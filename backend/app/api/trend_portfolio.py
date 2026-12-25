"""``/api/trend-portfolio`` - one portfolio of many assets, weighted by their trend (BT2, ADR 0261).

Not a set of rules on each symbol, so not a profile's board: one account that shares its capital
between the assets (``app.backtest.trend_portfolio``), judged as those boards judge theirs - walked
forward, against holding the same assets in equal parts, by the declared role, the Deflated Sharpe
beside it, and the top row once on the holdout no choice has seen. Three rows, one for each way to
choose the trend times and the rhythm: fixed, searched again in every window, and the average of
every choice. A run is a background job that shares the leaderboards' gate (one at a time).
"""

from __future__ import annotations

import hashlib
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from http import HTTPStatus
from typing import Annotated, Any, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, TypeAdapter, field_validator

from app.agent.definition import TrendLine, TrendPlan
from app.agent.record import ModelRecord
from app.api import failures
from app.api import trials as tr
from app.api.deps import get_bar_service, get_leaderboard, get_leaderboard_jobs, get_trials
from app.api.ideas import why
from app.api.leaderboard import (
    BUSY,
    CHANGED,
    DIVERSIFIED_ETFS,
    Job,
    Jobs,
    LeaderboardError,
    PassportRun,
    RunKey,
    Status,
    listings_of,
)
from app.backtest import evaluation as stats
from app.backtest import leaderboard as lb
from app.backtest import trend_portfolio as tp
from app.backtest.account import AgainstHolding, Role, passes
from app.backtest.cash import YEAR_SECONDS
from app.backtest.engine import BoolArray, Settings
from app.backtest.metrics import Metrics, bar_returns, compute, excess_returns
from app.backtest.passport import Passport, passed
from app.backtest.profiles import ProfileId
from app.backtest.trend_portfolio import Point, Rhythm, Way
from app.data.bar_service import BarService
from app.data.trading_calendar import calendar_for
from app.models.bars import ENDED, SECONDS_PER_DAY, FloatArray
from app.models.calc import (
    CAPITAL,
    COST_PCT,
    DEFAULT_CALC,
    HOLDOUT_PCT,
    RISK_FALL_PCT,
    Calc,
    HoldoutPct,
    RiskFallPct,
)
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

router = APIRouter(tags=["leaderboard"])
logger = logging.getLogger(__name__)

#: The run's document, beside the profiles' boards.
NAME: Literal["portfolio"] = "portfolio"
#: The best-known simple portfolio, for information: stocks and bonds, every month.
SIXTY_FORTY = {"SPY": 0.6, "IEF": 0.4}
NAMES: dict[Way, str] = {
    "fixed": "Fixed: 1, 3, 6 and 12 months, every month",
    "search": "Search: chosen again in every window",
    "average": "Average: every choice at once",
}


class TrendConfig(BaseModel):
    symbols: list[Annotated[str, Field(min_length=1, max_length=20)]] = Field(
        min_length=2, max_length=40
    )
    times: list[Annotated[int, Field(ge=2, le=504)]] = Field(
        default=[5, 10, 21, 42, 63, 126, 189, 252],
        min_length=1,
        max_length=8,
        description="The trend times the search and the average read, in trading days",
    )
    together: int = Field(default=4, ge=1, le=4, description="At most this many of them at once")
    rhythms: list[Rhythm] = Field(
        default=["week", "two_weeks", "month", "quarter"], min_length=1, max_length=5
    )
    cost_pct: float = Field(default=COST_PCT, ge=0, le=5, description="Commission a fill, %")
    slippage_bps: float = Field(default=1, ge=0, le=1000)
    in_sample_years: float = Field(default=5, ge=1, le=50)
    out_of_sample_years: float = Field(default=1, ge=0.25, le=20)
    holdout_pct: HoldoutPct = HOLDOUT_PCT
    role: Role = "risk"
    risk_fall_pct: RiskFallPct = RISK_FALL_PCT
    calc: Calc = DEFAULT_CALC

    @field_validator("symbols")
    @classmethod
    def _each_symbol_once(cls, symbols: list[str]) -> list[str]:
        return list(dict.fromkeys(s.strip().upper() for s in symbols))

    @field_validator("times", "rhythms")
    @classmethod
    def _each_once(cls, values: list[Any]) -> list[Any]:
        return list(dict.fromkeys(values))

    @property
    def menu(self) -> list[Point]:
        return tp.points_of(self.times, self.together, self.rhythms)

    def settings(self) -> Settings:
        return Settings(
            capital=CAPITAL,
            cost=self.cost_pct / 100,
            slippage=self.slippage_bps / 10_000,
            calc=self.calc,
        )


class TrendPoint(BaseModel):
    times: list[int] = Field(description="Trading days")
    rhythm: Rhythm


class TrendWindow(BaseModel):
    first: date
    last: date
    choice: TrendPoint


class TrendShare(BaseModel):
    symbol: str
    score: float = Field(description="The share of its trend times above cash, 0 to 1")
    base: float = Field(description="Its share before the trend: the inverse of its volatility")
    share: float = Field(description="Of the account; the rest is cash")


class TrendHoldout(BaseModel):
    first: date
    account: AgainstHolding
    passes: bool


class TrendRow(BaseModel):
    way: Way
    name: str
    model: list[TrendPoint] = Field(
        description="What it trades now: one choice, or the average's one a rhythm with every time"
    )
    windows: list[TrendWindow] = Field(description="The search's choice in each window")
    account: AgainstHolding = Field(description="Out of sample, beside holding the same assets")
    passes: bool = Field(description="Its account does what the run's role asks")
    invested: float = Field(description="The mean share of the account in the assets")
    turnover: float = Field(description="Bought and sold a year, over the account's worth")
    rebalances: int
    returns: stats.Moments
    bars_per_year: float
    trials: int = 0
    benchmark: float | None = Field(default=None, description="SR0, a bar")
    deflated_sharpe: float | None = None
    decided: date = Field(description="The close its newest shares were decided at")
    shares: list[TrendShare] = Field(description="Those shares, the largest first")
    holdout: TrendHoldout | None = None
    passport: Passport | None = Field(default=None, description="Its robustness tests (BT3)")
    rank: int | None = None


class TrendRun(BaseModel):
    config: TrendConfig
    until: date
    status: Status
    error: str | None
    skipped: dict[str, str]
    done: int
    total: int
    rows: list[TrendRow] = Field(description="Ranked first, by the Deflated Sharpe")
    points: int = Field(description="Choices the search and the average have")
    first: date | None = Field(default=None, description="The out-of-sample account's first day")
    last: date | None = None
    holdout: date | None = None
    symbols: list[str] = Field(default_factory=list[str], description="Those that loaded")
    left_out: int = Field(
        default=0, description="Trading days left out because one of the assets had no bar"
    )
    sixty_forty: Metrics | None = Field(
        default=None,
        description="60% SPY and 40% IEF every month at the same costs and interest over the same "
        "days, for information; null: not enough history",
    )


class TrendBoard(BaseModel):
    defaults: TrendConfig
    run: TrendRun | None
    running: RunKey | None = Field(description="The board or passport running (one at a time)")
    passport: PassportRun | None = Field(description="The last passport asked for (BT3)")
    fallen: dict[Way, failures.Fall] = Field(
        description="Rows that fell before the last run, judged by its role (BT4)"
    )


# --- The run --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, eq=False)
class Loaded:
    """A run's bars and spans: what its walk, its holdout and its passport read."""

    assets: tp.Assets
    settings: Settings
    ready: BoolArray
    start: int  # the first bar scored
    end: int  # the holdout's first
    spans: list[tuple[int, int]]  # each window's in-sample bars
    starts: list[int]  # and the first out-of-sample one
    left_out: int
    until: date

    def dates(self, k: int) -> date:
        return lb.day_of(int(self.assets.times[k]))


def load(document: Document, service: BarService) -> tuple[Loaded, dict[str, str]]:
    """The run's assets (those that loaded when it ran) on their shared days, and those skipped;
    of a run that ran, on its own holdout and windows, whatever bars were added since."""
    config = TrendConfig.model_validate(document["config"])
    until = date.fromisoformat(str(document["until"]))
    loaded = cast("list[str]", document.get("loaded") or [])
    listings, skipped = listings_of(ProfileId.POSITION, loaded or config.symbols, until, service)
    kept: list[lb.Listing] = []
    newest = max((int(x.frame.time[-1]) for x in listings), default=0)
    for x in listings:
        head = (kept or [x])[0].info
        if int(x.frame.time[-1]) < newest - ENDED:  # the shared days would end with it
            skipped[x.info.symbol] = f"Its bars end on {lb.day_of(int(x.frame.time[-1]))}"
        elif x.info.currency != head.currency:
            skipped[x.info.symbol] = f"In {x.info.currency}, not in {head.currency} as the first"
        elif calendar_for(x.info) != calendar_for(head):
            skipped[x.info.symbol] = f"Trades on other days than {head.symbol}"
        else:
            kept.append(x)
    if loaded and skipped:
        raise LeaderboardError(f"{', '.join(skipped)} loaded when this run ran but not now: Run")
    if len(kept) < 2:  # noqa: PLR2004
        raise LeaderboardError("A portfolio needs two assets that trade together")
    assets = tp.assets_of([(x.info, x.frame) for x in kept])
    settings = config.settings()
    # The three rows start together, when every time can score; after that holding buys an asset
    # when the fixed times can score it, whatever the search reads.
    ready = tp.Trend(assets, settings.calc, tp.FIXED.times).ready
    start = tp.start_of(tp.Trend(assets, settings.calc, config.times).ready) + 1
    times = assets.times
    ran = document.get("holdout")  # its first day: the same bars before it as the moment computed
    if ran is None:
        holdout = lb.holdout_start(kept, config.holdout_pct)
    else:
        holdout = (date.fromisoformat(str(ran)) - date(1970, 1, 1)).days * SECONDS_PER_DAY
    if start >= len(times):
        raise LeaderboardError("Too short: half the assets need a year of bars together")
    windows = lb.windows(
        int(times[start]), holdout, config.in_sample_years, config.out_of_sample_years
    )
    at = [tuple(int(k) for k in np.searchsorted(times, w)) for w in windows]
    at = [(a, b, e) for a, b, e in at if e - b >= 2]  # noqa: PLR2004
    if not at:
        longest = min(kept, key=lambda x: int(x.frame.time[0]))
        raise LeaderboardError(
            f"Too short: no window of {config.in_sample_years:g} years in sample from "
            f"{lb.day_of(int(times[start]))} before the holdout at {lb.day_of(holdout)} (the last "
            f"{config.holdout_pct}% of the longest history, {longest.info.symbol}'s)"
        )
    days = len(np.unique(np.concatenate([x.frame.time for x in kept])))
    end = at[-1][2]
    spans, starts = [(a, b) for a, b, _ in at], [b for _, b, _ in at]
    left = days - len(times)
    out = Loaded(assets, settings, ready, start, end, spans, starts, left, until)
    first = out.dates(starts[0]).isoformat()
    if document.get("first", first) != first:
        raise LeaderboardError(CHANGED)
    return out, skipped


def rows_of(document: Document) -> dict[Way, TrendRow]:
    rows = cast("dict[Way, Any]", document.get("rows") or {})
    return {way: TrendRow.model_validate(r) for way, r in rows.items()}


def seen_in(document: Document) -> list[failures.Seen]:
    """What a run says of its rows (BT4)."""
    c = TrendConfig.model_validate(document["config"])
    return [
        failures.seen_of(NAME, way, "long", row, c.role, c.risk_fall_pct, document)
        for way, row in rows_of(document).items()
    ]


def _point(p: Point) -> TrendPoint:
    return TrendPoint(times=list(p.times), rhythm=p.rhythm)


def points_in(row: TrendRow, windows: int, menu: Sequence[Point]) -> list[Point]:
    """What ``row`` traded in each window (the average's are the menu's: any of them)."""
    if row.way == "search":
        return [Point(tuple(w.choice.times), w.choice.rhythm) for w in row.windows]
    return [tp.FIXED if row.way == "fixed" else menu[0]] * windows


def row_of(x: Loaded, config: TrendConfig, way: Way, chosen: Sequence[Point]) -> TrendRow:
    """The way's row, before its Deflated Sharpe (``deflate``)."""
    menu = config.menu
    a, settings = x.assets, x.settings
    run = tp.walked(a, way, chosen, menu, x.starts, x.end, settings)
    account = _account(x, run)
    model = [line[-1] for line in tp.held_points(way, chosen, menu)]
    decided, shares = _shares(x, model)
    windows = [
        TrendWindow(first=x.dates(b), last=x.dates(e - 1), choice=_point(p))
        for p, b, e in zip(chosen, x.starts, [*x.starts[1:], x.end], strict=True)
    ]
    return TrendRow(
        way=way,
        name=NAMES[way],
        model=[_point(p) for p in model],
        windows=windows if way == "search" else [],
        account=account,
        passes=passes(config.role, config.risk_fall_pct, account),
        invested=float(run.held.mean()),
        turnover=float(run.traded.sum()) / (float(run.times[-1] - run.times[0]) / YEAR_SECONDS),
        rebalances=int((run.traded[:, 0] > 0).sum()),
        returns=stats.moments(excess_returns(run.equity[:, 0], settings.capital, run.idle)),
        bars_per_year=tp.per_year_of(run.times),
        decided=decided,
        shares=shares,
    )


def _account(x: Loaded, run: tp.Account) -> AgainstHolding:
    held = tp.holding(x.assets, run, x.ready, x.settings)
    return tp.against_holding(run, held, x.settings.capital)


def _shares(x: Loaded, model: Sequence[Point]) -> tuple[date, list[TrendShare]]:
    """The newest decision of each of ``model``'s accounts, read as one (equal parts)."""
    n = len(x.assets.infos)
    base, share, newest = np.zeros(n), np.zeros(n), 0
    for p in model:
        trend = tp.Trend(x.assets, x.settings.calc, p.times)
        day = int(tp.decision_days(x.assets.times, p.rhythm)[-1])
        newest = max(newest, day)
        base += trend.base[day] / len(model)
        share += trend.scores(day, trend.weigh([p.times]))[0] * trend.base[day] / len(model)
    out = [
        TrendShare(symbol=i.symbol, score=s / b if b > 0 else 0.0, base=b, share=s)
        for i, b, s in zip(x.assets.infos, base.tolist(), share.tolist(), strict=True)
    ]
    return x.dates(newest), sorted(out, key=lambda s: (-s.share, -s.base))


def ranked(rows: Sequence[TrendRow]) -> list[TrendRow]:
    good = sorted(
        (r for r in rows if r.deflated_sharpe is not None),
        key=lambda r: (-(r.deflated_sharpe or 0.0), -(r.account.strategy.sharpe or 0.0)),
    )
    rest = [r for r in rows if r.deflated_sharpe is None]
    return [r.model_copy(update={"rank": k + 1}) for k, r in enumerate(good)] + rest


def on_holdout(x: Loaded, config: TrendConfig, row: TrendRow) -> TrendHoldout:
    """The row's last choice from the holdout's first open to the run's last day."""
    a, last = x.assets, points_in(row, len(x.starts), config.menu)[-1]
    run = tp.walked(a, row.way, [last], config.menu, [x.end], len(a.times), x.settings)
    account = _account(x, run)
    return TrendHoldout(
        first=x.dates(x.end),
        account=account,
        passes=passes(config.role, config.risk_fall_pct, account),
    )


def trend_plan(
    document: Document, row: TrendRow, service: BarService
) -> tuple[TrendConfig, TrendPlan, ModelRecord]:
    """What a paper account on ``row`` freezes (BT4, ADR 0264): the run's settings; what it trades
    now, on the assets that loaded; and the row's daily returns, walked again as the run walked it:
    out of sample, and on the holdout when the row was shown there."""
    config = TrendConfig.model_validate(document["config"])
    x, _ = load(document, service)
    chosen = points_in(row, len(x.starts), config.menu)
    parts = [(chosen, x.starts, x.end)]
    if row.holdout is not None:
        parts.append(([chosen[-1]], [x.end], len(x.assets.times)))
    days, returns, interest = list[int](), list[float](), list[float]()
    for points, starts, end in parts:
        run = tp.walked(x.assets, row.way, points, config.menu, starts, end, x.settings)
        days += (run.times // SECONDS_PER_DAY).tolist()
        returns += bar_returns(run.equity[:, 0], x.settings.capital).tolist()
        interest += [] if run.idle is None else bar_returns(run.idle, 1.0).tolist()
    record = ModelRecord(
        days=days, returns=returns, holdout_from=x.dates(x.end), exact=True, interest=interest
    )
    plan = TrendPlan(
        way=row.way,
        symbols=[i.symbol for i in x.assets.infos],
        lines=[TrendLine(times=p.times, rhythm=p.rhythm) for p in row.model],
        until=x.until,
        record=f"trend-{_digest([record.model_dump_json()])}",
        role=config.role,
        passes=row.passes,
        robust=None if row.passport is None else passed(row.passport),
        holdout=None if row.holdout is None else row.holdout.passes,
    )
    return config, plan, record


def sixty_forty(x: Loaded, service: BarService) -> Metrics | None:
    """``SIXTY_FORTY`` over the out-of-sample account's days (None: too short a history)."""
    listings, skipped = listings_of(ProfileId.POSITION, list(SIXTY_FORTY), x.until, service)
    first, last = int(x.assets.times[x.starts[0]]), int(x.assets.times[x.end - 1])
    if skipped or any(int(y.frame.time[0]) >= first for y in listings):
        return None
    a = tp.assets_of([(y.info, y.frame) for y in listings])
    start, end = (int(k) for k in np.searchsorted(a.times, (first, last + 1)))
    share = np.array([list(SIXTY_FORTY.values())])
    days = tp.decision_days(a.times, "month")
    run = tp.follow(a, start, end, days, lambda _: share, x.settings, x.settings.capital)
    years = float(run.times[-1] - run.times[0]) / YEAR_SECONDS
    held = np.ones(len(run.times), dtype=np.bool_)
    equity, per_year = run.equity[:, 0], tp.per_year_of(run.times)
    return compute(equity, [], held, years, per_year, x.settings.capital, idle=run.idle)


def run_job(job: Job, store: DocumentStore, trials: DocumentStore, service: BarService) -> None:
    """Score every choice, then the three rows, each saved as it is done; the top one is run on
    the holdout. A stopped run is run again from its start (it takes seconds)."""
    revision, found = read_run(store)
    document: Document = found or {}

    def step() -> None:
        nonlocal revision
        job.done += 1
        document["done"] = job.done
        revision = store.put(NAME, revision, document)[0]
        if job.stop.is_set():
            raise lb.Stopped

    try:
        config = TrendConfig.model_validate(document["config"])
        menu = config.menu
        document["total"] = job.total = len(config.rhythms) + 6  # load, 60/40, 3 rows, holdout
        x, document["skipped"] = load(document, service)
        document |= {
            "loaded": [i.symbol for i in x.assets.infos],
            "holdout": x.dates(x.end).isoformat(),
            "first": x.dates(x.starts[0]).isoformat(),
            "last": x.dates(x.end - 1).isoformat(),
            "left_out": x.left_out,
        }
        step()
        other = sixty_forty(x, service)
        document["sixty_forty"] = TypeAdapter(Metrics | None).dump_python(other, mode="json")
        step()
        scores = tp.in_sample(x.assets, menu, x.start, x.end, x.spans, x.settings, step)
        best = [menu[int(k)] for k in np.argmax(scores, axis=0)]
        choices: dict[Way, list[Point]] = {
            "fixed": [tp.FIXED] * len(x.starts),
            "search": best,
            "average": [menu[0]] * len(x.starts),
        }
        rows: dict[Way, TrendRow] = {}
        for way, chosen in choices.items():
            rows[way] = deflate(row_of(x, config, way, chosen), trials, x, config, scores)
            document["rows"] = {k: r.model_dump(mode="json") for k, r in rows.items()}
            step()
        top = ranked(list(rows.values()))[0]
        held = on_holdout(x, config, top)
        rows[top.way] = rows[top.way].model_copy(update={"holdout": held})
        document["rows"] = {k: r.model_dump(mode="json") for k, r in rows.items()}
        job.done += 1
        document["done"], document["status"] = job.done, "done"
    except lb.Stopped:
        document["status"] = "stopped"
    except Exception as e:
        logger.exception("The trend portfolio's run failed")
        document["status"], document["error"] = "failed", why(e)
    try:
        store.put(NAME, revision, document)
    except Exception:
        logger.exception("The trend portfolio's end could not be saved")


def deflate(
    row: TrendRow, store: DocumentStore, x: Loaded, config: TrendConfig, scores: FloatArray
) -> TrendRow:
    """``row`` with its Deflated Sharpe among what was tried to get it, on every list so far: the
    search's choices, each once in each window; the fixed one and the average chose no numbers, so
    a list of assets (and the average's menu) is one trial."""
    menu = config.menu
    listed = _digest(sorted(i.symbol for i in x.assets.infos))
    if row.way == "search":
        tried = {
            f"{listed}:{'+'.join(map(str, p.times))}:{p.rhythm}:{x.dates(a)}-{x.dates(b)}": float(
                scores[i, k]
            )
            for k, (a, b) in enumerate(x.spans)
            for i, p in enumerate(menu)
        }
    else:
        key = listed if row.way == "fixed" else f"{listed}:{_digest(menu)}"
        tried = {key: row.account.strategy.sharpe or 0.0}
    trials = tr.record(store, f"trend-portfolio:{row.way}", NAME, tried)
    bar = stats.expected_max_sharpe(trials.count, trials.variance / row.bars_per_year)
    value = stats.psr(row.returns, bar)
    return row.model_copy(
        update={
            "trials": trials.count,
            "benchmark": bar,
            "deflated_sharpe": value if math.isfinite(value) else None,
        }
    )


def _digest(what: Sequence[object]) -> str:
    return hashlib.sha1(repr(what).encode()).hexdigest()[:10]  # noqa: S324 - a key


def read_run(store: DocumentStore) -> tuple[int, Document | None]:
    found = store.get(NAME)
    return (0, None) if found is None else (found[0], found[1])


# --- Endpoints ------------------------------------------------------------------------------------


def _run_out(document: Document, alive: bool, progress: tuple[int, int] | None) -> TrendRun:
    config = TrendConfig.model_validate(document["config"])
    status = "running" if alive else document.get("status") or "stopped"
    done, total = document.get("done") or 0, document.get("total") or 0
    kept = {k: document[k] for k in ("first", "last", "holdout", "sixty_forty") if k in document}
    return TrendRun.model_validate(
        {
            **kept,
            "config": config,
            "until": document["until"],
            # The app stopped meanwhile: its document still says running.
            "status": "stopped" if status == "running" and not alive else status,
            "error": document.get("error"),
            "skipped": document.get("skipped") or {},
            "done": progress[0] if alive and progress else done,
            "total": progress[1] if alive and progress else total,
            "rows": ranked(list(rows_of(document).values())),
            "points": len(config.menu),
            "symbols": document.get("loaded") or [],
            "left_out": document.get("left_out") or 0,
        }
    )


@router.get("/trend-portfolio", response_model=TrendBoard)
def get_trend_portfolio(
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
) -> TrendBoard:
    """The portfolio's defaults and its last run, its rows ranked."""
    running = jobs.running()
    _, document = read_run(store)
    run = None if document is None else _run_out(document, running == NAME, jobs.progress(NAME))
    return TrendBoard(
        defaults=TrendConfig(symbols=DIVERSIFIED_ETFS),
        run=run,
        running=running,
        passport=jobs.passport_run(),
        fallen={}
        if run is None
        else cast("dict[Way, failures.Fall]", failures.fallen(store, NAME, run.config.role)),
    )


@router.post("/trend-portfolio/run", response_model=TrendRun, responses=BUSY)
def start_trend_portfolio(
    body: TrendConfig,
    store: Annotated[DocumentStore, Depends(get_leaderboard)],
    jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    service: Annotated[BarService, Depends(get_bar_service)],
) -> TrendRun:
    """Run it in the background, in place of the last run."""
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "config": body.model_dump(mode="json"),
        "until": (date.today() - timedelta(days=1)).isoformat(),
        "started": failures.now_text(),
        "status": "running",
    }
    with jobs.idle():
        revision, last = read_run(store)
        store.put(NAME, revision, document)
        if last is not None:
            failures.keep(store, seen_in(last))
        jobs.start(NAME, lambda job: run_job(job, store, trials, service))
    return _run_out(document, True, (0, 0))


@router.post("/trend-portfolio/stop", status_code=HTTPStatus.NO_CONTENT, response_class=Response)
def stop_trend_portfolio(jobs: Annotated[Jobs, Depends(get_leaderboard_jobs)]) -> None:
    jobs.stop(NAME)
