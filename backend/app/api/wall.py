"""``GET /api/wall`` (WV4): the daily history of many symbols over one range, small enough to draw
each on a card of the wall of charts, read from the cache and never downloaded (E1).

Let :math:`P_i` be a symbol's dividend-adjusted closes on session days :math:`d_i`, scaled so the
last one is the last price itself (:math:`P_e = \\mathrm{close}_e`). The range of :math:`m` months
starts at the last bar on or before the anchor, as a period of ``/sectors/returns`` does:

.. math:: b = \\max\\{i : d_i \\le \\mathrm{months\\_back}(d_e, m)\\}, \\qquad
    \\mathrm{change} = \\frac{P_e}{P_b} - 1

so the wall, Markets and Sectors say one number for one period. A history that starts inside the
range is drawn whole and has no change (``since`` says from when), nor has one whose price is not
positive (a pair's spread).
"""

from __future__ import annotations

import math
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis.sectors import months_back
from app.api.deps import get_backfill, get_bar_service, get_universe
from app.api.quotes import MAX_SYMBOLS
from app.api.sectors import Daily
from app.data.adjust import dividend_adjust
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.models.bars import BarFrame, date_to_ts, ts_to_date

router = APIRouter(tags=["wall"])

WallRange = Literal["1M", "3M", "6M", "1Y", "5Y"]
MONTHS: dict[WallRange, int] = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "5Y": 60}
#: The ranges short enough for candles on a card; the others are a line of closes.
CANDLES: frozenset[WallRange] = frozenset({"1M", "3M"})
#: The most closes of a line: a card is a few hundred px wide. A longer one keeps every k-th.
MAX_POINTS = 260
#: Bars read of each symbol: five years of a market that never closes, and the bar before them.
TAIL = 5 * 366 + 10

#: Open, high, low, close.
Candle = tuple[float, float, float, float]


class WallChart(BaseModel):
    """One symbol over the range, its prices in terms of the last one (dividends reinvested)."""

    symbol: str
    base: float | None = Field(default=None, description="The close the change is counted from")
    change: float | None = Field(
        default=None,
        description="As a fraction; null when its history does not reach the range's start, or a "
        "price is not positive",
    )
    since: str | None = Field(
        default=None, description="Its first day, when that is inside the range"
    )
    low: float | None = Field(default=None, description="The lowest price of the drawing")
    high: float | None = Field(default=None, description="The highest price of the drawing")
    closes: list[float] = Field(default=[], description="From 6M up, oldest first")
    candles: list[Candle] = Field(
        default=[], description="At 1M and 3M, oldest first: open, high, low, close"
    )
    pending: bool = Field(default=False, description="Its bars are downloading: ask again soon")
    error: str | None = None


def wall_chart(symbol: str, daily: BarFrame, range_: WallRange, points: bool) -> WallChart:
    """The module's formulas on ``daily`` (not empty); without ``points``, the numbers alone."""
    start = date_to_ts(months_back(ts_to_date(int(daily.time[-1])), MONTHS[range_]))
    before = int(np.searchsorted(daily.time, start, side="right")) - 1
    shown = daily.take(slice(max(before, 0), None))
    # Both: a spread's adjusted close may be below zero where its close is not.
    positive = bool((np.minimum(shown.close, shown.adj_close) > 0).all())
    scale = float(shown.close[-1] / shown.adj_close[-1]) if positive else 1.0
    frame = dividend_adjust(shown) if positive else shown
    o, h, low, c = (scale * v for v in (frame.open, frame.high, frame.low, frame.close))
    chart = WallChart(
        symbol=symbol,
        base=float(c[0]),
        change=float(c[-1] / c[0] - 1.0) if before >= 0 and positive else None,
        since=None if before >= 0 else ts_to_date(int(frame.time[0])).isoformat(),
    )
    if range_ in CANDLES:
        chart.low, chart.high = float(low.min()), float(h.max())
        if points:
            chart.candles = [
                (float(a), float(b), float(d), float(e))
                for a, b, d, e in zip(o, h, low, c, strict=True)
            ]
        return chart
    chart.low, chart.high = float(c.min()), float(c.max())
    if points:
        # Every k-th close, with both ends (the change is between them), the lowest and the highest.
        kept = set(range(0, len(c), math.ceil(len(c) / MAX_POINTS)))
        kept |= {len(c) - 1, int(c.argmin()), int(c.argmax())}
        chart.closes = [float(c[i]) for i in sorted(kept)]
    return chart


@router.get("/wall", response_model=list[WallChart])
def get_wall(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    universe: Annotated[Universe, Depends(get_universe)],
    symbols: Annotated[str, Query(description="Comma-separated, e.g. 'AAPL,^GSPC'")],
    range_: Annotated[WallRange, Query(alias="range")] = "6M",
    points: Annotated[
        bool, Query(description="False: each symbol's numbers alone, for a sort and one scale")
    ] = True,
) -> list[WallChart]:
    """Each symbol's daily history over ``range``, in the order asked, from the cache: one with no
    bars yet is asked of the backfill queue and is ``pending``; per-symbol failures are in
    ``error``."""
    daily = Daily(service, queue, TAIL)
    out: list[WallChart] = []
    for symbol in [s.strip() for s in symbols.split(",") if s.strip()][:MAX_SYMBOLS]:
        info = universe.resolve(symbol)
        if info is None:
            out.append(WallChart(symbol=symbol, error="unknown symbol"))
        elif (frame := daily.get(info)) is not None:
            out.append(wall_chart(info.symbol, frame, range_, points))
        elif info.symbol in daily.missing:
            out.append(WallChart(symbol=info.symbol, pending=True))
        else:
            out.append(WallChart(symbol=info.symbol, error="No daily bars could be loaded"))
    return out
