"""``/api/markets``: the market overview (G5, ADR 0084), one page of what is already served.

``/markets/overview`` reads the daily bars from the cache and never downloads (E1), as
``/sectors`` does, through the same reader: the index tiles (each US index with its ETF, which
the page prices live), every sector's stocks with the day's change and their total returns over
the periods of ``/sectors/returns`` (by the same function), the volume of their last bar against
the sessions before it, each market's breadth (by ``/sectors/breadth``'s function) and the
headlines of the US stocks' last session (by the News indicator's rule, E9).

``/markets/macro`` is apart: the Bank of Israel's series may be refreshed from the network
(``MacroService``), and one slow answer must not hold the rest of the page.

A market is the currency of a group's benchmark: the sectors' ETFs trade in dollars (US), the
Tel Aviv index in shekels. The page ranks each market's day on its own, with the live prices of
the US stocks: their sessions keep other hours, so a part day of one is never set against a full
day of the other.
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis.sectors import PERIODS, Period, months_back
from app.api.deps import (
    get_backfill,
    get_bar_service,
    get_macro_service,
    get_news_service,
    get_universe,
)
from app.api.macro import MacroPoint
from app.api.sectors import TAIL, TREND_WINDOW, Daily, breadth_of, groups, return_row
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.news_service import NewsService
from app.data.universe import Universe
from app.errors import ChartLabError
from app.indicators import news as news_indicator
from app.indicators.registry import resolve_params
from app.macro.derived import decisions, monthly_change, real_rate, yearly_change
from app.macro.series import SERIES, MacroSeries
from app.macro.service import MacroService
from app.models.bars import (
    SECONDS_PER_DAY,
    BarFrame,
    FloatArray,
    Interval,
    ts_to_date,
    ts_to_iso_dates,
)
from app.models.symbols import SymbolInfo

router = APIRouter(tags=["markets"])

TILES: tuple[tuple[str, str | None], ...] = (
    ("BTC-USD", None),  # the coins first, priced live themselves (E5)
    ("ETH-USD", None),
    ("SOL-USD", None),
    ("^GSPC", "SPY"),
    ("^NDX", "QQQ"),
    ("^DJI", "DIA"),
    ("^VIX", None),
    ("TA35.TA", None),
    ("^TA125.TA", None),
)
"""The tiles: the coins, then the indexes, each with the ETF that tracks it (priced live) where
there is one; a symbol not in the universe is left out."""
MARKET_NAMES = {"USD": "US", "ILS": "Tel Aviv"}
VOLUME_WINDOW = 20
"""The sessions before the last bar its volume is set against."""
SPARK = 20
NEWS_TOP = 5


class MarketQuote(BaseModel):
    symbol: str
    display: str
    name: str
    time: date | None = Field(description="Its last daily bar")
    last: float | None = Field(description="The last bar's close")
    previous: float | None = Field(description="The close of the bar before it")
    change: float | None = Field(description="last / previous - 1, as a fraction")


class IndexTile(MarketQuote):
    spark: list[float] = Field(description=f"The last {SPARK} daily closes, oldest first")
    proxy: MarketQuote | None = Field(description="The ETF that tracks it (priced live)")


class Returns(MarketQuote):
    returns: dict[Period, float | None] = Field(
        description="As /sectors/returns gives them (a fraction; null before its history)"
    )


class StockRow(Returns):
    sector: str
    volume_ratio: float | None = Field(
        description=f"The last bar's volume over the mean of the {VOLUME_WINDOW} bars before "
        "it; a bar still forming counts its volume so far"
    )
    spark: list[float] = Field(description=f"The last {SPARK} daily closes, oldest first")


class MarketGroup(BaseModel):
    name: str
    market: str = Field(description="'US' or 'Tel Aviv': its benchmark's currency")
    benchmark: Returns | None
    members: list[StockRow]


class MarketBreadth(BaseModel):
    name: str
    day: date | None = Field(
        description="Its newest session: the last day at least half its stocks traded "
        "(/sectors/breadth's calendar), what the shares are of"
    )
    above50: float | None = Field(description="Percent above their 50-day average (/breadth)")
    above200: float | None


class NewsRow(BaseModel):
    symbol: str
    display: str
    count: int
    ratio: float | None = Field(description="The count over its usual (the News indicator)")
    unusual: bool


class NewsSummary(BaseModel):
    offered: bool = Field(description="Headlines can be downloaded (a news provider is on)")
    day: date | None = Field(description="The US stocks' newest session")
    covered: int = Field(description="Stocks whose headlines are downloaded for that day")
    headlines: int = Field(description="Their headlines of that session, all together")
    top: list[NewsRow] = Field(
        description=f"Up to {NEWS_TOP} of them, the unusual first, then by the ratio"
    )


class MarketsOverview(BaseModel):
    periods: list[Period]
    indexes: list[IndexTile]
    groups: list[MarketGroup]
    markets: list[MarketBreadth]
    news: NewsSummary
    missing: list[str] = Field(description="Symbols with no daily bars cached yet")
    failed: list[str] = Field(description="Symbols with no daily bars and none coming")


def _float(x: float) -> float | None:
    return float(x) if math.isfinite(x) else None


def _quote(info: SymbolInfo, frame: BarFrame | None) -> MarketQuote:
    """The last close against the one before (the watchlist's quote, as a fraction)."""
    if frame is None:
        return MarketQuote(
            symbol=info.symbol,
            display=info.display,
            name=info.name,
            time=None,
            last=None,
            previous=None,
            change=None,
        )
    last = float(frame.close[-1])
    previous = float(frame.close[-2]) if len(frame) > 1 else math.nan
    return MarketQuote(
        symbol=info.symbol,
        display=info.display,
        name=info.name,
        time=ts_to_date(int(frame.time[-1])),
        last=last,
        previous=_float(previous),
        change=_float(last / previous - 1.0) if previous > 0 else None,
    )


def volume_ratio(volume: FloatArray, window: int = VOLUME_WINDOW) -> float | None:
    r""":math:`V_T / \frac{1}{w}\sum_{k=1}^{w} V_{T-k}`: the last bar's volume over the mean of the
    ``window`` bars before it; None with fewer bars or no volume before."""
    if len(volume) <= window:
        return None
    before = float(np.mean(volume[-window - 1 : -1]))
    return _float(float(volume[-1]) / before) if before > 0 else None


def _returns(info: SymbolInfo, frame: BarFrame | None) -> Returns:
    row = return_row(info, frame, "total", None, "total", TREND_WINDOW)
    return Returns(**_quote(info, frame).model_dump(), returns=row.returns)


@router.get("/markets/overview", response_model=MarketsOverview)
def get_overview(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    news: Annotated[NewsService, Depends(get_news_service)],
) -> MarketsOverview:
    """The market overview, read from the cache. The members are today's leaders of their
    sectors: over past years they look better than their sectors were (survivorship)."""
    daily = Daily(service, queue, TAIL)
    indexes: list[IndexTile] = []
    for symbol, etf in TILES:
        info = universe.resolve(symbol)
        if info is None:
            continue
        frame = daily.get(info)
        proxy = None if etf is None else universe.resolve(etf)
        indexes.append(
            IndexTile(
                **_quote(info, frame).model_dump(),
                spark=[] if frame is None else [float(c) for c in frame.close[-SPARK:]],
                proxy=None if proxy is None else _quote(proxy, daily.get(proxy)),
            )
        )

    out: list[MarketGroup] = []
    frames: dict[str, list[tuple[StockRow, BarFrame, SymbolInfo]]] = {}
    us: list[SymbolInfo] = []
    for group in groups(universe):
        bench = group.benchmark
        currency = "" if bench is None else bench.currency
        market = MARKET_NAMES.get(currency, currency)
        rows: list[StockRow] = []
        for info in group.members:
            if info.type != "stock":
                continue
            frame = daily.get(info)
            row = StockRow(
                **_returns(info, frame).model_dump(),
                sector=group.name,
                volume_ratio=None if frame is None else volume_ratio(frame.volume),
                spark=[] if frame is None else [float(c) for c in frame.close[-SPARK:]],
            )
            rows.append(row)
            if market == MARKET_NAMES["USD"]:
                us.append(info)
            if frame is not None:
                frames.setdefault(market, []).append((row, frame, info))
        out.append(
            MarketGroup(
                name=group.name,
                market=market,
                benchmark=None if bench is None else _returns(bench, daily.get(bench)),
                members=rows,
            )
        )

    markets: list[MarketBreadth] = []
    us_day: date | None = None
    for name, held in frames.items():
        wide = breadth_of([f for _, f, _ in held], 1, [], [])
        day = date.fromisoformat(wide.time[-1]) if wide.time else None
        markets.append(
            MarketBreadth(
                name=name,
                day=day,
                above50=wide.above50[-1] if wide.above50 else None,
                above200=wide.above200[-1] if wide.above200 else None,
            )
        )
        if name == MARKET_NAMES["USD"]:
            us_day = day

    return MarketsOverview(
        periods=list(PERIODS),
        indexes=indexes,
        groups=out,
        markets=markets,
        news=_news(news, us, frames.get(MARKET_NAMES["USD"], []), us_day),
        missing=daily.missing,
        failed=daily.failed,
    )


def _news(
    news: NewsService,
    us: list[SymbolInfo],
    held: list[tuple[StockRow, BarFrame, SymbolInfo]],
    day: date | None,
) -> NewsSummary:
    """The headlines of the US stocks' newest session (``day``), by the News indicator's default
    rule; ``us`` are all the US stocks, ``held`` those with daily bars."""
    params = resolve_params(news_indicator.SPEC, {})
    length, factor, least = int(params["length"]), float(params["factor"]), int(params["min_count"])
    rows: list[NewsRow] = []
    for row, frame, info in held:
        if row.time != day:  # behind the session: its last bar's headlines are of another day
            continue
        # Cached headlines, offline too; the rule reads the last bar and the `length` before it.
        n = news.attach(info, Interval.D1, frame.take(slice(-(length + 2), None))).news
        if n is None or not math.isfinite(n[-1]):  # not downloaded that far: unknown, not 0
            continue
        rows.append(
            NewsRow(
                symbol=info.symbol,
                display=info.display,
                count=int(n[-1]),
                ratio=_float(float(news_indicator.ratio(n, length)[-1])),
                unusual=bool(news_indicator.unusual(n, length, factor, least)[-1]),
            )
        )
    ranked = sorted(
        (r for r in rows if r.count > 0),
        key=lambda r: (r.unusual, r.ratio or 0.0, r.count),
        reverse=True,
    )
    return NewsSummary(
        offered=any(news.offered(info) for info in us),
        day=day,
        covered=len(rows),
        headlines=sum(r.count for r in rows),
        top=ranked[:NEWS_TOP],
    )


# ---------------------------------------------------------------- macro

MACRO = ("boi_rate", "inflation", "usd_ils_boi")
INFLATION = "inflation"
DECIDED = "boi_rate"
"""A rate set by decisions: its daily series repeats the rate, so its date is the decision's and
the value before is the rate before it."""


class MacroValue(BaseModel):
    id: str
    name: str
    unit: str
    time: date | None = Field(
        description="Its last value's date (a monthly one is the 1st; the rate's, its decision's)"
    )
    value: float | None
    previous_time: date | None
    previous: float | None = Field(description="The value before it")
    stale: bool = Field(description="A refresh failed: the cached copy is served")
    error: str | None = Field(description="Why there is no value (the others still come)")


def _macro(service: MacroService, wanted: str) -> MacroValue:
    source = "cpi" if wanted == INFLATION else wanted
    spec = SERIES[source]
    name, unit = (
        ("Inflation over 12 months (CPI, CBS)", "%")
        if wanted == INFLATION
        else (spec.name, spec.unit)
    )
    empty = MacroValue(
        id=wanted,
        name=name,
        unit=unit,
        time=None,
        value=None,
        previous_time=None,
        previous=None,
        stale=False,
        error=None,
    )
    try:
        cached = service.get(source)
    except ChartLabError as exc:
        return empty.model_copy(update={"error": exc.detail})
    data = cached.data
    if wanted == INFLATION:
        data = yearly_change(data)
    elif wanted == DECIDED:
        data = decisions(data)
    if not len(data):
        return empty.model_copy(update={"error": "No values yet", "stale": cached.stale})
    days = [ts_to_date(int(d) * SECONDS_PER_DAY) for d in data.days[-2:]]
    values = [float(v) for v in data.values[-2:]]
    return empty.model_copy(
        update={
            "time": days[-1],
            "value": values[-1],
            "previous_time": days[0] if len(days) > 1 else None,
            "previous": values[0] if len(values) > 1 else None,
            "stale": cached.stale,
        }
    )


@router.get("/markets/macro", response_model=list[MacroValue])
def get_macro(service: Annotated[MacroService, Depends(get_macro_service)]) -> list[MacroValue]:
    """The Bank of Israel rate, the yearly inflation and the official dollar rate, each with the
    value before it; one series that cannot be had leaves the others."""
    return [_macro(service, wanted) for wanted in MACRO]


# ---------------------------------------------------------------- macro history (M2)

#: The first day of the history: the years before hold Israel's hyperinflation.
HISTORY_FROM = date(1994, 1, 1)


#: Each series of the history: its name, unit, shape and the note under its chart.
HISTORY_SERIES: dict[str, tuple[str, str, Literal["steps", "monthly", "daily"], str]] = {
    "boi_rate": ("Bank of Israel rate", "%", "steps", "In effect from each decision"),
    "real_rate": (
        "Real rate",
        "%",
        "steps",
        "The Bank of Israel rate deflated by the inflation over 12 months of the last CPI "
        "published by that day, (1 + i) / (1 + inflation) - 1 (a month's CPI is known from the "
        "16th of the next one)",
    ),
    "inflation": (
        "Inflation over 12 months",
        "%",
        "monthly",
        "The CBS's CPI, dated by its month; published about the 15th of the next month",
    ),
    "cpi_monthly": (
        "Monthly CPI change",
        "%",
        "monthly",
        "The CBS's CPI, dated by its month; published about the 15th of the next month",
    ),
    "usd_ils_boi": ("USD/ILS official rate", "ILS per USD", "daily", "Bank of Israel"),
    "mortgage_fixed_cpi": (
        "New mortgages: fixed, CPI-linked",
        "%",
        "monthly",
        "Average rate of the month's new loans (from 2011-07)",
    ),
    "mortgage_fixed_unlinked": (
        "New mortgages: fixed, not linked",
        "%",
        "monthly",
        "Average rate of the month's new loans (from 2011-07)",
    ),
}


class MacroHistory(BaseModel):
    id: str
    name: str
    unit: str
    shape: Literal["steps", "monthly", "daily"] = Field(
        description="'steps' (holds until the next point), 'monthly' (a value of its month, "
        "dated the 1st) or 'daily'"
    )
    note: str
    stale: bool
    error: str | None = Field(description="Why there are no points (the others still come)")
    points: list[MacroPoint]


def _since(series: MacroSeries, first: int, *, steps: bool) -> MacroSeries:
    """The points from day ``first``; a step series also keeps the one in effect on it, moved
    to it."""
    keep = series.days >= first
    if steps:
        before = int(np.searchsorted(series.days, first, side="right")) - 1
        if before >= 0 and not keep[before]:
            days = np.concatenate(([first], series.days[keep]))
            values = np.concatenate(([series.values[before]], series.values[keep]))
            return MacroSeries(days, values)
    return MacroSeries(series.days[keep], series.values[keep])


def _history(service: MacroService, id_: str, first: int) -> MacroHistory:
    """One series of the history from day ``first``; its own error leaves the others."""
    name, unit, shape, note = HISTORY_SERIES[id_]
    out = MacroHistory(
        id=id_, name=name, unit=unit, shape=shape, note=note, stale=False, error=None, points=[]
    )
    try:
        if id_ == "boi_rate":
            cached = [service.get("boi_rate")]
            data = decisions(cached[0].data)
        elif id_ == "real_rate":
            cached = [service.get("boi_rate"), service.get("cpi")]
            data = real_rate(cached[0].data, cached[1].data)
        elif id_ in ("inflation", "cpi_monthly"):
            cached = [service.get("cpi")]
            data = (yearly_change if id_ == "inflation" else monthly_change)(cached[0].data)
        else:
            cached = [service.get(id_)]
            data = cached[0].data
    except ChartLabError as exc:
        return out.model_copy(update={"error": exc.detail})
    data = _since(data, first, steps=shape == "steps")
    return out.model_copy(
        update={
            "stale": any(c.stale for c in cached),
            "error": None if len(data) else "No values in this range",
            "points": [
                MacroPoint(date=d, value=round(float(v), 6))
                for d, v in zip(
                    ts_to_iso_dates(data.days * SECONDS_PER_DAY), data.values, strict=True
                )
            ],
        }
    )


@router.get("/markets/macro/history", response_model=list[MacroHistory])
def get_macro_history(
    service: Annotated[MacroService, Depends(get_macro_service)],
    years: Annotated[int | None, Query(ge=1, le=40, description="None: from 1994")] = None,
) -> list[MacroHistory]:
    """Israel's rates and inflation over a range, ending today: the Bank of Israel rate, the
    real rate, inflation over 12 months, the monthly CPI change, USD/ILS and the new mortgages'
    rates. Each series comes on its own."""
    today = datetime.now(UTC).date()
    start = HISTORY_FROM if years is None else max(HISTORY_FROM, months_back(today, 12 * years))
    first = (start - date(1970, 1, 1)).days
    return [_history(service, id_, first) for id_ in HISTORY_SERIES]
