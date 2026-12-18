"""Golden model of ``app.analysis.seasonality`` (SA1): one plain loop over the days with the
standard library's calendar and statistics, compared cell by cell at the harness's tolerance."""

from __future__ import annotations

import math
import statistics
from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis.seasonality import MIN_N, MONTHS, TURN_FIRST, WEEKDAYS, Cell, Kind, seasonality
from tests.golden.harness import ATOL, RTOL

EPOCH = date(1970, 1, 1)
Z = 1.959963984540054


def golden(time: list[int], close: list[float], kind: str) -> dict[str, list[tuple[object, ...]]]:
    """``{cut: [(label, n, mean, positive, lo, hi, p, p_holm), ...]}``, the labels in order."""
    rows: list[tuple[date, float]] = []
    for i in range(1, len(close)):
        day = EPOCH + timedelta(days=time[i] // 86_400)
        ratio = close[i] / close[i - 1]
        rows.append((day, math.log(ratio) if kind == "log" else ratio - 1))
    first = (rows[0][0].year, rows[0][0].month)
    last = (rows[-1][0].year, rows[-1][0].month)
    kept = [(d, r) for d, r in rows if first < (d.year, d.month) < last]
    turn: list[bool] = []
    nth = 0
    for i, (d, _) in enumerate(kept):
        nth = 0 if i == 0 or kept[i - 1][0].month != d.month else nth + 1
        ends = i == len(kept) - 1 or kept[i + 1][0].month != d.month
        turn.append(nth < TURN_FIRST or ends)

    def cell(label: str, inside: list[float], rest: list[float]) -> list[object]:
        n = len(inside)
        mean = sum(inside) / n
        lo = hi = p = None
        if n >= MIN_N:
            half = Z * statistics.stdev(inside) / math.sqrt(n)
            lo, hi = mean - half, mean + half
            if len(rest) >= MIN_N:
                se = math.sqrt(
                    statistics.variance(inside) / n + statistics.variance(rest) / len(rest)
                )
                p = math.erfc(abs((mean - sum(rest) / len(rest)) / se) / math.sqrt(2))
        return [label, n, mean, sum(1 for r in inside if r > 0) / n, lo, hi, p, None]

    def cut(labels: tuple[str, ...], key: list[int]) -> list[list[object]]:
        out: list[list[object]] = []
        for k in sorted(set(key)):
            inside = [r for (_, r), g in zip(kept, key, strict=True) if g == k]
            rest = [r for (_, r), g in zip(kept, key, strict=True) if g != k]
            out.append(cell(labels[k], inside, rest))
        return out

    months = cut(MONTHS, [d.month - 1 for d, _ in kept])
    weekdays = cut(WEEKDAYS, [d.weekday() for d, _ in kept])
    on = [r for (_, r), t in zip(kept, turn, strict=True) if t]
    off = [r for (_, r), t in zip(kept, turn, strict=True) if not t]
    turns = [cell("Turn of month", on, off), cell("Rest of month", off, on)]
    turns[1][6] = None
    tested = [c for c in (*months, *weekdays, *turns) if c[6] is not None]
    tested.sort(key=lambda c: float(str(c[6])))
    running = 0.0
    for j, c in enumerate(tested):
        running = max(running, min(1.0, (len(tested) - j) * float(str(c[6]))))
        c[7] = running
    return {
        "months": [tuple(c) for c in months],
        "weekdays": [tuple(c) for c in weekdays],
        "turn": [tuple(c) for c in turns],
    }


def flat(cell: Cell) -> tuple[object, ...]:
    lo, hi = cell.ci if cell.ci is not None else (None, None)
    return (cell.label, cell.n, cell.mean, cell.positive, lo, hi, cell.p, cell.p_holm)


def assert_same(got: list[Cell], want: list[tuple[object, ...]]) -> None:
    assert [c.label for c in got] == [w[0] for w in want]
    for cell, row in zip(got, want, strict=True):
        mine = flat(cell)
        assert mine[1] == row[1]
        for a, b in zip(mine[2:], row[2:], strict=True):
            assert (a is None) == (b is None), (cell.label, mine, row)
            if a is not None:
                assert a == pytest.approx(b, rel=RTOL, abs=ATOL), (cell.label, mine, row)


def walk(days: list[int], seed: int) -> tuple[list[int], list[float]]:
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, len(days))))
    return [d * 86_400 for d in days], close.tolist()


def trading_days(start: date, years: int, week: set[int], seed: int) -> list[int]:
    """The days of ``week`` (0 = Monday) from ``start``, a few left out as holidays."""
    rng = np.random.default_rng(seed)
    out: list[int] = []
    for k in range(365 * years):
        day = start + timedelta(days=k)
        if day.weekday() in week and rng.random() > 0.03:
            out.append((day - EPOCH).days)
    return out


@pytest.mark.parametrize(
    ("week", "kind", "seed"),
    [
        ({0, 1, 2, 3, 4}, "log", 1),  # a New York stock
        ({0, 1, 2, 3, 4}, "simple", 2),
        ({6, 0, 1, 2, 3}, "log", 3),  # Tel Aviv before 2026: Sunday to Thursday
        (set(range(7)), "log", 4),  # a crypto
    ],
)
def test_matches_the_loop(week: set[int], kind: Kind, seed: int) -> None:
    time, close = walk(trading_days(date(2014, 3, 17), 9, week, seed), seed)
    got = seasonality(time, close, kind)
    assert got is not None
    want = golden(time, close, kind)
    assert_same(got.months, want["months"])
    assert_same(got.weekdays, want["weekdays"])
    assert_same(got.turn, want["turn"])
    assert [c.label for c in got.weekdays] == [WEEKDAYS[d] for d in sorted(week)]
