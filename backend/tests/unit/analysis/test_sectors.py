"""Hand vectors of the sector research (E2): period returns by calendar date, two calendars side
by side, relative strength and its trend."""

from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import pytest

from app.analysis.sectors import (
    FLAT,
    anchor,
    common_days,
    direction,
    months_back,
    period_return,
    rebased,
    relative_strength,
    trend,
)

EPOCH = date(1970, 1, 1)


def day(text: str) -> int:
    return (date.fromisoformat(text) - EPOCH).days


def weekdays(first: str, count: int, open_days: tuple[int, ...] = (0, 1, 2, 3, 4)) -> np.ndarray:
    """``count`` session days from ``first`` on the given weekdays (Monday is 0)."""
    out: list[int] = []
    d = date.fromisoformat(first)
    while len(out) < count:
        if d.weekday() in open_days:
            out.append((d - EPOCH).days)
        d += timedelta(days=1)
    return np.array(out, dtype=np.int64)


# ---------------------------------------------------------------- anchors


def test_months_back_keeps_the_day_or_takes_the_months_last() -> None:
    assert months_back(date(2026, 11, 20), 1) == date(2026, 10, 20)
    assert months_back(date(2026, 1, 15), 3) == date(2025, 10, 15)
    assert months_back(date(2024, 3, 31), 1) == date(2024, 2, 29)  # a leap year
    assert months_back(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert months_back(date(2028, 2, 29), 12) == date(2027, 2, 28)
    assert months_back(date(2026, 11, 20), 36) == date(2023, 11, 20)


def test_anchors_count_on_the_calendar_from_the_last_bar() -> None:
    last = date(2026, 11, 20)  # a Friday
    assert anchor(last, "1W") == date(2026, 11, 13)
    assert anchor(last, "1M") == date(2026, 10, 20)
    assert anchor(last, "3M") == date(2026, 8, 20)
    assert anchor(last, "YTD") == date(2025, 12, 31)
    assert anchor(last, "1Y") == date(2025, 11, 20)
    assert anchor(last, "3Y") == date(2023, 11, 20)


# ---------------------------------------------------------------- returns


def test_a_week_is_from_the_close_seven_days_before() -> None:
    days = weekdays("2026-11-09", 10)  # two weeks, Monday to Friday
    prices = np.arange(100.0, 110.0)  # the 13th closes at 104, the 20th at 109
    assert days[-1] == day("2026-11-20")
    assert period_return(days, prices, "1W") == pytest.approx(109 / 104 - 1)
    # As of the Wednesday before (bar 7, the 18th): from Wednesday the 11th (102) to 107.
    assert period_return(days, prices, "1W", end=7) == pytest.approx(107 / 102 - 1)


def test_an_anchor_on_a_day_without_a_bar_takes_the_last_bar_before_it() -> None:
    # From Monday 2026-11-16: seven days back is Monday the 9th; from Sunday-less data a
    # month back from 2026-11-16 is Friday 2026-10-16 (a bar); from Tuesday the 17th a month
    # back is Saturday 2026-10-17: the base is Friday the 16th's close.
    days = weekdays("2026-10-12", 30)
    prices = 100.0 + np.arange(30.0)
    tuesday = int(np.searchsorted(days, day("2026-11-17")))
    friday = int(np.searchsorted(days, day("2026-10-16")))
    expected = prices[tuesday] / prices[friday] - 1
    assert period_return(days, prices, "1M", end=tuesday) == pytest.approx(expected)


def test_ytd_starts_at_the_last_close_of_the_year_before() -> None:
    days = weekdays("2025-12-29", 8)  # Mon 29, Tue 30, Wed 31, Thu 1, Fri 2, Mon 5, ...
    prices = np.array([10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 18.0])
    assert period_return(days, prices, "YTD") == pytest.approx(18 / 12 - 1)
    # On the year's last day the year to date is the whole year: no bar of the year before.
    assert math.isnan(period_return(days, prices, "YTD", end=2))


def test_a_history_that_starts_after_the_anchor_has_no_return() -> None:
    days = weekdays("2026-11-16", 5)
    prices = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    assert math.isnan(period_return(days, prices, "1W"))  # the 13th is before the first bar
    assert math.isnan(period_return(days, prices, "3Y"))
    assert math.isnan(period_return(np.array([], dtype=np.int64), np.array([]), "1W"))


def test_a_price_that_is_not_positive_gives_no_return() -> None:
    days = weekdays("2026-11-09", 10)
    prices = np.arange(100.0, 110.0)
    prices[4] = 0.0  # the base
    assert math.isnan(period_return(days, prices, "1W"))
    prices[4], prices[9] = 104.0, float("nan")
    assert math.isnan(period_return(days, prices, "1W"))


def test_total_and_price_returns_differ_by_the_dividend() -> None:
    days = weekdays("2026-11-09", 10)
    close = np.full(10, 100.0)
    adjusted = close.copy()
    adjusted[:7] *= 0.99  # a 1 % dividend went ex on bar 7
    assert period_return(days, close, "1W") == 0.0
    assert period_return(days, adjusted, "1W") == pytest.approx(1 / 0.99 - 1)


# ---------------------------------------------------------------- two calendars


def test_new_york_and_tel_aviv_are_compared_on_the_days_both_trade() -> None:
    nyse = weekdays("2025-11-03", 10)  # Monday to Friday
    tase = weekdays("2025-11-02", 10, open_days=(6, 0, 1, 2, 3))  # Sunday to Thursday
    ia, ib = common_days(nyse, tase)
    assert (nyse[ia] == tase[ib]).all()
    shared = [(EPOCH + timedelta(days=int(d))).strftime("%a %d") for d in nyse[ia]]
    assert shared == [
        "Mon 03", "Tue 04", "Wed 05", "Thu 06", "Mon 10", "Tue 11", "Wed 12", "Thu 13",
    ]  # fmt: skip
    # Aligned first, the two returns from Thursday to Monday span the same days: Tel Aviv's
    # Sunday move is inside its Thursday-to-Monday return, not set against New York's Friday.
    us = np.arange(100.0, 110.0)[ia]
    il = np.arange(50.0, 60.0)[ib]
    rs = relative_strength(il, us)
    assert rs[0] == 100.0
    assert rs[4] == pytest.approx(100 * (il[4] / us[4]) / (il[0] / us[0]))


def test_no_common_day_is_two_empty_indices() -> None:
    ia, ib = common_days(np.array([1, 2, 3]), np.array([4, 5]))
    assert len(ia) == len(ib) == 0


# ---------------------------------------------------------------- relative strength


def test_relative_strength_is_the_ratio_rebased_to_100() -> None:
    rs = relative_strength(np.array([10.0, 11.0, 12.0]), np.array([100.0, 100.0, 120.0]))
    np.testing.assert_allclose(rs, [100.0, 110.0, 100.0])


def test_relative_strength_has_no_base_without_a_first_price() -> None:
    rs = relative_strength(np.array([0.0, 11.0]), np.array([100.0, 100.0]))
    assert np.isnan(rs).all()
    rs = relative_strength(np.array([10.0, 11.0, 12.0]), np.array([100.0, 0.0, 100.0]))
    np.testing.assert_allclose(rs, [100.0, np.nan, 120.0])
    assert len(relative_strength(np.array([]), np.array([]))) == 0


def test_a_later_first_day_is_rebased_at_its_first_value() -> None:
    rs = np.array([100.0, 110.0, 121.0, 133.1])
    start, cut = rebased(rs, 1)
    assert start == 1
    np.testing.assert_allclose(cut, [100.0, 110.0, 121.0])
    # A day without a value cannot be the base (it would blank the whole line): the next is.
    start, cut = rebased(np.array([100.0, np.nan, 121.0, 133.1]), 1)
    assert start == 2
    np.testing.assert_allclose(cut, [100.0, 110.0])
    start, cut = rebased(np.array([100.0, np.nan]), 1)
    assert (start, len(cut)) == (2, 0)
    start, cut = rebased(rs, 9)  # past the end
    assert (start, len(cut)) == (4, 0)
    assert rebased(np.array([]))[0] == 0


# ---------------------------------------------------------------- the trend


def test_the_trend_of_three_points_by_hand() -> None:
    # ln x = 0, 1, 3: slope = ((-1)(0) + (0)(1) + (1)(3)) / 2 = 1.5 a bar, over 2 bars: e^3 - 1.
    x = np.exp(np.array([0.0, 1.0, 3.0]))
    out = trend(x, 3)
    assert np.isnan(out[:2]).all()
    assert out[2] == pytest.approx(math.exp(3.0) - 1)


def test_the_trend_of_steady_growth_is_its_growth_over_the_window() -> None:
    x = 100.0 * np.exp(0.01 * np.arange(40.0))
    out = trend(x, 21)
    assert np.isnan(out[:20]).all()
    np.testing.assert_allclose(out[20:], math.exp(0.01 * 20) - 1, rtol=1e-12)
    np.testing.assert_allclose(trend(np.full(30, 7.0), 21)[20:], 0.0, atol=1e-15)


def test_the_trend_does_not_depend_on_where_the_series_was_rebased() -> None:
    rng = np.random.default_rng(3)
    x = 100.0 * np.exp(np.cumsum(rng.normal(0, 0.01, 200)))
    np.testing.assert_allclose(trend(x, 63), trend(x / x[50] * 100.0, 63), rtol=1e-9, atol=1e-12)


def test_a_window_with_a_missing_value_has_no_trend() -> None:
    x = np.array([1.0, 2.0, np.nan, 4.0, 5.0, 6.0, 7.0])
    out = trend(x, 3)
    assert np.isnan(out[:5]).all()  # warm-up, then every window holding the NaN
    assert not np.isnan(out[5:]).any()
    assert np.isnan(trend(np.array([1.0, 0.0, 2.0]), 3)).all()  # zero has no logarithm
    assert np.isnan(trend(np.array([1.0, 2.0]), 3)).all()  # shorter than the window
    with pytest.raises(ValueError, match="at least 2"):
        trend(x, 1)


def test_direction_is_up_or_down_past_one_percent() -> None:
    assert direction(FLAT + 1e-9) == "up"
    assert direction(-FLAT - 1e-9) == "down"
    assert direction(FLAT) == "flat"
    assert direction(0.0) == "flat"
    assert direction(float("nan")) is None
