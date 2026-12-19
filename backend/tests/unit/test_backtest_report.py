"""XY1: the drawdown periods and the rolling statistics of a backtest, against hand vectors, a
scalar loop, the run's own metrics and Agents' rolling Sharpe."""

from __future__ import annotations

import math
from datetime import date, timedelta
from itertools import pairwise
from typing import cast

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.agent.evaluate import rolling
from app.api.backtest import daily_days, drawdown_periods, outside_sessions
from app.backtest import drawdowns as dd
from app.backtest.metrics import _longest_run, compute  # pyright: ignore[reportPrivateUsage]
from app.backtest.rolling import (
    padded,
    rolling_sharpe,
    rolling_volatility,
    session_closes,
)
from app.data.bar_service import BarService
from app.errors import NoDataError
from app.models.bars import FloatArray
from app.models.symbols import SymbolInfo

EPOCH = date(1970, 1, 1).toordinal()

CAPITAL = 100.0


def _p(start: int, trough: int, recovery: int | None, depth: float) -> dd.Period:
    return dd.Period(start, trough, recovery, depth)


# --- the periods by hand --------------------------------------------------------------------------


def test_a_period_that_recovers_and_one_that_does_not() -> None:
    # Points: 0 capital 100, 1: 110 (peak), 2: 99, 3: 88 (trough), 4: 110 (back), 5: 120, 6: 90.
    equity = np.array([110.0, 99.0, 88.0, 110.0, 120.0, 90.0])
    assert dd.periods(equity, CAPITAL) == [_p(1, 3, 4, 88 / 110 - 1), _p(5, 6, None, 90 / 120 - 1)]


def test_the_capital_is_the_first_peak() -> None:
    equity = np.array([90.0, 80.0, 100.0])
    assert dd.periods(equity, CAPITAL) == [_p(0, 2, 3, 80 / 100 - 1)]


def test_an_equal_trough_takes_the_first_and_an_equal_depth_the_earlier_period() -> None:
    equity = np.array([90.0, 95.0, 90.0, 100.0, 90.0, 100.0])
    found = dd.periods(equity, CAPITAL)
    assert found == [_p(0, 1, 4, 90 / 100 - 1), _p(4, 5, 6, 90 / 100 - 1)]
    assert dd.deepest(found) == found


def test_a_flat_or_rising_curve_has_no_period() -> None:
    assert dd.periods(np.full(5, CAPITAL), CAPITAL) == []
    assert dd.periods(np.array([101.0, 102.0, 103.0]), CAPITAL) == []


def test_a_debt_is_kept_below_minus_100_percent() -> None:
    (p,) = dd.periods(np.array([50.0, -20.0, 10.0]), CAPITAL)
    assert p == _p(0, 2, None, -20 / 100 - 1)


def test_deepest_keeps_five_deepest_first() -> None:
    found = [_p(i, i, i + 1, -0.01 * i) for i in range(1, 9)]
    assert [p.depth for p in dd.deepest(found)] == [-0.08, -0.07, -0.06, -0.05, -0.04]


def test_trading_days_count_the_sessions_after_the_first_day_up_to_the_last() -> None:
    sessions = np.array([10, 11, 14, 15, 16])  # a weekend between 11 and 14
    assert dd.trading_days(sessions, 11, 14) == 1
    assert dd.trading_days(sessions, 10, 16) == 4
    assert dd.trading_days(sessions, 12, 13) == 0  # both days off
    assert dd.trading_days(sessions, 14, 14) == 0


# --- the periods against a scalar loop and the run's metrics --------------------------------------


def _scalar(equity: list[float], capital: float) -> list[dd.Period]:
    """The golden model: one pass, one point at a time."""
    out: list[dd.Period] = []
    peak, peak_at = capital, 0
    low, low_at, under = 0.0, 0, False
    for k, value in enumerate([capital, *equity]):
        if value >= peak:
            if under:
                out.append(dd.Period(peak_at, low_at, k, low))
                under = False
            peak, peak_at = value, k
            continue
        depth = value / peak - 1
        if not under or depth < low:
            low, low_at = depth, k
        under = True
    if under:
        out.append(dd.Period(peak_at, low_at, None, low))
    return out


#: Quarter steps from -50 to 300: equal values (ties, exact recoveries) come up often.
curves = st.lists(st.integers(-200, 1200).map(lambda i: i / 4), min_size=1, max_size=80)


@settings(max_examples=300, deadline=None)
@given(curves)
def test_the_periods_match_the_scalar_model(values: list[float]) -> None:
    got = dd.periods(np.array(values), CAPITAL)
    want = _scalar(values, CAPITAL)
    assert [(p.start, p.trough, p.recovery) for p in got] == [
        (p.start, p.trough, p.recovery) for p in want
    ]
    np.testing.assert_allclose(
        [p.depth for p in got], [p.depth for p in want], rtol=1e-9, atol=1e-12
    )


@settings(max_examples=300, deadline=None)
@given(curves)
def test_the_deepest_period_is_the_max_drawdown_and_the_periods_do_not_overlap(
    values: list[float],
) -> None:
    equity: FloatArray = np.array(values)
    found = dd.periods(equity, CAPITAL)
    m = compute(equity, [], np.zeros(len(equity), dtype=bool), 1.0, 252.0, CAPITAL)
    if not found:
        assert m.max_drawdown == 0.0
        return
    assert dd.deepest(found)[0].depth == m.max_drawdown
    longest = max((p.recovery or len(equity) + 1) - p.start - 1 for p in found)
    assert (
        longest
        == m.max_drawdown_bars
        == _longest_run(equity / np.maximum.accumulate(np.concatenate(([CAPITAL], equity)))[1:] < 1)
    )
    for a, b in pairwise(found):
        assert a.recovery is not None
        assert a.start < a.trough < a.recovery <= b.start


# --- the rolling statistics ----------------------------------------------------------------------


def test_agents_rolling_is_the_shared_function_with_its_defaults() -> None:
    r = np.random.default_rng(3).normal(0, 0.01, 120)
    np.testing.assert_array_equal(rolling(r), rolling_sharpe(r, 63))


def test_the_rolling_sharpe_against_a_scalar_loop() -> None:
    r = np.random.default_rng(5).normal(0.0004, 0.012, 90)
    w, periods, rf = 20, 252, 4.0
    rf_p = (1 + rf / 100) ** (1 / periods) - 1
    for ddof in (0, 1):
        want = [
            (sum(x) / w - rf_p) / _sd(x, ddof) * math.sqrt(periods)
            for x in (list(r[i - w : i]) for i in range(w, len(r) + 1))
        ]
        got = rolling_sharpe(r, w, periods=periods, ddof=ddof, risk_free_pct=rf)
        np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-12)
        vol = [_sd(list(r[i - w : i]), ddof) * math.sqrt(periods) for i in range(w, len(r) + 1)]
        got_vol = rolling_volatility(r, w, periods=periods, ddof=ddof)
        np.testing.assert_allclose(got_vol, vol, rtol=1e-9, atol=1e-12)


def _sd(x: list[float], ddof: int) -> float:
    mean = sum(x) / len(x)
    return math.sqrt(sum((v - mean) ** 2 for v in x) / (len(x) - ddof))


def test_a_flat_window_has_no_sharpe_and_a_short_series_none() -> None:
    r = np.zeros(10)
    assert np.isnan(rolling_sharpe(r, 5, flat=math.nan)).all()
    assert (rolling_sharpe(r, 5) == 0).all()  # Agents' 0
    assert rolling_sharpe(r, 11).size == 0
    assert rolling_volatility(r, 11).size == 0


def test_session_closes_and_padding() -> None:
    days = np.array([5, 5, 5, 6, 6, 9])
    assert session_closes(days).tolist() == [2, 4, 5]
    assert padded(np.array([1.0, math.nan]), 4) == [None, None, 1.0, None]


@pytest.mark.parametrize("window", [2, 7])
def test_a_rolling_value_reads_only_the_window_before_it(window: int) -> None:
    r = np.random.default_rng(11).normal(0, 0.01, 30)
    cut = rolling_sharpe(r[:20], window)
    np.testing.assert_array_equal(rolling_sharpe(r, window)[: len(cut)], cut)


# ------------------------------------------- drawdowns-rolling.md, the worked example (XY1)

#: 2-12 January 2024 on the NYSE, a bar a session.
JANUARY = ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08", "2024-01-09",
           "2024-01-10", "2024-01-11", "2024-01-12"]  # fmt: skip


def test_the_learn_pages_worked_example() -> None:
    equity = np.array([110, 99, 88, 104, 121, 115, 121, 126, 113.4])
    days = np.array([date.fromisoformat(d).toordinal() - EPOCH for d in JANUARY])
    aapl = SymbolInfo(symbol="AAPL", display="AAPL", name="Apple", type="stock", group="US",
                      exchange="NASDAQ", currency="USD", timezone="America/New_York")  # fmt: skip
    rows = [
        (p.start, p.trough, p.recovery, round(p.depth, 4), p.trading_days_down,
         p.trading_days_to_recover, p.trading_days, p.calendar_days_to_recover)
        for p in drawdown_periods(equity, 100.0, JANUARY, days, aapl)
    ]  # fmt: skip
    assert rows == [
        ("2024-01-02", "2024-01-04", "2024-01-08", -0.2, 2, 2, 4, 4),  # a weekend in the recovery
        ("2024-01-11", "2024-01-12", None, -0.1, 1, None, 1, None),
        ("2024-01-08", "2024-01-09", "2024-01-10", -0.0496, 1, 1, 2, 1),
    ]
    r = np.array([0.01, -0.005, 0.02])
    assert round(float(r.mean()), 6) == 0.008333
    assert round(float(r.std(ddof=1)), 6) == 0.012583
    assert round(float(rolling_sharpe(r, 3)[0]), 2) == 10.51
    assert round(float(rolling_volatility(r, 3)[0]), 4) == 0.1997
    assert round(float(rolling_sharpe(r, 3, ddof=0)[0]), 2) == 12.88
    assert round((1.04 ** (1 / 252) - 1) * 100, 4) == 0.0156
    assert round(float(rolling_sharpe(r, 3, risk_free_pct=4)[0]), 2) == 10.32


def test_days_before_the_calendar_count_the_runs_own_sessions() -> None:
    """The NYSE calendar starts in 1990: a period of 1987 counts the run's own bar days."""
    days_1987 = ["1987-01-02", "1987-01-05", "1987-01-06", "1987-01-07", "1987-01-08",
                 "1987-01-09", "1987-01-12", "1987-01-13", "1987-01-14"]  # fmt: skip
    equity = np.array([110, 99, 88, 104, 121, 115, 121, 126, 113.4])
    days = np.array([date.fromisoformat(d).toordinal() - EPOCH for d in days_1987])
    aapl = SymbolInfo(symbol="AAPL", display="AAPL", name="Apple", type="stock", group="US",
                      exchange="NASDAQ", timezone="America/New_York")  # fmt: skip
    first = drawdown_periods(equity, 100.0, days_1987, days, aapl)[0]
    assert (first.trading_days_down, first.trading_days_to_recover, first.trading_days) == (2, 2, 4)
    assert first.calendar_days_to_recover == 2


def test_a_weekly_run_before_the_calendar_counts_the_daily_bars_then_weekdays() -> None:
    """XY18: a week is not a session. Outside the calendar a weekly run counts the symbol's daily
    bar days, and before the first of them every weekday (holidays counted)."""
    mondays = [date(1929, 1, 7) + timedelta(weeks=k) for k in range(9)]
    weeks = [d.isoformat() for d in mondays]
    days = np.array([d.toordinal() - EPOCH for d in mondays])
    equity = np.array([110, 99, 88, 104, 121, 115, 121, 126, 113.4])
    aapl = SymbolInfo(symbol="AAPL", display="AAPL", name="Apple", type="stock", group="US",
                      exchange="NASDAQ", timezone="America/New_York")  # fmt: skip
    # Daily bars from the 4th week on, with a holiday (Wednesday of that week) missing.
    from_day = int(days[3])
    daily = np.array([d for d in range(from_day, int(days[-1]) + 1) if (d + 3) % 7 < 5])
    daily = np.delete(daily, 2)
    outside = outside_sessions(days, daily)
    first = drawdown_periods(equity, 100.0, weeks, days, aapl, outside)[0]
    # Down from week 0 to week 2: two weeks of weekdays. Back up by week 4: four weekdays, then
    # the daily bars of week 3 (its Wednesday a holiday, missing) and week 4's Monday.
    assert (first.trading_days_down, first.trading_days_to_recover) == (10, 4 + 4 + 1)
    later = drawdown_periods(equity, 100.0, weeks, days, aapl, outside)[1]
    # Week 7 to week 8 on the daily bars: no holiday there, five sessions.
    assert later.trading_days_down == 5
    weekly = drawdown_periods(equity, 100.0, weeks, days, aapl)[0]
    assert weekly.trading_days_down == 2  # the old count: the weeks themselves


def test_daily_bars_that_cannot_be_read_count_weekdays_and_never_fail_the_run() -> None:
    """A monthly run of 1927 with no daily bars to read (offline, a breaker open): the days are
    weekdays, and the backtest goes on."""

    class NoDaily:
        def get_bars(self, *_: object, **__: object) -> object:
            raise NoDataError("no daily bars")

    aapl = SymbolInfo(symbol="AAPL", display="AAPL", name="Apple", type="stock", group="US",
                      exchange="NASDAQ", timezone="America/New_York")  # fmt: skip
    got = daily_days(cast(BarService, NoDaily()), aapl, None)
    assert got.size == 0
    first = date(1927, 1, 3).toordinal() - EPOCH  # a Monday
    days = np.array([first, first + 14])
    assert outside_sessions(days, got).tolist() == [
        first + k for k in (0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 14)
    ]
