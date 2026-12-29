"""``GET /api/calendar`` (LP1, ADR 0150): the dated events of a window
(``app.data.calendar_events``), answered from what is held. A symbol whose sources were not read
today is ``pending`` and asked of the background refresh, so the page asks again later.
Information, not advice."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import BaseModel, Field

from app.api.deps import get_universe, get_watchlists
from app.api.watchlists import list_watchlists
from app.data.calendar_events import KINDS, CalendarRefresher, CalendarStore, EventKind, EventSource
from app.data.earnings import When
from app.data.ics import IcsEvent, to_ics
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError
from app.models.symbols import SymbolInfo
from app.settings_live import LiveSettings
from app.storage.documents import DocumentStore

router = APIRouter(tags=["calendar"])

FIRST = date(1990, 1, 1)
"""The NYSE calendar's first day: no window starts before it."""
LAST = date(2200, 12, 31)


class InvalidWindowError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_window"


class CalendarEventOut(BaseModel):
    date: str = Field(description="The exchange's day, 'YYYY-MM-DD' (a dividend's: its ex date)")
    kind: EventKind
    symbol: str | None = Field(description="Null: the market's (a holiday, a BoI decision)")
    title: str
    source: EventSource
    amount: float | None = Field(default=None, description="A dividend's, per share of its day")
    pay_date: str | None = Field(default=None, description="A dividend's, where Alpaca gives it")
    ratio: float | None = Field(default=None, description="A split's new / old shares")
    time: str | None = Field(
        default=None,
        description="'HH:MM' local to its source: an early close's, a decision's or a release's",
    )
    when: When | None = Field(default=None, description="An earnings report's time of day")
    estimated: bool = Field(default=False, description="Yahoo calls the date an estimate")
    unofficial: bool = Field(description="Yahoo's: unofficial, may move")
    read_on: str | None = Field(
        default=None, description="The day its published schedule was read (it may have moved)"
    )


class CalendarKnown(BaseModel):
    """The days a kind of event is known for: outside them an empty day says nothing."""

    start: str
    end: str


class CalendarResponse(BaseModel):
    events: list[CalendarEventOut] = Field(description="Oldest first")
    pending: list[str] = Field(
        description="Symbols whose dividends, splits or earnings were not read today: asked now"
    )
    known: dict[EventKind, CalendarKnown] = Field(
        description="Of the kinds that come from a calendar or a published schedule"
    )


def get_calendar_store(request: Request) -> CalendarStore:
    return cast("CalendarStore", request.app.state.calendar)


def get_calendar_refresher(request: Request) -> CalendarRefresher | None:
    return cast("CalendarRefresher | None", request.app.state.calendar_refresher)


@router.get("/calendar", response_model=CalendarResponse)
def get_calendar(
    store: Annotated[CalendarStore, Depends(get_calendar_store)],
    refresher: Annotated[CalendarRefresher | None, Depends(get_calendar_refresher)],
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    start: date,
    end: date,
    symbols: Annotated[
        str | None,
        Query(max_length=4000, description="Comma-separated; omitted: every watchlist's"),
    ] = None,
    kinds: Annotated[list[EventKind] | None, Query(description="Omitted: every kind")] = None,
) -> CalendarResponse:
    """Every event from ``start`` to ``end`` (inclusive): the exchanges' days off, the Bank of
    Israel's decisions and the United States' releases, and the symbols' dividends, splits and
    earnings. An exchange's days off are left out when ``symbols`` names none it trades."""
    if not FIRST <= start <= end <= LAST:
        raise InvalidWindowError(f"The window must lie in {FIRST}..{LAST}, its start first")
    if symbols is None:
        lists = list_watchlists(universe, watchlists).watchlists
        names = [s for w in lists for c in w.sections for s in c.symbols]
    else:
        names = [s.strip() for s in symbols.split(",") if s.strip()]
    infos = list({i.symbol: i for s in names if (i := universe.resolve(s)) is not None}.values())
    if refresher is not None and symbols is not None:  # a chart's symbol in no watchlist
        refresher.ask(infos)
    answer = read_calendar(store, refresher, infos, start, end, kinds or KINDS)
    if symbols is not None:  # an exchange's days off: only beside its symbols
        others = {"nyse", "tase"} - {calendar_for(i) for i in infos}
        answer.events = [e for e in answer.events if e.source not in others]
    return answer


def read_calendar(
    store: CalendarStore,
    refresher: CalendarRefresher | None,
    infos: Sequence[SymbolInfo],
    start: date,
    end: date,
    kinds: Iterable[EventKind] = KINDS,
) -> CalendarResponse:
    """The market's events and those of ``infos`` from ``start`` to ``end`` (inclusive)."""
    wanted = set(kinds)
    return CalendarResponse(
        events=[
            CalendarEventOut(
                date=e.day.isoformat(),
                kind=e.kind,
                symbol=e.symbol,
                title=e.title,
                source=e.source,
                amount=e.amount,
                pay_date=None if e.pay_date is None else e.pay_date.isoformat(),
                ratio=e.ratio,
                time=e.time,
                when=e.when,
                estimated=e.estimated,
                unofficial=e.source == "yahoo",
                read_on=None if e.read_on is None else e.read_on.isoformat(),
            )
            for e in store.events(start, end, [i.symbol for i in infos], wanted)
        ],
        known={
            k: CalendarKnown(start=first.isoformat(), end=last.isoformat())
            for k, (first, last) in store.known().items()
            if k in wanted
        },
        pending=[] if refresher is None else refresher.pending(infos),
    )


_WHEN = {"before_open": "Before the open", "after_close": "After the close"}


def _split(ratio: float) -> str:
    """A split's ratio as the calendar shows it: ``4-for-1``, a reverse one ``1-for-10``."""
    n = ratio if ratio >= 1 else 1 / ratio
    text = fmt(n, "count" if math.isclose(n, round(n)) else "ratio")
    return f"{text}-for-1" if ratio >= 1 else f"1-for-{text}"


def _note(e: CalendarEventOut, currency: str) -> str:
    """The details a calendar app shows under the title."""
    parts = [
        *([] if e.amount is None else [f"{fmt(e.amount, 'money', currency=currency)} a share"]),
        *([] if e.pay_date is None else [f"paid {e.pay_date}"]),
        *([] if e.ratio is None else [_split(e.ratio)]),
        *([] if e.when not in _WHEN else [_WHEN[e.when]]),
        *(["an estimate"] if e.estimated else []),
        f"source: {e.source}" + ("" if e.read_on is None else f", read {e.read_on}"),
    ]
    return ", ".join(parts)


@router.get(
    "/calendar.ics",
    response_class=Response,
    responses={200: {"content": {"text/calendar": {}}, "description": "An iCalendar file"}},
)
def get_calendar_ics(
    request: Request,
    store: Annotated[CalendarStore, Depends(get_calendar_store)],
    refresher: Annotated[CalendarRefresher | None, Depends(get_calendar_refresher)],
    universe: Annotated[Universe, Depends(get_universe)],
    watchlists: Annotated[DocumentStore, Depends(get_watchlists)],
    start: date,
    end: date,
    symbols: Annotated[
        str | None,
        Query(max_length=4000, description="Comma-separated; omitted: every watchlist's"),
    ] = None,
    kinds: Annotated[list[EventKind] | None, Query(description="Omitted: every kind")] = None,
) -> Response:
    """``GET /api/calendar``'s events as an iCalendar file to download (SA1): a symbol's event
    titled with its ticker, a market's as it is."""
    found = get_calendar(store, refresher, universe, watchlists, start, end, symbols, kinds)
    live = cast("LiveSettings", request.app.state.live)
    events: list[IcsEvent] = []
    for e in found.events:
        info = None if e.symbol is None else universe.resolve(e.symbol)
        title = e.title if info is None else f"{info.display} {e.title.lower()}"
        title = f"Tel Aviv: {title}" if e.source == "tase" else title
        currency = "" if info is None else info.currency
        events.append(IcsEvent(date.fromisoformat(e.date), e.kind, e.symbol, title, e.time,
                               _note(e, currency), e.source))  # fmt: skip
    return Response(
        to_ics(events, datetime.now(UTC), live.get().dates.ics_event_min),
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="chartlab-calendar.ics"'},
    )
