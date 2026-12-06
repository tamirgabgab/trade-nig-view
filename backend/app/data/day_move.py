r"""The move from yesterday's close and the price it is taken at (DT7, DT8, ADRs 0127 and 0128).

One implementation for the % move alert (DT7) and the move beside a headline (DT8).

**Yesterday's close.** For a trading day :math:`d` (the exchange's date), the reference is the
last daily close dated before :math:`d`, unadjusted (``adjusted=False``): :math:`R_d = C_{d'}`
with :math:`d' = \max\{d'' < d\}` over the daily bars. A weekend or a holiday has no bar, so
Monday's reference is Friday's close; a half day's close is its 13:00 close.

**The move.** :math:`m = 100\,(P / R_d - 1)` %, for :math:`P` the day's own close once it closed,
or the fresh price while it is open. The day passed must be the trading day of the price (never
the calendar's date of now): on a Saturday "today" has no session, and Friday's close against
Friday's reference would read a made-up 0 %.

**The fresh price** (DT4): IEX's newest live minute, else the newest bar's close of any cached
series, with its age from its bar's open (an upper bound on how long ago it traded).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.data.bar_service import BarService, LiveMinutes
from app.data.live import live_priced
from app.models.bars import BarFrame, Interval, ts_to_iso_dates
from app.models.symbols import SymbolInfo

#: The series a fresh price falls back to, newest first by its age.
FALLBACK = (Interval.MIN1, Interval.MIN5, Interval.H1, Interval.D1)


class FreshPrice(BaseModel):
    price: float | None
    age_s: float | None = Field(description="Seconds since it traded (an upper bound)")
    source: Literal["live", "bar"] | None = Field(description="IEX's live minute, or a bar")
    fresh: bool = Field(description="Under the maximum age")


def previous_close(daily: BarFrame, day: str) -> float | None:
    """:math:`R_d`: the last close of the unadjusted ``daily`` bars dated before ``day``
    ('YYYY-MM-DD'); None when there is none."""
    dates = ts_to_iso_dates(daily.time)
    before = [i for i, d in enumerate(dates) if d < day]
    return float(daily.close[before[-1]]) if before else None


def close_on(daily: BarFrame, day: str) -> float | None:
    """The close of the daily bar dated ``day``; None when there is none."""
    dates = ts_to_iso_dates(daily.time)
    found = [i for i, d in enumerate(dates) if d == day]
    return float(daily.close[found[0]]) if found else None


def unadjusted_daily(service: BarService, symbol: str, limit: int = 10) -> BarFrame:
    """The ``limit`` newest unadjusted daily bars, the frame both moves read."""
    return service.get_bars(symbol, Interval.D1, adjusted=False, limit=limit).frame


def fresh_price(
    service: BarService, live: LiveMinutes | None, info: SymbolInfo, now: float, max_min: float
) -> FreshPrice:
    """IEX's newest live minute, else the newest bar's close of the cached series; its age is
    from its bar's open, an upper bound on how long ago it traded."""
    found: tuple[float, float, Literal["live", "bar"]] | None = None
    if live is not None and live_priced(info):
        minutes = live.minutes(info.symbol)
        if minutes:
            found = minutes[-1].close, now - minutes[-1].time, "live"
    for base in FALLBACK if found is None else ():  # the newest bar of any cached series
        cached = service.cached(info, base, tail=1)
        if cached is not None and len(cached.frame):
            age = now - float(cached.frame.time[-1])
            if found is None or age < found[1]:
                found = float(cached.frame.close[-1]), age, "bar"
    if found is None:
        return FreshPrice(price=None, age_s=None, source=None, fresh=False)
    price, age, source = found
    age = max(age, 0.0)
    return FreshPrice(price=price, age_s=age, source=source, fresh=age <= max_min * 60)
