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
relative strength rose 3% over the window along its fitted line. It does not depend on the day
:math:`RS` was rebased at. NaN for the first :math:`W-1` bars. ``direction`` calls it up or down
past ``FLAT`` (1%), flat inside.

**Correlation** (E3, ADR 0068) of daily log returns :math:`r_t = \ln(P_t / P_{t-1})`
(``log_returns``), every series cut first to the days all of them have (``common_all``; a matrix
of pairs on different days need not be a correlation matrix at all). Over the last :math:`W` bars
(``correlation``; ``rolling_correlation`` is one pair at every bar):

.. math::

    \rho_{ab} = \frac{\sum_k (a_k - \bar a)(b_k - \bar b)}
                      {\sqrt{\sum_k (a_k - \bar a)^2 \; \sum_k (b_k - \bar b)^2}}

NaN while the window is not full, where it holds a missing return, or where a series has no
spread in it (the same return on every bar, to a billionth of its size, ``NO_SPREAD``: the ratio
is 0/0, or rounding noise over rounding noise).

**Rotation** (``rotation``): where a price stands against a benchmark and which way it is going.
With the relative price :math:`R_t = P_t / B_t` on their common days, and the exponential moving
average of ``app.indicators.core.ema`` (the chart's own EMA, an SMA seed, NaN during warm-up):

.. math::

    X_t = 100 \cdot \frac{R_t}{\mathrm{EMA}_n(R)_t}, \qquad
    Y_t = 100 \cdot \frac{X_t}{\mathrm{EMA}_m(X)_t}

:math:`X` is the **relative strength** (above 100: the relative price is above its own average
of the last :math:`n` bars, 63 by default); :math:`Y` is the **relative momentum** (above 100:
:math:`X` is above its own average of the last :math:`m` bars, 21 by default: the strength is
growing). The four quadrants around (100, 100) are ``quadrant``'s: leading
(:math:`X \ge 100, Y \ge 100`), weakening (:math:`X \ge 100, Y < 100`), lagging (both below) and
improving (:math:`X < 100, Y \ge 100`). :math:`X` is defined from bar :math:`n-1` and :math:`Y`
from bar :math:`n+m-2`. This is ChartLab's own formula, not the published Relative Rotation
Graph's, which is proprietary.

**Normalised** (LK5, ADR 0214; off by default): a quiet ETF and a wild stock on one map stand at
distances that say more about their volatility than about their lead. The switch measures each
distance from 100 in the symbol's own typical moves, with :math:`\sigma_t` the population standard
deviation of the last :math:`n` log returns of :math:`R`, in percent:

.. math::

    \sigma_t = 100 \cdot \mathrm{std}_n\big(\ln(R_t / R_{t-1})\big), \qquad
    X'_t = 100 + \frac{X_t - 100}{\sigma_t}, \qquad
    Y'_t = 100 + \frac{Y_t - 100}{\sigma_t}

102 is two of the pair's typical one-bar moves above its average. Both distances are divided by
the same positive number, so a point slides along its own ray from the centre: its quadrant and its
direction are unchanged. :math:`X'` is defined from bar :math:`n` (the first full window of
returns), :math:`Y'` from :math:`\max(n, n+m-2)`; both are NaN where :math:`R` had the same return
on every bar of the window (:math:`\sigma_t = 0`, to rounding).

**Breadth** of a group of members on one calendar (``breadth_above``, ``advance_decline``), on
their closes :math:`C_{i,t}` (the price, as "above its 200-day average" is defined):

.. math::

    A_N(t) = 100 \cdot \frac{\#\{i : C_{i,t} > \mathrm{SMA}_N(C_i)_t\}}
                             {\#\{i : \mathrm{SMA}_N(C_i)_t \text{ exists}\}}, \qquad
    AD_t = \sum_{s \le t} \big(\#\{i : C_{i,s} > C_{i,s-1}\} - \#\{i : C_{i,s} < C_{i,s-1}\}\big)

The share counts only the members that have a bar and the average on that day (a member listed
later joins when it has :math:`N` bars), and is NaN while none has. A member's average is over
its own last :math:`N` bars, as its chart draws it: a day it did not trade (a halt, a bar the
provider lacks) is not in its window and it is not counted that day, and its advance or decline
is against the last day it did trade. "Above" is above by more than a
billionth of the average (``TIE``): a close exactly on its average is not above it. The SMA is
``app.indicators.core.sma``.

Every value at bar :math:`t` uses bars :math:`\le t` only.
"""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from datetime import date, timedelta
from functools import reduce
from typing import Literal

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators.core import FLAT as STILL
from app.indicators.core import ema, sma, stdev
from app.models.bars import FloatArray, IntArray

Period = Literal["1W", "1M", "3M", "YTD", "1Y", "3Y"]
PERIODS: tuple[Period, ...] = ("1W", "1M", "3M", "YTD", "1Y", "3Y")
_MONTHS: dict[Period, int] = {"1M": 1, "3M": 3, "1Y": 12, "3Y": 36}
TREND_WINDOW = 63
"""Bars of the relative strength's trend by default: a quarter of sessions."""
FLAT = 0.01
"""A trend within one percent over its window is flat."""
Direction = Literal["up", "down", "flat"]
TIE = 1e-9
"""A close within this (relative) of its average is on it, not above: prices rounded to cents sit
exactly on an average now and then, and the sum's rounding must not decide the side."""
NO_SPREAD = 1e-18
"""A window's returns have no spread when their sum of squares about the mean is within this of
their plain sum of squares (a billionth, squared): equal returns bar after bar leave only the
rounding of the mean, and a correlation of that is noise."""
#: Window values per block of ``rolling_correlation`` (bounds its temporaries to a few MB).
_BLOCK = 1 << 20
STRENGTH_LENGTH, MOMENTUM_LENGTH = 63, 21
"""The rotation's two averages by default: a quarter of sessions, and a month."""
Quadrant = Literal["leading", "weakening", "lagging", "improving"]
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
    slope = sliding_window_view(logs, window) @ weights
    out[window - 1 :] = np.expm1(slope * (window - 1))
    return out


def direction(value: float, flat: float = FLAT) -> Direction | None:
    """Up or down past ``flat``, flat inside it, None for NaN."""
    if np.isnan(value):
        return None
    return "up" if value > flat else "down" if value < -flat else "flat"


# ---------------------------------------------------------------- correlation (E3)


def common_all(days: Sequence[IntArray]) -> list[IntArray]:
    """For each series, the indices of the days every series has, in order."""
    shared = reduce(lambda a, b: np.intersect1d(a, b, assume_unique=True), days)
    return [np.searchsorted(d, shared).astype(np.int64) for d in days]


def log_returns(prices: FloatArray) -> FloatArray:
    """:math:`r_t = \\ln(P_t / P_{t-1})` along the first axis (one series, or a column each);
    NaN on the first bar and wherever either price is not positive."""
    out = np.full(prices.shape, np.nan)
    if len(prices) > 1:
        now, before = prices[1:], prices[:-1]
        ok = (now > 0) & (before > 0)
        np.log(np.divide(now, before, out=np.ones_like(now), where=ok), out=out[1:], where=ok)
    return out


def correlation(returns: FloatArray, window: int) -> FloatArray:
    """The correlation matrix of the columns of ``returns`` over its last ``window`` rows; NaN
    everywhere while there are fewer rows, and for a column with a missing return or no
    variance there (its row and column; its diagonal too: it has no correlation, even with
    itself)."""
    n = returns.shape[1]
    if window < 2 or len(returns) < window:  # noqa: PLR2004 - a variance needs two points
        return np.full((n, n), np.nan)
    last = returns[-window:]
    centred = last - last.mean(axis=0)
    squares = (centred * centred).sum(axis=0)
    usable = squares > NO_SPREAD * (last * last).sum(axis=0)  # False for a NaN column too
    out = np.full((n, n), np.nan)
    unit = centred[:, usable] / np.sqrt(squares[usable])
    out[np.ix_(usable, usable)] = np.clip(unit.T @ unit, -1.0, 1.0)
    return out


def rolling_correlation(a: FloatArray, b: FloatArray, window: int) -> FloatArray:
    """:math:`\\rho_{ab}` of two aligned return series over the last ``window`` bars, at every
    bar: NaN during warm-up and as ``correlation`` says."""
    out = np.full(len(a), np.nan)
    if window < 2 or len(a) < window:  # noqa: PLR2004
        return out
    all_a, all_b = sliding_window_view(a, window), sliding_window_view(b, window)
    rows = max(1, _BLOCK // window)  # a long intraday chart: N x n values at once is gigabytes
    for lo in range(0, len(all_a), rows):
        wa, wb = all_a[lo : lo + rows], all_b[lo : lo + rows]
        ca = wa - wa.mean(axis=1, keepdims=True)
        cb = wb - wb.mean(axis=1, keepdims=True)
        saa, sbb = (ca * ca).sum(axis=1), (cb * cb).sum(axis=1)
        moved = (saa > NO_SPREAD * (wa * wa).sum(axis=1)) & (
            sbb > NO_SPREAD * (wb * wb).sum(axis=1)
        )
        rho = np.full(len(saa), np.nan)
        np.divide((ca * cb).sum(axis=1), np.sqrt(saa * sbb), out=rho, where=moved)
        out[window - 1 + lo : window - 1 + lo + len(rho)] = np.clip(rho, -1.0, 1.0)
    return out


# ---------------------------------------------------------------- rotation (E3)


def rotation(
    price: FloatArray,
    benchmark: FloatArray,
    strength: int = STRENGTH_LENGTH,
    momentum: int = MOMENTUM_LENGTH,
    normalized: bool = False,
) -> tuple[FloatArray, FloatArray]:
    """(:math:`X`, :math:`Y`) of two aligned series: the relative strength and the relative
    momentum, both around 100; ``normalized``, their distances from it in the pair's own typical
    moves. NaN during each one's warm-up and where a price is not positive."""
    ok = (price > 0) & (benchmark > 0)
    relative = np.full(len(price), np.nan)
    np.divide(price, benchmark, out=relative, where=ok)
    x = 100.0 * relative / ema(relative, strength)
    y = 100.0 * x / ema(x, momentum)
    if normalized:
        sigma = 100.0 * stdev(log_returns(relative), strength)
        sigma[sigma <= 100.0 * STILL] = np.nan
        x, y = 100.0 + (x - 100.0) / sigma, 100.0 + (y - 100.0) / sigma
    return x, y


def quadrant(x: float, y: float) -> Quadrant | None:
    """The quadrant of a point around (100, 100); None while either value is NaN."""
    if np.isnan(x) or np.isnan(y):
        return None
    if x >= 100.0:  # noqa: PLR2004 - the centre
        return "leading" if y >= 100.0 else "weakening"  # noqa: PLR2004
    return "improving" if y >= 100.0 else "lagging"  # noqa: PLR2004


def trail(length: int, points: int, step: int) -> IntArray:
    """The bars of a trail ending at the last one: ``points`` bars ``step`` apart, oldest first
    (fewer when the series is shorter)."""
    back = np.arange(points - 1, -1, -1, dtype=np.int64) * step
    return (length - 1 - back)[back < length]


# ---------------------------------------------------------------- breadth (E3)


def breadth_above(closes: FloatArray, length: int) -> tuple[FloatArray, IntArray]:
    """(:math:`A_N(t)`, the members counted): the percent of the members (the columns of
    ``closes``, one calendar, NaN where a member has no bar) whose close is above their own
    ``length``-bar SMA, among those that have a bar and an average that day; NaN while none has.
    A member's average is over its own last ``length`` bars, as its chart draws it: a day it did
    not trade is not in the window, and it is not counted on that day."""
    averages = np.full(closes.shape, np.nan)
    for i in range(closes.shape[1]):
        own = np.flatnonzero(~np.isnan(closes[:, i]))
        averages[own, i] = sma(closes[own, i], length)
    counted = ~np.isnan(averages)
    above = (closes > averages * (1.0 + TIE)) & counted
    members = counted.sum(axis=1)
    out = np.full(len(closes), np.nan)
    np.divide(100.0 * above.sum(axis=1), members, out=out, where=members > 0)
    return out, members.astype(np.int64)


def advance_decline(closes: FloatArray) -> FloatArray:
    """:math:`AD_t`: the running sum of the members that closed up less those that closed down,
    each against its own bar before (the last day it traded); 0 on the first bar."""
    net = np.zeros(len(closes))
    for i in range(closes.shape[1]):
        own = np.flatnonzero(~np.isnan(closes[:, i]))
        np.add.at(net, own[1:], np.sign(np.diff(closes[own, i])))
    return np.cumsum(net)
