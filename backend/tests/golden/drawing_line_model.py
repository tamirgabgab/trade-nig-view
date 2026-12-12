"""Scalar golden model of a drawing's line (LP5, ADR 0154): ``timeToLogical`` of
``frontend/src/drawings/anchors.ts`` line by line, and the line's price at a bar index."""

from __future__ import annotations

import math
from collections.abc import Sequence

DAY = 86_400


def spacing(times: Sequence[float], at: str) -> float:
    n = len(times)
    if n < 2:
        return DAY
    step = times[1] - times[0] if at == "start" else times[n - 1] - times[n - 2]
    return step if step > 0 else DAY


def time_to_logical(times: Sequence[float], t: float) -> float:
    n = len(times)
    if n == 0:
        return math.nan
    first, last = times[0], times[n - 1]
    if t < first:
        return (t - first) / spacing(times, "start")
    if t >= last:
        return n - 1 + (t - last) / spacing(times, "end")
    i = 0
    while i + 1 < n and times[i + 1] <= t:
        i += 1
    return i + (t - times[i]) / (times[i + 1] - times[i])


def line_price(
    a: tuple[float, float], b: tuple[float, float], x: float, *, log: bool, start: float, end: float
) -> float:
    """The price at bar index ``x`` of the line through the (index, price) anchors ``a`` and
    ``b`` (``b``'s index may equal ``a``'s for a flat line), NaN outside [start, end]."""
    if x < start or x > end:
        return math.nan
    ya = math.log(a[1]) if log else a[1]
    yb = math.log(b[1]) if log else b[1]
    slope = 0.0 if b[0] == a[0] else (yb - ya) / (b[0] - a[0])
    y = ya + slope * (x - a[0])
    if not log:
        return y
    try:
        return math.exp(y)
    except OverflowError:  # IEEE's +inf, as numpy gives
        return math.inf
