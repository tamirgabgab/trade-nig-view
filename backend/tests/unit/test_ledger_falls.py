"""DH0 (ADR 0290): the falls of the time-weighted growth from its peak."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.ledger.falls import Fall, falls

MONDAY = date(2026, 1, 5)


def _days(n: int, start: date = MONDAY) -> list[date]:
    return [start + timedelta(days=i) for i in range(n)]


def test_two_falls_one_not_back_yet() -> None:
    """1.10 on Tuesday to 0.99 on Thursday (-10%), back on Friday 9; then 1.20 to 1.14 (-5%)."""
    growth = np.array([1.0, 1.10, 1.045, 0.99, 1.10, 1.10, 1.10, 1.20, 1.14, 1.176])
    bench = np.array([1.0, 1.0, 1.0, 0.95, 1.0, 1.0, 1.0, 1.0, 1.02, 1.0])
    found, below = falls(_days(10), growth, bench)
    assert [(f.start, f.trough, f.recovery) for f in found] == [
        (date(2026, 1, 6), date(2026, 1, 8), date(2026, 1, 9)),
        (date(2026, 1, 12), date(2026, 1, 13), None),
    ]
    assert [f.depth for f in found] == pytest.approx([-0.10, -0.05])
    assert [f.benchmark for f in found] == pytest.approx([-0.05, 0.02])
    assert [(f.days_down, f.days_to_recover, f.days) for f in found] == [(2, 1, 3), (1, None, 2)]
    assert below == pytest.approx(1.176 / 1.20 - 1)


def test_a_weekend_at_the_peak_is_its_fridays() -> None:
    growth = np.array([1.0, 1.0, 1.0, 1.0, 1.1, 1.1, 1.1, 1.0])  # Friday 9, the weekend, Monday 12
    (fall,), _ = falls(_days(8), growth, None)
    assert (fall.start, fall.trough, fall.days_down) == (date(2026, 1, 9), date(2026, 1, 12), 3)
    assert fall.benchmark is None


def test_a_loss_on_the_first_day_falls_from_the_money_put_in() -> None:
    (fall,), below = falls(_days(3), np.array([0.9, 0.8, 0.85]), None)
    assert (fall.start, fall.trough, fall.recovery) == (MONDAY, date(2026, 1, 6), None)
    assert fall.depth == pytest.approx(-0.2)
    assert below == pytest.approx(-0.15)


def test_the_first_days_fall_is_beside_the_benchmarks_of_that_day() -> None:
    """From the money put in: the benchmark from its close before the first day, 1.00 to 1.05."""
    growth, bench = np.array([0.9, 0.95, 1.0]), np.array([1.05, 1.06, 1.1])
    (fall,), _ = falls(_days(3), growth, bench, before=1.0)
    assert fall.benchmark == pytest.approx(0.05)
    (unknown,), _ = falls(_days(3), growth, bench)
    assert unknown.benchmark is None


def test_a_benchmark_with_no_price_at_the_peak_has_no_return() -> None:
    bench = np.array([np.nan, 1.0, 1.0])
    (fall,), _ = falls(_days(3), np.array([1.0, 0.9, 1.0]), bench)
    assert fall.benchmark is None


def test_no_days_and_no_fall() -> None:
    assert falls([], np.array([]), None) == ([], 0.0)
    assert falls(_days(3), np.array([1.0, 1.1, 1.1 - 1e-16]), None) == ([], 0.0)


def _model(days: list[date], growth: list[float]) -> list[Fall]:
    """The falls by one walk over the days."""
    out: list[Fall] = []
    peak, at, low, low_at = 1.0, 0, 1.0, 0
    under = False

    def close(end: int | None) -> None:
        start = at
        while start > 0 and days[start].weekday() >= 5 and growth[start - 1] == growth[start]:
            start -= 1
        last = len(days) - 1 if end is None else end
        out.append(
            Fall(
                days[start],
                days[low_at],
                None if end is None else days[end],
                low / peak - 1.0,
                low_at - start,
                None if end is None else end - low_at,
                last - start,
                None,
            )
        )

    for i, g in enumerate(growth):
        if g < peak:
            if not under or g < low:
                low, low_at = g, i
            under = True
            continue
        if under:
            close(i)
        under, peak, at = False, g, i
    if under:
        close(None)
    return sorted(out, key=lambda f: (f.depth, f.start))[:5]


@given(st.lists(st.sampled_from([0.8, 0.9, 0.95, 1.0, 1.05, 1.1, 1.2]), min_size=1, max_size=40))
def test_the_falls_are_the_walks(growth: list[float]) -> None:
    days = _days(len(growth))
    found, below = falls(days, np.array(growth), None)
    want = _model(days, growth)
    assert [(f.start, f.trough, f.recovery, f.days) for f in found] == [
        (f.start, f.trough, f.recovery, f.days) for f in want
    ]
    assert [f.depth for f in found] == pytest.approx([f.depth for f in want], rel=1e-9, abs=1e-12)
    assert below == pytest.approx(growth[-1] / max(1.0, *growth) - 1.0, abs=1e-12)
