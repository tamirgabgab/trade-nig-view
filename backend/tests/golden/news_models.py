"""Golden scalar models of the news counts (E9, ADR 0080): when a bar closes and how many
headlines it counts, one bar at a time, straight from the rule in ``app.data.news``."""

from __future__ import annotations

import math
from datetime import date, timedelta

SECONDS_PER_DAY = 86_400
GRACE_S = 15 * 60


def golden_close(
    times: list[int], interval: str, sessions: list[tuple[int, int, int]], seconds: int = 0
) -> list[int]:
    """Each bar's close: ``sessions`` are (day, open, close) of the NYSE, ``interval`` is
    ``"intraday"`` (bars ``seconds`` long), ``"1D"``, ``"1W"`` or ``"1M"``."""
    out: list[int] = []
    for t in times:
        if interval == "intraday":
            inside = [c for _, o, c in sessions if o <= t < c]
            out.append(min(t + seconds, inside[0]) if inside else t + seconds)
            continue
        d = date(1970, 1, 1) + timedelta(days=t // SECONDS_PER_DAY)
        if interval == "1D":
            same = [c for day, _, c in sessions if day == t // SECONDS_PER_DAY]
            out.append(same[0] if same else t + SECONDS_PER_DAY)
            continue

        def period(x: date) -> tuple[int, int]:
            if interval == "1W":
                return (x - timedelta(days=x.weekday())).toordinal(), 0
            return x.year, x.month

        last = [
            c
            for day, _, c in sessions
            if period(date(1970, 1, 1) + timedelta(days=day)) == period(d)
        ]
        out.append(last[-1] if last else -1)
    return out


def golden_counts(
    close: list[int], times: list[int], span: tuple[int, int] | None, now: float
) -> list[float]:
    """Bar i counts the headlines h with close[i-1] < h <= close[i]; NaN unless the span holds
    that window (or the bar is still open while the span is fresh)."""
    out: list[float] = []
    for i, end in enumerate(close):
        if i == 0 or span is None:
            out.append(math.nan)
            continue
        start, (first, last) = close[i - 1], span
        live = end > now and last >= now - GRACE_S
        if start < 0 or end < 0 or start + 1 < first or (end > last and not live):
            out.append(math.nan)
            continue
        out.append(float(sum(1 for h in times if start < h <= end)))
    return out


def golden_news(
    counts: list[float], length: int, factor: float, min_count: int
) -> dict[str, list[float]]:
    """The News indicator bar by bar: the median of the ``length`` bars before (sorted by hand),
    the ratio to it (at least one), and the count on an unusual bar, 0 on another."""
    out: dict[str, list[float]] = {"count": list(counts), "unusual": [], "ratio": []}
    for t, n in enumerate(counts):
        before = counts[t - length : t] if t >= length else []
        if len(before) < length or any(math.isnan(x) for x in before) or math.isnan(n):
            out["ratio"].append(math.nan)
            out["unusual"].append(math.nan)
            continue
        ordered = sorted(before)
        half = length // 2
        median = ordered[half] if length % 2 else (ordered[half - 1] + ordered[half]) / 2
        r = n / max(median, 1.0)
        out["ratio"].append(r)
        out["unusual"].append(n if n >= min_count and r >= factor else 0.0)
    return out


def golden_study(
    close: list[float], bench: list[float] | None, unusual: list[bool]
) -> dict[str, object]:
    """The news event study by loops: excess returns, the counted events, and per offset -5..10
    the signed and absolute means with 1.96 standard errors; the other days' two means."""
    n = len(close)
    a = [math.nan] * n
    for t in range(1, n):
        own = math.log(close[t] / close[t - 1])
        a[t] = own if bench is None else own - math.log(bench[t] / bench[t - 1])
    events: list[int] = []
    for t in range(n):
        if not unusual[t] or t < 5 or t + 10 >= n or (events and t - events[-1] <= 10):
            continue
        if all(math.isfinite(a[t + k]) for k in range(-5, 11)):
            events.append(t)

    def band(values: list[list[float]]) -> tuple[list[float], list[float], list[float]]:
        mean: list[float] = []
        lo: list[float] = []
        hi: list[float] = []
        for column in zip(*values, strict=True) if values else [()] * 16:
            m = sum(column) / len(column) if column else math.nan
            if len(column) >= 2:
                var = sum((x - m) ** 2 for x in column) / (len(column) - 1)
                se = math.sqrt(var / len(column))
            else:
                se = math.nan
            mean.append(m)
            lo.append(m - 1.96 * se)
            hi.append(m + 1.96 * se)
        return mean, lo, hi

    rows = [[a[t + k] for k in range(-5, 11)] for t in events]
    other = [x for x, u in zip(a, unusual, strict=True) if math.isfinite(x) and not u]
    return {
        "events": events,
        "signed": band(rows),
        "absolute": band([[abs(x) for x in row] for row in rows]),
        "other_signed": sum(other) / len(other) if other else math.nan,
        "other_absolute": sum(abs(x) for x in other) / len(other) if other else math.nan,
    }
