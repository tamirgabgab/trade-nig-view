"""``GET /api/news`` - a symbol's headlines by bar, newest first, and its unusual bars for the
chart's marks; ``GET /api/news/study`` - what the price did around its unusual news days, against
SPY (E9, ADR 0080). Counts only, never a sentiment; a research tool, not advice.

DT8 (ADR 0128) adds, without changing a count: each headline's tags by keyword and its trading day,
each day's move from yesterday's close (``app.data.day_move``, DT7's one implementation), the
newest headline the News tab showed (``POST /api/news/seen``), and the user's earnings date with
``POST /api/earnings/check`` (an earnings date inside a planned trade). Information, not advice."""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, Field

from app.analysis import news_study as ns
from app.api.agents import clock
from app.api.deps import (
    get_bar_service,
    get_earnings,
    get_live_feed,
    get_news_seen,
    get_news_service,
)
from app.data import day_move as dm
from app.data import earnings as er
from app.data.bar_service import BarService, LiveMinutes
from app.data.news import Headline, bar_of, ends
from app.data.news_service import NewsService
from app.data.news_tags import tags
from app.errors import ChartLabError, RevisionConflictError
from app.indicators import news as indicator
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, FloatArray, IntArray, Interval, ts_to_iso_dates
from app.models.settings import NEWS_BARS, NewsTag, SizingSettings
from app.storage.documents import DocumentStore

router = APIRouter(tags=["news"])

BENCHMARK = "SPY"
#: Seconds far past any headline: "until now".
_END = 2**62
#: Bars read for the marks and the headlines.
#: shortcut: the newest 100k bars (all daily history, ~5 years of 5m, ~1 year of 1m), so a 1m
#: chart scrolled further back has no marks there; read the chart's range if that matters.
HISTORY = 100_000


Service = Annotated[BarService, Depends(get_bar_service)]
News = Annotated[NewsService, Depends(get_news_service)]
Seen = Annotated[DocumentStore, Depends(get_news_seen)]
Earnings = Annotated[DocumentStore, Depends(get_earnings)]
Live = Annotated[LiveMinutes | None, Depends(get_live_feed)]
Now = Annotated[datetime, Depends(clock)]
Symbol = Annotated[str, Query(min_length=1, max_length=20)]
Origin = Annotated[
    int | None, Query(description="At this bar (UTC epoch seconds of its open; replay)")
]
Length = Annotated[int | None, Query(description="The usual's window (the indicator's length)")]
Factor = Annotated[float | None, Query(description="Unusual at this many times the usual")]
MinCount = Annotated[int | None, Query(description="Unusual from this many headlines")]


class NewsHeadlineOut(BaseModel):
    id: int
    time: int = Field(description="When it was written, UTC epoch seconds")
    headline: str
    source: str
    url: str
    tags: list[NewsTag] = Field(
        default_factory=list[NewsTag], description="Its tags by keyword (DT8)"
    )
    day: str | None = Field(
        default=None,
        description="The NYSE trading day it belongs to: the next session after a close (DT8)",
    )


class NewsMoveOut(BaseModel):
    day: str
    move: float | None = Field(description="% from yesterday's close, unadjusted")
    state: dm.MoveState = Field(
        description="closed: its own close; live: the fresh price; not_open; no_price"
    )
    age_s: float | None = Field(description="The live price's age in seconds")


class NewsBarOut(BaseModel):
    time: str | int | None = Field(
        description="The bar ('YYYY-MM-DD' daily and longer, UTC seconds intraday); null for the "
        "headlines after the last bar's close"
    )
    count: int | None = Field(description="Null where its headlines were not all downloaded")
    ratio: float | None = Field(description="Its count over the usual (null while unknown)")
    unusual: bool
    headlines: list[NewsHeadlineOut] = Field(description="The newest first")


class NewsMark(BaseModel):
    time: str | int
    count: int


class NewsResponse(BaseModel):
    symbol: str
    interval: Interval
    offered: bool = Field(description="A US stock or ETF, and a provider of its news (Alpaca)")
    since: date | None = Field(description="The first day downloaded; null while none is")
    bars: list[NewsBarOut] = Field(
        description="The newest bars with headlines (or the bar asked), newest first; first of "
        "all the headlines since the last bar's close, out of replay"
    )
    unusual: list[NewsMark] = Field(description="Every unusual bar, for the chart's marks")
    moves: list[NewsMoveOut] = Field(
        default_factory=list[NewsMoveOut], description="The move of each headline's day (DT8)"
    )
    seen: int | None = Field(
        default=None, description="The newest headline the News tab showed (UTC s; DT8)"
    )


class NewsBand(BaseModel):
    mean: list[float | None]
    lo: list[float | None] = Field(description="95% interval (null under two events)")
    hi: list[float | None]


class NewsStudyResponse(BaseModel):
    symbol: str
    benchmark: str | None = Field(description="SPY, whose return is taken away; null for SPY")
    offsets: list[int] = Field(description="Days from the unusual day, -5 to 10")
    unusual_days: int = Field(description="Every unusual day of the history")
    events: list[str] = Field(description="The days counted (an event's window known and apart)")
    signed: NewsBand = Field(description="The mean excess log return: the direction")
    absolute: NewsBand = Field(description="The mean absolute excess log return: the size")
    other_signed: float | None = Field(description="The other days' mean excess return")
    other_absolute: float | None = Field(description="The other days' mean absolute one")


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


def _times(frame: BarFrame, interval: Interval) -> list[str | int]:
    t = frame.time
    return [int(x) for x in t] if interval.is_intraday else [*ts_to_iso_dates(t)]


def _on(spy: BarFrame, times: IntArray) -> FloatArray:
    """SPY's close on each of ``times`` (NaN on a day it has none)."""
    at = np.searchsorted(spy.time, times)
    ok = np.flatnonzero(at < len(spy))
    out = np.full(len(times), np.nan)
    out[ok] = np.where(spy.time[at[ok]] == times[ok], spy.close[at[ok]], np.nan)
    return out


def _rule(
    length: int | None, factor: float | None, min_count: int | None
) -> tuple[int, float, int]:
    raw = {"length": length, "factor": factor, "min_count": min_count}
    p = resolve_params(indicator.SPEC, {k: v for k, v in raw.items() if v is not None})
    return int(p["length"]), float(p["factor"]), int(p["min_count"])


def _before(origin: int | None) -> int | None:
    """The bars up to ``origin`` (the replay cursor's open), as ``get_bars`` pages them."""
    return None if origin is None else origin + 1


def _looked(seen: DocumentStore, symbol: str) -> tuple[int, int] | None:
    """(revision, the newest headline shown) of ``symbol``, if the News tab ever showed it."""
    found = seen.get(symbol)
    if found is None:
        return None
    time = found[1].get("time")
    return found[0], time if isinstance(time, int) else 0


def _day(time_s: int) -> str | None:
    k = dm.session_of(time_s)
    return None if k is None else str(np.datetime64(int(dm.nyse_hours()[0][k]), "D"))


def _headlines(found: list[Headline]) -> list[NewsHeadlineOut]:
    return [
        NewsHeadlineOut(
            id=h.id,
            time=h.time,
            headline=h.headline,
            source=h.source,
            url=h.url,
            tags=tags(h.headline),
            day=_day(h.time),
        )
        for h in reversed(found)
    ]


def _moves(
    service: BarService,
    live: LiveMinutes | None,
    symbol: str,
    bars: list[NewsBarOut],
    now: float,
    replay: tuple[Interval, int] | None,
) -> list[NewsMoveOut]:
    """The move of each day the listed headlines belong to (``day_move``). In a replay ``now``
    is the cursor's close and the open day's price is the close of the last regular bar up to
    the cursor (``replay``: the interval and the cursor's open)."""
    sessions = {k for b in bars for h in b.headlines if (k := dm.session_of(h.time)) is not None}
    if not sessions:
        return []
    # The daily bars from the session before the oldest day to today (one a session, with room).
    today = dm.session_of(int(max(now, datetime.now(UTC).timestamp())))
    limit = (len(dm.nyse_hours()[2]) if today is None else today) - min(sessions) + 3
    try:
        daily = dm.unadjusted_daily(service, symbol, limit=limit)
    except ChartLabError:
        return []
    price: tuple[float, float] | None = None
    if replay is None:
        fresh = dm.fresh_price(
            service, live, service.resolve(symbol), now, SizingSettings().quote_max_age_min
        )
        if fresh.price is not None and fresh.age_s is not None:
            price = fresh.price, fresh.age_s
    else:
        last = service.get_bars(
            symbol, replay[0], adjusted=False, limit=1, before=_before(replay[1])
        ).frame
        if len(last):
            price = float(last.close[-1]), now - float(last.time[-1])
    out: list[NewsMoveOut] = []
    for k in sorted(sessions, reverse=True):
        m = dm.day_move(daily, k, now, price)
        out.append(NewsMoveOut(day=m.day, move=m.move, state=m.state, age_s=m.age_s))
    return out


@router.get("/news", response_model=NewsResponse)
def get_news(
    service: Service,
    news: News,
    seen: Seen,
    live: Live,
    now_: Now,
    symbol: Symbol,
    interval: Interval = Interval.D1,
    origin: Origin = None,
    at: Annotated[
        int | None, Query(description="Only this bar (UTC epoch seconds of its open)")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=500, description="Bars with headlines")] = NEWS_BARS,
    length: Length = None,
    factor: Factor = None,
    min_count: MinCount = None,
    extended: Annotated[
        bool, Query(description="On the extended-hours bars (US stocks and ETFs, 1m to 30m)")
    ] = False,
) -> NewsResponse:
    """The headlines of the chart's bars up to the last (``origin`` in replay)."""
    rule = _rule(length, factor, min_count)
    result = service.get_bars(
        symbol, interval, limit=HISTORY, before=_before(origin), extended=extended
    )
    frame, info = result.frame, result.symbol
    looked = _looked(seen, info.symbol)
    out = NewsResponse(
        symbol=info.symbol,
        interval=interval,
        offered=news.offered(info),
        since=news.since(info.symbol),
        bars=[],
        unusual=[],
        seen=None if looked is None else looked[1],
    )
    if frame.news is None or len(frame) < 2:  # noqa: PLR2004 - the first bar has no count
        return out
    n, times, close = frame.news, _times(frame, interval), ends(frame, interval)
    hit = indicator.unusual(n, *rule)
    out.unusual = [NewsMark(time=times[i], count=int(n[i])) for i in np.flatnonzero(hit)]
    if origin is None and at is None:
        later = news.headlines(info.symbol, int(close[-1]) + 1, _END)
        if later:
            out.bars.append(
                NewsBarOut(
                    time=None,
                    count=len(later),
                    ratio=None,
                    unusual=False,
                    headlines=_headlines(later),
                )
            )
    with np.errstate(invalid="ignore"):
        picked = np.flatnonzero(frame.time == at) if at is not None else np.flatnonzero(n >= 1)
    picked = picked[picked >= 1][::-1][:limit]
    if not len(picked):
        return out
    found = news.headlines(info.symbol, int(close[picked[-1] - 1]) + 1, int(close[picked[0]]))
    where = bar_of(close, np.asarray([h.time for h in found], dtype=np.int64)).tolist()
    ratio: FloatArray = indicator.ratio(n, rule[0])
    for i in map(int, picked):
        mine = [h for h, b in zip(found, where, strict=True) if b == i]
        out.bars.append(
            NewsBarOut(
                time=times[i],
                count=int(n[i]) if math.isfinite(n[i]) else None,
                ratio=_num(float(ratio[i])),
                unusual=bool(hit[i]),
                headlines=_headlines(mine),
            )
        )
    replay = None if origin is None else (interval, origin)
    at_cursor = now_.timestamp() if origin is None else float(close[-1])
    out.moves = _moves(service, live, info.symbol, out.bars, at_cursor, replay)
    return out


@router.get("/news/study", response_model=NewsStudyResponse)
def get_news_study(
    service: Service,
    symbol: Symbol,
    origin: Origin = None,
    length: Length = None,
    factor: Factor = None,
    min_count: MinCount = None,
) -> NewsStudyResponse:
    """The excess daily returns around the unusual news days up to the last day (``origin``)."""
    rule = _rule(length, factor, min_count)
    result = service.get_bars(symbol, Interval.D1, limit=1_000_000_000, before=_before(origin))
    frame, info = result.frame, result.symbol
    bench: FloatArray | None = None
    if info.symbol != BENCHMARK:
        spy = service.get_bars(BENCHMARK, Interval.D1, limit=1_000_000_000).frame
        bench = _on(spy, frame.time)
    counts = frame.news if frame.news is not None else np.full(len(frame), np.nan)
    hit = indicator.unusual(counts, *rule)
    s = ns.study(ns.excess(frame.close, bench), hit)
    days = ts_to_iso_dates(frame.time[s.events])

    def band(b: ns.Band) -> NewsBand:
        return NewsBand(
            mean=[_num(float(x)) for x in b.mean],
            lo=[_num(float(x)) for x in b.lo],
            hi=[_num(float(x)) for x in b.hi],
        )

    return NewsStudyResponse(
        symbol=info.symbol,
        benchmark=None if bench is None else BENCHMARK,
        offsets=list(ns.OFFSETS),
        unusual_days=int(hit.sum()),
        events=days,
        signed=band(s.signed),
        absolute=band(s.absolute),
        other_signed=_num(s.other_signed),
        other_absolute=_num(s.other_absolute),
    )


class NewsSeenIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    time: int = Field(ge=0, description="The newest headline shown (UTC s)")


class NewsSeenOut(BaseModel):
    symbol: str
    time: int = Field(description="The newest headline shown so far (UTC s)")


@router.post("/news/seen", response_model=NewsSeenOut)
def post_news_seen(body: NewsSeenIn, service: Service, seen: Seen) -> NewsSeenOut:
    """Record that the News tab showed ``symbol``'s headlines up to ``time``: a later look keeps
    the newest (New since you looked, DT8)."""
    symbol = service.resolve(body.symbol).symbol
    try:
        return _keep_newest(seen, symbol, body.time)
    except RevisionConflictError:  # raced another post: read the newer one and try once more
        return _keep_newest(seen, symbol, body.time)


def _keep_newest(seen: DocumentStore, symbol: str, time: int) -> NewsSeenOut:
    found = _looked(seen, symbol)
    newest = time if found is None else max(time, found[1])
    seen.put(symbol, 0 if found is None else found[0], {"time": newest})
    return NewsSeenOut(symbol=symbol, time=newest)


class EarningsOut(BaseModel):
    symbol: str
    report: er.EarningsDate | None = Field(description="Null: no date entered")


class EarningsCheckIn(er.TradeSpan):
    symbol: str = Field(min_length=1, max_length=20)


class EarningsCheckOut(er.Exposure):
    end: int | None = Field(description="When the trade ends (UTC s); null: not modelled")
    report: er.EarningsDate | None


EarningsSymbol = Annotated[str, Path(min_length=1, max_length=20)]


@router.get("/earnings/{symbol}", response_model=EarningsOut)
def get_earnings_date(symbol: EarningsSymbol, service: Service, store: Earnings) -> EarningsOut:
    """The user's date of ``symbol``'s next report (DT8)."""
    info = service.resolve(symbol)
    return EarningsOut(symbol=info.symbol, report=er.stored(store, info.symbol))


@router.put("/earnings/{symbol}", response_model=EarningsOut)
def put_earnings_date(
    symbol: EarningsSymbol, body: er.EarningsDate, service: Service, store: Earnings
) -> EarningsOut:
    """Enter (or replace) the date of ``symbol``'s next report."""
    info = service.resolve(symbol)
    found = store.get(info.symbol)
    store.put(info.symbol, 0 if found is None else found[0], body.model_dump())
    return EarningsOut(symbol=info.symbol, report=body)


@router.delete("/earnings/{symbol}", status_code=HTTPStatus.NO_CONTENT)
def delete_earnings_date(symbol: EarningsSymbol, service: Service, store: Earnings) -> None:
    """Forget ``symbol``'s date (none is "unknown" again)."""
    info = service.resolve(symbol)
    found = store.get(info.symbol)
    if found is not None:
        store.delete(info.symbol, found[0])


@router.post("/earnings/check", response_model=EarningsCheckOut)
def post_earnings_check(
    body: EarningsCheckIn, service: Service, store: Earnings
) -> EarningsCheckOut:
    """Whether the planned trade holds the symbol's next report (``app.data.earnings``)."""
    info = service.resolve(body.symbol)
    end = er.trade_end(info, body.interval, body.entry_time, body.bars, body.flat_by)
    report = er.stored(store, info.symbol)
    found = er.exposure(info, report, body.entry_time, end)
    return EarningsCheckOut(status=found.status, text=found.text, end=end, report=report)
