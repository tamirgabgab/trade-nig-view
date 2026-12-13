"""Pair symbols (LP7): the join, the two formulas against hand values, the dollar conversion at the
rate before each bar's day, and no lookahead (a bar of the pair never changes when later bars of
either leg, or later rates, arrive)."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.data.pairs import Rate, in_dollars, pair_bars
from app.models.bars import SECONDS_PER_DAY, BarFrame

DAY = SECONDS_PER_DAY


def _frame(
    days: list[int], opens: list[float], closes: list[float], adj: list[float] | None = None
) -> BarFrame:
    return BarFrame.from_columns(
        time=[d * DAY for d in days],
        open=opens,
        high=[max(o, c) + 1 for o, c in zip(opens, closes, strict=True)],
        low=[min(o, c) - 1 for o, c in zip(opens, closes, strict=True)],
        close=closes,
        adj_close=adj if adj is not None else closes,
        volume=[1000.0] * len(days),
    )


def test_a_bar_missing_in_one_leg_is_missing_in_the_pair() -> None:
    a = _frame([1, 2, 3, 5], [10, 11, 12, 14], [11, 12, 13, 15])
    b = _frame([1, 3, 4, 5], [5, 6, 7, 8], [4, 5, 6, 7])
    pair = pair_bars(a, b, "ratio")
    assert (pair.time // DAY).tolist() == [1, 3, 5]


def test_the_ratio_against_hand_values() -> None:
    a = _frame([1, 2], [10.0, 12.0], [11.0, 9.0], adj=[10.5, 9.0])
    b = _frame([1, 2], [5.0, 4.0], [4.0, 6.0], adj=[3.5, 6.0])
    pair = pair_bars(a, b, "ratio")
    assert pair.open.tolist() == [2.0, 3.0]
    assert pair.close.tolist() == [2.75, 1.5]
    # No true range inside the bar: the high and low are the open's and close's max and min.
    assert pair.high.tolist() == [2.75, 3.0]
    assert pair.low.tolist() == [2.0, 1.5]
    assert pair.adj_close.tolist() == [3.0, 1.5]
    assert pair.volume.tolist() == [0.0, 0.0]


def test_the_spread_against_hand_values_crossing_zero() -> None:
    a = _frame([1, 2, 3], [10.0, 12.0, 7.0], [11.0, 9.0, 5.0])
    b = _frame([1, 2, 3], [5.0, 12.0, 6.0], [4.0, 9.0, 8.0])
    pair = pair_bars(a, b, "spread")
    assert pair.open.tolist() == [5.0, 0.0, 1.0]
    assert pair.close.tolist() == [7.0, 0.0, -3.0]
    assert pair.high.tolist() == [7.0, 0.0, 1.0]
    assert pair.low.tolist() == [5.0, 0.0, -3.0]


def test_the_session_of_leg_a_is_kept() -> None:
    a = _frame([1, 2, 3], [1, 1, 1], [1, 1, 1]).with_session(np.array([1, 2, 3], dtype=np.int64))
    b = _frame([2, 3], [1, 1], [1, 1])
    assert pair_bars(a, b, "ratio").session is not None
    assert pair_bars(a, b, "ratio").session.tolist() == [2, 3]  # type: ignore[union-attr]


def test_a_shekel_leg_takes_the_rate_published_before_its_day() -> None:
    rate = Rate(days=np.array([1, 2, 4], dtype=np.int64), values=np.array([4.0, 2.0, 5.0]))
    leg = _frame([1, 2, 3, 4, 5], [8.0] * 5, [8.0, 8.0, 8.0, 8.0, 10.0])
    dollars = in_dollars(leg, leg.time // DAY, rate)
    # Day 1 has no earlier rate: left out, never filled. Day 2 takes day 1's rate (4), day 3 day
    # 2's (2, the last before it), day 4 day 2's too (day 4's own is published that day), day 5
    # day 4's (5).
    assert (dollars.time // DAY).tolist() == [2, 3, 4, 5]
    assert dollars.close.tolist() == [2.0, 4.0, 4.0, 2.0]
    assert dollars.open.tolist() == [2.0, 4.0, 4.0, 1.6]


def test_no_rate_at_all_leaves_every_shekel_bar_out() -> None:
    # LP11: an empty rate series (no dollar rate read yet) gave an IndexError, a 500 on the chart.
    empty = Rate(days=np.array([], dtype=np.int64), values=np.array([], dtype=np.float64))
    leg = _frame([1, 2], [8.0] * 2, [8.0] * 2)
    assert np.isnan(empty.before(np.array([1, 2], dtype=np.int64))).all()
    assert len(in_dollars(leg, leg.time // DAY, empty).time) == 0


@settings(max_examples=60, deadline=None)
@given(
    n=st.integers(min_value=3, max_value=40),
    seed=st.integers(min_value=0, max_value=10_000),
    op=st.sampled_from(["ratio", "spread"]),
)
def test_no_lookahead(n: int, seed: int, op: str) -> None:
    """``pair(a, b)[k] == pair(a[:k'], b[:k''], rates up to k)[k]``: later bars of either leg and
    later rates never change a bar of the pair."""
    rng = np.random.default_rng(seed)
    days_a = np.sort(rng.choice(np.arange(1, 3 * n), size=n, replace=False))
    days_b = np.sort(rng.choice(np.arange(1, 3 * n), size=n, replace=False))
    a = _frame(days_a.tolist(), rng.uniform(5, 50, n).tolist(), rng.uniform(5, 50, n).tolist())
    b = _frame(days_b.tolist(), rng.uniform(5, 50, n).tolist(), rng.uniform(5, 50, n).tolist())
    rate = Rate(np.arange(0, 3 * n, dtype=np.int64), rng.uniform(3, 4, 3 * n))
    full = pair_bars(in_dollars(a, a.time // DAY, rate), b, op)  # type: ignore[arg-type]
    for k in range(len(full)):
        cut = int(full.time[k])
        a_k, b_k = a.take(a.time <= cut), b.take(b.time <= cut)
        rate_k = Rate(rate.days[rate.days <= cut // DAY], rate.values[rate.days <= cut // DAY])
        prefix = pair_bars(in_dollars(a_k, a_k.time // DAY, rate_k), b_k, op)  # type: ignore[arg-type]
        assert int(prefix.time[-1]) == cut
        for column in ("open", "high", "low", "close", "adj_close"):
            np.testing.assert_allclose(
                getattr(prefix, column)[-1], getattr(full, column)[k], rtol=1e-12, atol=1e-12
            )
