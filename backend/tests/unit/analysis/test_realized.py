"""Hand vectors of ``app.analysis.realized`` (E6): the realized variance of a session, which
sessions count, the value known at a bar, and the HAR-RV forecast's warm-up."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import realized
from app.analysis import volatility as vol
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame
from tests.golden.realized_models import daily_from, five_minute_bars

DAY = SECONDS_PER_DAY
STEP = realized.STEP_S


def calendar(slots: list[int], first_day: int = 100) -> realized.Calendar:
    """Sessions on consecutive days, each opening 1,000 s into its day with ``slots`` 5m slots."""
    days = np.arange(first_day, first_day + len(slots), dtype=np.int64)
    opens = days * DAY + 1000
    return days, opens, opens + STEP * np.array(slots, dtype=np.int64)


def bars(_cal: realized.Calendar, sessions: dict[int, list[tuple[int, float, float]]]) -> BarFrame:
    """``sessions``: day -> (slot, open, close) of each of its bars."""
    rows = [
        (d * DAY + 1000 + STEP * slot, o, c, d)  # as ``calendar`` opens its sessions
        for d, held in sessions.items()
        for slot, o, c in held
    ]
    frame = BarFrame.from_columns(
        [r[0] for r in rows], [r[1] for r in rows], *([[r[2] for r in rows]] * 3)
    )
    return frame.with_session(np.array([r[3] for r in rows], dtype=np.int64))


FOUR = [(0, 100.0, 101.0), (1, 101.0, 100.0), (2, 100.5, 102.0), (3, 102.0, 101.0)]
NEXT = [(0, 102.0, 103.0), (1, 103.0, 102.0), (2, 102.0, 104.0), (3, 104.0, 103.0)]


def sq(a: float, b: float) -> float:
    return math.log(a / b) ** 2


def test_the_realized_variance_of_a_session_by_hand() -> None:
    cal = calendar([4, 4, 2])
    half = [(0, 103.0, 105.0), (1, 105.0, 104.0)]
    five = bars(cal, {100: FOUR, 101: NEXT, 102: half})
    rv = realized.daily_rv(five, np.array([100, 101, 102]), cal)
    assert math.isnan(rv[0])  # no session before it: no overnight move
    # The night (101 -> 102), the first bar's own move, then close to close.
    by_hand = sq(102, 101) + sq(103, 102) + sq(102, 103) + sq(104, 102) + sq(103, 104)
    assert rv[1] == pytest.approx(by_hand, rel=1e-12)
    # A half day (2 slots) sums its own bars and is not scaled; its night is flat here.
    assert rv[2] == pytest.approx(sq(103, 103) + sq(105, 103) + sq(104, 105), rel=1e-12)
    # Only the closes inside a session count: the bar's open in the middle (100.5) is not read.
    again = bars(cal, {100: [(0, 100.0, 101.0), (1, 55.0, 100.0), (2, 1.0, 102.0), (3, 9.0, 101.0)],
                       101: NEXT})  # fmt: skip
    assert realized.daily_rv(again, np.array([101]), cal)[0] == rv[1]


def test_the_squared_returns_telescope_to_the_days_move() -> None:
    cal = calendar([4, 4])
    five = bars(cal, {100: FOUR, 101: NEXT})
    moves = [math.log(102 / 101), math.log(103 / 102), math.log(102 / 103), math.log(104 / 102)]
    moves.append(math.log(103 / 104))
    assert sum(moves) == pytest.approx(math.log(103 / 101))  # close to close, 5m bar to 5m bar
    assert realized.daily_rv(five, np.array([101]), cal)[0] == pytest.approx(
        sum(m * m for m in moves)
    )


def full(o: float, slots: int = 20) -> list[tuple[int, float, float]]:
    return [(k, o + k, o + k + 1) for k in range(slots)]


@pytest.mark.parametrize(
    ("kept", "counts"),
    [
        (range(20), True),
        (range(1, 19), True),  # 18 of 20 slots: 90 %, the first and the last in the edge slots
        ([*range(9), *range(11, 20)], True),  # 18 of 20, a hole in the middle
        (range(2, 20), False),  # the first bar after the first two slots
        (range(18), False),  # the last bar before the last two slots: the session still trades
        ([*range(8), *range(11, 20)], False),  # 17 of 20: under 90 %
    ],
)
def test_which_sessions_count(kept: list[int], counts: bool) -> None:
    cal = calendar([20, 20, 20])
    day = [bar for bar in full(200.0) if bar[0] in kept]
    five = bars(cal, {100: full(100.0), 101: day, 102: full(300.0)})
    rv = realized.daily_rv(five, np.array([100, 101, 102]), cal)
    assert np.isfinite(rv[1]) == counts
    # The day after needs only the closing bar of this one (its last bar in the last two slots).
    assert np.isfinite(rv[2]) == (max(kept) >= 18)


def test_a_session_after_a_missing_one_and_bars_outside_the_calendar() -> None:
    cal = calendar([4, 4, 4, 4])
    late = [(4, 50.0, 60.0), (9, 60.0, 70.0)]  # after the close: not regular bars
    five = bars(cal, {100: FOUR + late, 102: NEXT, 103: FOUR, 999: FOUR})
    rv = realized.daily_rv(five, np.array([100, 101, 102, 103, 999, 5]), cal)
    # 102 follows a session without bars: its night would hold two days. 103 follows 102.
    assert np.isnan(rv[[0, 1, 2, 4, 5]]).all()
    assert rv[3] == pytest.approx(
        sq(100, 103) + sq(101, 100) + sq(100, 101) + sq(102, 100) + sq(101, 102)
    )


def test_no_sessions_no_bars_and_no_calendar() -> None:
    cal = calendar([4, 4])
    five = bars(cal, {100: FOUR, 101: NEXT})
    days = np.array([100, 101])
    assert np.isnan(realized.daily_rv(five.with_session(None), days, cal)).all()
    assert np.isnan(realized.daily_rv(BarFrame.empty(), days, cal)).all()
    none = np.empty(0, np.int64)
    empty = (none, none, none)
    assert np.isnan(realized.daily_rv(five, days, empty)).all()
    assert len(realized.daily_rv(five, np.empty(0, np.int64), cal)) == 0


def test_the_value_known_at_a_bar_is_one_bar_old_at_most() -> None:
    nan = math.nan
    x = np.array([nan, 1.0, nan, nan, 4.0, nan])
    np.testing.assert_array_equal(realized.known(x), [nan, 1.0, 1.0, nan, 4.0, 4.0])
    np.testing.assert_array_equal(x[[1, 4]], [1.0, 4.0])  # the input is left alone
    assert len(realized.known(np.empty(0))) == 0


def test_the_window_is_the_root_of_the_mean_and_a_nan_day_blanks_it() -> None:
    rv = np.array([4.0, 16.0, math.nan, 4.0, 4.0])
    np.testing.assert_array_equal(
        realized.sigma_window(rv, 2), [math.nan, math.sqrt(10), math.nan, math.nan, 2.0]
    )


def rv_series(sessions: int, seed: int = 5) -> np.ndarray:
    cal = nyse_hours()
    first = int(np.searchsorted(cal[0], 18_995))
    five = five_minute_bars(cal, first, sessions, seed)
    return realized.daily_rv(five, daily_from(five).time // DAY, cal)


def test_the_har_rv_design_and_warm_up() -> None:
    rv = rv_series(120)
    x, y = realized.har_design(rv, 5)
    assert x.shape == (120, 4)
    assert (x[:, 0] == 1).all()
    t = 60
    assert x[t, 1] == pytest.approx(math.log(rv[t]))
    assert x[t, 2] == pytest.approx(math.log(rv[t - 4 : t + 1].mean()))
    assert x[t, 3] == pytest.approx(math.log(rv[t - 21 : t + 1].mean()))
    assert y[t] == pytest.approx(math.log(rv[t + 1 : t + 6].mean()))
    # Day 0 has no night, so the monthly mean exists from day 22; the last 5 days have no outcome.
    assert np.isnan(x[:22, 3]).all()
    assert np.isfinite(x[22:, 3]).all()
    assert np.isnan(y[-5:]).all()
    assert np.isfinite(y[:-5]).all()
    # 120 days: a day ahead is fitted (60 pairs by bar 100), a week ahead never (150 pairs).
    day, week = realized.har_series(rv, 1), realized.har_series(rv, 5)
    assert np.isnan(day[:100]).all()
    assert np.isfinite(day[100:]).all()
    assert np.isnan(week).all()
    assert (day[100:] > 0).all()


def test_a_nan_day_blanks_the_features_that_hold_it_and_nothing_else() -> None:
    rv = rv_series(400)
    broken = rv.copy()
    broken[300] = math.nan
    x, _ = realized.har_design(broken, 1)
    assert np.isnan(x[300:322, 3]).all()
    assert np.isfinite(x[322:, 3]).all()
    assert np.isnan(x[300:305, 2]).all()
    assert np.isfinite(x[305:, 2]).all()
    out, clean = realized.har_series(broken, 1), realized.har_series(rv, 1)
    assert np.isnan(out[300:322]).all()
    assert np.isfinite(out[322:]).all()
    np.testing.assert_array_equal(out[:300], clean[:300])  # the past does not move


def test_the_cone_of_the_realized_variance() -> None:
    cal = nyse_hours()
    first = int(np.searchsorted(cal[0], 18_995))
    five = five_minute_bars(cal, first, 900, 21)
    daily = daily_from(five)
    rv = realized.daily_rv(five, daily.time // DAY, cal)
    c = realized.cone(daily, rv)
    assert c is not None
    assert c.estimator == "realized_5m"
    assert [h.label for h in c.horizons] == ["week", "month", "quarter", "half", "year"]
    week, month = c.horizons[0], c.horizons[1]
    # Today's value is the root of the mean of the last h realized variances.
    assert week.current == pytest.approx(math.sqrt(rv[-week.bars :].mean()))
    assert week.ci[0] < week.current < week.ci[1]
    assert week.percentiles[0] <= week.current <= week.percentiles[-1]
    # A forecast needs 30 non-overlapping outcomes: 900 days give a week and a month, not a year.
    assert week.forecast is not None
    assert month.forecast is not None
    assert c.horizons[-1].forecast is None
    f = month.forecast
    assert f.low < f.median < f.high
    assert f.coverage is not None
    assert 0.5 < f.coverage <= 1
    assert f.qlike is not None
    assert f.qlike_naive is not None
    assert f.qlike < f.qlike_naive
    # The scores are against the realized variance of the next month.
    names = {s.estimator for s in c.scores}
    assert names == {*vol.hv.ESTIMATORS, "realized_5m", "har_rv"}
    by = {s.estimator: s for s in c.scores}
    assert by["realized_5m"].bias is None
    assert by["yang_zhang"].bias is not None
    assert by["har_rv"].qlike < by["close"].qlike
    assert c.squeeze is not None
    assert c.squeeze.bars == month.bars


def test_the_cone_needs_a_value_today_and_enough_windows() -> None:
    cal = nyse_hours()
    first = int(np.searchsorted(cal[0], 18_995))
    five = five_minute_bars(cal, first, 60, 3)
    daily = daily_from(five)
    rv = realized.daily_rv(five, daily.time // DAY, cal)
    assert realized.cone(daily.take(slice(0, 15)), rv[:15]) is None  # under 20 windows
    assert realized.cone(daily, rv) is not None
    blank = rv.copy()
    blank[-1] = math.nan
    assert realized.cone(daily, blank) is None  # no value at the origin: the caller steps back
