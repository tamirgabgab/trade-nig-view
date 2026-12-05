"""Scalar golden models of employee equity on the chart (ES3a): ``espp_price`` and
``equity_compare``, written independently of the vectorised code (datetime and calendar for the
months, plain loops for the windows and per-case branches for the tax)."""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

NAN = float("nan")


def _months_back(t: int, months: int) -> int:
    when = datetime.fromtimestamp(t, UTC)
    index = when.year * 12 + (when.month - 1) - months
    year, month = divmod(index, 12)
    month += 1
    day = min(when.day, calendar.monthrange(year, month)[1])
    back = datetime(year, month, day, tzinfo=UTC) + timedelta(
        hours=when.hour, minutes=when.minute, seconds=when.second
    )
    return int(back.timestamp())


def golden_espp_price(
    time: Sequence[int], s: Sequence[float], discount: float, months: int
) -> tuple[list[float], list[float]]:
    """P_t = (1-d) min(S_{t-L}, S_t) and 1 - P_t/S_t, bar by bar, scanning back for t-L."""
    price: list[float] = []
    effective: list[float] = []
    for t in range(len(time)):
        target = _months_back(time[t], months)
        j = t
        while j >= 0 and time[j] > target:
            j -= 1
        if j < 0:
            price.append(NAN)
            effective.append(NAN)
            continue
        p = (1.0 - discount) * min(s[j], s[t])
        price.append(p)
        effective.append(1.0 - p / s[t] if s[t] != 0 else NAN)
    return price, effective


def golden_daily(
    days: Sequence[int],
    o: Sequence[float],
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    source: str,
) -> tuple[list[int], list[float]]:
    """Each day's number and source value from bars grouped by consecutive day numbers."""
    out_days: list[int] = []
    out: list[float] = []
    i = 0
    while i < len(days):
        j = i
        hi, low = h[i], lo[i]
        while j + 1 < len(days) and days[j + 1] == days[i]:
            j += 1
            hi, low = max(hi, h[j]), min(low, lo[j])
        value = {
            "close": c[j],
            "open": o[i],
            "hl2": (hi + low) / 2,
            "oc2": (o[i] + c[j]) / 2,
        }[source]
        out_days.append(days[i])
        out.append(value)
        i = j + 1
    return out_days, out


def golden_rsu_reference(
    bar_days: Sequence[int], days: Sequence[int], values: Sequence[float], n: int = 30
) -> list[float]:
    """The mean of the n day values before each bar's day (that day excluded)."""
    out: list[float] = []
    for day in bar_days:
        before = [v for d, v in zip(days, values, strict=True) if d < day]
        out.append(sum(before[-n:]) / n if len(before) >= n else NAN)
    return out
