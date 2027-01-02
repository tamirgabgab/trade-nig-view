r"""``/api/recommendations`` - a profile's board: what its saved model would do now, as order
tickets (AG1b, ADR 0089; ``app.agent.recommend``).

Paper only (CLAUDE.md §10): a board is a model's output, not financial advice, and nothing here
sends an order anywhere. A board reads one of the profile's saved models (the newest unless
asked), only on the symbols that model was walked forward on, on the profile's decision bars
closed by the cursor: now, or the end of a past day (``as_of``: the board as it would have been;
a bar within the model's data is marked in-sample). A model that does not beat buy-and-hold has no
ticket: its board says so, where it fails (``NoEdge``) and the evidence. The :math:`N` first tickets
are the board (``recommend.ranked``; :math:`N` Settings > Agents', 5 by default, DEF7); the symbols
with nothing to do are counted.

**The recommended portfolio (AG4, ADR 0094):** how the capital splits over the :math:`N`, equally
(:math:`1/N` each, as each ticket is sized) or by risk parity (:math:`\tau / (N \sigma)`,
:math:`\tau` Settings > Agents' board target volatility, 10% by default, :math:`\sigma` the
symbol's HAR forecast a year at the last close), through the profile's limits in Settings > Agents
(``portfolio.admit``): each ticket that leaves a position gets an amount, its units
the ticket's scaled to it, the limits that cut it, and what is left is cash.
"""

from __future__ import annotations

import math
from datetime import date, datetime
from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, BeforeValidator, Field, TypeAdapter

from app.agent.definition import Frozen
from app.agent.meta_filter import Filters, FilterState
from app.agent.recommend import Ticket, TicketBreak, TicketFilter, ranked, ticket_of
from app.agent.runner import SleeveRun, cursor_of, run_sleeve
from app.api.agents import clock
from app.api.backtest import BacktestSettings
from app.api.deps import (
    get_agent_settings,
    get_bar_service,
    get_filters,
    get_python_strategies,
    get_spread_profiles,
    get_strategies,
)
from app.api.ideas import why
from app.api.leaderboard import NO_EDGE, saved_models
from app.api.relations_run import Relations
from app.api.strategies import Evidence, SavedModel, StrategyNotFoundError, model_of
from app.backtest.account import passes
from app.backtest.families import Side, side_of
from app.backtest.portfolio import Limits, Reason, admit
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.python_loader import PythonStrategies
from app.backtest.strategy import RulesStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.errors import ChartLabError
from app.models.agents import BOARD_CAPITAL, BOARD_TARGET_VOLATILITY_PCT, RECOMMENDATIONS
from app.models.bars import Interval
from app.models.calc import RISK_FALL_PCT
from app.models.settings import Agents
from app.storage.documents import DocumentStore

router = APIRouter(tags=["recommendations"])

_STRATEGY: TypeAdapter[Strategy] = TypeAdapter(Strategy)
#: A sleeve trades from its symbol's first bar: what the model would hold today.
_FIRST = date(1970, 1, 1)
#: Settings > Agents never saved: today's board (a direct call, the service's, passes its own).
DEFAULT_AGENTS = Agents()


class ModelChoice(BaseModel):
    name: str
    edge: bool = Field(description="False: it does not do what its role asks (no ticket)")
    side: Side = Field(description="The side its rules trade (AG2)")


class NoEdge(BaseModel):
    """Why a model gives no ticket: where its evidence fails what its role asks (``beats``). A
    period with no account to judge fails neither way."""

    fails_out_of_sample: bool
    fails_holdout: bool
    risk_fall_pct: float | None = Field(
        description="The deepest fall its run allowed, % of holding's; null: not a model that "
        "cuts risk"
    )


def _limits(v: object) -> object:
    """A board stored before ADR 0334 holds one limit's name, or null."""
    return [v] if isinstance(v, str) else v or []


class Allocation(BaseModel):
    symbol: str
    asked_pct: float | None = Field(
        description="Its weight, % of the capital; null: no volatility forecast yet"
    )
    amount: float = Field(description="Dollars, after the limits")
    units: float | None = Field(description="The entry's units at that amount; null: no size")
    cut: Annotated[list[Reason], BeforeValidator(_limits)] = Field(
        description="The limits that cut it, in their order; empty: none"
    )


class BoardPortfolio(BaseModel):
    weighting: Literal["equal", "risk_parity"]
    target_volatility_pct: float
    limits: Limits = Field(description="The profile's defaults")
    allocations: list[Allocation] = Field(description="The tickets that leave a position")
    cash: float = Field(description="Dollars left")


class BoardOut(BaseModel):
    profile: ProfileId
    interval: Interval = Field(description="The profile's decision bars")
    models: list[ModelChoice] = Field(description="The profile's saved models, the newest first")
    model: str | None = Field(description="The one read; null: the profile has none saved")
    edge: bool | None = Field(description="False: no ticket, only the evidence")
    strategy: RulesStrategy | None = Field(description="The model: its rules, exits and sizing")
    data_until: date | None = Field(description="The last day of the data it was chosen on")
    evidence: Evidence | None = Field(description="Null: saved before AG1b")
    no_edge: NoEdge | None = Field(default=None, description="Null: an edge, or no evidence")
    capital: float = Field(description="Each ticket is sized on 1/count of it")
    cursor: int = Field(description="UTC epoch s: the bars closed by it are read")
    count: int = Field(
        default=RECOMMENDATIONS, description="N: the board's tickets (Settings > Agents)"
    )
    tickets: list[Ticket] = Field(description="At most count, in the board's order")
    more: int = Field(description="Tickets beyond the count")
    quiet: int = Field(description="Symbols with nothing to do: flat, no order")
    skipped: dict[str, str] = Field(description="Symbols that could not be read, and why")
    portfolios: list[BoardPortfolio] = Field(
        default_factory=list[BoardPortfolio],
        description="The capital over the tickets, equal and risk parity (AG4)",
    )


def _read(strategies: DocumentStore, name: str) -> tuple[RulesStrategy, SavedModel] | None:
    """A saved model's rules and data; None when its name no longer holds a rules model."""
    found = strategies.get(name)
    document = None if found is None else found[1]
    data = None if document is None else model_of(name, document)
    if document is None or data is None:
        return None
    strategy = _STRATEGY.validate_python(document["strategy"])
    return (strategy, data) if isinstance(strategy, RulesStrategy) else None


def models_of(
    strategies: DocumentStore, profile: ProfileId
) -> dict[str, tuple[RulesStrategy, SavedModel]]:
    """The profile's saved models, newest first; a name whose rules were saved over (no data) or
    are Python's is not a model."""
    return {n: m for _, n in saved_models(strategies, profile) if (m := _read(strategies, n))}


def choices(models: dict[str, tuple[RulesStrategy, SavedModel]]) -> list[ModelChoice]:
    return [
        ModelChoice(name=n, edge=not n.endswith(NO_EDGE), side=side_of(m[0]))
        for n, m in models.items()
    ]


def no_edge_of(model: SavedModel) -> NoEdge | None:
    """``beats`` on a saved model's evidence, each period by itself."""
    e = model.evidence
    if e is None:
        return None
    role = e.role
    if role is None:
        return NoEdge(
            fails_out_of_sample=e.beat * 2 <= e.scored,
            fails_holdout=e.holdout_beat * 2 <= e.holdout_symbols,
            risk_fall_pct=None,
        )
    config = {} if model.walk is None else model.walk.config
    fall = float(cast("float", config.get("risk_fall_pct", RISK_FALL_PCT)))
    oos, held = (
        a is not None and not passes(role, fall, a) for a in (e.account, e.holdout_account)
    )
    return NoEdge(
        fails_out_of_sample=oos,
        fails_holdout=held,
        risk_fall_pct=fall if role == "risk" else None,
    )


def _lab(request: Request) -> Relations | None:
    return getattr(request.app.state, "relations", None)


@router.get("/recommendations/{profile}", response_model=BoardOut)
def get_recommendations(
    profile: ProfileId,
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    now: Annotated[datetime, Depends(clock)],
    model: Annotated[str | None, Query(description="A saved model; null: the newest")] = None,
    capital: Annotated[float, Query(gt=0, le=1e12)] = BOARD_CAPITAL,
    as_of: Annotated[
        date | None, Query(description="A past day (all of it); null: the last closed bar now")
    ] = None,
    filters: Annotated[Filters | None, Depends(get_filters)] = None,
    agents: Annotated[Agents, Depends(get_agent_settings)] = DEFAULT_AGENTS,
    lab: Annotated[Relations | None, Depends(_lab)] = None,
) -> BoardOut:
    """The profile's board (module docstring)."""
    n = agents.recommendations
    models = models_of(strategies, profile)
    names = list(models)
    name = model or (names[0] if names else None)
    board = BoardOut(
        profile=profile,
        interval=PROFILES[profile].decision_intervals[0],
        models=choices(models),
        model=name,
        edge=None,
        strategy=None,
        data_until=None,
        evidence=None,
        capital=capital,
        count=n,
        cursor=int(now.timestamp()) if as_of is None else cursor_of(as_of),
        tickets=[],
        more=0,
        quiet=0,
        skipped={},
    )
    if name is None:
        return board
    if name not in models:
        label = PROFILES[profile].label
        raise StrategyNotFoundError(f"{name!r} is not a saved model of the {label} profile")
    strategy, data = models[name]
    board = board.model_copy(
        update={
            "edge": not name.endswith(NO_EDGE),
            "strategy": strategy,
            "data_until": data.data_until,
            "evidence": data.evidence,
        }
    )
    if not board.edge:
        return board.model_copy(update={"no_edge": no_edge_of(data)})
    frozen = Frozen(name=name, strategy=strategy, data_until=data.data_until)
    account = _FIRST, BacktestSettings(capital=capital / n)
    by_symbol = {} if data.evidence is None else {s.symbol: s for s in data.evidence.symbols}
    deps = service, files, profiles
    tickets: list[Ticket] = []
    runs: dict[str, SleeveRun] = {}
    quiet, skipped = 0, dict[str, str]()
    for symbol in data.symbols:
        try:
            run = run_sleeve(frozen, symbol, None, account, board.cursor, as_of is None, deps)
            ticket = None if run is None else ticket_of(run, by_symbol.get(run.info.symbol))
        except (ChartLabError, ValueError) as e:
            skipped[symbol] = why(e)
            continue
        if run is None:
            skipped[symbol] = "No bar had closed yet"
            continue
        if ticket is None:
            quiet += 1
        else:
            tickets.append(ticket)
            runs[ticket.symbol] = run
    tickets = ranked(tickets)
    board_tickets = tickets[:n]
    # The API's board of now: an agent's stored board has no filter line, and a past day's would
    # read a refit fitted on trades closed after it; none at all when Settings hides it.
    if filters is not None and as_of is None and agents.show_filter:
        board_tickets = [
            t.model_copy(update={"filter": _line(filters, name, runs[t.symbol], t)})
            for t in board_tickets
        ]
    summary = None if lab is None or as_of is not None else lab.summary()
    if summary is not None:  # QB5's line, from the stored run (the board of now only)
        rows = {r.symbol: r for r in summary.breaks}
        board_tickets = [
            t.model_copy(
                update={
                    "relation": TicketBreak(
                        state=r.state, etf=r.etf, rho=r.rho, lower=r.lower, as_of=summary.as_of
                    )
                }
            )
            if (r := rows.get(t.symbol)) is not None
            else t
            for t in board_tickets
        ]
    limits: Limits = getattr(agents.limits, profile.value)
    tau = agents.board_target_volatility_pct
    return board.model_copy(
        update={
            "tickets": board_tickets,
            "more": max(len(tickets) - n, 0),
            "quiet": quiet,
            "skipped": skipped,
            "portfolios": [
                portfolio_of(w, board_tickets, runs, capital, limits, n, tau)
                for w in ("equal", "risk_parity")
            ],
        }
    )


def _line(filters: Filters, name: str, run: SleeveRun, ticket: Ticket) -> TicketFilter | None:
    """The filter's line on a ticket's trade (AG6): an entry's at the last close, a held one's at
    the close before its entry; none for a close."""
    held = run.traded.result.held
    at = len(run.frame) - 1
    if ticket.action == "close":
        return None
    if ticket.action == "hold" and held is not None:
        at = held.entry_index - 1
    if at < 0:
        return None
    profile = run.frozen.strategy.profile
    return filters.line(name, run.indicators, run.info, profile, at)


@router.get("/recommendations/{profile}/filter", response_model=FilterState)
def board_filter(
    profile: ProfileId,
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    filters: Annotated[Filters, Depends(get_filters)],
    agents: Annotated[Agents, Depends(get_agent_settings)],
    model: Annotated[str | None, Query(description="A saved model; null: the newest")] = None,
) -> FilterState:
    """The meta-label filter of the board's model (AG6, ADR 0097): shown only, computed once in
    the background the first time it is asked."""
    if not agents.show_filter:  # not computed (the user's answer 16)
        return FilterState(status="failed", note="The filter is off in Settings > Agents")
    models = models_of(strategies, profile)
    name = model or next(iter(models), None)
    if name is None:
        return FilterState(status="failed", note="The profile has no saved model")
    if name not in models:
        label = PROFILES[profile].label
        raise StrategyNotFoundError(f"{name!r} is not a saved model of the {label} profile")
    return filters.get(name)


def portfolio_of(
    weighting: Literal["equal", "risk_parity"],
    tickets: list[Ticket],
    runs: dict[str, SleeveRun],
    capital: float,
    limits: Limits,
    n: int = RECOMMENDATIONS,
    tau: float = BOARD_TARGET_VOLATILITY_PCT,
) -> BoardPortfolio:
    """The capital over the tickets that leave a position (module docstring)."""
    held = [t for t in tickets if t.side != 0]
    weights: list[float | None] = []
    for t in held:
        sigma = 1.0 if weighting == "equal" else float(runs[t.symbol].volatility()[-1])
        share = 1 / n if weighting == "equal" else tau / 100 / (n * sigma)
        weights.append(share if sigma > 0 else None)
    asked = [0.0 if w is None else w * capital for w in weights]
    symbols = [t.symbol for t in held]
    admitted = admit(asked, symbols, {}, capital, capital, limits)
    # ``admit`` names the first limit that cut an entry (the journal's reason); the exposure can
    # cut one again: what each had before the exposure and the cash tells.
    alone = limits.model_copy(update={"max_exposure_pct": None})
    before = admit(asked, symbols, {}, capital, math.inf, alone)
    allocations = [
        Allocation(
            symbol=t.symbol,
            asked_pct=None if w is None else 100 * w,
            amount=amount,
            units=None if t.size is None else t.size.units * amount / t.size.capital,
            cut=[
                *([] if first is None else [first]),
                *(["max_exposure"] if limits.max_exposure_pct and amount < whole else []),
            ],
        )
        for t, w, (amount, _), (whole, first) in zip(held, weights, admitted, before, strict=True)
    ]
    return BoardPortfolio(
        weighting=weighting,
        target_volatility_pct=tau,
        limits=limits,
        allocations=allocations,
        cash=capital - sum(a.amount for a in allocations),
    )
