"""Golden models of the sector research (E2): scalar loops written from the definitions in
``app/analysis/sectors.py``'s docstring, sharing no code with it (dates by the calendar, the
line by its sums)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta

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
