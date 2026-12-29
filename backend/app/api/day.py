"""``GET /api/day`` - a page for a day (WV6, ADR 0270): what moved, what fired, what was decided,
the paper accounts' trades, the events and the headlines of one day. The real portfolio's own part
is ``/api/ledger/day``.

**A day's edge.** What has a time is of its exchange's date then: an alert on a New York stock at
00:30 in Israel is of the session that ended. A headline is of the first session that closes at or
after it, as ``app.data.news`` counts it.

**What was known then.** A decision stands as it was recorded; how it ended, a note or a void added
on a later day are apart, in ``later``. A symbol with no bar of the day is left out, never shown
with the bar before it. The movers are of today's watchlists. ``kept_from`` says from when the
notification centre still has its messages, so a day before it is not read as a quiet one.

Read from the caches: nothing is computed twice, written or downloaded here. Not a Claude tool: the
arrows and the headlines read the ledger's days and symbols (ADR 0190).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import asdict
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import numpy as np
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.accounts import (
    _accounts,  # pyright: ignore[reportPrivateUsage]
    _taken,  # pyright: ignore[reportPrivateUsage]
)
from app.api.agents import Desk, get_desk
from app.api.calendar import (
    FIRST,
    CalendarEventOut,
    CalendarKnown,
    InvalidWindowError,
    get_calendar,
)
from app.api.deps import (
    get_backfill,
    get_bar_service,
    get_news_service,
    get_universe,
    get_watchlists,
)
from app.api.inbox import get_inbox
from app.api.journal import (
    DecisionRecord,
    _outcome,  # pyright: ignore[reportPrivateUsage]
    _zone,  # pyright: ignore[reportPrivateUsage]
    clock,
    get_decisions,
)
from app.api.journal_days import get_journal_days
from app.api.ledger import _no_rate, get_ledger  # pyright: ignore[reportPrivateUsage]
from app.api.ledger_allocation import israel_today
from app.api.markets import TILES
from app.api.sectors import Daily
from app.api.today import FIRED_KINDS, MOVERS, AccountFill, ClosedDecision
from app.api.watchlists import list_watchlists
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.calendar_events import EventKind
from app.data.news_service import NewsService
from app.data.providers.alpaca import serves
from app.data.trading_calendar import nyse_hours, sessions, tel_aviv_days
from app.data.universe import Universe
from app.ledger import book
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval, date_to_ts, ts_to_date
from app.models.symbols import SymbolInfo
from app.storage.decisions import Decisions, Row
from app.storage.documents import DocumentStore
from app.storage.inbox import Inbox, Message
from app.storage.ledger import LedgerStore

router = APIRouter(tags=["day"])

#: The newest headlines shown of one symbol.
HEADLINES = 3
ISRAEL = "Asia/Jerusalem"


class DayMarket(BaseModel):
    name: str
    open: bool


class DayMove(BaseModel):
    symbol: str
    change_pct: float = Field(description="The day's close against the one before it")


class DayDecision(BaseModel):
    """A decision as it was recorded, with what was added to it on its own day."""

    id: str
    symbol: str
    side: Literal["long", "short"]
    entered: bool
    confidence: int
    note: str
    added: list[str] = Field(description="Notes of the same day")
    void: str | None = Field(description="Voided on the same day: why")


class LaterDecision(BaseModel):
    """What a later day added to a decision of this one."""

    id: str
    symbol: str
    day: date
    kind: Literal["outcome", "note", "void"]
    code: str | None = Field(description="An outcome's: target, stop, neither or not_filled")
    r: float | None
    text: str


class DayAccount(BaseModel):
    id: str
    name: str
    fills: list[AccountFill]


class DayHeadline(BaseModel):
    id: int
    time: int
    headline: str
    source: str
    url: str
    symbols: list[str] = Field(description="Of the ones asked")


class DayResponse(BaseModel):
    day: date
    previous: date | None = Field(
        description="The nearest day before with a session, a transaction, a decision or a note"
    )
    next: date | None = Field(description="The nearest after, up to today")
    markets: list[DayMarket]
    indexes: list[DayMove]
    movers: list[DayMove] = Field(description="The largest moves first, without the indexes")
    watched: int = Field(description="Symbols of today's watchlists")
    with_bar: int = Field(description="Those with a bar of the day")
    fired: list[Message] = Field(description="Oldest first")
    kept_from: float | None = Field(
        description="When the oldest message still kept was written (UTC s); null: none is"
    )
    decisions: list[DayDecision] = Field(description="Recorded on the day, oldest first")
    closed: list[ClosedDecision] = Field(description="Ended on the day, whenever recorded")
    later: list[LaterDecision]
    accounts: list[DayAccount] = Field(description="The paper accounts that traded")
    calendar: list[CalendarEventOut]
    calendar_known: dict[EventKind, CalendarKnown] = Field(
        description="As the calendar's: a day outside a kind's says nothing of it"
    )
    headlines: list[DayHeadline] = Field(
        description="Of what was held and of the movers, the newest first"
    )
    no_headlines: list[str] = Field(description="Of them, those not downloaded for the day")


def _number(day: date) -> int:
    return date_to_ts(day) // SECONDS_PER_DAY


def _near(day: int, today: int, sets: Iterable[np.ndarray]) -> tuple[date | None, date | None]:
    """The nearest day of ``sets`` (sorted day numbers) before ``day``, and after it to today."""
    before: list[int] = []
    after: list[int] = []
    for days in sets:
        lo = int(np.searchsorted(days, day, side="left"))
        hi = int(np.searchsorted(days, day, side="right"))
        before += [int(days[lo - 1])] if lo > 0 else []
        after += [int(days[hi])] if hi < len(days) and days[hi] <= today else []
    return (
        ts_to_date(max(before) * SECONDS_PER_DAY) if before else None,
        ts_to_date(min(after) * SECONDS_PER_DAY) if after else None,
    )


def _bar(frame: BarFrame | None, day: date) -> int | None:
    """The index of the day's own bar with one before it (None: no bar, never a carried one)."""
    if frame is None:
        return None
    i = int(np.searchsorted(frame.time, date_to_ts(day)))
    dated = 0 < i < len(frame) and int(frame.time[i]) == date_to_ts(day)
    return i if dated and frame.close[i - 1] > 0 else None


def _move(symbol: str, frame: BarFrame | None, day: date) -> DayMove | None:
    i = _bar(frame, day)
    if frame is None or i is None:
        return None
    return DayMove(
        symbol=symbol, change_pct=(float(frame.close[i] / frame.close[i - 1]) - 1.0) * 100.0
    )


def _decided(
    rows: list[Row], day: date, on: Callable[[float, str | None], date]
) -> tuple[list[DayDecision], list[ClosedDecision], list[LaterDecision]]:
    """The decisions recorded on ``day``, the ones that ended on it, and what later days added to
    the first."""
    by: defaultdict[str, list[Row]] = defaultdict(list)
    for r in rows:
        by[r.decision].append(r)
    made: list[DayDecision] = []
    closed: list[ClosedDecision] = []
    later: list[LaterDecision] = []
    for row in rows:
        if row.kind != "decision":
            continue
        d, symbol = row.body, str(row.body["symbol"])
        side = "short" if d["side"] == "short" else "long"
        own = on(d["time"], symbol)
        if own > day:
            continue
        added: list[str] = []
        void: str | None = None
        for r in by[row.decision]:
            if r.kind == "decision":
                continue
            # A bar closing at midnight (a coin's day) is of the day it ends.
            when = on(r.body["known_at"] - 1 if r.kind == "outcome" else r.wall, symbol)
            text = "" if r.kind == "outcome" else str(r.body["text"])
            code, gross = r.body.get("code"), r.body.get("r")
            if own == day and when > day:
                later.append(
                    LaterDecision(
                        id=row.decision, symbol=symbol, day=when, kind=r.kind, code=code,
                        r=gross, text=text,
                    )
                )  # fmt: skip
            elif r.kind == "outcome":
                if when == day:
                    closed.append(
                        ClosedDecision(
                            id=row.decision, symbol=symbol, side=side, code=str(code), r=gross,
                            known_at=r.body["known_at"],
                        )
                    )  # fmt: skip
            elif own == day and r.kind == "note":
                added.append(text)
            elif own == day:
                void = text
        if own == day:
            made.append(
                DayDecision(
                    id=row.decision, symbol=symbol, side=side, entered=d["entered"],
                    confidence=d["confidence"], note=d["note"], added=added, void=void,
                )
            )  # fmt: skip
    return made, closed, sorted(later, key=lambda x: x.day)


def _traded(desk: Desk, day: date, on: Callable[[float, str | None], date]) -> list[DayAccount]:
    out: list[DayAccount] = []
    for agent_id in _accounts(desk):
        fills = [
            AccountFill.model_validate(f, from_attributes=True)
            for f in _taken(desk.journal.rows(agent_id))
            # A daily bar's time is its date's midnight UTC, whatever the exchange.
            if (
                on(f.time, f.symbol)
                if f.interval is not None and Interval(f.interval).is_intraday
                else ts_to_date(f.time)
            )
            == day
        ]
        found = desk.store.get(agent_id) if fills else None
        if found is not None:
            out.append(DayAccount(id=agent_id, name=str(found[1]["name"]), fills=fills))
    return out


def _settled(
    service: BarService, rows: list[Row], day: date, on: Callable[[float, str | None], date],
    now: float,
) -> list[Row]:  # fmt: skip
    """``rows`` with the outcomes the Journal has not joined yet of the decisions up to ``day``:
    joined as it does, never kept."""
    done = {r.decision for r in rows if r.kind in {"outcome", "void"}}
    frames: dict[tuple[str, str], tuple[BarFrame, SymbolInfo] | None] = {}
    joined: list[Row] = []
    for r in rows:
        if r.kind != "decision" or r.decision in done or on(r.body["time"], r.body["symbol"]) > day:
            continue
        got = _outcome(service, DecisionRecord.model_validate(r.body), now, frames)
        if got is not None:
            joined.append(Row(r.seq, r.decision, "outcome", int(now), asdict(got)))
    return [*rows, *joined]


def _headlines(
    news: NewsService, symbols: Iterable[SymbolInfo], day: date
) -> tuple[list[DayHeadline], list[str]]:
    """The newest headlines from New York's close before ``day`` to its own, and the symbols whose
    headlines were not all downloaded."""
    days, _, closes = nyse_hours()
    at = int(np.searchsorted(days, _number(day)))
    if not 0 < at < len(days) or days[at] != _number(day):
        return [], []
    start, end = int(closes[at - 1]), int(closes[at])
    found: dict[int, DayHeadline] = {}
    missing: list[str] = []
    for info in symbols:
        if not serves(info):
            continue
        if not news.covers(info.symbol, start, end):
            missing.append(info.symbol)
            continue
        for h in sorted(news.headlines(info.symbol, start + 1, end), key=lambda h: -h.time)[
            :HEADLINES
        ]:
            shown = found.setdefault(
                h.id,
                DayHeadline(
                    id=h.id, time=h.time, headline=h.headline, source=h.source, url=h.url,
                    symbols=[],
                ),
            )  # fmt: skip
            shown.symbols.append(info.symbol)
    return sorted(found.values(), key=lambda h: -h.time), missing


@router.get("/day", response_model=DayResponse)
def get_day(
    request: Request,
    desk: Annotated[Desk, Depends(get_desk)],
    inbox: Annotated[Inbox, Depends(get_inbox)],
    decisions: Annotated[Decisions, Depends(get_decisions)],
    notes: Annotated[DocumentStore, Depends(get_journal_days)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    service: Annotated[BarService, Depends(get_bar_service)],
    news: Annotated[NewsService, Depends(get_news_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    ledger: Annotated[LedgerStore, Depends(get_ledger)],
    now: Annotated[datetime, Depends(clock)],
    day: date,
) -> DayResponse:
    """What the app's stores hold of ``day`` (module docstring)."""
    today = israel_today()
    if not FIRST <= day <= today:
        raise InvalidWindowError(f"The day must be from {FIRST} to today, {today}")

    def on(moment: float, symbol: str | None) -> date:
        """The date of ``moment`` at the symbol's exchange, or in Israel for what has none."""
        zone = ISRAEL if symbol is None else _zone(service, symbol)
        return datetime.fromtimestamp(moment, UTC).astimezone(ZoneInfo(zone)).date()

    # Daily bars hold a day at most once: enough to reach the day and the bar before it.
    daily = Daily(service, queue, (today - day).days + 15)
    lists = list_watchlists(universe, watchlists).watchlists
    watched = list(dict.fromkeys(s for w in lists for c in w.sections for s in c.symbols))
    known = {s: i for s in watched if (i := universe.resolve(s)) is not None}
    moves = [m for s, i in known.items() if (m := _move(s, daily.get(i), day)) is not None]
    indexes = [
        m
        for s, _ in TILES
        if (i := universe.resolve(s)) is not None
        and (m := _move(i.symbol, daily.get(i), day)) is not None
    ]
    shown = {m.symbol for m in indexes}
    movers = sorted((m for m in moves if m.symbol not in shown), key=lambda m: -abs(m.change_pct))[
        :MOVERS
    ]

    txns = ledger.transactions()
    held = {
        h.symbol for h in book.run([t for t in txns if t.day <= day], _no_rate).holdings.values()
    }
    held |= {t.symbol for t in txns if t.day == day and t.symbol}  # sold out on the day
    asked = {
        i.symbol: i
        for s in [*sorted(held), *(m.symbol for m in movers)]
        if (i := universe.resolve(s)) is not None
    }
    headlines, no_headlines = _headlines(news, asked.values(), day)

    midnight = date_to_ts(day)
    messages = inbox.since(midnight - SECONDS_PER_DAY, midnight + 2 * SECONDS_PER_DAY)
    rows = _settled(service, decisions.rows(), day, on, now.timestamp())
    made, closed, later = _decided(rows, day, on)

    n = _number(day)
    exchanges = {"New York": sessions("nyse")[0], "Tel Aviv": tel_aviv_days()}
    own = {_number(t.day) for t in txns}
    own |= {_number(date.fromisoformat(name)) for name, _, _, d in notes.list() if d["text"]}
    own |= {
        _number(on(r.body["time"], str(r.body["symbol"]))) for r in rows if r.kind == "decision"
    }
    previous, following = _near(
        n,
        _number(today),
        [*exchanges.values(), np.array(sorted(own), dtype=np.int64)],
    )
    dated = get_calendar(request.app.state.calendar, None, universe, watchlists, day, day)
    return DayResponse(
        day=day,
        previous=None if previous is None or previous < FIRST else previous,
        next=following,
        markets=[
            DayMarket(name=name, open=bool((days == n).any())) for name, days in exchanges.items()
        ],
        indexes=indexes,
        movers=movers,
        watched=len(watched),
        with_bar=len(moves),
        fired=[
            m
            for m in reversed(messages)
            if m.kind in FIRED_KINDS
            and on(m.created, None if m.link is None else m.link.symbol) == day
        ],
        kept_from=inbox.oldest(),
        decisions=made,
        closed=closed,
        later=later,
        accounts=_traded(desk, day, on),
        calendar=dated.events,
        calendar_known=dated.known,
        headlines=headlines,
        no_headlines=no_headlines,
    )
