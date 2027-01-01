"""``/api/agents`` - paper agents: their definitions, runs and journals (AG0, ADR 0086).

Paper only (CLAUDE.md §10): an agent is the engine run on saved strategies to a cursor. Nothing
here sends an order anywhere. An agent is a draft until its first run, which freezes it
(``app.agent.definition``) and starts its journal (``app.agent.journal``); from then on a change
is refused (a new agent), and every run checks the hash first. A run appends to the journal what
became known after the last run's cursor; what it computes again before that cursor is compared
with the journal: an event the journal does not hold is appended too (late: its bar came after
that run), and one of the journal's it no longer computes is ``gone`` (its bars changed, e.g. a
provisional bar made final, a dividend that rescaled the history); either makes the run
``diverged``, once. A cursor at or before the last run's appends nothing: a look back.

A forward agent's run also writes the bars it read that were not final yet, and its ``run`` row
the span it read (AG3); ``/agents/{id}/reconcile`` compares the journal with a run on the final
data (``app.agent.reconcile``) and keeps the report beside it.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated, Literal, cast

import numpy as np
from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.agent.accounts import FINAL_S, computed_with, cursor_now, killed_at, pauses, status_of
from app.agent.definition import AgentDefinition, Frozen, FrozenSpread, digest
from app.agent.journal import Journal, JournalRow, SeenBar
from app.agent.reconcile import Report, Tape, bars_read, factor_of, report_of
from app.agent.record import Records
from app.agent.runner import AgentRun, Span, cursor_of, run_agent
from app.agent.trend import TrendState
from app.api.backtest import TradeOut, trades_out
from app.api.deps import (
    get_agent_journal,
    get_agents,
    get_bar_service,
    get_python_strategies,
    get_records,
    get_spread_profiles,
    get_strategies,
    get_tape,
    get_trials,
)
from app.api.strategies import InvalidStrategyError, StrategyNotFoundError, bar_times, model_of
from app.api.trials import record
from app.backtest.measured import TableSpread
from app.backtest.metrics import Metrics
from app.backtest.portfolio import Limits, day_start, drawdown
from app.backtest.profiles import PROFILES
from app.backtest.python_loader import PythonStrategies
from app.backtest.signals import bar_days
from app.backtest.strategy import OrderKind, PythonStrategy, RulesStrategy, Strategy
from app.data.bar_service import BarService
from app.data.spread_profile import SpreadProfiles
from app.data.trading_calendar import calendar_for, nyse_hours
from app.errors import ChartLabError
from app.models.bars import SECONDS_PER_DAY, Interval, date_to_ts
from app.models.layouts import DocumentName
from app.models.synthetic import is_pair
from app.storage.documents import SCHEMA_VERSION, Document, DocumentStore

router = APIRouter(tags=["agents"])

_STRATEGY: TypeAdapter[RulesStrategy | PythonStrategy] = TypeAdapter(Strategy)


class AgentNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "agent_not_found"


class AgentStartedError(ChartLabError):
    """A started agent is frozen: a change is a new agent."""

    status = HTTPStatus.CONFLICT
    code = "agent_started"


class AgentNotStartedError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "agent_not_started"


class AccountKeptError(ChartLabError):
    """A live account is retired, never deleted: its journal stays in the history."""

    status = HTTPStatus.CONFLICT
    code = "account_kept"


class InvalidAgentError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_agent"


def clock() -> datetime:
    """Now (a forward agent's cursor); a dependency, so that a test sets the time."""
    return datetime.now(UTC)


#: The trials of the chat's agent variants (XY11, ADR 0185): one structure, by the agent changed.
VARIANTS = "agent-change"


class AgentOrigin(BaseModel):
    """A variant the chat proposed (XY11, ADR 0185): the agent it changes, the card, and the
    variant's annual Sharpe on its models' records (out of sample and holdout), its trial."""

    model_config = ConfigDict(extra="forbid")

    agent: DocumentName = Field(description="The agent it is a variant of")
    proposal: Annotated[str, Field(min_length=1, max_length=80)] = Field(
        description="The chat card it came from"
    )
    sharpe: float = Field(allow_inf_nan=False, description="Its records' annual Sharpe")


class AgentIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    definition: AgentDefinition
    origin: AgentOrigin | None = Field(
        default=None, description="A variant Claude proposed in the chat (XY11)"
    )


class Started(BaseModel):
    """A started agent's ``frozen`` block."""

    hash: str
    strategies: list[Frozen]
    spreads: dict[str, FrozenSpread | None] | None = None  # AG8: by symbol (definition)
    #: Each series' first bar, as first read (AG9, ``runner``); None: an agent from before. Not in
    #: the hash.
    firsts: dict[str, int] | None = None


class AgentOut(BaseModel):
    id: str
    revision: int
    name: str
    definition: AgentDefinition
    hash: str | None = Field(default=None, description="Since its first run: frozen")
    frozen: list[Frozen] | None = Field(
        default=None, description="Its strategies as its first run copied them"
    )
    origin: AgentOrigin | None = Field(
        default=None, description="A variant Claude proposed in the chat (XY11)"
    )


class RunRequest(BaseModel):
    cursor: date | int | None = Field(
        default=None,
        description="A replay's: a day (all of it, to the midnight UTC after it) or a moment "
        "(UTC epoch s); null: its end. A forward agent runs to now and takes none",
    )


class PositionOut(BaseModel):
    strategy: str
    symbol: str
    side: Literal["long", "short"]
    units: float = Field(description="In the account")
    entry_time: int = Field(description="Its entry's bar (UTC epoch s)")
    entry_price: float
    price: float = Field(description="Its last close")


class PendingOut(BaseModel):
    strategy: str
    symbol: str
    action: Literal["open", "close", "reverse", "buy", "sell"] = Field(
        description="buy and sell: a trend portfolio's, a part of a position (BT4)"
    )
    side: int = Field(description="The side it leaves the sleeve on: 1 long, -1 short, 0 flat")
    reason: str
    decided_at: int = Field(description="Its bar (UTC epoch s): it fills at the next open")
    order: OrderKind = Field(default="market", description="The entry's order (AG1a)")
    price: float | None = Field(default=None, description="A priced order's limit or stop")
    limit: float | None = Field(default=None, description="A stop-limit's limit")


class AgentTradeOut(TradeOut):
    """A sleeve's trade (its pnl in the sleeve's own capital); one still open at the cursor is
    marked at the last close there (``open``)."""

    strategy: str
    symbol: str
    interval: Interval
    open: bool


class SampleOut(BaseModel):
    strategy: str
    data_until: date
    sample: Literal["in_sample", "partly", "out_of_sample"] = Field(
        description="The bars traded to the cursor against the data the strategy was made on"
    )


class RiskOut(BaseModel):
    """An account's limits at its last close (AG4, ADR 0094), each measure against its limit."""

    limits: Limits
    exposure_pct: float = Field(description="Its allocations, % of the equity")
    largest_symbol: str | None = Field(description="The symbol it allocates the most to")
    largest_pct: float = Field(description="That symbol's allocations, % of the equity")
    positions: int = Field(description="Symbols held")
    today_pct: float = Field(description="% since the last session's close")
    drawdown_pct: float = Field(description="% below its peak (0 or below)")
    blocked: dict[str, int] = Field(description="Entries a limit blocked, by limit")
    trimmed: dict[str, int] = Field(description="Entries a limit trimmed, by limit")
    stops: int = Field(description="Daily loss stops")
    killed: int | None = Field(description="The kill switch's close (UTC epoch s); null: none")


class TrendLeg(BaseModel):
    """An asset of a trend portfolio at its last close."""

    symbol: str
    share: float = Field(description="Of the account, %")
    target: float | None = Field(
        description="The share decided at that close, %; null: nothing was decided there"
    )
    units: float
    move: float = Field(
        description="Units the next open buys (sells, under 0), an estimate at that close"
    )
    price: float = Field(description="Its last close")
    ended: date | None = Field(
        description="Its last bar's day, once it stopped trading: at its last price, sold at it at "
        "the next rebalance"
    )


class TrendNow(BaseModel):
    """What a trend portfolio's account holds, and what it does next (BT4)."""

    decided: date = Field(description="The close of its last rebalance")
    next: date = Field(description="The close the next one is decided at")
    legs: list[TrendLeg] = Field(description="The largest share first, the decided one before")


class AgentRunResponse(BaseModel):
    cursor: int = Field(description="UTC epoch s")
    time: list[int] = Field(description="When each bar on the account's grid closed (UTC epoch s)")
    equity: list[float] = Field(description="Marked at each close; the last: sold at the cursor")
    metrics: Metrics
    buy_and_hold: Metrics = Field(description="The sleeves' symbols in equal weight")
    buy_and_hold_equity: list[float]
    positions: list[PositionOut] = Field(description="Open at the cursor (the equity sold them)")
    pending: list[PendingOut] = Field(description="Ordered at the last close, for the next open")
    trades: list[AgentTradeOut] = Field(description="Each sleeve's, as the chart draws them")
    samples: list[SampleOut]
    appended: list[JournalRow] = Field(description="What this run wrote to the journal")
    diverged: bool = Field(
        description="Before the last run's cursor, it computed an event the journal does not "
        "hold (appended, late) or no longer computes one it holds (gone)"
    )
    risk: RiskOut | None = Field(default=None, description="Its limits now (AG4); null: none")
    trend: TrendNow | None = Field(default=None, description="A trend portfolio's account (BT4)")


def variant_key(definition: AgentDefinition) -> str:
    """A variant among the trials of the agent it changes: its models, symbols and weights."""
    parts = [(s.strategy, sorted(s.symbols), s.weight) for s in definition.strategies]
    text = json.dumps([definition.weighting, sorted(parts, key=str)], separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def started_of(document: Document) -> Started | None:
    block = document.get("frozen")
    return None if block is None else Started.model_validate(block)


def _out(name: str, revision: int, document: Document) -> AgentOut:
    started = started_of(document)
    return AgentOut.model_validate(
        {
            "id": name,
            "revision": revision,
            "name": document["name"],
            "definition": document["definition"],
            "hash": None if started is None else started.hash,
            "frozen": None if started is None else started.strategies,
            "origin": document.get("origin"),
        }
    )


def _shorts_on_residual(strategy: RulesStrategy) -> bool:
    """A strategy with a short entry whose entry, filters (they gate both sides) or short order
    base reads a ``residual_mr`` indicator."""
    if not strategy.short.entry:
        return False
    ids = {i for i, ind in enumerate(strategy.indicators) if ind.id == "residual_mr"}
    ops = [
        op
        for groups in (strategy.short.entry, strategy.filters)
        for group in groups
        for cond in group
        for op in (cond.left, cond.right)
    ]
    if strategy.entry.short_at is not None:
        ops.append(strategy.entry.short_at)
    return any(op.indicator in ids for op in ops)


def check_definition(
    definition: AgentDefinition, strategies: DocumentStore, service: BarService
) -> None:
    """Each strategy saved and on an interval of its profile, each symbol known and in the
    account's currency."""
    for s in definition.strategies:
        found = strategies.get(s.strategy)
        if found is None:
            raise StrategyNotFoundError(f"No strategy named {s.strategy!r} is saved")
        strategy = _STRATEGY.validate_python(found[1]["strategy"])
        profile = PROFILES[strategy.profile]
        # The user's decision (QB1, ADR 0142): a short on the s-score is for backtests only.
        # shortcut: a Python strategy's ind() calls are not seen here; check them once one shorts
        # on the s-score.
        if isinstance(strategy, RulesStrategy) and _shorts_on_residual(strategy):
            raise InvalidAgentError(
                f"{s.strategy} goes short on the s-score: that side is for backtests only. "
                "Save its long-only variant for a paper account"
            )
        if s.interval is not None and s.interval not in profile.decision_intervals:
            allowed = ", ".join(profile.decision_intervals)
            raise InvalidStrategyError(
                f"{s.interval} is not a decision interval of the {profile.label} profile "
                f"({allowed}): {s.strategy}"
            )
        if len(set(s.symbols)) < len(s.symbols):
            raise InvalidAgentError(f"{s.strategy}: a symbol twice")
        _check_symbols(s.symbols, definition, service)
    if definition.trend is not None:
        _check_symbols(definition.trend.symbols, definition, service)


def _check_symbols(symbols: list[str], definition: AgentDefinition, service: BarService) -> None:
    for symbol in symbols:
        info = service.resolve(symbol)
        if is_pair(info):
            raise InvalidAgentError(
                f"{info.display} is a pair of two symbols: a paper account cannot buy a ratio"
                " or a spread"
            )
        if info.currency != definition.currency:
            raise InvalidAgentError(
                f"{info.symbol} trades in {info.currency}, the account in "
                f"{definition.currency}: accounts in other currencies come with AG2"
            )
        if definition.trend is not None and calendar_for(info) != "nyse":
            raise InvalidAgentError(
                f"{info.symbol} does not trade on the NYSE's days: a paper account of the trend "
                "portfolio decides at the NYSE's closes"
            )


def _freeze(
    definition: AgentDefinition, strategies: DocumentStore, files: PythonStrategies
) -> list[Frozen]:
    """Each strategy copied whole, with its data's last day and a Python file's hash."""
    out: list[Frozen] = []
    for s in definition.strategies:
        found = strategies.get(s.strategy)
        if found is None:
            raise StrategyNotFoundError(f"No strategy named {s.strategy!r} is saved")
        _, document, updated_at = found
        strategy = _STRATEGY.validate_python(document["strategy"])
        model = model_of(s.strategy, document)
        out.append(
            Frozen(
                name=s.strategy,
                strategy=strategy,
                # A model's data, else the strategy's: tuned on the bars up to its last save.
                data_until=model.data_until
                if model is not None
                else date.fromisoformat(updated_at[:10]),
                source_sha256=_source(strategy, files),
            )
        )
    return out


def _spreads(
    definition: AgentDefinition, frozen: list[Frozen], desk: Desk
) -> dict[str, FrozenSpread | None] | None:
    """With the spread on, each intraday symbol's curve now (``definition``: frozen with the
    agent); None: the spread is off. A symbol with no table yet is left out: it reads the table
    on each run (as before AG8) rather than paying no spread for good."""
    column = definition.settings.spread
    if column == "off":
        return None
    table = TableSpread(desk.profiles, column)
    out: dict[str, FrozenSpread | None] = {}
    for s, f in zip(definition.strategies, frozen, strict=True):
        if (s.interval or PROFILES[f.strategy.profile].decision_intervals[0]).is_intraday:
            for symbol in s.symbols:
                info = desk.service.resolve(symbol)
                curve = table.curve(info)
                if curve is not None:
                    out[info.symbol] = FrozenSpread.of(curve)
    return out


def _source(strategy: Strategy, files: PythonStrategies) -> str | None:
    if not isinstance(strategy, PythonStrategy):
        return None
    return hashlib.sha256(files.load(strategy.module).path.read_bytes()).hexdigest()


def _get(store: DocumentStore, agent_id: str) -> tuple[int, Document]:
    found = store.get(agent_id)
    if found is None:
        raise AgentNotFoundError(f"No agent {agent_id!r}")
    return found[0], found[1]


@router.post("/agents", response_model=AgentOut)
def create_agent(
    body: AgentIn,
    store: Annotated[DocumentStore, Depends(get_agents)],
    trials: Annotated[DocumentStore, Depends(get_trials)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
) -> AgentOut:
    """A draft agent: edited freely until its first run. A variant the chat proposed (``origin``,
    XY11) is one more trial of the agent it changes; its first run names it in the journal."""
    check_definition(body.definition, strategies, service)
    if body.origin is not None and store.get(body.origin.agent) is None:
        raise AgentNotFoundError(f"No agent {body.origin.agent!r} to make a variant of")
    agent_id = f"{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "name": body.name,
        "definition": body.definition.model_dump(mode="json"),
        "frozen": None,
    }
    if body.origin is not None:  # left out otherwise: a document as before XY11
        document["origin"] = body.origin.model_dump(mode="json")
        record(
            trials, VARIANTS, body.origin.agent, {variant_key(body.definition): body.origin.sharpe}
        )
    revision, _ = store.put(agent_id, 0, document)
    return _out(agent_id, revision, document)


@router.get("/agents", response_model=list[AgentOut])
def list_agents(store: Annotated[DocumentStore, Depends(get_agents)]) -> list[AgentOut]:
    """The agents, newest first."""
    found = sorted(store.list(), key=lambda r: r[0], reverse=True)
    return [_out(name, revision, document) for name, revision, _, document in found]


@router.get("/agents/{agent_id}", response_model=AgentOut)
def get_agent(
    agent_id: DocumentName, store: Annotated[DocumentStore, Depends(get_agents)]
) -> AgentOut:
    return _out(agent_id, *_get(store, agent_id))


@router.put(
    "/agents/{agent_id}",
    response_model=AgentOut,
    responses={409: {"description": "Started (frozen), or saved meanwhile (problem+json)"}},
)
def put_agent(
    agent_id: DocumentName,
    body: AgentIn,
    revision: Annotated[int, Query(ge=1, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_agents)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
) -> AgentOut:
    """A draft's new definition; a started agent's is refused: a change is a new agent."""
    _, stored = _get(store, agent_id)
    if stored.get("frozen") is not None:
        raise AgentStartedError(
            "This agent has started: its definition is frozen. Create a new one"
        )
    check_definition(body.definition, strategies, service)
    document = stored | {"name": body.name, "definition": body.definition.model_dump(mode="json")}
    new_revision, _ = store.put(agent_id, revision, document)
    return _out(agent_id, new_revision, document)


@router.delete(
    "/agents/{agent_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses={404: {"description": "No agent with this id (problem+json)"}},
)
def delete_agent(
    agent_id: DocumentName,
    revision: Annotated[int, Query(ge=0, description="Revision the client last read")],
    store: Annotated[DocumentStore, Depends(get_agents)],
    journal: Annotated[Journal, Depends(get_agent_journal)],
) -> None:
    """The agent and its journal, in one statement. A live account not retired is refused (409):
    the view never deletes an account (a retired one stays in the history); the API may, once
    it is retired."""
    found = store.get(agent_id)
    stored = None if found is None else cast("dict[str, object]", found[1]["definition"])
    account = None if stored is None else stored.get("account")
    if account is not None and status_of(journal.rows(agent_id)) != "retired":
        raise AccountKeptError("A live account is retired before it is deleted")
    store.delete(agent_id, revision)


@router.get("/agents/{agent_id}/journal", response_model=list[JournalRow])
def agent_journal(
    agent_id: DocumentName,
    store: Annotated[DocumentStore, Depends(get_agents)],
    journal: Annotated[Journal, Depends(get_agent_journal)],
) -> list[JournalRow]:
    """Every row, in the order written."""
    _get(store, agent_id)
    return journal.rows(agent_id)


@dataclass(frozen=True, slots=True)
class Desk:
    """What a run reads and writes."""

    store: DocumentStore  # the agents
    journal: Journal
    strategies: DocumentStore
    service: BarService
    files: PythonStrategies
    profiles: SpreadProfiles
    tape: Tape | None = None  # SIP's quotes and trades (AG3); None: no Alpaca keys
    records: Records | None = None  # the models' records (AG5); None: no band


def get_desk(
    store: Annotated[DocumentStore, Depends(get_agents)],
    journal: Annotated[Journal, Depends(get_agent_journal)],
    strategies: Annotated[DocumentStore, Depends(get_strategies)],
    service: Annotated[BarService, Depends(get_bar_service)],
    files: Annotated[PythonStrategies, Depends(get_python_strategies)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    tape: Annotated[Tape | None, Depends(get_tape)],
    records: Annotated[Records, Depends(get_records)],
) -> Desk:
    return Desk(store, journal, strategies, service, files, profiles, tape, records)


@dataclass(frozen=True, slots=True, eq=False)
class Advanced:
    ran: AgentRun
    appended: list[JournalRow]  # as written
    diverged: bool


def start_agent(desk: Desk, name: str, definition: AgentDefinition, now: datetime) -> AgentOut:
    """A new agent frozen at once, its journal started (a live account: its first run may find
    no bar closed yet)."""
    check_definition(definition, desk.strategies, desk.service)
    frozen = _freeze(definition, desk.strategies, desk.files)
    spreads = _spreads(definition, frozen, desk)
    hashed = digest(definition, frozen, spreads)
    agent_id = f"{now:%Y%m%d%H%M%S}-{uuid.uuid4().hex[:6]}"
    block = Started(hash=hashed, strategies=frozen, spreads=spreads, firsts={})
    document: Document = {
        "schema_version": SCHEMA_VERSION,
        "name": name,
        "definition": definition.model_dump(mode="json"),
        "frozen": block.model_dump(mode="json"),
    }
    revision, _ = desk.store.put(agent_id, 0, document)
    wall = now.isoformat(timespec="seconds")
    desk.journal.append(agent_id, [JournalRow(kind="start", wall=wall, detail={"hash": hashed})], 0)
    return _out(agent_id, revision, document)


def advance(desk: Desk, agent_id: str, at: date | int | None, now: datetime) -> Advanced:
    """The agent to its cursor (``at``: a replay's; module docstring): freezes a draft first;
    refused when it changed since, or (a live account) once retired. The service's run, Update
    now's and ``POST /agents/{id}/run``'s."""
    revision, document = _get(desk.store, agent_id)
    definition = AgentDefinition.model_validate(document["definition"])
    rows = desk.journal.rows(agent_id)
    if status_of(rows) == "retired":
        raise AgentStartedError("This account is retired: it runs no more")
    started = started_of(document)
    frozen = (
        _freeze(definition, desk.strategies, desk.files) if started is None else started.strategies
    )
    # An agent started before AG8 has no frozen curves: it reads the tables now, as it did.
    spreads = _spreads(definition, frozen, desk) if started is None else started.spreads
    hashed = digest(definition, frozen, spreads)
    if started is not None:
        _verify(hashed, started.hash, rows, frozen, desk.files)
    cursor = _cursor(definition, at, now)
    live = definition.mode == "forward"
    deps = desk.service, desk.files, desk.profiles
    firsts = {} if started is None else started.firsts  # None: an agent from before AG9
    controls = _controls(definition, rows)
    ran = run_agent(definition, frozen, cursor, live, *deps, *controls, spreads, firsts)
    last = max((r.known_at or 0 for r in rows if r.kind == "run"), default=None)
    appended, gone = _new_rows(ran, rows, last)
    late = 0 if last is None else sum((e.known_at or 0) <= last for e in appended)
    diverged = bool(late or gone)
    seen: list[SeenBar] = []
    if last is None or cursor > last:
        equity = float(ran.account.equity[-1])
        detail: dict[str, object] = {
            "equity": equity,
            "diverged": diverged,
            "late": late,
            "gone": gone,
        }
        before = computed_with(rows)
        appended += [
            JournalRow(kind="version", known_at=cursor, detail={"id": k, "from": v, "to": after})
            for k, v in before.items()
            if (after := ran.versions.get(k, v)) != v
        ]
        if (versions := before | ran.versions) != before:
            detail["versions"] = versions
        if live:  # the bars it read not final yet (AG3)
            previous = next((r for r in reversed(rows) if r.kind == "run"), None)
            seen, detail["seen"] = bars_read(
                ran, previous, lambda s, iv, since: desk.journal.seen(agent_id, s, iv, since)
            )
        appended.append(JournalRow(kind="run", known_at=cursor, detail=detail))
    else:  # a look back writes nothing
        appended = []
    # Frozen at the first run, and each series' first bar as it is first read, a look back excepted.
    # An agent from before AG9 waits for a run with all its symbols, whose every series reaches its
    # start day: a cleared cache's do not, and would stay short for good.
    opened = date_to_ts(definition.start) + SECONDS_PER_DAY
    whole = firsts is not None or (
        len(ran.sleeves) == sum(len(s.symbols) for s in definition.strategies)
        and all(t < opened for t in ran.firsts.values())
    )
    if started is None or (ran.firsts != firsts and whole and cursor >= (last or 0)):
        block = Started(hash=hashed, strategies=frozen, spreads=spreads, firsts=ran.firsts)
        desk.store.put(agent_id, revision, document | {"frozen": block.model_dump(mode="json")})
    if not rows:  # the journal's first row: the hash (a first run's, or one whose append failed)
        start: dict[str, object] = {"hash": hashed}
        if document.get("origin") is not None:  # the chat's variant (XY11): what it changes
            start["origin"] = document["origin"]
        appended.insert(0, JournalRow(kind="start", detail=start))
    wall = now.isoformat(timespec="seconds")
    desk.journal.append(
        agent_id, [r.model_copy(update={"wall": wall}) for r in appended], len(rows), seen
    )
    return Advanced(ran, desk.journal.rows(agent_id)[len(rows) :], diverged)


def reconcile(desk: Desk, agent_id: str, now: datetime) -> Report:
    """A forward agent's journal against a run on the final data (``app.agent.reconcile``), to
    the earlier of its last run's cursor and now minus ``FINAL_S``, its bars downloaded again
    first; the report replaces the last one. "Reconcile now"'s and the service's daily run."""
    _, document = _get(desk.store, agent_id)
    definition = AgentDefinition.model_validate(document["definition"])
    if definition.mode != "forward":
        raise InvalidAgentError("A replay reads final bars only: it has nothing to reconcile")
    if definition.trend is not None:
        raise InvalidAgentError(
            "A trend portfolio decides on final daily bars only: it has nothing to reconcile"
        )
    started = started_of(document)
    rows = desk.journal.rows(agent_id)
    last = max((r.known_at or 0 for r in rows if r.kind == "run"), default=None)
    if started is None or last is None:
        raise AgentNotStartedError("Nothing to reconcile yet: it has not run")
    frozen = started.strategies
    _verify(digest(definition, frozen, started.spreads), started.hash, rows, frozen, desk.files)
    cursor = min(last, int(now.timestamp()) - FINAL_S)
    service = desk.service
    for s, f in zip(definition.strategies, frozen, strict=True):
        interval = s.interval or PROFILES[f.strategy.profile].decision_intervals[0]
        for symbol in s.symbols:
            service.history(service.resolve(symbol), interval.base, fresh_after=cursor + FINAL_S)
    deps = service, desk.files, desk.profiles
    controls = _controls(definition, rows)
    ran = run_agent(
        definition, frozen, cursor, False, *deps, *controls, started.spreads, started.firsts
    )
    held = desk.journal.report(agent_id)
    tape = desk.tape
    report = report_of(
        ran,
        rows,
        lambda s, iv: desk.journal.seen(agent_id, s, iv),
        definition.profile,
        tape,
        None if tape is None else factor_of(lambda info: service.daily(info).frame, tape),
        None if held is None else Report.model_validate_json(held),
        now,
    )
    desk.journal.put_report(agent_id, report.model_dump_json())
    return report


@router.post(
    "/agents/{agent_id}/reconcile",
    response_model=Report,
    responses={409: {"description": "Not started yet, or changed since (problem+json)"}},
)
def agent_reconcile(
    agent_id: DocumentName,
    desk: Annotated[Desk, Depends(get_desk)],
    now: Annotated[datetime, Depends(clock)],
) -> Report:
    """Reconcile now: the journal against a run on the final data, and the fills against SIP's
    quotes and trades (AG3). Writes the report only: never the journal."""
    return reconcile(desk, agent_id, now)


@router.get("/agents/{agent_id}/reconcile", response_model=Report | None)
def agent_reconciliation(
    agent_id: DocumentName,
    store: Annotated[DocumentStore, Depends(get_agents)],
    journal: Annotated[Journal, Depends(get_agent_journal)],
) -> Report | None:
    """The last report (none yet: null)."""
    _get(store, agent_id)
    held = journal.report(agent_id)
    return None if held is None else Report.model_validate_json(held)


@router.post("/agents/{agent_id}/run", response_model=AgentRunResponse)
def agent_run(
    agent_id: DocumentName,
    body: RunRequest,
    desk: Annotated[Desk, Depends(get_desk)],
    now: Annotated[datetime, Depends(clock)],
) -> AgentRunResponse:
    """The agent to the cursor: freezes a draft first; refused when it changed since."""
    done = advance(desk, agent_id, body.cursor, now)
    return run_response(done.ran, done.appended, done.diverged)


@router.get(
    "/agents/{agent_id}/run",
    response_model=AgentRunResponse,
    responses={409: {"description": "Not started yet, or changed since (problem+json)"}},
)
def agent_view(
    agent_id: DocumentName, desk: Annotated[Desk, Depends(get_desk)]
) -> AgentRunResponse:
    """A started agent at its last run's cursor, on the bars as they are now: what that run
    showed. Nothing is written (``appended`` is empty); a run is ``POST``."""
    return run_response(last_run(desk, agent_id)[1], [], diverged=False)


def last_run(desk: Desk, agent_id: str) -> tuple[AgentDefinition, AgentRun]:
    """``agent_id`` run again to its last run's cursor (also AG5's evaluation)."""
    _, document = _get(desk.store, agent_id)
    started = started_of(document)
    rows = desk.journal.rows(agent_id)
    last = max((r.known_at or 0 for r in rows if r.kind == "run"), default=None)
    if started is None or last is None:
        raise AgentNotStartedError("This agent has not run yet: run it first")
    definition = AgentDefinition.model_validate(document["definition"])
    frozen = started.strategies
    _verify(digest(definition, frozen, started.spreads), started.hash, rows, frozen, desk.files)
    live = definition.mode == "forward"
    ran = run_agent(
        definition,
        frozen,
        last,
        live,
        desk.service,
        desk.files,
        desk.profiles,
        *_controls(definition, rows),
        started.spreads,
        started.firsts,
    )
    return definition, ran


def _verify(
    hashed: str, stored: str, rows: list[JournalRow], frozen: list[Frozen], files: PythonStrategies
) -> None:
    """The definition and its copies as they started (the document's hash and the journal's),
    and each Python file as it was then."""
    first = rows[0] if rows else None  # none: the first run's append failed
    journaled = first is None or (
        first.kind == "start" and (first.detail or {}).get("hash") == hashed
    )
    if stored != hashed or not journaled:
        raise AgentStartedError("This agent changed since it started: create a new one")
    for f in frozen:
        if _source(f.strategy, files) != f.source_sha256:
            raise AgentStartedError(
                f"{f.name}'s Python file changed since the agent started: create a new agent"
            )


def _controls(
    definition: AgentDefinition, rows: list[JournalRow]
) -> tuple[list[Span] | None, int | None]:
    """A live account's pauses (AG2; None: an agent of AG0) and the kill switch journaled (AG4)."""
    return (None if definition.account is None else pauses(rows)), killed_at(rows)


def _cursor(definition: AgentDefinition, at: date | int | None, now: datetime) -> int:
    if definition.mode == "forward":
        if at is not None:
            raise InvalidAgentError("A forward agent runs to now: it takes no cursor")
        # A live account decides on the bars closed its profile's wait ago (AG2).
        live = definition.account is not None
        return cursor_now(definition.profile, now) if live else int(now.timestamp())
    assert definition.end is not None  # noqa: S101 - a replay has an end (validated)
    end = cursor_of(definition.end)
    cursor = end if at is None else cursor_of(at)
    if cursor > end:
        raise InvalidAgentError(f"The cursor is after the replay's end ({definition.end})")
    return cursor


#: The rows a run computes (the rest are the controls a person writes, and the runs).
DECIDED = ("order", "fill", "block", "kill")


def _key(r: JournalRow) -> tuple[object, ...]:
    """What a decision is: not when it was written, nor where its bars came from."""
    return (
        r.kind,
        r.known_at,
        r.bar_time,
        r.strategy,
        r.symbol,
        r.interval,
        r.action,
        r.side,
        r.reason,
        r.units,
        r.price,
        r.at,
    )


#: A trend portfolio's rows match up to this many points of the account: a dividend rescales the
#: units and the prices of the bars before it, and a share only by the arithmetic.
SHARE_POINTS = 0.05


def _trend_key(r: JournalRow) -> tuple[object, ...]:
    return (r.kind, r.known_at, r.bar_time, r.symbol)


def _same_shares(x: JournalRow, y: JournalRow) -> bool:
    a, b = x.detail or {}, y.detail or {}
    return all(
        abs(cast(float, a[k]) - cast(float, b[k])) < SHARE_POINTS for k in ("from_pct", "to_pct")
    )


def _new_rows(
    ran: AgentRun, rows: list[JournalRow], last: int | None
) -> tuple[list[JournalRow], list[int]]:
    """The events to write: those after the last run's cursor (``last``), and those before it the
    journal does not hold (late); and the journal's events up to the cursor this run no longer
    computes (gone, by seq; those an earlier run found gone are not counted again)."""
    if last is None:
        return list(ran.events), []
    upto = min(last, ran.cursor)
    key, same = (_key, None) if ran.trend is None else (_trend_key, _same_shares)
    found = {
        s
        for r in rows
        if r.kind == "run"
        for s in cast(list[int], (r.detail or {}).get("gone", []))
    }
    held: dict[tuple[object, ...], list[JournalRow]] = {}
    for r in rows:
        if r.kind in DECIDED and (r.known_at or 0) <= upto and r.seq not in found:
            held.setdefault(key(r), []).append(r)
    new: list[JournalRow] = []
    for e in ran.events:  # each known by the cursor
        kept = held.get(key(e), []) if (e.known_at or 0) <= last else []
        match = next((r for r in kept if same is None or same(e, r)), None)
        if match is None:
            new.append(e)
        else:
            kept.remove(match)
    return new, sorted(r.seq for kept in held.values() for r in kept)


def run_response(ran: AgentRun, appended: list[JournalRow], diverged: bool) -> AgentRunResponse:
    positions: list[PositionOut] = []
    pending: list[PendingOut] = []
    trades: list[AgentTradeOut] = []
    by_strategy: dict[str, tuple[int, int, date]] = {}  # first and last day traded, data's end
    for i, r in enumerate(ran.sleeves):
        result, last = r.traded.result, len(r.frame) - 1
        if result.open_at_end and ran.account.scale[i][-1] > 0:
            t = result.trades[-1]
            positions.append(
                PositionOut(
                    strategy=r.frozen.name,
                    symbol=r.info.symbol,
                    side="long" if t.side == 1 else "short",
                    units=result.executions[-1].units * float(ran.account.scale[i][-1]),
                    entry_time=int(r.frame.time[t.entry_index]),
                    entry_price=t.entry_price,
                    price=float(r.frame.close[last]),
                )
            )
        pending += [
            PendingOut(
                strategy=r.frozen.name,
                symbol=r.info.symbol,
                action=o.action,
                side=o.side,
                reason=o.reason,
                decided_at=int(r.frame.time[o.index]),
                order=o.kind,
                price=o.price,
                limit=o.limit,
            )
            for o in (result.waiting,)
            if o is not None and o.action in ("open", "close", "reverse")
        ]
        made = trades_out(result.trades, bar_times(r.frame.time, r.interval))
        trades += [
            AgentTradeOut(
                **t.model_dump(),
                strategy=r.frozen.name,
                symbol=r.info.symbol,
                interval=r.interval,
                open=result.open_at_end and k == len(made) - 1,
            )
            for k, t in enumerate(made)
        ]
        days = bar_days(r.frame, r.interval)
        first_day, last_day = int(days[r.start]), int(days[last])
        was = by_strategy.get(r.frozen.name, (first_day, last_day, r.frozen.data_until))
        by_strategy[r.frozen.name] = (min(was[0], first_day), max(was[1], last_day), was[2])
    if ran.trend is not None:
        positions, pending = _of_trend(ran.trend)
        first_day, last_day = (int(t) // SECONDS_PER_DAY for t in ran.account.times[[0, -1]])
        by_strategy[ran.trend.plan.name] = (first_day, last_day, ran.trend.plan.until)
    return AgentRunResponse(
        cursor=ran.cursor,
        time=[int(t) for t in ran.account.times],
        equity=ran.account.equity.tolist(),
        metrics=ran.metrics,
        buy_and_hold=ran.held_metrics,
        buy_and_hold_equity=ran.held.tolist(),
        positions=positions,
        pending=pending,
        trades=trades,
        samples=[
            SampleOut(strategy=name, data_until=until, sample=_sample(first, last, until))
            for name, (first, last, until) in by_strategy.items()
        ],
        appended=appended,
        diverged=diverged,
        risk=None if ran.limits is None else risk_of(ran, ran.limits),
        trend=None if ran.trend is None else _trend_now(ran.trend),
    )


def _of_trend(state: TrendState) -> tuple[list[PositionOut], list[PendingOut]]:
    """A trend portfolio's assets as positions, and its last close's decision as orders."""
    name, at = state.plan.name, date_to_ts(state.decided)
    return [
        PositionOut(
            strategy=name,
            symbol=x.info.symbol,
            side="long",
            units=x.units,
            entry_time=x.since,
            entry_price=x.basis,
            price=x.price,
        )
        for x in state.legs
        if x.since is not None
    ], [
        PendingOut(
            strategy=name,
            symbol=x.info.symbol,
            action="buy" if x.move > 0 else "sell",
            side=1 if x.target else 0,
            reason="rebalance",
            decided_at=at,
        )
        for x in state.legs
        if x.move
    ]


def _trend_now(state: TrendState) -> TrendNow:
    legs = [
        TrendLeg(
            symbol=x.info.symbol,
            share=100 * x.share,
            target=None if x.target is None else 100 * x.target,
            units=x.units,
            move=x.move,
            price=x.price,
            ended=x.ended,
        )
        for x in state.legs
    ]
    legs.sort(key=lambda x: (-(x.target or 0), -x.share, x.symbol))
    return TrendNow(decided=state.decided, next=state.next, legs=legs)


def risk_of(ran: AgentRun, limits: Limits) -> RiskOut:
    """The account's measures at its last close (``RiskOut``)."""
    account = ran.account
    times, equity = account.times, account.equity
    now = float(equity[-1])
    by_symbol: dict[str, float] = {}
    for r, value in zip(ran.sleeves, account.values, strict=True):
        if value > 0:
            by_symbol[r.info.symbol] = by_symbol.get(r.info.symbol, 0.0) + float(value)
    largest = max(by_symbol, key=lambda k: by_symbol[k], default=None)
    opens = nyse_hours()[1]
    session = int(np.searchsorted(opens, int(times[-1]), side="left")) - 1
    start = day_start(times, equity, ran.capital, int(opens[max(session, 0)]))
    counts: dict[str, dict[str, int]] = {"blocked": {}, "trimmed": {}}
    for g in account.gates:
        kind = counts["trimmed" if g.given > 0 else "blocked"]
        kind[g.reason] = kind.get(g.reason, 0) + 1
    return RiskOut(
        limits=limits,
        exposure_pct=100 * sum(by_symbol.values()) / now,
        largest_symbol=largest,
        largest_pct=0.0 if largest is None else 100 * by_symbol[largest] / now,
        positions=len(by_symbol),
        today_pct=100 * (now / start - 1),
        drawdown_pct=100 * float(drawdown(equity, ran.capital)[-1]),
        blocked=counts["blocked"],
        trimmed=counts["trimmed"],
        stops=len(account.stops),
        killed=ran.killed,
    )


def _sample(first: int, last: int, until: date) -> Literal["in_sample", "partly", "out_of_sample"]:
    limit = (until - date(1970, 1, 1)).days
    if last <= limit:
        return "in_sample"
    return "out_of_sample" if first > limit else "partly"
