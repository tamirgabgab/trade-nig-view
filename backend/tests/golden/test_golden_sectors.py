"""Golden models vs ``app.analysis.sectors`` (E2, E3): every bar of every golden data set, each
against SPY on the days both have, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis.sectors import (
    PERIODS,
    advance_decline,
    breadth_above,
    common_all,
    common_days,
    correlation,
    log_returns,
    period_return,
    relative_strength,
    rolling_correlation,
    rotation,
    trend,
)
from app.models.bars import SECONDS_PER_DAY
from tests.golden.harness import compare, golden_frames
from tests.golden.sector_models import (
    golden_advance_decline,
    golden_breadth_above,
    golden_common_all,
    golden_common_days,
    golden_correlation,
    golden_log_returns,
    golden_period_return,
    golden_relative_strength,
    golden_rolling_correlation,
    golden_rotation,
    golden_trend,
)

FRAMES = golden_frames()
DATA = sorted(FRAMES)
MARKET = "data/SPY"
WINDOWS = (2, 21, 63)


@pytest.mark.parametrize("data", DATA)
@pytest.mark.parametrize("column", ["adj_close", "close"])
def test_period_returns_match_the_golden_model_at_every_bar(data: str, column: str) -> None:
    frame = FRAMES[data]
    days = frame.time // SECONDS_PER_DAY
    prices = getattr(frame, column)
    listed, plain = days.tolist(), prices.tolist()
    for period in PERIODS:
        actual = np.array([period_return(days, prices, period, e) for e in range(len(days))])
        compare(actual, (golden_period_return(listed, plain, period, e) for e in range(len(days))))
        # A history that starts after the anchor has no return, and later ones do.
        assert np.isnan(actual[0])
        # (3Y needs three years of calendar: 800 sessions of a stock, 1,096 days of a coin.)
        assert not np.isnan(actual[-1]) or days[-1] - days[0] < 3 * 366


@pytest.mark.parametrize("data", DATA)
def test_common_days_and_relative_strength_match_the_golden_models(data: str) -> None:
    frame, market = FRAMES[data], FRAMES[MARKET]
    days, ref_days = frame.time // SECONDS_PER_DAY, market.time // SECONDS_PER_DAY
    ia, ib = common_days(days, ref_days)
    want_a, want_b = golden_common_days(days.tolist(), ref_days.tolist())
    assert ia.tolist() == want_a
    assert ib.tolist() == want_b
    assert len(ia) > 250  # Tel Aviv's days and New York's still share most of a year

    price, ref = frame.adj_close[ia], market.adj_close[ib]
    rs = relative_strength(price, ref)
    compare(rs, golden_relative_strength(price.tolist(), ref.tolist()))
    for window in WINDOWS:
        compare(trend(rs, window), golden_trend(rs.tolist(), window))


def test_tel_aviv_and_new_york_share_no_sunday_and_no_friday_before_2026() -> None:
    tase, nyse = FRAMES["data/TEVA.TA"], FRAMES[MARKET]
    days = tase.time // SECONDS_PER_DAY
    ia, _ = common_days(days, nyse.time // SECONDS_PER_DAY)
    weekday = (days[ia] + 3) % 7  # 1970-01-01 was a Thursday: Monday is 0
    switch = (np.datetime64("2026-01-05") - np.datetime64("1970-01-01")).astype(int)
    assert set(weekday[days[ia] < switch].tolist()) == {0, 1, 2, 3}  # Monday to Thursday
    assert set(weekday[days[ia] >= switch].tolist()) == {0, 1, 2, 3, 4}
    assert len(ia) < len(days)  # the Sundays are Tel Aviv's alone


# ---------------------------------------------------------------- E3

US = ["data/AAPL", "data/MSFT", "data/NVDA", "data/JPM", "data/XLK", "data/XLF", "data/SPY"]
"""The New York series of the e2e data: one calendar, different first days."""


def _aligned(names: list[str], column: str) -> np.ndarray:
    """The series of ``names`` on the days all of them have, a column each."""
    days = [FRAMES[n].time // SECONDS_PER_DAY for n in names]
    indices = common_all(days)
    assert [i.tolist() for i in indices] == golden_common_all([d.tolist() for d in days])
    return np.column_stack(
        [getattr(FRAMES[n], column)[i] for n, i in zip(names, indices, strict=True)]
    )


@pytest.mark.parametrize("names", [US, ["data/TEVA.TA", "data/TA35.TA", "data/SPY"]])
@pytest.mark.parametrize("window", [2, 21, 63, 252])
def test_the_correlation_matrix_matches_the_golden_model(names: list[str], window: int) -> None:
    prices = _aligned(names, "adj_close")
    returns = log_returns(prices)
    columns = [golden_log_returns(prices[:, i].tolist()) for i in range(len(names))]
    for i, column in enumerate(columns):
        compare(returns[:, i], column)
    matrix = correlation(returns, window)
    want = golden_correlation(columns, window)
    for i in range(len(names)):
        compare(matrix[i], want[i])
    # A correlation matrix: symmetric, 1 on its diagonal, nothing outside [-1, 1].
    np.testing.assert_array_equal(matrix, matrix.T)
    np.testing.assert_allclose(np.diag(matrix), 1.0, rtol=1e-12)
    assert np.abs(matrix).max() <= 1.0


@pytest.mark.parametrize("data", [d for d in DATA if d != MARKET])
@pytest.mark.parametrize("window", [21, 63])
def test_the_rolling_correlation_matches_the_golden_model_at_every_bar(
    data: str, window: int
) -> None:
    prices = _aligned([data, MARKET], "adj_close")
    a, b = log_returns(prices[:, 0]), log_returns(prices[:, 1])
    rolling = rolling_correlation(a, b, window)
    compare(rolling, golden_rolling_correlation(a.tolist(), b.tolist(), window))
    # The matrix is the rolling value of the last bar.
    last = correlation(np.column_stack([a, b]), window)[0, 1]
    np.testing.assert_allclose(rolling[-1], last, rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize("data", [d for d in DATA if d != MARKET])
@pytest.mark.parametrize(("strength", "momentum"), [(63, 21), (21, 10), (126, 21)])
def test_the_rotation_matches_the_golden_model_at_every_bar(
    data: str, strength: int, momentum: int
) -> None:
    prices = _aligned([data, MARKET], "adj_close")
    x, y = rotation(prices[:, 0], prices[:, 1], strength, momentum)
    want_x, want_y = golden_rotation(
        prices[:, 0].tolist(), prices[:, 1].tolist(), strength, momentum
    )
    compare(x, want_x)
    compare(y, want_y)
    # X is there from bar n - 1 and Y from bar n + m - 2: never earlier.
    assert np.isnan(x[: strength - 1]).all()
    assert not np.isnan(x[strength - 1])
    assert np.isnan(y[: strength + momentum - 2]).all()
    assert not np.isnan(y[strength + momentum - 2])


def _union(members: list[str]) -> np.ndarray:
    """The members' closes on every day any of them has, NaN where one has no bar."""
    days = [FRAMES[m].time // SECONDS_PER_DAY for m in members]
    union = np.unique(np.concatenate(days))
    closes = np.full((len(union), len(members)), np.nan)
    for i, (member, own) in enumerate(zip(members, days, strict=True)):
        closes[np.searchsorted(union, own), i] = FRAMES[member].close
    return closes


MEMBERS = ["data/AAPL", "data/MSFT", "data/NVDA", "data/JPM"]


@pytest.mark.parametrize("length", [50, 200])
@pytest.mark.parametrize("holes", [0, 40])
def test_breadth_matches_the_golden_model_on_the_union_of_the_members_days(
    length: int, holes: int
) -> None:
    # The last 1,600 days (the golden model reads each member's whole past at every bar), with
    # ``holes`` bars knocked out here and there: a halt, a bar the provider lacks.
    closes = _union(MEMBERS)[-1600:]
    rng = np.random.default_rng(length + holes)
    closes[rng.integers(0, len(closes), holes), rng.integers(0, len(MEMBERS), holes)] = np.nan
    columns = [closes[:, i].tolist() for i in range(len(MEMBERS))]
    share, counted = breadth_above(closes, length)
    want_share, want_counted = golden_breadth_above(columns, length)
    compare(share, want_share)
    assert counted.tolist() == want_counted
    compare(advance_decline(closes), golden_advance_decline(columns))
    # A hole takes a member out of that day's count, not out of the days after it.
    assert counted[-1] == len(MEMBERS)
    assert (counted[length:] >= len(MEMBERS) - 2).all()


def test_before_the_others_are_listed_the_share_is_one_members() -> None:
    # AAPL alone trades for years before the others: the share then counts one member.
    share, counted = breadth_above(_union(MEMBERS)[:1000], 50)
    assert set(np.unique(share[49:]).tolist()) <= {0.0, 100.0}
    assert set(counted[49:].tolist()) == {1}
