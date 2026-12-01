"""Property tests of the sector research (E2): no lookahead, scale invariance, a series against
itself, and aligned calendars, on generated positive prices and irregular calendars."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.analysis.sectors import (
    PERIODS,
    Period,
    common_days,
    period_return,
    relative_strength,
    trend,
)
from app.models.bars import FloatArray, IntArray

MOVES = st.sampled_from([0.0, 0.0, 0.004, -0.006, 0.02, -0.03, 0.1])


@st.composite
def series(draw: st.DrawFn, min_size: int = 2, max_size: int = 150) -> tuple[IntArray, FloatArray]:
    """(session days with gaps of 1 to 40 days, positive prices from log moves)."""
    n = draw(st.integers(min_size, max_size))
    gaps = draw(arrays(np.int64, n, elements=st.sampled_from([1, 1, 1, 2, 3, 4, 40])))
    first = draw(st.integers(10_000, 20_000))
    start = draw(st.sampled_from([0.5, 20.0, 3000.0]))
    return first + np.cumsum(gaps), start * np.exp(
        np.cumsum(draw(arrays(np.float64, n, elements=MOVES)))
    )


@given(series(), st.sampled_from(PERIODS), st.data())
def test_a_period_return_never_reads_a_later_bar(
    data: tuple[IntArray, FloatArray], period: Period, draw: st.DataObject
) -> None:
    days, prices = data
    k = draw.draw(st.integers(0, len(days) - 1))
    at_k = period_return(days, prices, period, end=k)
    np.testing.assert_equal(at_k, period_return(days[: k + 1], prices[: k + 1], period))
    later = prices.copy()
    later[k + 1 :] *= 3.0  # whatever comes after bar k
    np.testing.assert_equal(at_k, period_return(days, later, period, end=k))


@given(series(), st.sampled_from(PERIODS), st.sampled_from([0.01, 7.0, 1e4]))
def test_a_period_return_does_not_depend_on_the_price_unit(
    data: tuple[IntArray, FloatArray], period: Period, unit: float
) -> None:
    days, prices = data  # agorot or shekels: the same return
    np.testing.assert_allclose(
        period_return(days, prices * unit, period),
        period_return(days, prices, period),
        rtol=1e-12,
        equal_nan=True,
    )


@given(series(), st.sampled_from(PERIODS))
def test_a_period_return_is_above_minus_one(
    data: tuple[IntArray, FloatArray], period: Period
) -> None:
    value = period_return(*data, period)
    assert np.isnan(value) or value > -1.0


@given(series(min_size=3), st.integers(2, 30), st.data())
def test_relative_strength_and_its_trend_never_read_a_later_bar(
    data: tuple[IntArray, FloatArray], window: int, draw: st.DataObject
) -> None:
    _, price = data
    benchmark = price[::-1].copy()  # another positive series of the same length
    k = draw.draw(st.integers(0, len(price) - 1))
    rs = relative_strength(price, benchmark)
    cut = relative_strength(price[: k + 1], benchmark[: k + 1])
    np.testing.assert_allclose(cut[k], rs[k], rtol=1e-12, equal_nan=True)
    np.testing.assert_allclose(
        trend(cut, window)[k], trend(rs, window)[k], rtol=1e-9, atol=1e-12, equal_nan=True
    )


@given(series(min_size=3), st.sampled_from([0.01, 7.0, 1e4]), st.integers(2, 30))
def test_relative_strength_does_not_depend_on_either_unit(
    data: tuple[IntArray, FloatArray], unit: float, window: int
) -> None:
    _, price = data
    benchmark = price[::-1].copy()
    rs = relative_strength(price, benchmark)
    np.testing.assert_allclose(relative_strength(price * unit, benchmark), rs, rtol=1e-12)
    np.testing.assert_allclose(relative_strength(price, benchmark * unit), rs, rtol=1e-12)
    # The trend reads changes only: a series times a constant has the same one.
    np.testing.assert_allclose(
        trend(rs * unit, window), trend(rs, window), rtol=1e-7, atol=1e-10, equal_nan=True
    )


@given(series())
def test_a_series_against_itself_is_100_and_two_series_mirror_each_other(
    data: tuple[IntArray, FloatArray],
) -> None:
    _, price = data
    np.testing.assert_allclose(relative_strength(price, price), 100.0, rtol=1e-12)
    benchmark = price[::-1].copy()
    product = relative_strength(price, benchmark) * relative_strength(benchmark, price)
    np.testing.assert_allclose(product, 1e4, rtol=1e-12)


@given(st.integers(2, 60), st.sampled_from([0.001, 0.01, 0.05]))
def test_a_rising_series_trends_up_and_a_falling_one_down(window: int, step: float) -> None:
    rising = np.exp(step * np.arange(window + 10.0))
    assert (trend(rising, window)[window - 1 :] > 0).all()
    assert (trend(rising[::-1].copy(), window)[window - 1 :] < 0).all()


@given(series(), series())
def test_common_days_are_the_same_days_in_order_whichever_side_is_first(
    a: tuple[IntArray, FloatArray], b: tuple[IntArray, FloatArray]
) -> None:
    ia, ib = common_days(a[0], b[0])
    assert (a[0][ia] == b[0][ib]).all()
    assert (np.diff(ia) > 0).all()
    assert (np.diff(ib) > 0).all()
    assert set(a[0][ia].tolist()) == set(a[0].tolist()) & set(b[0].tolist())
    jb, ja = common_days(b[0], a[0])
    assert (ia == ja).all()
    assert (ib == jb).all()
