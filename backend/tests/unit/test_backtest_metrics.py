"""B1: the metrics against known series, and the profile's market arrays (cap periods, session)."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.backtest.engine import Settings, Trade
from app.backtest.market import cap_periods, first_bar, session_flags
from app.backtest.metrics import bar_returns, buy_and_hold, compute, trade_stats
from app.models.bars import BarFrame, Interval, date_to_ts
from app.models.symbols import SymbolInfo


def trade(pnl: float, ret: float, r: float | None = None) -> Trade:
    return Trade(1, 0, 1.0, 1, 1.0, "exit", 1, pnl, ret, r, 0.0, 0.0)


def test_a_single_drawdown() -> None:
    equity = np.array([100.0, 120, 90, 100, 130])
    m = compute(equity, [], np.zeros(5, dtype=np.bool_), 1.0, 4.0, capital=100)
    assert m.total_return == pytest.approx(0.3)
    assert m.net_profit == pytest.approx(30)
    # Five bar returns at four bars a year span 1.25 years; the first to the last bar only 1 (V1a-8).
    assert m.cagr == pytest.approx(1.3**0.8 - 1)
    assert m.max_drawdown == pytest.approx(90 / 120 - 1)
    assert m.max_drawdown_bars == 2  # 90 and 100 are under the peak of 120
    assert m.calmar == pytest.approx((1.3**0.8 - 1) / 0.25)
    curve = np.concatenate(([100.0], equity))  # from the capital: the first bar's return too
    r = curve[1:] / curve[:-1] - 1
    assert m.sharpe == pytest.approx(r.mean() / r.std(ddof=1) * 2)
    assert m.sortino == pytest.approx(r.mean() / math.sqrt(np.mean(np.minimum(r, 0) ** 2)) * 2)
    assert m.volatility == pytest.approx(r.std(ddof=1) * 2)
    assert (m.trades, m.win_rate, m.profit_factor, m.expectancy, m.avg_r) == (
        0,
        None,
        None,
        None,
        None,
    )


def test_a_ruin_keeps_its_debt_and_the_returns_the_deflated_sharpe_reads() -> None:
    """V1a-3: an equity under 0 (a short gapped through its stop) is kept, a debt: -150 %, a
    drawdown under -100 %, no CAGR; the returns are ``bar_returns`` (0 once ruined), the series
    the PSR, the DSR and the bootstraps read."""
    equity = np.array([100.0, 99.95, -50.175, -50.175, -50.175])
    m = compute(equity, [], np.zeros(5, dtype=np.bool_), 1.0, 252.0, capital=100)
    assert m.total_return == pytest.approx(-1.50175)
    assert m.max_drawdown == pytest.approx(-1.50175)
    assert m.cagr is None
    r = bar_returns(equity, 100)
    np.testing.assert_allclose(r, [0, -0.0005, -50.175 / 99.95 - 1, 0, 0])
    assert m.sharpe == pytest.approx(r.mean() / r.std(ddof=1) * math.sqrt(252))


def test_an_equity_ruined_at_exactly_zero_has_its_returns() -> None:
    # Before V1a-3 the metrics divided by the 0 (a NaN return): no volatility, no Sharpe.
    equity = np.array([100.0, 50.0, 0.0, 0.0])
    m = compute(equity, [], np.zeros(4, dtype=np.bool_), 1.0, 252.0, capital=100)
    r = bar_returns(equity, 100)
    np.testing.assert_array_equal(r, [0, -0.5, -1, 0])
    assert m.volatility == pytest.approx(r.std(ddof=1) * math.sqrt(252))
    assert m.sharpe is not None


def test_a_constant_return_has_no_sharpe_and_two_years_compound() -> None:
    equity = 100 * 1.01 ** np.arange(9, dtype=np.float64)  # 1 % a bar from a capital of 100/1.01
    # Two years from the first bar to the last (8 steps at 4 a year): 9 returns over 2.25 years.
    m = compute(equity, [], np.ones(9, dtype=np.bool_), 2.0, 4.0, capital=100 / 1.01)
    assert m.sharpe is None  # no deviation
    assert m.sortino is None  # no losing bar
    assert m.cagr == pytest.approx(1.01**4 - 1)
    assert m.max_drawdown == 0
    assert m.calmar is None
    assert m.exposure == 1


def test_trade_statistics() -> None:
    trades = [trade(30, 0.3, 3.0), trade(-10, -0.1, -1.0), trade(-5, -0.05), trade(20, 0.2)]
    m = compute(np.array([100.0, 135]), trades, np.array([True, False]), 1.0, 1.0, capital=100)
    assert m.win_rate == 0.5
    assert m.profit_factor == pytest.approx(50 / 15)
    assert m.expectancy == pytest.approx(0.0875)
    assert m.avg_r == pytest.approx(1.0)  # over the trades with a stop
    assert m.exposure == 0.5


def test_buy_and_hold_pays_both_fills() -> None:
    opens, closes = np.array([10.0, 11, 12]), np.array([10.5, 11.5, 12.0])
    e, *_ = buy_and_hold(opens, closes, Settings(capital=1000, cost=0.001))
    assert e.tolist() == pytest.approx(
        [1000 - 1 + 50, 1000 - 1 + 150, 1000 - 1 + 200 - 0.001 * 1200]
    )
    # B3: whole units, slippage (1 % and 10 % of the bar before's range), so much a unit and a fill.
    costs = Settings(capital=1000, cost=0.001, per_unit=0.01, per_fill=1, slippage=0.01)
    e, units_held, buy_at, sell_at = buy_and_hold(
        opens, closes, replace(costs, slippage_range=0.1), whole_units=True, spreads=(2.0, 3.0)
    )
    buy = 10 * 1.01 + 0.1 * 2  # 10.3
    units = 97  # 1000 / 10.3 = 97.08, rounded down
    cash = 1000 - units * buy - (0.001 * units * buy + 0.01 * units + 1)
    sell = 12 * 0.99 - 0.1 * 3  # 11.58
    assert (units_held, buy_at, sell_at) == (units, pytest.approx(buy), pytest.approx(sell))
    assert e.tolist() == pytest.approx(
        [
            cash + units * 10.5,
            cash + units * 11.5,
            cash + units * sell - (0.001 * units * sell + 0.01 * units + 1),
        ]
    )


def _days(*days: date) -> BarFrame:
    t = [date_to_ts(d) for d in days]
    return BarFrame.from_columns(t, *([np.ones(len(t))] * 4))


def test_buy_and_hold_without_a_whole_unit_keeps_the_capital() -> None:
    dear = Settings(capital=1000, cost=0.001, per_fill=5)
    e, units, _, _ = buy_and_hold(
        np.array([2000.0, 2100]), np.array([2050.0, 2200]), dear, whole_units=True
    )
    assert units == 0
    assert e.tolist() == [1000, 1000]  # nothing bought, nothing paid


def test_cap_periods() -> None:
    f = _days(
        date(2024, 1, 5), date(2024, 1, 8), date(2024, 1, 31), date(2024, 2, 1), date(2025, 1, 2)
    )
    assert len(set(cap_periods(f, Interval.D1, "day").tolist())) == 5
    week = cap_periods(f, Interval.D1, "week").tolist()
    assert week[0] != week[1]  # Friday and the next Monday
    month = cap_periods(f, Interval.D1, "month").tolist()
    assert month[1] == month[2] != month[3]
    year = cap_periods(f, Interval.D1, "year").tolist()
    assert year[:4] == [year[0]] * 4 != year[4:]


US = SymbolInfo.model_validate(
    {"symbol": "X", "display": "X", "name": "X", "type": "stock", "group": "Stocks",
     "exchange": "NASDAQ", "currency": "USD", "timezone": "America/New_York"}
)  # fmt: skip


def _fifteen(day: date, sessions: int = 1) -> BarFrame:
    """15m bars of a regular US session (09:30-16:00 = 14:30-21:00 UTC in January)."""
    times: list[int] = []
    session: list[int] = []
    for k in range(sessions):
        base = date_to_ts(day) + k * 86_400 + 14 * 3600 + 30 * 60
        times += [base + 900 * i for i in range(26)]
        session += [date_to_ts(day) // 86_400 + k] * 26
    f = BarFrame.from_columns(times, *([np.ones(len(times))] * 4))
    return f.with_session(np.asarray(session, dtype=np.int64))


def test_the_session_end_of_15m_bars() -> None:
    f = _fifteen(date(2024, 1, 3), sessions=2)  # a Wednesday and a Thursday
    end, no_entry, first = session_flags(f, Interval.MIN15, US, 15)
    assert np.flatnonzero(end).tolist() == [25, 51]  # the 15:45 bars end at 16:00
    assert np.flatnonzero(no_entry).tolist() == [24, 25, 50, 51]  # fills at 15:45 or later
    assert np.flatnonzero(first).tolist() == [26]
    fri = US.model_copy(update={"friday_hours": "09:30-13:00"})
    end_fri, _, _ = session_flags(_fifteen(date(2024, 1, 5)), Interval.MIN15, fri, 15)
    assert np.flatnonzero(end_fri).tolist()[0] == 13  # 12:45 ends at 13:00


def test_an_early_close_ends_the_session_at_13() -> None:
    # The day after Thanksgiving 2024: the NYSE closes at 13:00 New York (exchange_calendars).
    end, no_entry, _ = session_flags(_fifteen(date(2024, 11, 29)), Interval.MIN15, US, 15)
    assert np.flatnonzero(end).tolist()[0] == 13  # the 12:45 bar ends at 13:00
    assert np.flatnonzero(no_entry).tolist()[0] == 12  # fills at 12:45 or later
    # The universe's own hours, when it gives them, come first.
    own = US.model_copy(update={"cash_hours": "09:30-16:00"})
    end_own, _, _ = session_flags(_fifteen(date(2024, 11, 29)), Interval.MIN15, own, 15)
    assert np.flatnonzero(end_own).tolist() == [25]


def test_no_session_end_for_daily_bars_or_24_hour_markets() -> None:
    f = _fifteen(date(2024, 1, 3))
    fx = US.model_copy(update={"session_start": "17:00"})
    for flags in (session_flags(f, Interval.MIN15, fx, 15), session_flags(f, Interval.D1, US, 15)):
        assert not any(a.any() for a in flags)


def test_a_huge_short_gain_has_no_annual_return() -> None:
    m = compute(np.array([100.0, 1e6]), [], np.zeros(2, dtype=np.bool_), 1e-6, 1e6, capital=100)
    assert m.cagr is None
    assert m.total_return == pytest.approx(9999)


def test_a_start_date_is_a_session_date() -> None:
    # A futures session of 2024-03-05 opens at 18:00 New York on 03-04 (23:00 UTC).
    day = date_to_ts(date(2024, 3, 5)) // 86_400
    times = [date_to_ts(date(2024, 3, 4)) + 23 * 3600 + 3600 * i for i in range(4)]
    f = BarFrame.from_columns(times, *([np.ones(4)] * 4)).with_session(
        np.array([day - 1, day, day, day], dtype=np.int64)
    )
    assert first_bar(f, Interval.H1, date(2024, 3, 5)) == 1
    assert first_bar(_days(date(2024, 3, 4), date(2024, 3, 5)), Interval.D1, date(2024, 3, 5)) == 1


def _closed(side: int, ret: float, pnl: float, bars: int) -> Trade:
    return Trade(
        side=side,
        entry_index=0,
        entry_price=1.0,
        exit_index=bars,
        exit_price=1.0,
        reason="exit",
        bars=bars,
        pnl=pnl,
        ret=ret,
        r_multiple=None,
        mae=0.0,
        mfe=0.0,
    )


def test_trade_stats_by_hand() -> None:
    trades = [
        _closed(1, 0.10, 1_000.0, 4),
        _closed(-1, -0.05, -550.0, 2),
        _closed(1, 0.02, 209.0, 6),
        _closed(1, 0.0, 0.0, 1),  # flat: not a win (as in ``compute``)
    ]
    s = trade_stats(trades)
    assert (s.trades, s.net_profit) == (4, pytest.approx(659.0))
    assert s.win_rate == 0.5
    assert s.profit_factor == pytest.approx(1_209 / 550)
    assert s.avg_return == pytest.approx(0.0175)
    assert (s.avg_win, s.avg_loss) == (pytest.approx(0.06), pytest.approx(-0.025))
    assert (s.best, s.worst, s.avg_bars) == (0.10, -0.05, 3.25)
    longs = trade_stats([t for t in trades if t.side == 1])
    assert (longs.trades, longs.profit_factor, longs.avg_loss) == (3, None, 0.0)  # no losing pnl
    none = trade_stats([])
    assert none.trades == 0
    assert none.net_profit == 0
    assert none.win_rate is none.avg_return is none.best is none.avg_bars is None
    # The same win rate, profit factor and average return as the run's metrics.
    m = compute(np.array([1e4, 1e4]), trades, np.zeros(2, dtype=np.bool_), 1.0, 252.0, 1e4)
    assert (s.win_rate, s.profit_factor, s.avg_return) == (
        m.win_rate,
        m.profit_factor,
        pytest.approx(m.expectancy),
    )
