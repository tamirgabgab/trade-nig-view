"""``/api/accounts`` - the live paper accounts in shekels, one a profile (AG2, ADR 0090).

Paper only (CLAUDE.md §10): an account is a forward agent (AG0) on a saved model's symbols at
:math:`1/N` each, run by ``app.agent.service`` on the real clock; nothing here sends an order
anywhere. The user starts it (a side, a model of that side, the shekels): it starts flat at the
next session, its dollars the shekels at the Bank of Israel's rate before (``app.agent.accounts``).
Pause, Resume and Retire are journal rows; a reset is a retire and a new account (the old one stays
in the history). The view is the account at its last run, in shekels, with a **provisional layer**
during a session: positions marked at the newest minute's price, and a market order due at the
open shown filled at the session's first minute's open (a close of a position held: that position
marked there). The layer does not size a new entry: its units come with the engine's next run.
"""

from __future__ import annotations

import contextlib
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.agent.accounts import (
    Status,
    cursor_now,
    first_session,
    late,
    next_open,
    parts,
    pauses,
    rate_at,
    rate_before,
    rates_at,
    retired_at,
    status_of,
)
from app.agent.definition import AgentDefinition, AgentStrategy, Frozen, Shekels
from app.agent.journal import JournalRow
from app.agent.runner import AgentRun, run_agent
from app.agent.service import AgentService, Notes, StepOut, StoredBoard
from app.api.agents import (
    AgentNotFoundError,
    AgentStartedError,
    AgentTradeOut,
    Desk,
    PendingOut,
    PositionOut,
    advance,
    clock,
    get_desk,
    run_response,
    start_agent,
    started_of,
)
from app.api.deps import get_agent_service, get_macro_service
from app.api.leaderboard import DEFAULTS, NO_EDGE, saved_models
from app.api.recommendations import ModelChoice, choices, models_of
from app.api.strategies import StrategyNotFoundError, model_of
from app.backtest.families import Side, side_of
from app.backtest.profiles import PROFILES, ProfileId
from app.backtest.runs import TooFewBarsError
from app.backtest.strategy import RulesStrategy
from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import nyse_session_at
from app.errors import ChartLabError
from app.macro.series import MacroSeries
from app.macro.service import MacroService
from app.models.bars import SECONDS_PER_DAY, Interval
from app.models.layouts import DocumentName

router = APIRouter(tags=["accounts"])

NEW_YORK = "America/New_York"


class AccountExistsError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "account_exists"


class AccountStateError(ChartLabError):
    status = HTTPStatus.CONFLICT
    code = "account_state"


class NoEdgeError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "no_edge"


class PaperAccountIn(BaseModel):
    profile: ProfileId
    model: DocumentName = Field(description="A saved model of the profile (its side is its own)")
    capital: float = Field(default=100_000, gt=0, le=1e12, description="Shekels")


class PaperAccountOut(BaseModel):
    id: str
    name: str
    profile: ProfileId
    model: str
    side: Side
    symbols: list[str]
    status: Status
    start: date = Field(description="Its first session: it starts flat")
    created: str = Field(description="When it was started (UTC, ISO 8601)")
    capital: float = Field(description="Shekels at the start")
    rate0: float = Field(description="X_0: shekels per dollar, the BoI rate before the start")
    rate0_day: date
    dollars: float = Field(description="E_0: the dollar sleeve, capital / X_0")
    cursor: int | None = Field(description="Its last run's (UTC epoch s); null: none yet")
    retired: int | None = Field(description="When it was retired (its cursor then)")
    rate: float | None = Field(description="X_t: the BoI rate now (a retired one's: then)")
    rate_day: date | None
    equity: float | None = Field(description="Shekels at its last run: E_t X_t")
    profit: float | None = Field(description="Shekels since the start: E_t X_t - E_0 X_0")
    trading: float | None = Field(description="What the trading made: (E_t - E_0) X_t")
    dollar: float | None = Field(description="What the dollar's move made: E_0 (X_t - X_0)")


class LivePosition(PositionOut):
    mark: float | None = Field(
        description="The newest minute's price in this session (provisional)"
    )
    profit: float = Field(description="Shekels, at the mark (else the last close), by its side")


class LivePending(PendingOut):
    filled: float | None = Field(
        description="A market order due at an open that has come: the session's first price "
        "(provisional)"
    )


class PaperAccountView(PaperAccountOut):
    time: list[int] = Field(description="When each point of the curve closed (UTC epoch s)")
    curve: list[float] = Field(description="Shekels at each point: E X")
    held: list[float] = Field(description="The same shekels bought and held from its start")
    today: float | None = Field(description="Shekels since the last session's close")
    provisional: bool = Field(description="A session is open: the marks are provisional")
    live_equity: float | None = Field(description="Shekels with the provisional marks")
    positions: list[LivePosition]
    pending: list[LivePending]
    trades: list[AgentTradeOut]
    journal: list[JournalRow]
    late: list[int] = Field(description="Journal rows (seq) written after the open they were for")


def _usd_ils(macro: MacroService) -> MacroSeries:
    return macro.get("usd_ils_boi").data


Account = tuple[str, AgentDefinition, Shekels, list[JournalRow], list[Frozen]]


def _account(desk: Desk, agent_id: str) -> Account:
    """Its name, definition, shekels, journal and frozen strategies (frozen at its start)."""
    found = desk.store.get(agent_id)
    definition = None if found is None else AgentDefinition.model_validate(found[1]["definition"])
    started = None if found is None else started_of(found[1])
    if found is None or definition is None or definition.account is None or started is None:
        raise AgentNotFoundError(f"No account {agent_id!r}")
    rows = desk.journal.rows(agent_id)
    return str(found[1]["name"]), definition, definition.account, rows, started.strategies


def _summary(
    desk: Desk, agent_id: str, series: MacroSeries | None, now: datetime
) -> PaperAccountOut:
    """The account at its last run; its rate is the one at ``now`` (a retired one's: at its
    retirement), never a rate the clock has not reached."""
    name, definition, shekels, rows, frozen = _account(desk, agent_id)
    strategy = frozen[0].strategy
    runs = [r for r in rows if r.kind == "run"]
    e0 = definition.settings.capital
    et = float((runs[-1].detail or {})["equity"]) if runs else None  # type: ignore[arg-type]
    retired = retired_at(rows)
    moment = int(now.timestamp()) if retired is None else retired
    xt, rate_day = (None, None) if series is None else rate_at(series, moment) or (None, None)
    split = None if et is None or xt is None else parts(e0, shekels.rate, et, xt)
    return PaperAccountOut(
        id=agent_id,
        name=name,
        profile=definition.profile,
        model=definition.strategies[0].strategy,
        side=side_of(strategy) if isinstance(strategy, RulesStrategy) else "long",
        symbols=definition.strategies[0].symbols,
        status=status_of(rows),
        start=definition.start,
        created=rows[0].wall if rows else "",
        capital=shekels.capital,
        rate0=shekels.rate,
        rate0_day=shekels.rate_day,
        dollars=e0,
        cursor=runs[-1].known_at if runs else None,
        retired=retired,
        rate=xt,
        rate_day=rate_day,
        equity=None if et is None or xt is None else et * xt,
        profit=None if split is None else sum(split),
        trading=None if split is None else split[0],
        dollar=None if split is None else split[1],
    )


def _accounts(desk: Desk) -> list[str]:
    """The accounts' ids, newest first."""
    ids = [
        agent_id
        for agent_id, _, _, document in desk.store.list()
        if AgentDefinition.model_validate(document["definition"]).account is not None
    ]
    return sorted(ids, reverse=True)


def _series(macro: MacroService) -> MacroSeries | None:
    try:
        return _usd_ils(macro)
    except ChartLabError:  # no rate yet: the shekels wait for it
        return None


@router.get("/accounts", response_model=list[PaperAccountOut])
def list_accounts(
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
) -> list[PaperAccountOut]:
    """Every account, newest first: a profile's live one is its newest not retired."""
    series = _series(macro)
    return [_summary(desk, agent_id, series, now) for agent_id in _accounts(desk)]


@router.post("/accounts", response_model=PaperAccountOut)
def start_account(
    body: PaperAccountIn,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    service: Annotated[AgentService, Depends(get_agent_service)],
    now: Annotated[datetime, Depends(clock)],
) -> PaperAccountOut:
    """A new account of the profile on one of its saved models, flat until the next session."""
    with service.lock:  # two starts at once: one account
        agent_id = _start(body, desk, macro, now)
    return _summary(desk, agent_id, _series(macro), now)


def _start(body: PaperAccountIn, desk: Desk, macro: MacroService, now: datetime) -> str:
    label = PROFILES[body.profile].label
    for agent_id in _accounts(desk):
        _, definition, _, rows, _ = _account(desk, agent_id)
        if definition.profile == body.profile and status_of(rows) != "retired":
            raise AccountExistsError(f"The {label} profile has an account: retire it first")
    if body.model not in [n for _, n in saved_models(desk.strategies, body.profile)]:
        raise StrategyNotFoundError(f"{body.model!r} is not a saved model of the {label} profile")
    if body.model.endswith(NO_EDGE):
        raise NoEdgeError(f"{body.model} does not beat buy-and-hold: the plan is to hold the index")
    found = desk.strategies.get(body.model)
    data = None if found is None else model_of(body.model, found[1])
    if data is None or not data.symbols:
        raise StrategyNotFoundError(f"{body.model!r} has no symbols it was validated on")
    start = first_session(now)
    rate, day = rate_before(_usd_ils(macro), start)
    settings = DEFAULTS[body.profile].settings.model_copy(update={"capital": body.capital / rate})
    definition = AgentDefinition(
        profile=body.profile,
        strategies=[AgentStrategy(strategy=body.model, symbols=data.symbols)],
        settings=settings,
        start=start,
        mode="forward",
        account=Shekels(capital=body.capital, rate=rate, rate_day=day),
    )
    return start_agent(desk, f"{label} account", definition, now).id


@router.post("/accounts/update", response_model=StepOut)
def update_now(service: Annotated[AgentService, Depends(get_agent_service)]) -> StepOut:
    """Every account and board that is due, now: the automatic run's code (closed bars only,
    nothing twice)."""
    return service.step()


@router.get("/accounts/notes", response_model=Notes)
def account_notes(
    service: Annotated[AgentService, Depends(get_agent_service)],
    since: Annotated[int, Query(ge=0, description="The last note's seq already shown")] = 0,
) -> Notes:
    return service.notes(since)


@router.get("/accounts/boards/{profile}", response_model=StoredBoard | None)
def stored_board(
    profile: ProfileId, service: Annotated[AgentService, Depends(get_agent_service)]
) -> StoredBoard | None:
    """The profile's board as the service last made it (null: not yet)."""
    return service.board(profile)


@router.get("/accounts/models/{profile}", response_model=list[ModelChoice])
def account_models(
    profile: ProfileId, desk: Annotated[Desk, Depends(get_desk)]
) -> list[ModelChoice]:
    """The profile's saved models with their side, newest first: an account's choice."""
    return choices(models_of(desk.strategies, profile))


@router.get("/accounts/{agent_id}", response_model=PaperAccountView)
def get_account(
    agent_id: DocumentName,
    desk: Annotated[Desk, Depends(get_desk)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    now: Annotated[datetime, Depends(clock)],
) -> PaperAccountView:
    """The account at its last run, in shekels, with the session's provisional layer."""
    series = _series(macro)
    summary = _summary(desk, agent_id, series, now)
    _, definition, shekels, rows, frozen = _account(desk, agent_id)
    seqs = [r.seq for r in rows if r.kind in ("order", "fill") and late(r, _wall(r))]
    empty = PaperAccountView(
        **summary.model_dump(),
        time=[],
        curve=[],
        held=[],
        today=None,
        provisional=False,
        live_equity=summary.equity,
        positions=[],
        pending=[],
        trades=[],
        journal=rows,
        late=seqs,
    )
    xt = summary.rate
    if summary.cursor is None or series is None or xt is None:
        return empty
    ran = run_agent(
        definition,
        frozen,
        summary.cursor,
        True,
        desk.service,
        desk.files,
        desk.profiles,
        pauses(rows),
    )
    out = run_response(ran, [], diverged=False)
    retired = summary.status == "retired"
    if retired:  # sold at its retire run: nothing held or waiting, every trade closed
        closed = [t.model_copy(update={"open": False}) for t in out.trades]
        out = out.model_copy(update={"positions": [], "pending": [], "trades": closed})
    times = np.asarray(out.time, dtype=np.int64)
    rates = rates_at(series, times, shekels.rate)
    curve = np.asarray(out.equity) * rates
    held = np.asarray(out.buy_and_hold_equity) * rates
    session = None if retired else nyse_session_at(now.timestamp())
    marks = {} if session is None else _marks(desk, ran, session[0])
    pending = [
        LivePending(**p.model_dump(), filled=marks.get(p.symbol, _NONE)[0]) for p in out.pending
    ]
    positions, gain = _positions(out.positions, pending, marks, xt)
    live = float(out.equity[-1]) * xt + gain
    days = local_wall_seconds(times, NEW_YORK) // SECONDS_PER_DAY
    today_day = local_wall_seconds(np.array([int(now.timestamp())]), NEW_YORK)[0] // SECONDS_PER_DAY
    before = np.flatnonzero(days < today_day)
    return empty.model_copy(
        update={
            "time": out.time,
            "curve": curve.tolist(),
            "held": held.tolist(),
            "today": None if not len(before) else live - float(curve[before[-1]]),
            "provisional": bool(marks),
            "live_equity": live,
            "positions": positions,
            "pending": pending,
            "trades": out.trades,
        }
    )


def _wall(row: JournalRow) -> datetime:
    return datetime.fromisoformat(row.wall) if row.wall else datetime.now(UTC)


#: symbol: (a market order's provisional fill, the newest minute's close)
Marks = dict[str, tuple[float | None, float]]
_NONE: tuple[float | None, float] = (None, float("nan"))


def _marks(desk: Desk, ran: AgentRun, opened: int) -> Marks:
    """Each sleeve's newest price in the session that opened at ``opened`` and, when its last
    close ordered at market, the open of the first minute from the open it was due at; from its
    minute bars (Yahoo's provisional tail, IEX's live minutes)."""
    out: Marks = {}
    for r in ran.sleeves:
        try:
            frame = desk.service.get_bars(r.info.symbol, Interval.MIN1, limit=500).frame
        except (ChartLabError, ValueError):
            continue
        today = np.flatnonzero(frame.time >= opened)
        if not len(today):
            continue
        order = r.traded.result.waiting
        due = next_open(int(r.closes[-1]))
        at = today[frame.time[today] >= due]
        market = order is not None and order.price is None and len(at) > 0
        out[r.info.symbol] = (
            (float(frame.open[at[0]]) if market else None),
            float(frame.close[today[-1]]),
        )
    return out


def _positions(
    held: list[PositionOut], pending: list[LivePending], marks: Marks, xt: float
) -> tuple[list[LivePosition], float]:
    """The positions at their marks (one a close has filled: at its fill), and the shekels the
    marks add to the last run's equity."""
    out: list[LivePosition] = []
    gain = 0.0
    fills = {(p.strategy, p.symbol): p.filled for p in pending if p.filled is not None}
    for p in held:
        sign = 1 if p.side == "long" else -1
        newest = marks.get(p.symbol, _NONE)[1]
        price = fills.get((p.strategy, p.symbol)) or (None if np.isnan(newest) else newest)
        at = p.price if price is None else price
        gain += sign * p.units * (at - p.price) * xt
        profit = sign * p.units * (at - p.entry_price) * xt
        out.append(LivePosition(**p.model_dump(), mark=price, profit=profit))
    return out, gain


def _control(
    desk: Desk, agent_id: str, kind: Literal["pause", "resume", "retire"], now: datetime
) -> None:
    _, definition, _, rows, _ = _account(desk, agent_id)
    status = status_of(rows)
    allowed = {"pause": "live", "resume": "paused"}.get(kind)
    if status == "retired" or (allowed is not None and status != allowed):
        raise AccountStateError(f"The account is {status}: it cannot {kind}")
    if kind == "retire":  # its last number: sold at this moment
        with contextlib.suppress(TooFewBarsError, AgentStartedError):
            advance(desk, agent_id, None, now)
        rows = desk.journal.rows(agent_id)
    row = JournalRow(
        kind=kind,
        known_at=cursor_now(definition.profile, now),
        wall=now.astimezone(UTC).isoformat(timespec="seconds"),
    )
    desk.journal.append(agent_id, [row], len(rows))


def _controlled(kind: Literal["pause", "resume", "retire"], doc: str) -> None:
    def endpoint(
        agent_id: DocumentName,
        desk: Annotated[Desk, Depends(get_desk)],
        macro: Annotated[MacroService, Depends(get_macro_service)],
        now: Annotated[datetime, Depends(clock)],
    ) -> PaperAccountOut:
        _control(desk, agent_id, kind, now)
        return _summary(desk, agent_id, _series(macro), now)

    endpoint.__doc__ = doc
    endpoint.__name__ = f"{kind}_account"
    router.post(f"/accounts/{{agent_id}}/{kind}", response_model=PaperAccountOut)(endpoint)


_controlled("pause", "No new entry from now; the exits go on (a journal row).")
_controlled("resume", "Entries again from the next close (a journal row).")
_controlled("retire", "Sold at this moment and stopped for good; it stays in the history.")
