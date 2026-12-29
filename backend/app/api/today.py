"""``/api/today`` - what changed in the user's own things since the last look (UT5, ADR 0192).

One read that gathers what other pages already hold: what fired (the notification centre's
alerts, watchers and follow-ups), the paper accounts, the journal's decisions that closed,
today's and tomorrow's calendar of the watchlists, the next two weeks of what is held and of the
market (DH6, ADR 0296), NT7's proposals that wait, data problems,
the watchlists' movers and the real portfolio's new transactions and its holdings' day. It
computes nothing new and writes nothing: the page sends ``since`` (Settings' ``today_seen``)
and marks what is newer. Read from the caches: nothing downloads here (a held symbol's dates not
read today are asked of the calendar's background refresh).

Not a Claude tool: it carries the ledger, which no tool reads (ADR 0190).
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal, cast
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.agent.journal import JournalRow
from app.api.accounts import (
    _accounts,  # pyright: ignore[reportPrivateUsage]
    _series,  # pyright: ignore[reportPrivateUsage]
    _summary,  # pyright: ignore[reportPrivateUsage]
    _taken,  # pyright: ignore[reportPrivateUsage]
)
from app.api.agent import PROPOSAL
from app.api.agents import Desk, clock, get_desk
from app.api.calendar import (
    CalendarEventOut,
    CalendarResponse,
    get_calendar,
    get_calendar_refresher,
    read_calendar,
)
from app.api.deps import (
    get_backfill,
    get_bar_service,
    get_macro_service,
    get_universe,
    get_watchlists,
)
from app.api.inbox import get_inbox
from app.api.journal import get_decisions
from app.api.ledger import (
    _no_rate,  # pyright: ignore[reportPrivateUsage]
    get_ledger,
    symbol_info,
)
from app.api.watchlists import list_watchlists
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService, Quote
from app.data.trading_calendar import nyse_last_close
from app.data.universe import Universe
from app.ledger import book
from app.macro.series import MacroSeries
from app.macro.service import MacroService
from app.models.agent import Proposal
from app.storage.decisions import Decisions
from app.storage.documents import DocumentStore
from app.storage.inbox import Inbox, Kind, Message
from app.storage.ledger import LedgerStore

router = APIRouter(tags=["today"])

DAY = 86_400.0
#: The movers shown: the largest moves of the watchlists' symbols, and of the holdings.
MOVERS = 8
#: How far Coming up looks (DH6).
AHEAD_DAYS = 14
#: An opened import shows so many of its rows; the portfolio has them all.
IMPORT_SHOWN = 100
FIRED_KINDS: frozenset[Kind] = frozenset({"alert", "watcher", "follow_up", "portfolio"})


class AccountFill(BaseModel):
    seq: int
    time: int = Field(description="The fill's bar (UTC s; a daily bar's: its day's midnight)")
    interval: str | None = Field(description="Its bars' interval")
    action: Literal["entry", "exit"]
    side: int = Field(description="1 long, -1 short")
    symbol: str | None
    price: float
    part: bool = Field(description="A trend portfolio's buy or sale of a part, not a trade")


class AccountDay(BaseModel):
    id: str
    name: str
    status: str = Field(description="live, paused, stopped (the kill switch) or retired")
    equity: float | None = Field(description="Shekels at the last run")
    change_pct: float | None = Field(
        description="The equity's change in dollars from the last run before `since`"
    )
    fills: list[AccountFill] = Field(description="Written after `since`, newest first")


class ClosedDecision(BaseModel):
    id: str
    symbol: str
    side: Literal["long", "short"]
    code: str = Field(description="target, stop, neither or not_filled")
    r: float | None
    known_at: int | None = Field(description="When it closed (UTC s)")


class WaitingProposal(BaseModel):
    id: str
    title: str
    created: str
    new: bool = Field(description="Made after `since`")


class Problem(BaseModel):
    kind: Literal["backfill", "actions", "backup"]
    symbol: str | None
    text: str
    created: float | None = Field(description="A backup's failure (UTC s); the others: none")


class Mover(BaseModel):
    symbol: str
    last: float | None
    change: float | None
    change_pct: float | None
    time: int | None = Field(description="The last bar (UTC s)")
    spark: list[float] = Field(description="The last 20 daily closes, oldest first")


class AddedTransaction(BaseModel):
    id: int
    account_id: int
    day: date
    kind: str
    symbol: str | None
    units: float | None
    amount: float | None
    currency: str


class ImportedRows(BaseModel):
    """What one file added (UI2)."""

    id: int
    file_name: str
    account: str
    rows: int
    transactions: list[AddedTransaction] = Field(description=f"The newest {IMPORT_SHOWN} of them")


class HoldingMove(BaseModel):
    account_id: int
    symbol: str
    chart_symbol: str = Field(description="As the chart names it; the typed one with no bars")
    currency: str
    units: float
    change_pct: float | None
    value_change: float | None = Field(
        description="Units x the day's change, in `currency` (the quote's, else the ledger's)"
    )


class PortfolioDay(BaseModel):
    added: list[AddedTransaction] = Field(description="Typed one by one")
    imported: list[ImportedRows]
    holdings: list[HoldingMove] = Field(description="The largest moves first")


class Upcoming(CalendarResponse):
    start: date
    end: date = Field(description="Inclusive")
    not_covered: list[str] = Field(description="Held, and no symbol ChartLab can read")


class TodayResponse(BaseModel):
    since: float = Field(description="The boundary used (UTC s): `since`, or a day ago")
    now: float
    session: date = Field(description="The last New York session that closed (WV6's link)")
    fired: list[Message] = Field(
        description="Alerts, watchers, follow-ups and the portfolio's rules after `since`"
    )
    accounts: list[AccountDay]
    journal: list[ClosedDecision] = Field(description="Outcomes the journal learnt after `since`")
    calendar: list[CalendarEventOut] = Field(description="Today's and tomorrow's")
    upcoming: Upcoming = Field(
        description=f"The market's and the real holdings' next {AHEAD_DAYS} days, today's first"
    )
    proposals: list[WaitingProposal] = Field(description="Every proposal that waits")
    problems: list[Problem]
    movers: list[Mover]
    portfolio: PortfolioDay


def _epoch(iso: str) -> float:
    try:
        moment = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    return (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).timestamp()


def _account(
    desk: Desk, agent_id: str, series: MacroSeries | None, since: float, now: datetime
) -> AccountDay:
    summary = _summary(desk, agent_id, series, now)
    rows: list[JournalRow] = desk.journal.rows(agent_id)
    fresh = {r.seq for r in rows if _epoch(r.wall) > since}
    fills = [f for f in _taken(rows) if f.seq in fresh]
    runs = [r for r in rows if r.kind == "run" and r.detail and "equity" in r.detail]
    # By when the run was written, as the fills: a late run of an old bar is still news.
    before = [r for r in runs if _epoch(r.wall) <= since]
    change = None
    if runs and before:
        e1 = float(cast("float", runs[-1].detail["equity"]))  # pyright: ignore[reportOptionalSubscript]
        e0 = float(cast("float", before[-1].detail["equity"]))  # pyright: ignore[reportOptionalSubscript]
        change = (e1 / e0 - 1.0) * 100.0 if e0 else None
    return AccountDay(
        id=agent_id,
        name=summary.name,
        status=summary.status,
        equity=summary.equity,
        change_pct=change,
        fills=[AccountFill.model_validate(f, from_attributes=True) for f in reversed(fills)],
    )


def _journal(decisions: Decisions, since: float) -> list[ClosedDecision]:
    rows = decisions.rows()
    made = {r.decision: r.body for r in rows if r.kind == "decision"}
    voided = {r.decision for r in rows if r.kind == "void"}
    out: list[ClosedDecision] = []
    for r in rows:
        made_body = made.get(r.decision)
        if r.kind != "outcome" or r.wall <= since or r.decision in voided or made_body is None:
            continue
        r_value, known_at = r.body.get("r"), r.body.get("known_at")
        out.append(
            ClosedDecision(
                id=r.decision,
                symbol=str(made_body.get("symbol", "")),
                side="short" if made_body.get("side") == "short" else "long",
                code=str(r.body.get("code", "")),
                r=float(r_value) if isinstance(r_value, int | float) else None,
                known_at=int(known_at) if isinstance(known_at, int | float) else None,
            )
        )
    return out[::-1]


def _proposals(runs: DocumentStore, since: float) -> list[WaitingProposal]:
    waiting = [
        Proposal.model_validate(doc["proposal"])
        for name, _, _, doc in runs.list()
        if name.startswith(PROPOSAL)
    ]
    return [
        WaitingProposal(id=p.id, title=p.title, created=p.created, new=_epoch(p.created) > since)
        for p in sorted(waiting, key=lambda p: p.created, reverse=True)
        if p.state == "proposed"
    ]


def _problems(queue: BackfillQueue, backups: list[Message]) -> list[Problem]:
    out = [Problem(kind="backup", symbol=None, text=m.title, created=m.created) for m in backups]
    # The rows' errors, as Data quality shows them (a series no longer wanted is left out).
    out += [
        Problem(
            kind="backfill",
            symbol=r.info.symbol,
            text=f"{r.error_series}: {r.error}",
            created=None,
        )
        for r in queue.status().rows
        if r.error is not None
    ]
    out += [
        Problem(kind="actions", symbol=a.info.symbol, text=a.error, created=None)
        for a in queue.actions_summary()
        if a.error is not None
    ]
    return out


def _quotes(service: BarService, queue: BackfillQueue, symbols: list[str]) -> dict[str, Quote]:
    found = service.quotes(symbols, queue.daily if queue.live else None)
    # By the name asked (a ledger's symbol as typed), not the one it resolved to.
    return {s: q for s, q in zip(symbols, found, strict=True) if q.error is None}


def _by_move(change: float | None) -> float:
    return -abs(change) if change is not None else 0.0


def _portfolio(
    ledger: LedgerStore, played: book.Book, quotes: dict[str, Quote], since: float
) -> PortfolioDay:
    names = {a.id: a.name for a in ledger.accounts()}
    files = {i.id: i for i in ledger.imports()}
    added: list[AddedTransaction] = []
    by_file: defaultdict[int, list[AddedTransaction]] = defaultdict(list)
    for t in ledger.added_since(since):
        file = files.get(t.import_id or 0)  # none: typed, or its import's account is deleted
        rows = added if file is None else by_file[file.id]
        rows.append(AddedTransaction.model_validate(t, from_attributes=True))
    imported = [
        ImportedRows(
            id=i,
            file_name=files[i].file_name,
            account=names.get(files[i].account_id, ""),
            rows=len(rows),
            transactions=rows[:IMPORT_SHOWN],
        )
        for i, rows in by_file.items()
    ]
    moves: list[HoldingMove] = []
    for h in played.holdings.values():
        q = quotes.get(h.symbol)
        moves.append(
            HoldingMove(
                account_id=h.account_id,
                symbol=h.symbol,
                chart_symbol=h.symbol if q is None else q.symbol.symbol,
                currency=h.currency if q is None else q.symbol.currency,
                units=h.units,
                change_pct=None if q is None else q.change_pct,
                value_change=None if q is None or q.change is None else q.change * h.units,
            )
        )
    moves.sort(key=lambda m: _by_move(m.change_pct))
    return PortfolioDay(added=added, imported=imported, holdings=moves[:MOVERS])


@router.get("/today", response_model=TodayResponse)
def get_today(
    request: Request,
    desk: Annotated[Desk, Depends(get_desk)],
    inbox: Annotated[Inbox, Depends(get_inbox)],
    decisions: Annotated[Decisions, Depends(get_decisions)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    service: Annotated[BarService, Depends(get_bar_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    ledger: Annotated[LedgerStore, Depends(get_ledger)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    moment: Annotated[datetime, Depends(clock)],
    since: Annotated[
        float | None, Query(ge=0, description="The last look (UTC s); omitted: a day ago")
    ] = None,
) -> TodayResponse:
    now = moment.timestamp()
    boundary = now - DAY if since is None else since
    messages = inbox.since(boundary)
    state = request.app.state
    lists = list_watchlists(universe, watchlists).watchlists
    watched = list(dict.fromkeys(s for w in lists for c in w.sections for s in c.symbols))
    played = book.run(ledger.transactions(), _no_rate)
    held = {h.symbol for h in played.holdings.values()}
    quotes = _quotes(service, queue, list(dict.fromkeys([*watched, *sorted(held)])))
    movers = [
        Mover(
            symbol=s,
            last=q.last,
            change=q.change,
            change_pct=q.change_pct,
            time=q.time,
            spark=list(q.spark),
        )
        for s in watched
        if (q := quotes.get(s)) is not None and q.change_pct is not None
    ]
    movers.sort(key=lambda m: _by_move(m.change_pct))
    ids = _accounts(desk)
    series = _series(macro) if ids else None
    today = date.today()
    ahead = today + timedelta(days=AHEAD_DAYS)
    models = {a.id for a in ledger.accounts() if a.kind == "model"}  # theoretical: not held
    mine = {h.symbol for h in played.holdings.values() if h.account_id not in models}
    read = {s: symbol_info(universe, s) for s in sorted(mine)}
    infos = [i for i in read.values() if i is not None]
    refresher = get_calendar_refresher(request)
    if refresher is not None:
        refresher.ask(infos)
    return TodayResponse(
        since=boundary,
        now=now,
        session=datetime.fromtimestamp(nyse_last_close(now), ZoneInfo("America/New_York")).date(),
        fired=[m for m in messages if m.kind in FIRED_KINDS],
        accounts=[_account(desk, a, series, boundary, moment) for a in ids],
        journal=_journal(decisions, boundary),
        calendar=get_calendar(
            state.calendar, None, universe, watchlists, today, today + timedelta(days=1)
        ).events,
        upcoming=Upcoming(
            start=today,
            end=ahead,
            not_covered=[s for s, i in read.items() if i is None],
            **read_calendar(state.calendar, refresher, infos, today, ahead).model_dump(),
        ),
        proposals=_proposals(state.agent_runs, boundary),
        problems=_problems(queue, [m for m in messages if m.kind == "backup"]),
        movers=movers[:MOVERS],
        portfolio=_portfolio(ledger, played, quotes, boundary),
    )
