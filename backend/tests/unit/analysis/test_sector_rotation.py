"""Hand vectors of the sector research II (E3): correlation, rotation and breadth."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis.sectors import (
    advance_decline,
    breadth_above,
    common_all,
    correlation,
    log_returns,
    quadrant,
    rolling_correlation,
    rotation,
    trail,
)

NAN = float("nan")

# ---------------------------------------------------------------- correlation


def test_log_returns_by_hand() -> None:
    out = log_returns(np.array([100.0, 110.0, 99.0]))
    assert math.isnan(out[0])
    np.testing.assert_allclose(out[1:], [math.log(1.1), math.log(0.9)])
    # A price that is not positive has no return, on its bar and on the next.
    out = log_returns(np.array([100.0, 0.0, 50.0, 55.0]))
    assert np.isnan(out[:3]).all()
    assert out[3] == pytest.approx(math.log(1.1))
    assert len(log_returns(np.array([]))) == 0
    # A column a series.
    table = log_returns(np.array([[1.0, 4.0], [2.0, 2.0]]))
    np.testing.assert_allclose(table[1], [math.log(2), math.log(0.5)])


def test_the_correlation_of_three_series_by_hand() -> None:
    a = np.array([1.0, 2.0, 3.0, 4.0])
    returns = np.column_stack([a, 2 * a + 5, -a, np.array([1.0, -1.0, -1.0, 1.0])])
    matrix = correlation(returns, 4)
    # A line of a: 1. Its mirror: -1. A series with no linear part of a: 0.
    np.testing.assert_allclose(matrix[0], [1.0, 1.0, -1.0, 0.0], atol=1e-15)
    np.testing.assert_allclose(matrix, matrix.T)
    # By the sums: a = 1, 2, 3, 4 against b = 1, 3, 2, 5.
    b = np.array([1.0, 3.0, 2.0, 5.0])
    sab = sum((x - 2.5) * (y - 2.75) for x, y in zip(a, b, strict=True))
    want = sab / math.sqrt(5.0 * 8.75)
    assert correlation(np.column_stack([a, b]), 4)[0, 1] == pytest.approx(want)


def test_the_window_is_the_last_bars_only() -> None:
    a = np.array([9.0, -7.0, 1.0, 2.0, 3.0])
    b = np.array([-3.0, 8.0, 2.0, 4.0, 6.0])
    assert correlation(np.column_stack([a, b]), 3)[0, 1] == pytest.approx(1.0)
    assert correlation(np.column_stack([a, b]), 5)[0, 1] < 1.0


def test_no_correlation_without_a_full_window_a_value_or_any_movement() -> None:
    a = np.array([1.0, 2.0, 3.0, 4.0])
    still = np.full(4, 0.5)
    gap = np.array([1.0, NAN, 3.0, 5.0])
    assert np.isnan(correlation(np.column_stack([a, a]), 5)).all()  # fewer bars than the window
    assert np.isnan(correlation(np.column_stack([a, a]), 1)).all()  # one point has no spread
    matrix = correlation(np.column_stack([a, still, gap]), 4)
    assert matrix[0, 0] == pytest.approx(1.0)
    # A series that did not move, or with a missing return: no correlation, even with itself.
    assert np.isnan(matrix[1]).all()
    assert np.isnan(matrix[:, 2]).all()
    # The same return on every bar is no movement either: what is left is the mean's rounding.
    steady = np.log(np.array([1.004**k for k in range(1, 5)]))
    assert np.isnan(correlation(np.column_stack([a, np.diff(steady, prepend=0.0)]), 4)[0, 1])
    # The missing return is outside the last two bars.
    assert not np.isnan(correlation(np.column_stack([a, gap]), 2)).any()


def test_the_rolling_correlation_at_every_bar() -> None:
    a = np.array([1.0, 2.0, 3.0, 2.0, 1.0])
    b = np.array([2.0, 4.0, 6.0, 7.0, 8.0])
    out = rolling_correlation(a, b, 3)
    assert np.isnan(out[:2]).all()
    # Bars 0-2 move together; in bars 2-4 one falls while the other rises.
    np.testing.assert_allclose(
        out[2:], [1.0, correlation(np.column_stack([a, b])[1:4], 3)[0, 1], -1.0]
    )
    assert np.isnan(rolling_correlation(a, np.full(5, 1.0), 3)).all()
    assert np.isnan(rolling_correlation(a[:2], b[:2], 3)).all()


def test_many_series_are_cut_to_the_days_all_of_them_have() -> None:
    a, b, c = np.array([1, 2, 3, 4, 5]), np.array([2, 3, 5, 8]), np.array([0, 2, 5])
    ia, ib, ic = common_all([a, b, c])
    assert (a[ia].tolist(), b[ib].tolist(), c[ic].tolist()) == ([2, 5], [2, 5], [2, 5])
    assert [len(i) for i in common_all([a, np.array([9])])] == [0, 0]


# ---------------------------------------------------------------- rotation


def test_the_rotation_by_hand() -> None:
    # R = 1, 1, 2 with n = 2: the average is seeded on bar 1 (1.0), then (2/3)(2) + (1/3)(1).
    price = np.array([10.0, 10.0, 20.0, 20.0])
    bench = np.full(4, 10.0)
    x, y = rotation(price, bench, strength=2, momentum=2)
    average = [1.0, 1.0 + (2 / 3) * (2.0 - 1.0)]
    average.append(average[1] + (2 / 3) * (2.0 - average[1]))
    want_x = [NAN, 100.0, 100 * 2 / average[1], 100 * 2 / average[2]]
    np.testing.assert_allclose(x, want_x, equal_nan=True)
    # Y: X over its own 2-bar average, seeded on the second X.
    seed = (want_x[1] + want_x[2]) / 2
    np.testing.assert_allclose(y[:3], [NAN, NAN, 100 * want_x[2] / seed], equal_nan=True)
    assert x[2] > 100  # the relative price jumped above its average
    assert y[2] > 100  # and its strength is growing


def test_a_series_that_tracks_its_benchmark_sits_at_the_centre() -> None:
    bench = 100.0 * np.exp(np.cumsum(np.full(60, 0.01)))
    x, y = rotation(3.0 * bench, bench, strength=10, momentum=5)
    np.testing.assert_allclose(x[9:], 100.0, rtol=1e-12)
    np.testing.assert_allclose(y[13:], 100.0, rtol=1e-12)
    assert np.isnan(x[:9]).all()
    assert np.isnan(y[:13]).all()
    # A price that is not positive: no value there, and the averages start again after it.
    broken = bench.copy()
    broken[30] = 0.0
    x, _ = rotation(broken, bench, strength=10, momentum=5)
    assert np.isnan(x[30:40]).all()  # the bar itself, then nine bars of a new seed
    assert not np.isnan(x[40])


def test_a_steady_gain_is_strength_without_momentum_and_a_growing_one_leads() -> None:
    bench = np.full(400, 50.0)
    g, n = 0.01, 20
    steady = 50.0 * np.exp(g * np.arange(400.0))  # gains 1 % a bar on the benchmark, always
    x, y = rotation(steady, bench, strength=n, momentum=10)
    # An EMA of e^{gt} is e^{gt} alpha / (1 - (1 - alpha) e^{-g}): X settles above 100 ...
    alpha = 2 / (n + 1)
    assert x[-1] == pytest.approx(100 * (1 - (1 - alpha) * math.exp(-g)) / alpha, rel=1e-9)
    assert x[-1] > 100
    # ... and a strength that no longer grows has no momentum: Y is 100.
    assert y[-1] == pytest.approx(100.0, abs=1e-9)
    # A gain that keeps growing (2 % more each bar than the bar before) has both.
    growing = 50.0 * np.exp(0.0001 * np.arange(400.0) ** 2)
    x, y = rotation(growing, bench, strength=n, momentum=10)
    assert quadrant(float(x[-1]), float(y[-1])) == "leading"
    # And its mirror, a loss that keeps growing, has neither.
    x, y = rotation(bench, growing, strength=n, momentum=10)
    assert quadrant(float(x[-1]), float(y[-1])) == "lagging"


def test_the_four_quadrants_around_100() -> None:
    assert quadrant(101.0, 101.0) == "leading"
    assert quadrant(101.0, 99.0) == "weakening"
    assert quadrant(99.0, 99.0) == "lagging"
    assert quadrant(99.0, 101.0) == "improving"
    assert quadrant(100.0, 100.0) == "leading"  # the centre belongs to the upper right
    assert quadrant(NAN, 101.0) is None
    assert quadrant(101.0, NAN) is None


def test_a_trail_is_points_a_step_apart_ending_at_the_last_bar() -> None:
    assert trail(100, 3, 5).tolist() == [89, 94, 99]
    assert trail(100, 1, 5).tolist() == [99]
    assert trail(8, 4, 5).tolist() == [2, 7]  # a short series has a short trail
    assert trail(0, 4, 5).tolist() == []


# ---------------------------------------------------------------- breadth


def test_breadth_counts_the_members_above_their_average_among_those_that_have_one() -> None:
    #            A     B     C (listed on bar 2)
    closes = np.array(
        [
            [10.0, 10.0, NAN],
            [12.0, 8.0, NAN],  # SMA2: A 11 (above), B 9 (below)
            [11.0, 9.0, 5.0],  # A 11.5 (below), B 8.5 (above); C has one bar: not counted
            [13.0, 9.0, 7.0],  # A 12 (above), B 9 (on it: not above), C 6 (above)
        ]
    )
    share, counted = breadth_above(closes, 2)
    np.testing.assert_allclose(share, [NAN, 50.0, 50.0, 200 / 3], equal_nan=True)
    assert counted.tolist() == [0, 2, 2, 3]  # what each share is a share of
    assert np.isnan(breadth_above(closes, 9)[0]).all()  # nobody has nine bars


def test_a_day_a_member_did_not_trade_is_not_in_its_average_and_does_not_blank_it() -> None:
    #            A     B (halted on bar 2)
    closes = np.array(
        [
            [10.0, 10.0],
            [12.0, 12.0],
            [11.0, NAN],  # B: not counted today
            [13.0, 13.0],  # B's 2-bar average is of its own last two bars: (12 + 13) / 2
            [12.0, 12.0],
        ]
    )
    share, counted = breadth_above(closes, 2)
    assert counted.tolist() == [0, 2, 1, 2, 2]  # one hole costs one day, not the window after it
    np.testing.assert_allclose(share[1:], [100.0, 0.0, 100.0, 0.0])
    # Up or down against the last day it traded: B's 13 against its 12 two days before.
    np.testing.assert_allclose(advance_decline(closes), [0.0, 2.0, 1.0, 3.0, 1.0])


def test_a_close_on_its_average_is_not_above_it() -> None:
    # The average of 0.2, 0.4 and 0.3 is 0.3; in floating point the sum gives 0.3 or
    # 0.30000000000000004 by its order. A close of 0.3 is on it either way: not above.
    assert breadth_above(np.array([[0.2], [0.4], [0.3]]), 3)[0][-1] == 0.0
    assert breadth_above(np.array([[0.4], [0.2], [0.3]]), 3)[0][-1] == 0.0
    assert breadth_above(np.array([[0.2], [0.4], [0.3001]]), 3)[0][-1] == 100.0


def test_the_advance_decline_line_by_hand() -> None:
    closes = np.array(
        [
            [10.0, 10.0, NAN],
            [11.0, 9.0, NAN],  # one up, one down: 0
            [12.0, 9.5, 5.0],  # two up (C's first bar: nothing to compare with): +2
            [12.0, 9.0, 4.0],  # one unchanged, two down: -2
            [13.0, 9.5, 4.5],  # three up: +3
        ]
    )
    np.testing.assert_allclose(advance_decline(closes), [0.0, 0.0, 2.0, 0.0, 3.0])
    assert advance_decline(closes[:1]).tolist() == [0.0]
