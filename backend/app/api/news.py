"""``GET /api/news`` - a symbol's headlines by bar, newest first, and its unusual bars for the
chart's marks; ``GET /api/news/study`` - what the price did around its unusual news days, against
SPY (E9, ADR 0080). Counts only, never a sentiment; a research tool, not advice."""

from __future__ import annotations

import math
from datetime import date
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis import news_study as ns
from app.api.deps import get_bar_service, get_news_service
from app.data.bar_service import BarService
from app.data.news import Headline, bar_of, ends
from app.data.news_service import NewsService
from app.indicators import news as indicator
from app.indicators.registry import resolve_params
from app.models.bars import BarFrame, FloatArray, IntArray, Interval, ts_to_iso_dates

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


class NewsBand(BaseModel):
    mean: list[float | None]
    lo: list[float | None] = Field(description="95 % interval (null under two events)")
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


def _headlines(found: list[Headline]) -> list[NewsHeadlineOut]:
    return [
        NewsHeadlineOut(id=h.id, time=h.time, headline=h.headline, source=h.source, url=h.url)
        for h in reversed(found)
    ]


@router.get("/news", response_model=NewsResponse)
def get_news(
    service: Service,
    news: News,
    symbol: Symbol,
    interval: Interval = Interval.D1,
    origin: Origin = None,
    at: Annotated[
        int | None, Query(description="Only this bar (UTC epoch seconds of its open)")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=500, description="Bars with headlines")] = 30,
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
    out = NewsResponse(
        symbol=info.symbol,
        interval=interval,
        offered=news.offered(info),
        since=news.since(info.symbol),
        bars=[],
        unusual=[],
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
