"""Property tests of the sector research II (E3): no lookahead, bounds, symmetry and the price
unit, on generated positive prices."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.analysis.sectors import (
    advance_decline,
    breadth_above,
    correlation,
    log_returns,
    rolling_correlation,
    rotation,
)
from app.models.bars import FloatArray

MOVES = st.sampled_from([0.0, 0.0, 0.004, -0.006, 0.02, -0.03, 0.1])


@st.composite
def prices(draw: st.DrawFn, columns: int = 3, min_size: int = 3, max_size: int = 90) -> FloatArray:
    """Positive prices from log moves, a column a series (flat stretches are likely)."""
    n = draw(st.integers(min_size, max_size))
    moves = draw(arrays(np.float64, (n, columns), elements=MOVES))
    starts = draw(arrays(np.float64, columns, elements=st.sampled_from([0.5, 20.0, 3000.0])))
    return starts * np.exp(np.cumsum(moves, axis=0))


@given(prices(), st.integers(2, 40))
def test_a_correlation_matrix_is_symmetric_bounded_and_one_on_its_diagonal(
    table: FloatArray, window: int
) -> None:
    matrix = correlation(log_returns(table), window)
    np.testing.assert_array_equal(np.isnan(matrix), np.isnan(matrix.T))
    known = ~np.isnan(matrix)
    np.testing.assert_allclose(matrix[known], matrix.T[known], rtol=1e-12, atol=1e-12)
    assert (np.abs(matrix[known]) <= 1.0).all()
    diagonal = np.diag(matrix)
    np.testing.assert_allclose(diagonal[~np.isnan(diagonal)], 1.0, rtol=1e-9)
    # A series without a correlation has none with anyone: a whole row and column.
    for i in np.flatnonzero(np.isnan(diagonal)):
        assert np.isnan(matrix[i]).all()
        assert np.isnan(matrix[:, i]).all()


@given(prices(), st.integers(2, 40), st.sampled_from([0.01, 7.0, 1e4]))
def test_a_correlation_does_not_depend_on_the_price_unit(
    table: FloatArray, window: int, unit: float
) -> None:
    scaled = table * np.array([unit, 1.0, 1.0 / unit])  # agorot, shekels, dollars: the same
    np.testing.assert_allclose(
        correlation(log_returns(scaled), window),
        correlation(log_returns(table), window),
        rtol=1e-6,
        atol=1e-9,
        equal_nan=True,
    )


@given(prices(columns=2, min_size=4), st.integers(2, 30), st.data())
def test_a_rolling_correlation_never_reads_a_later_bar_and_ends_at_the_matrix(
    table: FloatArray, window: int, draw: st.DataObject
) -> None:
    returns = log_returns(table)
    a, b = returns[:, 0], returns[:, 1]
    rolling = rolling_correlation(a, b, window)
    k = draw.draw(st.integers(0, len(a) - 1))
    cut = rolling_correlation(a[: k + 1], b[: k + 1], window)
    np.testing.assert_allclose(cut[k], rolling[k], rtol=1e-9, atol=1e-12, equal_nan=True)
    matrix = correlation(returns, window)
    np.testing.assert_allclose(rolling[-1], matrix[0, 1], rtol=1e-9, atol=1e-12, equal_nan=True)
    known = rolling[~np.isnan(rolling)]
    assert (np.abs(known) <= 1.0).all()
    np.testing.assert_allclose(
        rolling_correlation(b, a, window), rolling, rtol=1e-12, atol=1e-12, equal_nan=True
    )


@given(prices(columns=2, min_size=4), st.integers(2, 20), st.integers(2, 10), st.data())
def test_the_rotation_never_reads_a_later_bar(
    table: FloatArray, strength: int, momentum: int, draw: st.DataObject
) -> None:
    price, benchmark = table[:, 0], table[:, 1]
    x, y = rotation(price, benchmark, strength, momentum)
    k = draw.draw(st.integers(0, len(price) - 1))
    cut_x, cut_y = rotation(price[: k + 1], benchmark[: k + 1], strength, momentum)
    np.testing.assert_allclose(cut_x[k], x[k], rtol=1e-12, equal_nan=True)
    np.testing.assert_allclose(cut_y[k], y[k], rtol=1e-12, equal_nan=True)
    # Warm-up: X from bar n - 1, Y from bar n + m - 2, positive wherever they exist.
    assert np.isnan(x[: strength - 1]).all()
    assert np.isnan(y[: strength + momentum - 2]).all()
    assert (x[strength - 1 :] > 0).all()
    assert (y[strength + momentum - 2 :] > 0).all()


@given(prices(columns=2, min_size=4), st.sampled_from([0.01, 7.0, 1e4]))
def test_the_rotation_does_not_depend_on_either_unit(table: FloatArray, unit: float) -> None:
    price, benchmark = table[:, 0], table[:, 1]
    x, y = rotation(price, benchmark, 5, 3)
    for scaled in (
        rotation(price * unit, benchmark, 5, 3),
        rotation(price, benchmark * unit, 5, 3),
    ):
        np.testing.assert_allclose(scaled[0], x, rtol=1e-9, equal_nan=True)
        np.testing.assert_allclose(scaled[1], y, rtol=1e-9, equal_nan=True)
    # A series against itself is the centre.
    own_x, own_y = rotation(price, price, 5, 3)
    np.testing.assert_allclose(own_x[4:], 100.0, rtol=1e-12)
    np.testing.assert_allclose(own_y[6:], 100.0, rtol=1e-12)


@given(prices(columns=2, min_size=4), st.integers(2, 20), st.integers(2, 10), st.data())
def test_normalising_moves_a_point_along_its_own_ray(
    table: FloatArray, strength: int, momentum: int, draw: st.DataObject
) -> None:
    """The quadrant and the direction from the centre are the plain map's at every bar (LK5), and
    a value never reads a later bar."""
    price, benchmark = table[:, 0], table[:, 1]
    x, y = rotation(price, benchmark, strength, momentum)
    own_x, own_y = rotation(price, benchmark, strength, momentum, normalized=True)
    k = draw.draw(st.integers(0, len(price) - 1))
    cut = rotation(price[: k + 1], benchmark[: k + 1], strength, momentum, normalized=True)
    np.testing.assert_allclose([c[k] for c in cut], [own_x[k], own_y[k]], rtol=1e-12)
    assert np.isnan(own_x[:strength]).all()
    there = ~np.isnan(own_x)
    for plain, own in ((x, own_x), (y, own_y)):
        off = there & (np.abs(plain - 100.0) > 1e-9)  # nearer is the centre, to rounding
        np.testing.assert_array_equal(np.sign(own - 100.0)[off], np.sign(plain - 100.0)[off])
    np.testing.assert_allclose(
        (own_x - 100.0) * (y - 100.0), (own_y - 100.0) * (x - 100.0), atol=1e-6, equal_nan=True
    )


@given(prices(columns=4, min_size=2), st.integers(1, 30), st.data())
def test_breadth_is_a_percentage_that_never_reads_a_later_bar(
    table: FloatArray, length: int, draw: st.DataObject
) -> None:
    # Some members are listed late: no close before.
    late = draw.draw(st.integers(0, len(table) - 1))
    closes = table.copy()
    closes[:late, 0] = np.nan
    share, counted = breadth_above(closes, length)
    known = share[~np.isnan(share)]
    assert ((known >= 0.0) & (known <= 100.0)).all()
    # A member is counted from its own bar number ``length`` on, and nobody before that.
    np.testing.assert_array_equal(
        counted, ((~np.isnan(closes)).cumsum(axis=0) >= length).sum(axis=1)
    )
    assert np.isnan(share[counted == 0]).all()
    k = draw.draw(st.integers(0, len(closes) - 1))
    cut_share, cut_counted = breadth_above(closes[: k + 1], length)
    np.testing.assert_allclose(cut_share[k], share[k], rtol=1e-12, equal_nan=True)
    assert cut_counted[k] == counted[k]
    line = advance_decline(closes)
    np.testing.assert_allclose(advance_decline(closes[: k + 1])[k], line[k])
    # A day moves the line by the number of members at most.
    assert (np.abs(np.diff(line)) <= closes.shape[1]).all()
    assert line[0] == 0.0


@given(prices(columns=4, min_size=2))
def test_everyone_up_is_everyone_advancing_and_mirrored_prices_mirror_the_line(
    table: FloatArray,
) -> None:
    line = advance_decline(table)
    np.testing.assert_allclose(advance_decline(1.0 / table), -line)  # a rise is a fall of 1/P
    rising = np.exp(np.cumsum(np.full(table.shape, 0.01), axis=0))
    np.testing.assert_allclose(np.diff(advance_decline(rising)), table.shape[1])
    np.testing.assert_allclose(breadth_above(rising, 2)[0][1:], 100.0)


@given(prices(columns=3, min_size=4), st.integers(1, 10), st.data())
def test_a_day_nobody_traded_changes_no_other_day(
    table: FloatArray, length: int, draw: st.DataObject
) -> None:
    """A member's average is over its own bars: a hole (here a whole empty day, a holiday one
    calendar has and another does not) is not in anybody's window."""
    at = draw.draw(st.integers(1, len(table) - 1))
    holed = np.insert(table, at, np.nan, axis=0)
    share, counted = breadth_above(table, length)
    holed_share, holed_counted = breadth_above(holed, length)
    np.testing.assert_allclose(np.delete(holed_share, at), share, rtol=1e-12, equal_nan=True)
    np.testing.assert_array_equal(np.delete(holed_counted, at), counted)
    assert holed_counted[at] == 0
    line = advance_decline(holed)
    np.testing.assert_allclose(np.delete(line, at), advance_decline(table))
    assert line[at] == line[at - 1]  # nobody moved
