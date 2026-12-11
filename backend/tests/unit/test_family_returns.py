"""QB3 (ADR 0147): the leaderboard's daily excess returns and their files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.api import family as family_api
from app.api.family import FamilyParams, family
from app.backtest.family_returns import FamilyReturns, Series, daily_excess, on_symbol


def test_intraday_bars_become_days_at_each_day_s_last_bar() -> None:
    days = np.array([7, 7, 8, 8, 8, 9])
    equity = np.array([101.0, 102.0, 99.0, 100.0, 104.0, 104.0])
    held = np.array([100.0, 100.0, 100.0, 100.0, 110.0, 99.0])
    s = daily_excess(days, equity, held, 100.0, 1000.0)
    np.testing.assert_array_equal(s.days, [7, 8, 9])
    # strategy 102/100, 104/102, 104/104; buy-and-hold 100/100, 110/100, 99/110
    want = [0.02 - 0.0, 104 / 102 - 1 - 0.1, 0.0 - (99 / 110 - 1)]
    np.testing.assert_allclose(s.excess, want, rtol=1e-12)
    assert s.per_year == 252.0


def test_daily_bars_are_their_own_days() -> None:
    days = np.array([1, 2, 3])
    s = daily_excess(days, np.array([1.0, 2.0, 3.0]), np.array([1.0, 1.0, 1.0]), 1.0, 52.0)
    np.testing.assert_allclose(s.excess, [0.0, 1.0, 0.5])
    assert s.per_year == 52.0


def test_the_files_round_trip_and_clear(tmp_path: Path) -> None:
    store = FamilyReturns(tmp_path)
    a = Series(np.array([1, 2], dtype=np.int64), np.array([0.1, -0.2]), 252.0)
    store.save("position", "trend:long", {"AAPL": a, "SPY": a})
    got = store.load("position", "trend:long")
    assert got is not None
    assert set(got) == {"AAPL", "SPY"}
    np.testing.assert_array_equal(got["AAPL"].excess, a.excess)
    assert store.load("position", "other:long") is None
    store.clear("position")
    assert store.load("position", "trend:long") is None


def test_a_symbol_s_rows_meet_on_their_shared_days() -> None:
    one = Series(np.array([1, 2, 3], dtype=np.int64), np.array([0.1, 0.2, 0.3]), 252.0)
    two = Series(np.array([2, 3, 4], dtype=np.int64), np.array([1.0, 2.0, 3.0]), 252.0)
    names, excess, per_year = on_symbol({"a": one, "b": two})
    assert names == ["a", "b"]
    np.testing.assert_array_equal(excess, [[0.2, 1.0], [0.3, 2.0]])
    assert per_year == 252.0


def test_the_block_is_at_most_a_quarter_of_the_bars() -> None:
    """A month of 1m bars (21 x 390) on 40 bars would make most draws a rotation (code review)."""
    d = np.random.default_rng(1).normal(0.001, 0.01, (40, 2))
    out = family(d, FamilyParams(), 252 * 390, "buy_and_hold")
    assert out is not None
    assert out.block_bars == 10


def test_too_large_a_family_is_not_tested_in_a_request(monkeypatch: pytest.MonkeyPatch) -> None:
    d = np.random.default_rng(1).normal(0.001, 0.01, (40, 2))
    monkeypatch.setattr(family_api, "MAX_WORK", 40 * 1000 * 3 - 1)
    assert family(d, FamilyParams(), 252, "buy_and_hold") is None
