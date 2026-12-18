from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis.seasonality import holm, seasonality

EPOCH = date(1970, 1, 1)


def test_holm_by_hand() -> None:
    # sorted 0.005, 0.01, 0.03, 0.04 -> 4x, 3x, 2x, 1x -> 0.02, 0.03, 0.06, max(0.06, 0.04)
    assert holm([0.01, 0.04, 0.03, 0.005]) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert holm([0.5, 0.9]) == pytest.approx([1.0, 1.0])  # capped at 1
    assert holm([]).size == 0


def weekdays(first: date, last: date) -> list[date]:
    days = [first + timedelta(days=k) for k in range((last - first).days + 1)]
    return [d for d in days if d.weekday() < 5]


def test_a_quarter_by_hand() -> None:
    """Dec 2025 to Apr 2026, every weekday: Dec and Apr are left out (first and last month), so
    Jan (22 days), Feb (20) and Mar (22) stay; every month has a turn of 4 days. Each day's close
    is 1% up on a turn day, flat otherwise; too few days for an interval or a p."""
    days = weekdays(date(2025, 12, 29), date(2026, 4, 2))
    kept = [d for d in days if d.month in (1, 2, 3) and d.year == 2026]
    by_month = {m: [d for d in kept if d.month == m] for m in (1, 2, 3)}
    turn = {d for m in by_month.values() for d in (*m[:3], m[-1])}
    close = np.cumprod([1.0] + [1.01 if d in turn else 1.0 for d in days[1:]])
    out = seasonality([(d - EPOCH).days * 86_400 for d in days], close, "simple")
    assert out is not None
    assert out.first == (date(2026, 1, 1) - EPOCH).days * 86_400
    assert out.last == (date(2026, 3, 31) - EPOCH).days * 86_400
    assert [(c.label, c.n) for c in out.months] == [("Jan", 22), ("Feb", 20), ("Mar", 22)]
    assert [(c.label, c.n) for c in out.turn] == [("Turn of month", 12), ("Rest of month", 52)]
    assert out.turn[0].mean == pytest.approx(0.01)
    assert out.turn[0].positive == 1.0
    assert out.turn[1].mean == 0.0
    assert out.turn[1].positive == 0.0
    assert [c.label for c in out.weekdays] == ["Mon", "Tue", "Wed", "Thu", "Fri"]
    assert all(c.ci is None and c.p is None and c.p_holm is None for c in out.months)


def test_no_whole_month_is_none() -> None:
    days = weekdays(date(2026, 1, 5), date(2026, 2, 20))  # January and February only
    assert seasonality([(d - EPOCH).days * 86_400 for d in days], np.ones(len(days))) is None
    assert seasonality([0], [1.0]) is None


def test_constant_returns_and_non_positive_closes() -> None:
    """Every day up 1% except the turn's 2%: no spread on either side, a gap for certain (p 0);
    a close at zero has no return."""
    days = weekdays(date(2025, 11, 3), date(2026, 10, 2))
    keys = [(d.year, d.month) for d in days]
    turn = {
        d
        for k in set(keys)
        for m in [[d for d, kk in zip(days, keys, strict=True) if kk == k]]
        for d in (*m[:3], m[-1])
    }
    close = np.cumprod([1.0] + [1.02 if d in turn else 1.01 for d in days[1:]])
    out = seasonality([(d - EPOCH).days * 86_400 for d in days], close, "simple")
    assert out is not None
    assert out.turn[0].p == 0.0
    assert out.turn[0].mean == pytest.approx(0.02)
    with pytest.raises(ValueError, match="zero"):
        seasonality([0, 86_400], [1.0, 0.0])
