"""``GET /api/calendar`` (LP1, ADR 0150): the dated events of a window
(``app.data.calendar_events``), answered from what is held. A symbol whose sources were not read
today is ``pending`` and asked of the background refresh, so the page asks again later.
Information, not advice."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from app.api.deps import get_universe, get_watchlists
from app.api.watchlists import list_watchlists
from app.data.calendar_events import KINDS, CalendarRefresher, CalendarStore, EventKind, EventSource
from app.data.earnings import When
from app.data.trading_calendar import calendar_for
from app.data.universe import Universe
from app.errors import ChartLabError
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
        default=None, description="'HH:MM' local: an early close's, a BoI decision's publication"
    )
    when: When | None = Field(default=None, description="An earnings report's time of day")
    estimated: bool = Field(default=False, description="Yahoo calls the date an estimate")
    unofficial: bool = Field(description="Yahoo's: unofficial, may move")


class CalendarResponse(BaseModel):
    events: list[CalendarEventOut] = Field(description="Oldest first")
    pending: list[str] = Field(
        description="Symbols whose dividends, splits or earnings were not read today: asked now"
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
    """Every event from ``start`` to ``end`` (inclusive): the market's days off and the Bank of
    Israel's decisions, and the symbols' dividends, splits and earnings. The NYSE's days off are
    left out when ``symbols`` names none it trades (a TASE stock's or a coin's chart)."""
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
    wanted = set(kinds or KINDS)
    if symbols is not None and not any(calendar_for(i) == "nyse" for i in infos):
        wanted -= {"holiday", "early_close"}  # the NYSE's days off: only beside its symbols
    found = store.events(start, end, [i.symbol for i in infos], wanted)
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
            )
            for e in found
        ],
        pending=[] if refresher is None else refresher.pending(infos),
    )
