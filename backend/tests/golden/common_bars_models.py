"""Scalar-loop golden model of QB-D11's common bars (``registry.on_common_bars``): plain Python,
written from the definition, with the calendar from ``datetime``."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

DAY = 86_400


def golden_period(t: int, interval: str) -> tuple[int, ...]:
    """A bar's date (1D), ISO year and week (1W) or year and month (1M)."""
    d = datetime.fromtimestamp(t, UTC).date()
    if interval == "1D":
        return (d.year, d.month, d.day)
    if interval == "1W":
        iso = d.isocalendar()
        return (iso.year, iso.week)
    return (d.year, d.month)


def golden_common(
    times: Sequence[int], others: Sequence[Sequence[int]], interval: str
) -> tuple[list[int], list[list[int]]]:
    """The chart's bars whose period every other symbol has, and each one's bar of it."""
    index: list[int] = []
    at: list[list[int]] = [[] for _ in others]
    found = [{golden_period(t, interval): j for j, t in enumerate(o)} for o in others]
    for i, t in enumerate(times):
        key = golden_period(t, interval)
        if all(key in f for f in found):
            index.append(i)
            for k, f in enumerate(found):
                at[k].append(f[key])
    return index, at


def golden_scatter(n: int, index: Sequence[int], values: Sequence[float]) -> list[float]:
    out = [math.nan] * n
    for i, v in zip(index, values, strict=True):
        out[i] = v
    return out


def golden_on_common(
    times: Sequence[int],
    close: Sequence[float],
    other_times: Sequence[int],
    other_close: Sequence[float],
    interval: str,
    model: Callable[[list[float], list[float]], list[float]],
) -> list[float]:
    """``model`` (a golden indicator of the stock's and the benchmark's closes on the same bars)
    on the common bars, back on the chart's bars."""
    index, (at,) = golden_common(times, [other_times], interval)
    values = model([close[i] for i in index], [other_close[j] for j in at])
    return golden_scatter(len(times), index, values)
