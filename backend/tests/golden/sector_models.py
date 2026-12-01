"""Golden models of the sector research (E2, E3): scalar loops written from the definitions in
``app/analysis/sectors.py``'s docstring, sharing no code with it (dates by the calendar, the
line and the correlation by their sums; the averages are the golden EMA and SMA of the
indicators' own models)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta

from tests.golden.models import golden_ema_of

NAN = math.nan
EPOCH = date(1970, 1, 1)


def golden_anchor(last: date, period: str) -> date:
    if period == "1W":
        return last - timedelta(days=7)
    if period == "YTD":
        return date(last.year - 1, 12, 31)
    year, month = last.year, last.month
    for _ in range({"1M": 1, "3M": 3, "1Y": 12, "3Y": 36}[period]):
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    day = last.day
    while True:  # the month's last day when it has no such day
        try:
            return date(year, month, day)
        except ValueError:
            day -= 1


def golden_period_return(
    days: Sequence[int], prices: Sequence[float], period: str, end: int
) -> float:
    anchor = (golden_anchor(EPOCH + timedelta(days=days[end]), period) - EPOCH).days
    base = end
    while base >= 0 and days[base] > anchor:
        base -= 1
    if base < 0 or not prices[base] > 0 or not prices[end] > 0:
        return NAN
    return prices[end] / prices[base] - 1.0


def golden_common_days(a: Sequence[int], b: Sequence[int]) -> tuple[list[int], list[int]]:
    """Two pointers over two ascending lists of days."""
    ia: list[int] = []
    ib: list[int] = []
    i = j = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            ia.append(i)
            ib.append(j)
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return ia, ib


def golden_relative_strength(price: Sequence[float], benchmark: Sequence[float]) -> list[float]:
    def ratio(t: int) -> float:
        return price[t] / benchmark[t] if price[t] > 0 and benchmark[t] > 0 else NAN

    if not price or math.isnan(ratio(0)):
        return [NAN] * len(price)
    return [100.0 * ratio(t) / ratio(0) for t in range(len(price))]


def golden_trend(x: Sequence[float], window: int) -> list[float]:
    """The least-squares slope of ln x over each window, by its sums, as a change over it."""
    out: list[float] = []
    k_mean = (window - 1) / 2.0
    for t in range(len(x)):
        if t < window - 1 or any(not x[t - window + 1 + k] > 0 for k in range(window)):
            out.append(NAN)
            continue
        logs = [math.log(x[t - window + 1 + k]) for k in range(window)]
        y_mean = sum(logs) / window
        sxy = sum((k - k_mean) * (logs[k] - y_mean) for k in range(window))
        sxx = sum((k - k_mean) ** 2 for k in range(window))
        out.append(math.exp(sxy / sxx * (window - 1)) - 1.0)
    return out


# ---------------------------------------------------------------- E3


def golden_common_all(days: Sequence[Sequence[int]]) -> list[list[int]]:
    """For each list, the indices of the days every list has."""
    shared = [d for d in days[0] if all(d in set(other) for other in days[1:])]
    return [[list(series).index(d) for d in shared] for series in days]


def golden_log_returns(prices: Sequence[float]) -> list[float]:
    out = [NAN] * len(prices)
    for t in range(1, len(prices)):
        if prices[t] > 0 and prices[t - 1] > 0:
            out[t] = math.log(prices[t] / prices[t - 1])
    return out


def golden_rho(a: Sequence[float], b: Sequence[float]) -> float:
    """Pearson's correlation of two equally long lists; NaN with a missing value or no spread."""
    if any(math.isnan(v) for v in (*a, *b)):
        return NAN
    mean_a, mean_b = sum(a) / len(a), sum(b) / len(b)
    saa = sum((x - mean_a) ** 2 for x in a)
    sbb = sum((y - mean_b) ** 2 for y in b)
    # No spread: the same return on every bar, to a billionth of its size (squared: 1e-18).
    if not saa > 1e-18 * sum(x * x for x in a) or not sbb > 1e-18 * sum(y * y for y in b):
        return NAN
    sab = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b, strict=True))
    return max(-1.0, min(1.0, sab / math.sqrt(saa * sbb)))


def golden_correlation(columns: Sequence[Sequence[float]], window: int) -> list[list[float]]:
    """The matrix of ``columns`` (a list of return series) over their last ``window`` values."""
    n = len(columns)
    if window < 2 or len(columns[0]) < window:
        return [[NAN] * n for _ in range(n)]
    last = [list(c[-window:]) for c in columns]
    return [[golden_rho(last[i], last[j]) for j in range(n)] for i in range(n)]


def golden_rolling_correlation(a: Sequence[float], b: Sequence[float], window: int) -> list[float]:
    out: list[float] = []
    for t in range(len(a)):
        if window < 2 or t < window - 1:
            out.append(NAN)
        else:
            out.append(golden_rho(a[t - window + 1 : t + 1], b[t - window + 1 : t + 1]))
    return out


def golden_rotation(
    price: Sequence[float], benchmark: Sequence[float], strength: int, momentum: int
) -> tuple[list[float], list[float]]:
    relative = [p / b if p > 0 and b > 0 else NAN for p, b in zip(price, benchmark, strict=True)]
    average = golden_ema_of(relative, strength)
    x = [100.0 * r / a for r, a in zip(relative, average, strict=True)]
    smoothed = golden_ema_of(x, momentum)
    y = [100.0 * v / s for v, s in zip(x, smoothed, strict=True)]
    return x, y


def golden_breadth_above(
    columns: Sequence[Sequence[float]], length: int
) -> tuple[list[float], list[int]]:
    """(percent of the members above their own SMA, the members counted), bar by bar. A member's
    average is over its own last ``length`` closes (the days it has a bar); it is counted on a
    day it has both a bar and that average."""
    share: list[float] = []
    members: list[int] = []
    for t in range(len(columns[0])):
        counted = above = 0
        for close in columns:
            if math.isnan(close[t]):
                continue
            own = [c for c in close[: t + 1] if not math.isnan(c)]
            if len(own) < length:
                continue
            average = sum(own[-length:]) / length
            counted += 1
            # Above by more than a billionth: a close on its average (a tie, but for the
            # rounding of the sum) is not above it.
            if close[t] - average > 1e-9 * average:
                above += 1
        share.append(100.0 * above / counted if counted else NAN)
        members.append(counted)
    return share, members


def golden_advance_decline(columns: Sequence[Sequence[float]]) -> list[float]:
    """Members up less members down, each against the last day it traded, summed."""
    out: list[float] = []
    total = 0.0
    before = [NAN] * len(columns)
    for t in range(len(columns[0])):
        for i, close in enumerate(columns):
            if math.isnan(close[t]):
                continue
            if close[t] > before[i]:  # never on its first bar: there is no day before
                total += 1
            elif close[t] < before[i]:
                total -= 1
            before[i] = close[t]
        out.append(total)
    return out
