"""``/api/leaderboard`` - the final models: one validated set per profile (B7, ADR 0050).

A profile's leaderboard walks every family (``app.backtest.families``), long only, and long and
short (and short only when asked, AG2), forward on the profile's symbols together
(``app.backtest.leaderboard``), as a background job: each finished family is saved at once, so a run
stopped midway resumes where it stopped. A family's rank is the median over the symbols of its
out-of-sample Deflated Sharpe, deflated by every configuration of every family of the profile tried
on the symbol (the conservative count); beside it, the account its symbols make together against
holding them all, judged by the run's declared role (BT1, ``app.backtest.account``: it beats the
index, or it cuts risk), and on how many symbols it beat buy-and-hold after costs. A family needs
``min_trades`` (30 by default) out of sample over all the symbols to be ranked. The top row, and any
row saved, is then run once on the holdout no choice has seen; Save stores it as the strategy
"<Profile> — vN · <side>", marked when it cuts risk, or does not do what its role asks.
"""

from __future__ import annotations

import json
import logging
import math
import re
import statistics
import threading
import uuid
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING, Annotated, Any, Literal, cast

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, field_validator

from app.api import failures
from app.api import trials as tr
from app.api.backtest import BacktestSettings, engine_settings
from app.api.deps import (
    get_bar_service,
    get_claude,
    get_family_returns,
    get_leaderboard,
    get_leaderboard_jobs,
    get_meter,
    get_secrets,
    get_spread_profiles,
    get_strategies,
    get_trials,
    get_universe,
    get_untest,
)
from app.api.evaluate import WALK_STEPS
from app.api.family import FamilyParams, FamilyTestRow, FamilyTests, family
from app.api.ideas import why
from app.api.sectors import NO_SECTOR, placed
from app.api.strategies import Evidence, SavedModel, SymbolEvidence, WalkOf, source_of
from app.assistant.claude import ERRORS, ClaudeChoice, Turn, Usage, checked
from app.assistant.families import DraftFamilies, families_schema, system
from app.assistant.meter import Ledger
from app.assistant.translate import DraftRules
from app.backtest import evaluation as stats
from app.backtest import leaderboard as lb
from app.backtest.account import AgainstHolding, Role, Share, account_of, passes
from app.backtest.cash import since
from app.backtest.engine import Settings
from app.backtest.evaluation import Moments
from app.backtest.families import (
    SIDE_LABELS,
    SIDES,
    Axis,
    Family,
    Side,
    families_of,
    side_of,
    variant,
)
from app.backtest.family_returns import FamilyReturns, Series, daily_excess, on_symbol
from app.backtest.holdout import annual_return
from app.backtest.metrics import Metrics, excess_returns
from app.backtest.passport import Passport
from app.backtest.portfolio import Sleeve
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.research import moved, numbers
from app.backtest.signals import bar_days
from app.backtest.strategy import RulesStrategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError, RevisionConflictError
from app.models.agent import Reason
from app.models.bars import Interval
from app.models.calc import (
    HOLDOUT_PCT,
    MIN_TRADES,
    RISK_FALL_PCT,
    HoldoutPct,
    MinTrades,
    RiskFallPct,
)
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

if TYPE_CHECKING:
    import anthropic
    from anthropic.types.beta import BetaTextBlockParam

router = APIRouter(tags=["leaderboard"])
logger = logging.getLogger(__name__)

_LARGE = ["SPY", "QQQ", "IWM", "DIA", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META"]
_RUNNING = "A leaderboard or a passport is running"
#: A stored run whose windows cannot be read again as they were.
CHANGED = "Older bars were added since the board ran, and its windows moved: run the board again"
BUSY: dict[int | str, dict[str, Any]] = {409: {"description": _RUNNING}}

#: What a background run belongs to: a profile's board, the portfolio's (BT2) or a passport (BT3).
type RunKey = ProfileId | Literal["portfolio", "passport"]


class LeaderboardError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_leaderboard"


class LeaderboardBusyError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "leaderboard_running"


class RowNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "leaderboard_row_not_found"


class LeaderboardConfig(BaseModel):
    symbols: list[Annotated[str, Field(min_length=1, max_length=20)]] = Field(
        min_length=1, max_length=20
    )
    settings: BacktestSettings
    in_sample_years: float = Field(ge=0.25, le=50)
    out_of_sample_years: float = Field(ge=0.05, le=20)
    short_only: bool = Field(
        default=False,
        description="Walk each family short only too (AG2): a half more trials, every row held "
        "to a higher bar",
    )
    holdout_pct: HoldoutPct = Field(
        default=HOLDOUT_PCT, description="The share of the span held out, % (DEF6)"
    )
    min_trades: MinTrades = Field(
        default=MIN_TRADES, description="The out-of-sample trades a row needs (DEF6)"
    )
    role: Role | None = Field(
        default=None,
        description="What the models are for, declared before the run (BT1): `beat` the index, or "
        "cut `risk`; null: a run before roles, judged by the symbols that beat buy-and-hold",
    )
    risk_fall_pct: RiskFallPct = Field(
        default=RISK_FALL_PCT,
        description="A cuts-risk model's deepest fall, at most this % of holding's",
    )
    family: FamilyParams = Field(
        default_factory=FamilyParams,
        description="The tests on each symbol's rows when the run ends (QB3)",
    )

    @property
    def sides(self) -> tuple[Side, ...]:
        return SIDES if self.short_only else SIDES[:2]

    @field_validator("symbols")
    @classmethod
    def _once_each(cls, symbols: list[str]) -> list[str]:
        """Upper case, each once (a symbol twice would count twice in every median)."""
        return list(dict.fromkeys(s.strip().upper() for s in symbols))


def _costs(slippage_bps: float) -> BacktestSettings:
    return BacktestSettings(slippage_bps=slippage_bps, borrow_pct=1)


#: A ready symbol list beside the large companies' (BT1, ADR 0259): stock markets, bonds, credit,
#: gold, commodities, real estate and the S&P 500's older sectors, so a board is not only shares
#: that did well.
DIVERSIFIED_ETFS = [
    *("SPY", "QQQ", "IWM", "EFA", "EEM"),
    *("TLT", "IEF", "LQD", "GLD", "DBC", "VNQ"),
    *("XLE", "XLF", "XLK", "XLU", "XLP", "XLV", "XLI", "XLB", "XLY"),
]

#: The user's choices before B7 (2026-11-29): each profile's symbols, costs and windows.
DEFAULTS: dict[ProfileId, LeaderboardConfig] = {
    ProfileId.DAY: LeaderboardConfig(
        symbols=_LARGE,
        settings=_costs(3),
        in_sample_years=0.25,
        out_of_sample_years=1 / 12,
        role="beat",
    ),
    ProfileId.SWING: LeaderboardConfig(
        symbols=_LARGE, settings=_costs(2), in_sample_years=1, out_of_sample_years=0.25, role="beat"
    ),
    ProfileId.POSITION: LeaderboardConfig(
        symbols=_LARGE, settings=_costs(1), in_sample_years=4, out_of_sample_years=1, role="beat"
    ),
    ProfileId.LONG_TERM: LeaderboardConfig(
        symbols=_LARGE, settings=_costs(1), in_sample_years=10, out_of_sample_years=3, role="beat"
    ),
}


class AxisOut(BaseModel):
    what: str
    values: list[float]


class FamilyOut(BaseModel):
    id: str
    name: str
    description: str
    axes: list[AxisOut]
    points: int
    claude: bool = Field(default=False, description="Proposed by Claude (it can be removed)")
    research: bool = Field(
        default=False,
        description="Found by the research agent, on days this board scores (BT4; removable)",
    )


class ProposeRequest(ClaudeChoice):
    count: int = Field(default=2, ge=1, le=3)
    goal: str = Field(default="", max_length=500, description="Optional: what to look for")


class ProposeOut(BaseModel):
    families: list[FamilyOut]
    usage: Usage


class SymbolOut(BaseModel):
    symbol: str
    note: str | None = Field(description="Why it has no result (too short)")
    first: date | None = Field(description="Its first out-of-sample bar")
    last: date | None
    strategy: Metrics | None = Field(description="The out-of-sample windows stitched")
    buy_and_hold: Metrics | None = Field(description="Over the same bars")
    beat: bool | None = Field(description="Its net annual return above buy-and-hold's")
    returns: Moments | None = Field(
        default=None, description="Its out-of-sample bar returns' Sharpe and shape (for the DSR)"
    )
    bars_per_year: float | None = None
    deflated_sharpe: float | None = None
    benchmark: float | None = Field(
        default=None,
        description="SR0, a bar: the best Sharpe its trials would reach with no skill (null in "
        "a row saved before AG1b)",
    )
    trials: int = Field(default=0, description="Configurations of the profile's families on it")
    trades: int | None = Field(
        default=None,
        description="Its out-of-sample trades the strategy closed (a close at a window's end does "
        "not count; null in a row saved before ADR 0053)",
    )
    family: FamilyTestRow | None = Field(
        default=None,
        description="Against buy-and-hold among the run's rows on this symbol (QB3); null: not "
        "tested (the run has not finished, or ran before QB3)",
    )


class WindowOut(BaseModel):
    first: date
    last: date
    values: list[float] = Field(description="The point chosen, one value an axis")
    symbols: int = Field(description="Symbols that took part in the choice")


class HeldOut(BaseModel):
    symbol: str
    strategy: Metrics
    buy_and_hold: Metrics
    beat: bool


class HoldoutOut(BaseModel):
    first: date
    symbols: list[HeldOut]
    beat: int
    trades: int
    median_return: float | None
    median_hold_return: float | None
    account: AgainstHolding | None = Field(default=None, description="As the row's, on the holdout")
    passes: bool | None = Field(default=None, description="As the row's, on the holdout")


class RowOut(BaseModel):
    family: str
    side: Side
    name: str
    description: str
    axes: list[str]
    values: list[float] | None = Field(description="The last window's point: the model's numbers")
    windows: list[WindowOut]
    symbols: list[SymbolOut]
    median_dsr: float | None = None
    median_sharpe: float | None
    beat: int
    scored: int = Field(description="Symbols with an out-of-sample result")
    trades: int = Field(
        description="Out-of-sample trades the strategy closed, over the symbols (a close at a "
        "window's end does not count)"
    )
    worst_drawdown: float | None
    median_return: float | None
    median_hold_return: float | None
    survives: int = Field(default=0, description="Symbols where it survives its family (StepM)")
    tested: int = Field(default=0, description="Symbols where its family was tested")
    account: AgainstHolding | None = Field(
        default=None,
        description="Its symbols on one account beside holding them all, out of sample (BT1); "
        "null: a run before it, or a sector's rows",
    )
    passes: bool | None = Field(
        default=None,
        description="Its account does what the run's role asks, out of sample; null: not judged",
    )
    note: str | None = None
    holdout: HoldoutOut | None = None
    passport: Passport | None = Field(
        default=None, description="Its robustness tests (BT3); null: not run on this row"
    )
    rank: int | None = None


Status = Literal["running", "stopped", "done", "failed"]


class RunOut(BaseModel):
    config: LeaderboardConfig
    until: date = Field(description="The run's last day (fixed when it starts)")
    holdout: date | None = Field(description="The holdout's first day, the same for every symbol")
    status: Status
    error: str | None
    skipped: dict[str, str] = Field(description="Symbols that could not be loaded, and why")
    done: int = Field(description="Windows walked, over every family")
    total: int
    rows: list[RowOut] = Field(description="Ranked first, by the median Deflated Sharpe")
    family: dict[str, FamilyTests] = Field(
        default_factory=dict[str, FamilyTests],
        description="Each symbol's family of rows (its rows are on the rows' symbols); empty: "
        "not tested yet (QB3)",
    )


class SectorChoice(BaseModel):
    sector: str
    stocks: list[str] = Field(
        description="The sector's stocks in the universe (without its ETF): a symbol list to run"
    )
    on_board: int = Field(description="Symbols of the last run in the sector, its ETF included")


class LeaderboardOut(BaseModel):
    profile: ProfileId
    families: list[FamilyOut]
    defaults: LeaderboardConfig
    run: RunOut | None = Field(
        description="The last run; with ?sector=, its rows read on that sector's symbols only"
    )
    sectors: list[SectorChoice] = Field(
        description="The universe's sectors, then the symbols without one (E4)"
    )
    diversified: list[str] = Field(
        description="The ready list of ETFs of many kinds, those in the universe (BT1)"
    )
    saved: list[str] = Field(description="The profile's saved models, newest first")
    running: RunKey | None = Field(
        default=None,
        description="The profile whose leaderboard is running, the portfolio's "
        "(BT2) or a passport (BT3): one runs at a time",
    )
    passport: PassportRun | None = Field(
        default=None, description="The last passport asked for since the app started (BT3)"
    )
    fallen: dict[str, failures.Fall] = Field(
        description="Rules that fell before the last run (BT4), by their row there "
        "(`<family>:<side>`), judged by its role",
    )


class PassportRun(BaseModel):
    """A row's robustness tests in the background (BT3)."""

    board: ProfileId | Literal["portfolio"]
    row: str = Field(description="`<family>:<side>`, or the portfolio's way")
    status: Status
    error: str | None = None
    done: int = 0
    total: int = 0


class SaveRequest(BaseModel):
    family: str
    side: Side


class SaveOut(BaseModel):
    name: str
    row: RowOut


# --- Rows -----------------------------------------------------------------------------------------


def _median(values: Sequence[float | None]) -> float | None:
    finite = [v for v in values if v is not None and abs(v) != float("inf")]
    return statistics.median(finite) if finite else None


def row_of(family: Family, side: Side, walked: lb.Walked, capital: float) -> RowOut:
    """A family's row, before its Deflated Sharpes (``deflate``)."""
    symbols: list[SymbolOut] = []
    for run in walked.runs:
        if run.metrics is None or run.held is None or run.equity is None:
            symbols.append(
                SymbolOut(
                    symbol=run.info.symbol,
                    note="Too short: its history covers no in-sample window",
                    first=None,
                    last=None,
                    strategy=None,
                    buy_and_hold=None,
                    beat=None,
                )
            )
            continue
        symbols.append(
            SymbolOut(
                symbol=run.info.symbol,
                note=None,
                first=run.first,
                last=run.last,
                strategy=run.metrics,
                buy_and_hold=run.held,
                beat=annual_return(run.metrics) > annual_return(run.held),
                returns=stats.moments(excess_returns(run.equity, capital, run.idle)),
                bars_per_year=run.bars_per_year,
                trades=run.decided,
            )
        )
    return RowOut(
        family=family.id,
        side=side,
        name=f"{family.name}, {SIDE_LABELS[side]}",
        description=family.strategy.description,
        axes=[a.what for a in family.axes],
        values=walked.values,
        windows=[
            WindowOut(first=c.first, last=c.last, values=c.values, symbols=c.symbols)
            for c in walked.windows
        ],
        **_over(symbols),
    )


def _over(symbols: list[SymbolOut]) -> dict[str, Any]:
    """A row's numbers over ``symbols`` (all of the run's, or a sector's)."""
    done = [s for s in symbols if s.strategy is not None]
    return {
        "symbols": symbols,
        "beat": sum(1 for s in done if s.beat),
        "scored": len(done),
        "trades": sum(s.trades or 0 for s in done),
        "survives": sum(1 for s in done if s.family is not None and s.family.survives),
        "tested": sum(1 for s in done if s.family is not None),
        "worst_drawdown": min(
            (s.strategy.max_drawdown for s in done if s.strategy is not None), default=None
        ),
        "median_sharpe": _median([s.strategy.sharpe for s in done if s.strategy is not None]),
        "median_return": _median(
            [annual_return(s.strategy) for s in done if s.strategy is not None]
        ),
        "median_hold_return": _median(
            [annual_return(s.buy_and_hold) for s in done if s.buy_and_hold is not None]
        ),
    }


def deflate(
    row: RowOut, trials: Callable[[str], tr.Trials], min_trades: int = MIN_TRADES
) -> RowOut:
    """``row`` with each symbol's Deflated Sharpe among its ``trials`` (all the profile's so far),
    their median and the note that keeps it out of the ranking."""
    symbols: list[SymbolOut] = []
    for s in row.symbols:
        tried = trials(s.symbol)
        dsr = bar = None
        if s.returns is not None and s.bars_per_year is not None and s.bars_per_year > 0:
            bar = stats.expected_max_sharpe(tried.count, tried.variance / s.bars_per_year)
            value = stats.psr(s.returns, bar)  # the Deflated Sharpe
            dsr = value if math.isfinite(value) else None
        update = {"deflated_sharpe": dsr, "benchmark": bar, "trials": tried.count}
        symbols.append(s.model_copy(update=update))
    median_dsr = _median([s.deflated_sharpe for s in symbols if s.strategy is not None])
    note = None
    if not row.scored:
        note = "No symbol has the history of one window"
    elif row.trades < min_trades:
        note = f"Not enough trades: {row.trades} out of sample ({min_trades} needed)"
    elif median_dsr is None:
        note = "No Deflated Sharpe: no symbol's returns vary"
    return row.model_copy(update={"symbols": symbols, "median_dsr": median_dsr, "note": note})


def ranked(rows: Sequence[RowOut]) -> list[RowOut]:
    """The rows without a note by the median Deflated Sharpe, ties by the median out-of-sample
    Sharpe (best first), then the rest as they ran."""
    good = sorted(
        (r for r in rows if r.note is None and r.median_dsr is not None),
        key=lambda r: (-(r.median_dsr or 0.0), -(r.median_sharpe or 0.0)),
    )
    rest = [r for r in rows if r.note is not None or r.median_dsr is None]
    return [r.model_copy(update={"rank": k + 1}) for k, r in enumerate(good)] + [
        r.model_copy(update={"rank": None}) for r in rest
    ]


def holdout_of(held: Sequence[lb.Held], first: date) -> HoldoutOut:
    out = [
        HeldOut(
            symbol=h.info.symbol,
            strategy=h.metrics,
            buy_and_hold=h.held,
            beat=annual_return(h.metrics) > annual_return(h.held),
        )
        for h in held
    ]
    return _held_over(first, out)


def _held_over(first: date, out: list[HeldOut]) -> HoldoutOut:
    return HoldoutOut(
        first=first,
        symbols=out,
        beat=sum(1 for h in out if h.beat),
        trades=sum(h.strategy.trades for h in out),
        median_return=_median([annual_return(h.strategy) for h in out]),
        median_hold_return=_median([annual_return(h.buy_and_hold) for h in out]),
    )


def judged(
    config: LeaderboardConfig,
    settings: Settings,
    listings: Sequence[lb.Listing],
    runs: Sequence[lb.SymbolRun | lb.Held],
) -> dict[str, Any]:
    """The account of ``runs`` and whether it does what the run's role asks (BT1)."""
    account = account_of(shares_of(listings, runs), settings.capital, settings.calc)
    if config.role is None or account is None:
        return {"account": account, "passes": None}
    good = passes(config.role, config.risk_fall_pct, account)
    return {"account": account, "passes": good}


def shares_of(
    listings: Sequence[lb.Listing], runs: Sequence[lb.SymbolRun | lb.Held]
) -> list[Share]:
    """Each symbol's run as a share of the account."""
    times = {x.info.symbol: x.frame.time for x in listings}
    shares: list[Share] = []
    for r in runs:
        if r.equity is None or r.held_equity is None:
            continue
        t = times[r.info.symbol]
        trades = [
            replace(x, entry_index=x.entry_index - r.start, exit_index=x.exit_index - r.start)
            for x in r.trades
        ]
        at = t[r.start : r.start + len(r.equity)]
        shares.append(Share(Sleeve(at, r.equity, trades, since=since(t, r.start)), r.held_equity))
    return shares


def narrowed(row: RowOut, keep: Callable[[str], bool]) -> RowOut:
    """``row`` read on the symbols ``keep`` holds only (a sector, E4): the same result a symbol,
    with the medians and counts over those symbols. Nothing is run, chosen or deflated again: the
    model's numbers were chosen on all the run's symbols, and its note (why it is not ranked)
    stays the whole run's. The account is of all the symbols: a part of them has none (the run
    keeps its numbers, not its curves)."""
    symbols = [s for s in row.symbols if keep(s.symbol)]
    if len(symbols) == len(row.symbols):
        return row
    held = row.holdout
    return row.model_copy(
        update={
            **_over(symbols),
            "median_dsr": _median([s.deflated_sharpe for s in symbols if s.strategy is not None]),
            "account": None,
            "passes": None,
            "passport": None,
            "holdout": None
            if held is None
            else _held_over(held.first, [h for h in held.symbols if keep(h.symbol)]),
        }
    )


#: What a saved model's name ends with when it does not beat buy-and-hold, or does not cut risk
#: (BT1): a board's "no edge" (``name.endswith(NO_EDGE)``).
NO_BEAT, NO_CUT = " (does not beat buy-and-hold)", " (does not cut risk)"
NO_EDGE = (NO_BEAT, NO_CUT)
#: And when it passed as a model that cuts risk: the role is beside it wherever its name is.
CUTS_RISK = " · cuts risk"
ROLE_LABELS: dict[Role, str] = {"beat": "beats the index", "risk": "cuts risk"}
FAILS: dict[Role, str] = {
    "beat": " It does not beat buy-and-hold after costs.",
    "risk": " It does not cut risk enough to be worth its costs.",
}
#: A saved model's side in its name: with the mark, a name fits a document name (60 characters).
NAME_SIDES: dict[Side, str] = {"long": "long only", "both": "long+short", "short": "short only"}


def evidence_of(row: RowOut, role: Role | None = None) -> Evidence:
    """What a saved model keeps of its row (AG1b): the row's counts, and each symbol's
    out-of-sample and holdout results with the record its Sharpe needs (MinTRL, in bars)."""
    held = row.holdout
    on_holdout = {} if held is None else {h.symbol: h for h in held.symbols}
    symbols: list[SymbolEvidence] = []
    for s in row.symbols:
        needed = None
        if s.returns is not None and s.benchmark is not None:
            length = stats.min_track_record(s.returns, s.benchmark)
            needed = length if math.isfinite(length) else None
        h = on_holdout.get(s.symbol)
        symbols.append(
            SymbolEvidence(
                symbol=s.symbol,
                deflated_sharpe=s.deflated_sharpe,
                trials=s.trials,
                beat=s.beat,
                track_bars=None if s.returns is None else s.returns.count,
                min_track_bars=needed,
                bars_per_year=s.bars_per_year,
                holdout_return=None if h is None else annual_return(h.strategy),
                holdout_hold_return=None if h is None else annual_return(h.buy_and_hold),
                survives=None if s.family is None else s.family.survives,
            )
        )
    return Evidence(
        family=row.name,
        side=row.side,
        median_dsr=row.median_dsr,
        beat=row.beat,
        scored=row.scored,
        trades=row.trades,
        holdout_beat=0 if held is None else held.beat,
        holdout_symbols=0 if held is None else len(held.symbols),
        symbols=symbols,
        role=role,
        account=row.account,
        holdout_account=None if held is None else held.account,
        passport=row.passport,
    )


def beats(row: RowOut, role: Role | None) -> bool:
    """Its account does what ``role`` asks, out of sample and on the holdout; in a run before
    roles, more than half its symbols beat buy-and-hold after costs in both."""
    held = row.holdout
    if held is None:
        return False
    if role is not None:
        return bool(row.passes and held.passes)
    return row.beat * 2 > row.scored and held.beat * 2 > len(held.symbols)


def ending(role: Role | None, good: bool) -> str:
    """The end of a saved model's name: what it does."""
    if role == "risk":
        return CUTS_RISK if good else NO_CUT
    return "" if good else NO_BEAT


def _account_text(row: RowOut, role: Role | None) -> str:
    """The accounts' returns a year in a saved model's description."""
    parts = [
        f"{where} {fmt(100 * annual_return(a.strategy), 'percent')} a year against "
        f"{fmt(100 * annual_return(a.buy_and_hold), 'percent')} holding"
        for where, a in (
            ("out of sample", row.account),
            ("holdout", None if row.holdout is None else row.holdout.account),
        )
        if a is not None
    ]
    if role is None or not parts:
        return ""
    return f" On one account ({ROLE_LABELS[role]}): {'; '.join(parts)}."


# --- The job --------------------------------------------------------------------------------------


@dataclass(slots=True)
class Job:
    stop: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None
    done: int = 0
    total: int = 0

    @property
    def alive(self) -> bool:
        return self.thread is not None and self.thread.is_alive()


@dataclass(slots=True)
class Jobs:
    """The background runs (one at a time: they share the machine)."""

    _jobs: dict[RunKey, Job] = field(default_factory=dict[RunKey, Job])
    _lock: threading.Lock = field(default_factory=threading.Lock)
    #: Profiles whose run resumes when the one running ends (AG7's hypotheses), in order.
    _queued: list[ProfileId] = field(default_factory=list[ProfileId])
    _closed: bool = False
    #: Resumes a profile's last run (the app sets it: ``resume_run`` with its stores).
    resume: Callable[[ProfileId], None] | None = None
    #: The last passport asked for (BT3): its result is on its row.
    passport: PassportRun | None = None

    def passport_run(self) -> PassportRun | None:
        if self.passport is None or self.running() != "passport":
            return self.passport
        done, total = self.progress("passport") or (0, 0)
        return self.passport.model_copy(update={"status": "running", "done": done, "total": total})

    def running(self) -> RunKey | None:
        with self._lock:
            return next((p for p, j in self._jobs.items() if j.alive), None)

    def progress(self, key: RunKey) -> tuple[int, int] | None:
        job = self._jobs.get(key)
        return None if job is None else (job.done, job.total)

    @contextmanager
    def idle(self, busy: str = f"{_RUNNING}: stop it first") -> Generator[None]:
        """No run alive (409 ``busy`` otherwise), and none starts until the block ends: a check
        and the writes after it are one step (V4)."""
        with self._lock:
            if any(j.alive for j in self._jobs.values()):
                raise LeaderboardBusyError(busy)
            yield

    def start(self, key: RunKey, target: Callable[[Job], None]) -> None:
        """Start ``key``'s run: called inside ``idle()``, after its document is written."""
        job = Job()
        if self.passport is not None and self.passport.board == key:
            self.passport = None  # of a row this run walks again (BT6)

        def body(j: Job) -> None:
            try:
                target(j)
            finally:  # the next queued run starts once this thread has ended
                ended = threading.current_thread()
                threading.Thread(target=self._next, args=(ended,), daemon=True).start()

        job.thread = threading.Thread(
            target=body, args=(job,), daemon=True, name=f"leaderboard-{key}"
        )
        self._jobs[key] = job
        job.thread.start()

    def walk(self, profile: ProfileId) -> bool:
        """Resume ``profile``'s run now (True), or queue it until the run going on ends."""
        if self.resume is None:
            return False
        try:
            self.resume(profile)
        except LeaderboardBusyError:
            with self._lock:
                if profile not in self._queued:
                    self._queued.append(profile)
                ended = not any(j.alive for j in self._jobs.values())
            if ended:  # the run ended between the check and the queueing: its _next saw no queue
                self._drain()
            return False
        return True

    def queued(self, profile: ProfileId) -> bool:
        with self._lock:
            return profile in self._queued

    def _next(self, ended: threading.Thread) -> None:
        ended.join()
        self._drain()

    def _drain(self) -> None:
        """Start the first queued run; one that fails is logged and dropped."""
        while True:
            with self._lock:
                if self._closed or not self._queued:
                    return
                profile = self._queued.pop(0)
            try:
                self.walk(profile)
            except Exception:
                logger.exception("The queued %s leaderboard run did not start", profile.value)
                continue
            return

    def stop(self, key: RunKey) -> None:
        """Stop ``key``'s run; the runs queued behind it are dropped too (Run walks them)."""
        with self._lock:
            self._queued.clear()
        job = self._jobs.get(key)
        if job is not None:
            job.stop.set()

    def stop_all(self, timeout: float = 30) -> None:
        with self._lock:
            self._closed = True  # nothing queued starts after
        for job in self._jobs.values():
            job.stop.set()
        for job in self._jobs.values():
            if job.thread is not None:
                job.thread.join(timeout)


def read_run(store: DocumentStore, profile: ProfileId) -> tuple[int, Document | None]:
    """(revision, document): 0 and None when the profile has no run."""
    found = store.get(profile.value)
    return (0, None) if found is None else (found[0], found[1])


def write_run(store: DocumentStore, profile: ProfileId, revision: int, document: Document) -> int:
    """Save on top of ``revision`` (the one read; another writer meanwhile is a 409)."""
    return store.put(profile.value, revision, document)[0]


def listings_of(
    profile: ProfileId, symbols: Sequence[str], until: date, service: BarService
) -> tuple[list[lb.Listing], dict[str, str]]:
    out: list[lb.Listing] = []
    skipped: dict[str, str] = {}
    for symbol in symbols:
        try:
            bars, source = source_of(symbol, PROFILES[profile], None, until, service)
        except (ChartLabError, ValueError) as e:
            skipped[symbol] = why(e)
            continue
        if len(bars.frame) < 2:  # noqa: PLR2004
            skipped[symbol] = "Fewer than two bars"
        elif any(x.info.symbol == bars.symbol.symbol for x in out):
            skipped[symbol] = f"The same symbol as {bars.symbol.symbol}"
        else:
            out.append(lb.Listing(bars.symbol, source))
    return out, skipped


def run_listings(
    profile: ProfileId, document: Document, service: BarService
) -> tuple[list[lb.Listing], dict[str, str]]:
    """The run's symbols: as the config says when it starts; after that, exactly the ones that
    loaded then (a resumed run or a save on other symbols would compare unlike rows)."""
    config = LeaderboardConfig.model_validate(document["config"])
    until = date.fromisoformat(str(document["until"]))
    loaded = cast("list[str] | None", document.get("loaded"))
    listings, skipped = listings_of(profile, loaded or config.symbols, until, service)
    if loaded is not None and skipped:
        raise LeaderboardError(
            f"{', '.join(skipped)} loaded when this run started but not now: run again with "
            "other choices to start afresh"
        )
    return listings, skipped


#: The id of a family the research agent found (BT4, ``app.api.agent.strategy_of``).
RESEARCH = "research_"
#: What its saved model says of itself: the days that score it are not new to its rule.
SEEN = " The research agent found its rule on these same days."


def _claude_name(profile: ProfileId) -> str:
    return f"{profile.value}:claude"


def added_families(store: DocumentStore, profile: ProfileId) -> list[Family]:
    found = store.get(_claude_name(profile))
    stored = cast("list[dict[str, Any]]", (found[1].get("families") if found else None) or [])
    # The axes as they were walked: a later change of an indicator's numbers must not move them.
    return [
        Family(
            f["id"],
            profile,
            f["name"],
            RulesStrategy.model_validate(f["strategy"]),
            tuple(Axis(a[0], tuple(a[1]), tuple(a[2]), a[3]) for a in f["axes"]),
        )
        for f in stored
    ]


def families(store: DocumentStore, profile: ProfileId) -> list[Family]:
    """The profile's built-in families, the ones Claude proposed and the research agent's."""
    return families_of(profile) + added_families(store, profile)


def axes_of(strategy: RulesStrategy) -> tuple[Axis, ...]:
    """A proposed family's axes: its first two numbers that move (not the trade cap), each moved
    by B4's walk-forward steps (-50% to +50%)."""
    cap = PROFILES[strategy.profile].default_max_trades
    out: list[Axis] = []
    for what, base, integer, low, high, path in numbers(strategy, cap, ()):
        values = sorted({moved(base, step, integer, low, high) for step in WALK_STEPS})
        # The long-only variant has no short side: a number of it cannot move there (one of the
        # long side does not move the short-only variant: its points are one configuration).
        movable = path[0] not in ("short", "max_trades")
        if movable and len(values) > 1 and len(out) < 2:  # noqa: PLR2004
            out.append(Axis(what, tuple(path), tuple(values), integer))
    return tuple(out)


def _walks(family: Family, side: Side) -> bool:
    """Short only walks a family with a short side (a long-only family has nothing to enter)."""
    return side != "short" or bool(family.strategy.short.entry)


def _sides(family: Family, config: LeaderboardConfig) -> list[Side]:
    """The sides a run walks a family on: the config's, a research proposal's only its own."""
    if family.id.startswith(RESEARCH):
        return [side_of(family.strategy)]
    return [d for d in config.sides if _walks(family, d)]


def _parts(
    store: DocumentStore, profile: ProfileId, config: LeaderboardConfig
) -> list[tuple[Family, Side]]:
    """The run's families, each side it walks."""
    return [(f, d) for f in families(store, profile) for d in _sides(f, config)]


def rows_of(document: Document) -> dict[str, RowOut]:
    rows = cast("dict[str, Any]", document.get("rows") or {})
    return {k: RowOut.model_validate(v) for k, v in rows.items()}


def series_of(
    walked: lb.Walked, listings: Sequence[lb.Listing], interval: Interval, capital: float
) -> dict[str, Series]:
    """Each symbol's daily excess over buy-and-hold out of sample (QB3)."""
    frames = {x.info.symbol: x.frame for x in listings}
    out: dict[str, Series] = {}
    for run in walked.runs:
        equity, held = run.equity, run.held_equity
        if equity is None or held is None or len(held) != len(equity):
            continue
        days = bar_days(frames[run.info.symbol], interval)[run.start : run.start + len(equity)]
        if len(days) == len(equity):
            out[run.info.symbol] = daily_excess(days, equity, held, capital, run.bars_per_year)
    return out


def tested(
    rows: dict[str, RowOut], returns: FamilyReturns, profile: ProfileId, params: FamilyParams
) -> tuple[dict[str, RowOut], dict[str, FamilyTests]]:
    """On each symbol, the rows that ran there against buy-and-hold as one family (QB3); each
    row's symbols with their result, and each symbol's family (its rows left in ``rows``)."""
    by_symbol: dict[str, dict[str, Series]] = {}
    for name in rows:
        kept = returns.load(profile, name)
        if kept is None:  # walked before QB3 (or its file is gone): a part is not the family
            return rows, {}
        for symbol, series in kept.items():
            by_symbol.setdefault(symbol, {})[name] = series
    results: dict[tuple[str, str], FamilyTestRow] = {}
    families_out: dict[str, FamilyTests] = {}
    for symbol, members in by_symbol.items():
        names, excess, per_year = on_symbol(members)
        out = family(excess, params, per_year, "buy_and_hold")
        if out is None:
            continue
        families_out[symbol] = out.model_copy(update={"rows": []})
        for name, result in zip(names, out.rows, strict=True):
            if result is not None:
                results[name, symbol] = result
    updated: dict[str, RowOut] = {}
    for name, row in rows.items():
        symbols = [
            s.model_copy(update={"family": results.get((name, s.symbol))}) for s in row.symbols
        ]
        updated[name] = row.model_copy(update={**_over(symbols), "symbols": symbols})
    return updated, families_out


def run_job(  # noqa: PLR0915 - one run in order: load, walk each family, deflate, holdout
    job: Job,
    profile: ProfileId,
    store: DocumentStore,
    trials: DocumentStore,
    service: BarService,
    profiles: SpreadProfiles,
    returns: FamilyReturns,
) -> None:
    """Walk every family of ``profile`` not walked yet, saving each; then the top on the holdout.
    However it ends, every row is deflated by the final count of the profile's trials."""
    revision, found = read_run(store, profile)
    document: Document = found or {}
    rows = rows_of(document)

    def tried(symbol: str) -> tr.Trials:
        return tr.counted(trials, f"leaderboard:{profile}", symbol)

    def save() -> None:
        nonlocal revision
        document["rows"] = {k: r.model_dump(mode="json") for k, r in rows.items()}
        document["done"], document["total"] = job.done, job.total
        revision = write_run(store, profile, revision, document)

    min_trades = MIN_TRADES
    try:
        config = LeaderboardConfig.model_validate(document["config"])
        min_trades = config.min_trades
        listings, skipped = run_listings(profile, document, service)
        if "loaded" not in document:
            document["skipped"] = skipped
            if not listings:
                raise LeaderboardError("No symbol could be loaded")
            document["loaded"] = [x.info.symbol for x in listings]
        holdout = int(
            cast(
                "int", document.get("holdout_ts") or lb.holdout_start(listings, config.holdout_pct)
            )
        )
        document["holdout_ts"] = holdout
        prof = PROFILES[profile]
        interval = listings[0].source.interval
        settings = engine_settings(config.settings, prof, profiles)
        first = min(int(x.frame.time[0]) for x in listings)
        document.setdefault("first_ts", first)  # a passport's windows are the ones walked here
        count = len(lb.windows(first, holdout, config.in_sample_years, config.out_of_sample_years))
        parts = _parts(store, profile, config)
        job.total = count * len(parts)
        if not rows:  # a new run: the last run's returns are not its rows'
            returns.clear(profile)
        save()
        for family, side in parts:
            name = f"{family.id}:{side}"
            if name in rows:
                job.done += count
                continue

            def tick() -> bool:
                job.done += 1
                return job.stop.is_set()

            walked = lb.walk(
                list(family.points(side)),
                listings,
                prof,
                interval,
                settings,
                holdout,
                config.in_sample_years,
                config.out_of_sample_years,
                key=lambda s: tr.config(s, interval)[1],
                tick=tick,
            )
            structure = tr.config(walked.model or variant(family.strategy, side), interval)[0]

            for run in walked.runs:
                tr.record(trials, structure, run.info.symbol, run.sharpes)  # B4's rules counter
                tr.record(trials, f"leaderboard:{profile}", run.info.symbol, run.sharpes)
            row = row_of(family, side, walked, settings.capital).model_copy(
                update=judged(config, settings, listings, walked.runs)
            )
            rows[name] = deflate(row, tried, min_trades)
            returns.save(profile, name, series_of(walked, listings, interval, settings.capital))
            save()
        rows = {k: deflate(r, tried, min_trades) for k, r in rows.items()}
        top = next((r for r in ranked(list(rows.values())) if r.rank == 1), None)
        if top is not None and top.holdout is None:
            rows[f"{top.family}:{top.side}"] = with_holdout(
                top, listings, profile, config, holdout, store, profiles
            )
        # A family added while it ran (Claude's) is not walked yet: Run resumes with it.
        missing = any(f"{f.id}:{d}" not in rows for f, d in _parts(store, profile, config))
        document["status"] = "stopped" if missing else "done"
        if not missing:  # every row walked: each symbol's rows are one family (QB3)
            rows, found = tested(rows, returns, profile, config.family)
            document["family"] = {k: v.model_dump(mode="json") for k, v in found.items()}
    except lb.Stopped:
        document["status"] = "stopped"
    except Exception as e:
        logger.exception("Leaderboard %s failed", profile)
        document["status"], document["error"] = "failed", why(e)
    try:
        # A stopped or failed run is ranked too: deflate the first families by the later trials.
        rows = {k: deflate(r, tried, min_trades) for k, r in rows.items()}
        save()
    except Exception:
        logger.exception("Leaderboard %s: the run's end could not be saved", profile)


def seen_in(profile: ProfileId, document: Document) -> list[failures.Seen]:
    """What a run says of its rules (BT4): the rows whose account a role judged."""
    config = LeaderboardConfig.model_validate(document["config"])
    role, fall = config.role, config.risk_fall_pct
    return [
        failures.seen_of(profile, key, row.side, row, role, fall, document).model_copy(
            update={"name": row.name.removesuffix(f", {SIDE_LABELS[row.side]}")}
        )
        for key, row in rows_of(document).items()
        if role is not None and row.passes is not None
    ]


def _model(row: RowOut, profile: ProfileId, store: DocumentStore) -> RulesStrategy:
    family = next((f for f in families(store, profile) if f.id == row.family), None)
    if family is None or row.values is None:
        raise RowNotFoundError(f"{row.name} has no model to run")
    return family.at(row.side, row.values)


def with_holdout(
    row: RowOut,
    listings: Sequence[lb.Listing],
    profile: ProfileId,
    config: LeaderboardConfig,
    holdout: int,
    store: DocumentStore,
    profiles: SpreadProfiles,
) -> RowOut:
    """``row`` with its model's run on the holdout."""
    prof = PROFILES[profile]
    settings = engine_settings(config.settings, prof, profiles)
    interval = listings[0].source.interval
    held = lb.on_holdout(_model(row, profile, store), listings, prof, interval, settings, holdout)
    out = holdout_of(held, lb.day_of(holdout))
    account = judged(config, settings, listings, held)
    return row.model_copy(update={"holdout": out.model_copy(update=account)})


# --- Endpoints ------------------------------------------------------------------------------------


def _family_out(f: Family) -> FamilyOut:
    return FamilyOut(
        id=f.id,
        name=f.name,
        description=f.strategy.description,
        axes=[AxisOut(what=a.what, values=list(a.values)) for a in f.axes],
        points=math.prod(len(a.values) for a in f.axes),
        claude=f.id.startswith("claude_"),
        research=f.id.startswith(RESEARCH),
    )


def _run_out(
    document: Document,
    alive: bool,
    progress: tuple[int, int] | None,
    keep: Callable[[str], bool] | None = None,
) -> RunOut:
    """The stored run; with ``keep``, its rows read on those symbols only (``narrowed``)."""
    rows = list(rows_of(document).values())
    if keep is not None:
        rows = [narrowed(r, keep) for r in rows]
    status = cast("Status", document.get("status") or "stopped")
    if alive:
        # Its end is saved a moment before its thread ends: "done" only once nothing runs, so a
        # Delete or a Run right after it is never refused as busy (AB2).
        status = "running"
    elif status == "running":
        status = "stopped"  # the app stopped meanwhile
    holdout = document.get("holdout_ts")
    stored = (
        int(cast("int", document.get("done") or 0)),
        int(cast("int", document.get("total") or 0)),
    )
    done, total = progress if alive and progress is not None else stored
    return RunOut(
        config=LeaderboardConfig.model_validate(document["config"]),
        until=date.fromisoformat(str(document["until"])),
        holdout=None if holdout is None else lb.day_of(int(cast("int", holdout))),
        status=status,
        error=cast("str | None", document.get("error")),
        skipped=cast("dict[str, str]", document.get("skipped") or {}),
        done=done,
        total=total,
        rows=ranked(rows),
        family={
            k: FamilyTests.model_validate(v)
            for k, v in cast("dict[str, Any]", document.get("family") or {}).items()
            if keep is None or keep(k)
        },
    )


def saved_models(strategies: DocumentStore, profile: ProfileId) -> list[tuple[int, str]]:
    """(version, name) of the profile's saved models, the newest first."""
    pattern = re.compile(rf"^{re.escape(PROFILES[profile].label)} — v(\d+)")
    found = ((pattern.match(name), name) for name, *_ in strategies.list())
    return sorted(((int(m.group(1)), name) for m, name in found if m), reverse=True)


@router.get("/leaderboard/{profile}", response_model=LeaderboardOut)
def get_board(
    profile: ProfileId,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    universe: Annotated[Universe, Depends(get_universe)],
    sector: Annotated[
        str | None, Query(description="Read the rows on this sector's symbols only")
    ] = None,
) -> LeaderboardOut:
    """The profile's families, its defaults, its last run (ranked) and its saved models. With
    ``sector`` (E4), the run's rows are read on the sector's symbols and ranked again; nothing
    runs and nothing stored changes."""
    running = jobs.running()  # before the rows: what a run writes as it ends is read, or read again
    _, document = read_run(store, profile)
    names, place = placed(universe)

    def sector_of(symbol: str) -> str:
        return place.get(symbol, (NO_SECTOR, False))[0]

    if sector is not None and sector not in (*names, NO_SECTOR):
        raise LeaderboardError(f"No sector {sector!r}")
    # The run's symbols as they loaded (an alias resolved); none before its first window.
    ran = cast("list[str]", [] if document is None else document.get("loaded") or [])

    def in_sector(symbol: str) -> bool:
        return sector_of(symbol) == sector

    keep = None if sector is None else in_sector
    run = (
        None
        if document is None
        else _run_out(document, running == profile, jobs.progress(profile), keep)
    )
    return LeaderboardOut(
        profile=profile,
        families=[_family_out(f) for f in families(store, profile)],
        defaults=DEFAULTS[profile],
        run=run,
        sectors=[
            SectorChoice(
                sector=name,
                stocks=[s for s, (at, etf) in place.items() if at == name and not etf],
                on_board=sum(1 for s in ran if sector_of(s) == name),
            )
            for name in (*names, NO_SECTOR)
        ],
        diversified=[s for s in DIVERSIFIED_ETFS if universe.resolve(s) is not None],
        saved=[name for _, name in saved_models(strategies, profile)],
        running=running,
        passport=jobs.passport_run(),
        fallen={} if run is None else failures.fallen(store, profile, run.config.role),
    )


@router.post("/leaderboard/{profile}/run", response_model=RunOut, responses=BUSY)
def start_run(
    profile: ProfileId,
    body: LeaderboardConfig,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    returns: Annotated[FamilyReturns, Depends(get_family_returns)],
) -> RunOut:
    """Start the profile's run in the background, or resume the last one if it did not finish
    with the same choices (its last day and holdout kept)."""
    if not families(store, profile):
        raise LeaderboardError(f"No families for the {PROFILES[profile].label} profile yet")
    config = body.model_dump(mode="json")
    with jobs.idle():  # no other run starts between the check and the writes
        revision, last = read_run(store, profile)
        was = None if last is None else LeaderboardConfig.model_validate(last["config"])
        was_json = None if was is None else was.model_dump(mode="json")
        # The family tests (QB3) are not the walk: other family settings resume the run, and a
        # done run's rows are tested again from their kept returns, nothing walked again.
        resume = (
            last is not None
            and was_json is not None
            and walk_of(was_json) == walk_of(config)
            and (last.get("status") != "done" or was_json["family"] != config["family"])
        )
        if last is not None and resume:
            last["config"] = config
        document: Document = (
            last
            if last is not None and resume
            else {
                "schema_version": SCHEMA_VERSION,
                "config": config,
                "until": (date.today() - timedelta(days=1)).isoformat(),
                "started": failures.now_text(),
                "rows": {},
            }
        )
        document["status"], document["error"] = "running", None
        write_run(store, profile, revision, document)
        if last is not None and not resume:
            failures.keep(store, seen_in(profile, last))
        jobs.start(
            profile,
            lambda job: run_job(job, profile, store, trials, service, profiles, returns),
        )
    return _run_out(document, True, (0, 0))


def walk_of(config: dict[str, Any]) -> dict[str, Any]:
    """A run's config without the tests on its family: what its walk depends on."""
    return {k: v for k, v in config.items() if k != "family"}


def resume_run(
    profile: ProfileId,
    store: DocumentStore,
    jobs: Jobs,
    trials: DocumentStore,
    service: BarService,
    profiles: SpreadProfiles,
    returns: FamilyReturns,
) -> None:
    """Resume the profile's last run with its own choices (it walks the families it has not
    walked); a finished one has nothing to walk. ``LeaderboardBusyError``: a run is going on."""
    _, last = read_run(store, profile)
    if last is None:
        raise LeaderboardError(f"The {PROFILES[profile].label} leaderboard has not run yet")
    if last.get("status") != "done":
        config = LeaderboardConfig.model_validate(last["config"])
        start_run(profile, config, store, jobs, trials, service, profiles, returns)


@router.post(
    "/leaderboard/{profile}/stop", status_code=HTTPStatus.NO_CONTENT, response_class=Response
)
def stop_run(profile: ProfileId, jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)]) -> None:
    """Stop after the window being walked; Run with the same choices resumes."""
    jobs.stop(profile)


@router.post(
    "/leaderboard/{profile}/save",
    response_model=SaveOut,
    responses={**BUSY, 404: {"description": "No such row (problem+json)"}},
)
def save_model(
    profile: ProfileId,
    body: SaveRequest,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
) -> SaveOut:
    """Run the row's model on the holdout (if not yet), then save it as "<Profile> — vN ·
    <side>"."""
    if jobs.running() is not None:
        raise LeaderboardBusyError(f"{_RUNNING}: save when it has finished")
    revision, document = read_run(store, profile)
    rows = {} if document is None else rows_of(document)
    row = rows.get(f"{body.family}:{body.side}")
    if document is None or row is None:
        raise RowNotFoundError(f"No {body.family} ({body.side}) row in the last run")
    model = _model(row, profile, store)
    if row.holdout is None:
        config = LeaderboardConfig.model_validate(document["config"])
        listings, _ = run_listings(profile, document, service)
        if not listings:
            raise LeaderboardError("No symbol could be loaded for the holdout")
        holdout = int(cast("int", document["holdout_ts"]))
        row = with_holdout(row, listings, profile, config, holdout, store, profiles)
        rows[f"{row.family}:{row.side}"] = row
        document["rows"] = {k: r.model_dump(mode="json") for k, r in rows.items()}
        write_run(store, profile, revision, document)  # a Run meanwhile: 409, nothing saved
    config_of = LeaderboardConfig.model_validate(document["config"])
    label = PROFILES[profile].label
    version = max((v for v, _ in saved_models(strategies, profile)), default=0) + 1
    role = config_of.role
    good = beats(row, role)
    name = f"{label} — v{version} · {NAME_SIDES[row.side]}{ending(role, good)}"
    held = row.holdout
    assert held is not None  # noqa: S101 - set above
    numbers = ", ".join(f"{a} {v:g}" for a, v in zip(row.axes, row.values or [], strict=False))
    text = (
        f"{row.name} ({numbers}). Out of sample: median Deflated Sharpe "
        f"{'n/a' if row.median_dsr is None else fmt(row.median_dsr, 'ratio')}, beat "
        "buy-and-hold on "
        f"{row.beat} of {row.scored} symbols; holdout from {held.first}: beat it on {held.beat} of "
        f"{len(held.symbols)}. Data to {document['until']}."
        + (SEEN if row.family.startswith(RESEARCH) else "")
        + _account_text(row, role)
        + ("" if good else FAILS[role or "beat"])
    )
    strategy = model.model_copy(update={"description": text[:500]})
    data = SavedModel(
        data_until=date.fromisoformat(str(document["until"])),
        symbols=[x.symbol for x in held.symbols],
        holdout_from=held.first,
        evidence=evidence_of(row, role),
        walk=WalkOf(
            family=row.family,
            symbols=cast("list[str] | None", document.get("loaded")) or list(config_of.symbols),
            config=cast("dict[str, object]", document["config"]),
            holdout=int(cast("int", document["holdout_ts"])),
        ),
    )
    strategies.put(
        name,
        0,
        {
            "schema_version": SCHEMA_VERSION,
            "strategy": strategy.model_dump(mode="json"),
            "model": data.model_dump(mode="json"),
        },
    )
    out = next(
        r for r in ranked(list(rows.values())) if (r.family, r.side) == (row.family, row.side)
    )
    return SaveOut(name=name, row=out)


def family_of(
    where: str, name: str, summary: str, rules: DraftRules, profile: ProfileId, known: list[Family]
) -> Family:
    """Claude's rules as a new family of ``profile`` (B7b; AG7's hypotheses too): its first two
    numbers as axes, every point of each side valid; a ``ValueError`` (``where``: the answer's
    part) sends the answer back."""
    strategy = rules.strategy()
    if strategy.profile != profile:
        raise ValueError(f"{where}: rules on the {profile.value} profile")
    if strategy.sizing.forecast != "har":  # the leaderboard reads no 5m bars (ADR 0071)
        raise ValueError(f"{where}: sizing.forecast must stay har")
    axes = axes_of(strategy)
    if not axes:
        raise ValueError(f"{where} ({name}): no number to tune")
    name = name.strip()[:40]
    if any(f.name == name for f in known):
        raise ValueError(f"{where}: {name!r} is already on the leaderboard")
    described = strategy.model_copy(update={"description": summary[:500]})
    fam = Family(f"claude_{uuid.uuid4().hex[:8]}", profile, name, described, axes)
    try:  # every point of each side must be a valid strategy
        for side in SIDES:
            if _walks(fam, side):
                list(fam.points(side))
    except (ValueError, IndexError, KeyError) as e:
        raise ValueError(f"{where} ({name}): {why(e)}") from None
    return fam


def add_families(store: DocumentStore, profile: ProfileId, new: Sequence[Family]) -> None:
    """Add ``new`` to the profile's families; a finished run is left to resume (Run walks the
    new ones only). A run going on is not touched: it ends stopped, its new families missing."""
    added = [
        {
            "id": f.id,
            "name": f.name,
            "strategy": f.strategy.model_dump(mode="json"),
            "axes": [[a.what, list(a.path), list(a.values), a.integer] for a in f.axes],
        }
        for f in new
    ]
    while True:  # another proposal saved meanwhile (it got through): add to it
        found = store.get(_claude_name(profile))
        stored = cast("list[Any]", (found[1].get("families") if found else None) or [])
        doc: Document = {"schema_version": SCHEMA_VERSION, "families": stored + added}
        try:
            store.put(_claude_name(profile), 0 if found is None else found[0], doc)
            break
        except RevisionConflictError:
            continue
    revision, run = read_run(store, profile)
    if run is not None and run.get("status") == "done":
        run["status"] = "stopped"  # Run resumes: the new families only
        write_run(store, profile, revision, run)


@router.post(
    "/leaderboard/{profile}/propose", response_model=ProposeOut, responses={**ERRORS, **BUSY}
)
def propose_families(
    profile: ProfileId,
    body: ProposeRequest,
    client: Annotated[object, Depends(get_claude)],
    meter: Annotated[Ledger, Depends(get_meter)],
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    secrets: Annotated[tuple[str, ...], Depends(get_secrets)],
) -> ProposeOut:
    """Claude's families for the profile (``app.assistant.families``: it sees no data and no
    result), each with its first two numbers as axes; added to the profile's families, and the
    last run left to resume (Run walks the new ones only)."""
    if jobs.running() is not None:
        raise LeaderboardBusyError(f"{_RUNNING}: stop it first")
    known = families(store, profile)

    def accept(text: str, last: bool) -> list[Family]:
        del last  # a failing family fails the answer both times
        drafts = DraftFamilies.model_validate_json(text).families
        if len(drafts) != body.count:
            raise ValueError(f"families: give exactly {body.count} (there were {len(drafts)})")
        out: list[Family] = []
        for i, d in enumerate(drafts):
            out.append(
                family_of(f"families[{i}]", d.name, d.summary, d.rules, profile, [*known, *out])
            )
        return out

    facts = {
        "profile": profile.value,
        "interval": PROFILES[profile].decision_intervals[0],
        "families": body.count,
        "goal": body.goal,
        "on_the_leaderboard": [
            {"name": f.name, "description": f.strategy.description}
            for f in known
            # The agent's are there because its holdout kept them: Claude sees no holdout's result.
            if not f.id.startswith(RESEARCH)
        ],
    }
    blocks: list[BetaTextBlockParam] = [
        {"type": "text", "text": system(), "cache_control": {"type": "ephemeral"}}
    ]
    claude = cast("anthropic.Anthropic", client)
    turns = [Turn(role="user", text=json.dumps(facts))]
    plan = meter.plan("leaderboard", body)
    new, _, usage = checked(claude, plan, blocks, turns, families_schema(), accept, secrets)
    add_families(store, profile, new)
    return ProposeOut(families=[_family_out(f) for f in new], usage=usage)


@router.delete(
    "/leaderboard/{profile}/families/{family}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={**BUSY, 404: {"description": "No added family with this id"}},
)
def remove_family(
    profile: ProfileId,
    family: str,
    reason: Annotated[Reason, Query(description="Why, for the failure log (BT4)")],
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    untest: Annotated[Callable[[str], None], Depends(get_untest)],
) -> None:
    """Remove a family Claude or the research agent proposed, and its rows from the last run (its
    trials stay counted: they were tried, and the failure log keeps why). A research agent's
    proposal is an idea again. Refused while a run is alive: it may be walking the family."""
    with jobs.idle("A leaderboard run is using this family; stop it first"):
        found = store.get(_claude_name(profile))
        stored = cast("list[dict[str, Any]]", (found[1].get("families") if found else None) or [])
        gone = next((f for f in stored if f["id"] == family), None)
        if found is None or gone is None:
            raise RowNotFoundError(f"No added family named {family!r}")
        doc: Document = {
            "schema_version": SCHEMA_VERSION,
            "families": [f for f in stored if f["id"] != family],
        }
        store.put(_claude_name(profile), found[0], doc)
        revision, run = read_run(store, profile)
        walked: list[failures.Seen] = []
        if run is not None:
            rows = cast("dict[str, Any]", run.get("rows") or {})
            mine = {k: v for k, v in rows.items() if k.startswith(f"{family}:")}
            walked = seen_in(profile, run | {"rows": mine})
            run["rows"] = {k: v for k, v in rows.items() if k not in mine}
            write_run(store, profile, revision, run)
        failures.dismiss(store, walked, profile, family, str(gone["name"]), reason)
        if family.startswith(RESEARCH):
            untest(family.removeprefix(RESEARCH))
