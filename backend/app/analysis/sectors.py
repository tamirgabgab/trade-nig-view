r"""Sector research: returns by period and relative strength (E2, ADR 0067).

Pure functions of arrays: nothing here reads the cache or knows a symbol. A daily series is its
session days :math:`d_i` (days since 1970-01-01, ascending) and a price :math:`P_i`: the adjusted
close for a **total return** (dividends reinvested), the close for a **price return**.

**Aligning two calendars.** New York and Tel Aviv trade on different days (Tel Aviv on Sundays,
with its own holidays). Two series are compared on the days both have, :math:`D = D_a \cap D_b`
(``common_days``), and returns are taken *after* that: a return from Thursday to Monday on one
side is then set against the same days on the other, never a Sunday-to-Monday one.

**The return of a period** ending at bar :math:`e` (``period_return``):

.. math:: R = \frac{P_e}{P_b} - 1, \qquad b = \max\{i \le e : d_i \le a\}

with :math:`a` the period's anchor date counted on the calendar from :math:`d_e` (``anchor``):
7 days back for ``1W``; the same day of the month 1, 3, 12 or 36 months back for ``1M``, ``3M``,
``1Y``, ``3Y`` (the month's last day when it has no such day); 31 December of the year before for
``YTD``. The base is the last bar at or before the anchor, so "one month" from a Monday whose
anchor is a Sunday starts at Friday's close. A series that starts after the anchor has no such bar
and the return is NaN: nothing is made up.

**Relative strength** of a price against a benchmark on their common days (``relative_strength``),
rebased to 100 at the first:

.. math:: RS_t = 100 \cdot \frac{P_t / B_t}{P_0 / B_0}

Above 100 the price has gained on the benchmark since the first day; the level depends on that
day, its changes do not. Shown from a later day it is rebased there (``rebased``):
:math:`RS'_t = 100 \cdot RS_t / RS_s`, with :math:`s` the first shown day that has a value.

**Its trend** over a window of :math:`W` bars (``trend``): the least-squares line through
:math:`\ln RS` of the last :math:`W` bars,

.. math::

    \beta_t = \frac{\sum_{k=0}^{W-1} (k - \bar k)\,\ln RS_{t-W+1+k}}
                   {\sum_{k=0}^{W-1} (k - \bar k)^2},
    \qquad \bar k = \frac{W-1}{2}, \qquad T_t = e^{\beta_t (W-1)} - 1

:math:`T_t` is the line's own change from the window's first bar to its last: +0.03 says the
relative strength rose 3 % over the window along its fitted line. It does not depend on the day
:math:`RS` was rebased at. NaN for the first :math:`W-1` bars. ``direction`` calls it up or down
past ``FLAT`` (1 %), flat inside.

Every value at bar :math:`t` uses bars :math:`\le t` only.
"""

from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Literal

import numpy as np

from app.models.bars import FloatArray, IntArray

Period = Literal["1W", "1M", "3M", "YTD", "1Y", "3Y"]
PERIODS: tuple[Period, ...] = ("1W", "1M", "3M", "YTD", "1Y", "3Y")
_MONTHS: dict[Period, int] = {"1M": 1, "3M": 3, "1Y": 12, "3Y": 36}
TREND_WINDOW = 63
"""Bars of the relative strength's trend by default: a quarter of sessions."""
FLAT = 0.01
"""A trend within one percent over its window is flat."""
Direction = Literal["up", "down", "flat"]
_EPOCH = date(1970, 1, 1).toordinal()


def months_back(day: date, months: int) -> date:
    """The same day of the month ``months`` earlier; the month's last day when it has none
    (31 March less one month is 28 or 29 February)."""
    index = day.year * 12 + day.month - 1 - months
    year, month = divmod(index, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def anchor(last: date, period: Period) -> date:
    """The calendar date ``period`` starts from, counted back from the last bar's date."""
    if period == "1W":
        return last - timedelta(days=7)
    if period == "YTD":
        return date(last.year - 1, 12, 31)
    return months_back(last, _MONTHS[period])


def period_return(
    days: IntArray, prices: FloatArray, period: Period, end: int | None = None
) -> float:
    """The return of ``period`` ending at bar ``end`` (the last bar by default): the module's
    first formula. NaN when no bar is at or before the anchor, or a price is not positive."""
    e = len(days) - 1 if end is None else end
    if e < 0:
        return float("nan")
    start = anchor(date.fromordinal(int(days[e]) + _EPOCH), period).toordinal() - _EPOCH
    b = int(np.searchsorted(days[: e + 1], start, side="right")) - 1
    if b < 0 or not prices[b] > 0 or not prices[e] > 0:
        return float("nan")
    return float(prices[e] / prices[b] - 1.0)


def common_days(a: IntArray, b: IntArray) -> tuple[IntArray, IntArray]:
    """Indices into ``a`` and into ``b`` of the days both have, in order."""
    _, ia, ib = np.intersect1d(a, b, assume_unique=True, return_indices=True)
    return ia.astype(np.int64), ib.astype(np.int64)


def relative_strength(price: FloatArray, benchmark: FloatArray) -> FloatArray:
    """:math:`RS_t` of two aligned series, 100 at the first bar. NaN where either price is not
    positive, and everywhere when the first bar's is not (there is no base)."""
    ok = (price > 0) & (benchmark > 0)
    ratio = np.full(len(price), np.nan)
    np.divide(price, benchmark, out=ratio, where=ok)
    if len(ratio) == 0 or np.isnan(ratio[0]):
        return np.full(len(price), np.nan)
    return 100.0 * ratio / ratio[0]


def rebased(rs: FloatArray, first: int = 0) -> tuple[int, FloatArray]:
    """A relative strength shown from bar ``first``: (the first bar from there that has a
    value, the values from it with 100 at it). A bar without a value (a price that was not
    positive) cannot be the base: it would blank the whole line. Past the last value: the
    length and nothing."""
    valued = np.flatnonzero(~np.isnan(rs[first:]))
    if len(valued) == 0:
        return len(rs), rs[len(rs) :]
    start = first + int(valued[0])
    return start, 100.0 * rs[start:] / rs[start]


def trend(x: FloatArray, window: int = TREND_WINDOW) -> FloatArray:
    """:math:`T_t` of a positive series: the change of the least-squares line through its
    logarithm over the last ``window`` bars. NaN for the first ``window - 1`` bars and wherever
    the window holds a value that is not positive."""
    if window < 2:  # noqa: PLR2004 - a line needs two points
        raise ValueError("window must be at least 2")
    out = np.full(len(x), np.nan)
    if len(x) < window:
        return out
    logs = np.full(len(x), np.nan)
    np.log(x, out=logs, where=x > 0)
    k = np.arange(window, dtype=np.float64) - (window - 1) / 2.0
    weights = k / float(k @ k)
    slope = np.lib.stride_tricks.sliding_window_view(logs, window) @ weights
    out[window - 1 :] = np.expm1(slope * (window - 1))
    return out


def direction(value: float, flat: float = FLAT) -> Direction | None:
    """Up or down past ``flat``, flat inside it, None for NaN."""
    if np.isnan(value):
        return None
    return "up" if value > flat else "down" if value < -flat else "flat"
