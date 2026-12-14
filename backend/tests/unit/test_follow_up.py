"""Hand vectors for ``app.analysis.follow_up`` (NT4): the exits as the backtester takes them, the
costs, the check-in schedule across weekends, holidays and early closes, and the record."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import numpy as np
import pytest

from app.analysis import follow_up as fu
from app.analysis import setup_history as sh
from app.analysis.volatility import wilson
from app.backtest.strategy import Level
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame
from tests.unit.test_setup_history import frame_of

PCT2 = Level(kind="percent", value=2)
PCT1 = Level(kind="percent", value=1)


def _levels(side: sh.Side = "long") -> tuple[float, float]:
    return fu.levels(100.0, side, PCT1, PCT2, math.nan)


def test_levels_are_the_engines_distances_as_oriented_log_ratios() -> None:
    up, down = _levels()
    assert (up, down) == (pytest.approx(math.log(1.02)), pytest.approx(math.log(0.99)))
    up, down = _levels("short")
    assert (up, down) == (pytest.approx(-math.log(0.98)), pytest.approx(-math.log(1.01)))
    atr = fu.levels(100.0, "long", Level(kind="atr", value=2), None, 1.5)
    assert atr == (math.inf, pytest.approx(math.log(97 / 100)))
    assert fu.levels(100.0, "long", Level(kind="atr", value=2), None, math.nan) == (
        math.inf,
        -math.inf,
    )


def test_a_target_exits_at_its_level() -> None:
    frame = frame_of([(100, 101, 99.5, 100.5), (100.5, 102.5, 100, 102)])
    up, down = _levels()
    r = fu.play(frame, 0, 100.0, up, down, 9, False, "long", sh.Costs())
    assert (r.code, r.exit_bar) == ("target", 1)
    assert r.exit_price == pytest.approx(102.0)
    assert r.gross == pytest.approx(0.02)
    assert r.r_gross == pytest.approx(0.02 / 0.01)
    assert r.worst == pytest.approx(-0.005)
    assert r.best == pytest.approx(0.02)


def test_a_gap_through_the_stop_fills_at_the_open() -> None:
    frame = frame_of([(100, 100.5, 99.5, 100), (97, 98, 96, 97.5)])
    up, down = _levels()
    r = fu.play(frame, 0, 100.0, up, down, 9, False, "long", sh.Costs())
    assert (r.code, r.exit_bar, r.exit_price) == ("stop", 1, pytest.approx(97.0))
    assert r.gross == pytest.approx(-0.03)
    assert r.r_gross == pytest.approx(-3.0)


def test_a_stop_and_a_target_in_one_bar_is_the_stop() -> None:
    frame = frame_of([(100, 100.5, 99.5, 100), (100, 103, 98, 101)])
    up, down = _levels()
    r = fu.play(frame, 0, 100.0, up, down, 9, False, "long", sh.Costs())
    assert (r.code, r.both, r.exit_price) == ("stop", True, pytest.approx(99.0))


def test_the_horizon_exits_at_its_last_close_or_stays_open() -> None:
    frame = frame_of([(100, 100.5, 99.8, 100.2), (100.2, 100.6, 99.9, 100.4), (100, 101, 99, 100)])
    r = fu.play(frame, 0, 100.0, math.inf, -math.inf, 1, True, "long", sh.Costs())
    assert (r.code, r.exit_bar, r.exit_price) == ("neither", 1, pytest.approx(100.4))
    assert r.r_gross is None
    still = fu.play(frame, 0, 100.0, math.inf, -math.inf, 5, False, "long", sh.Costs())
    assert (still.code, still.exit_bar, still.exit_price) == ("open", 2, pytest.approx(100.0))


def test_an_exit_condition_fills_at_the_next_open_unless_a_level_came_first() -> None:
    frame = frame_of(
        [
            (100, 100.5, 99.5, 100),
            (100, 101, 99.8, 100.8),
            (101.2, 101.5, 100.9, 101),
            (99, 99, 98, 98),
        ]
    )
    up, down = _levels()
    r = fu.play(frame, 0, 100.0, up, down, 9, False, "long", sh.Costs(), signal=1)
    assert (r.code, r.exit_bar, r.exit_price) == ("exit", 2, pytest.approx(101.2))
    assert r.best == pytest.approx(0.012)
    # the signal on bar 2: bar 3's open is beyond the stop, a gap: the stop's at that open
    gap = fu.play(frame, 0, 100.0, up, down, 9, False, "long", sh.Costs(), signal=2)
    assert (gap.code, gap.exit_bar, gap.exit_price) == ("stop", 3, pytest.approx(99.0))
    # a signal on the horizon's last bar: its close comes first
    last = fu.play(frame, 0, 100.0, up, down, 1, True, "long", sh.Costs(), signal=1)
    assert (last.code, last.exit_bar) == ("neither", 1)


def test_a_fill_inside_the_entry_bar_takes_the_conservative_extreme() -> None:
    # entered at 100 inside a bar that opened at 103 and reached 103.5: that high came before it
    frame = frame_of([(103, 103.5, 99.6, 100.5), (100.5, 100.8, 100.2, 100.6)])
    up, down = _levels()
    r = fu.play(frame, 0, 100.0, up, down, 1, True, "long", sh.Costs())
    assert r.code == "neither"
    assert r.best == pytest.approx(0.008)  # bar 1's high, not bar 0's 103.5


def test_the_costs_by_hand_gross_and_net() -> None:
    frame = frame_of([(100, 100, 100, 100), (110, 110, 110, 110)])
    half = np.full(2, 0.001)
    costs = sh.Costs(commission=0.002, slippage=0.0005, half_open=half, half_close=half)
    r = fu.play(frame, 0, 100.0, math.inf, -math.inf, 1, True, "long", costs)
    e, x = 100 * (1 + 0.0015), 110 * (1 - 0.0015)
    assert r.gross == pytest.approx(0.10, rel=1e-12)
    assert r.net == pytest.approx((x - e - 0.002 * (e + x)) / 100, rel=1e-12)
    short = fu.play(frame, 0, 100.0, math.inf, -math.inf, 1, True, "short", costs)
    e, x = 100 * (1 - 0.0015), 110 * (1 + 0.0015)
    assert short.gross == pytest.approx(-0.10, rel=1e-12)
    assert short.net == pytest.approx((e - x - 0.002 * (e + x)) / 100, rel=1e-12)


def test_a_dividend_is_paid_to_a_long_and_by_a_short() -> None:
    frame = frame_of([(100, 100, 100, 100), (99, 99, 99, 99), (99, 99, 99, 99)])
    daily = BarFrame.from_columns(
        frame.time, frame.open, frame.high, frame.low, frame.close, [98.01, 99, 99]
    )  # the factor 0.9801 to 1 on day 1: 100 x (1 - 0.9801) = 1.99 paid
    days, amounts = fu.payouts(daily)
    assert days.tolist() == [1]
    assert amounts[0] == pytest.approx(1.99)
    assert fu.payout(days, amounts, 0, 2) == pytest.approx(1.99)
    assert fu.payout(days, amounts, 1, 2) == 0  # entered on the ex-date: none
    r = fu.play(frame, 0, 100.0, math.inf, math.log(0.98), 2, True, "long", sh.Costs())
    paid = fu.with_payout(r, 0.0199, "long", math.log(0.98))
    assert paid.gross == pytest.approx(r.gross + 0.0199)
    assert paid.r_gross == pytest.approx((r.gross + 0.0199) / 0.02)
    assert fu.with_payout(r, 0.0199, "short", math.log(0.98)).gross == pytest.approx(
        r.gross - 0.0199
    )


def test_the_horizon_in_days_counts_sessions_from_the_entrys() -> None:
    days = np.array([10, 10, 11, 11, 13, 13], dtype=np.int64)  # day 12 is a holiday
    sessions = np.array([10, 11, 13, 14], dtype=np.int64)
    assert fu.horizon_end(days, 1, 2, True, sessions) == (3, 11)
    assert fu.horizon_end(days, 1, 3, True, sessions) == (5, 13)
    assert fu.horizon_end(days, 1, 4, True, sessions) == (5, 14)  # ahead of the bars read
    assert fu.horizon_end(days, 1, 4, False) == (4, None)


def _ny(text: str) -> float:
    from zoneinfo import ZoneInfo  # noqa: PLC0415

    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo("America/New_York")).timestamp()


@pytest.mark.parametrize(
    ("fired", "delay", "expected"),
    [
        ("2026-12-09 15:30", "1h", "2026-12-10 10:00"),  # 30 minutes on, 30 the next morning
        ("2026-12-11 15:30", "1h", "2026-12-14 10:00"),  # Friday: over the weekend
        ("2026-12-24 12:30", "1h", "2026-12-28 10:00"),  # an early close (13:00), Christmas
        ("2026-12-09 10:31", "1d", "2026-12-10 16:00"),
        ("2026-12-23 10:31", "1d", "2026-12-24 13:00"),  # its close: the early one
        ("2026-12-09 16:30", "1w", "2026-12-16 16:00"),  # five sessions opening after it
        ("2026-12-22 10:00", "1w", "2026-12-30 16:00"),  # Christmas is no session
    ],
)
def test_check_ins_count_trading_time(fired: str, delay: str, expected: str) -> None:
    _, opens, closes = nyse_hours()
    assert fu.due(_ny(fired), delay, opens, closes) == _ny(expected)


def test_a_coins_check_ins_never_stop() -> None:
    t = datetime(2026, 12, 12, 10, tzinfo=UTC).timestamp()  # a Saturday
    assert fu.due(t, "1h", None, None) == t + 3600
    assert fu.due(t, "1d", None, None) == t + 86_400
    assert fu.due(t, "2w", None, None) == t + 14 * 86_400
    with pytest.raises(ValueError, match="count and m, h, d or w"):
        fu.parse_delay("1y")


def test_the_record_by_hand_and_too_few() -> None:
    nets = np.array([0.02, -0.01, 0.03, 0.0, -0.02, 0.01])
    rs = np.array([2.0, -1.0, 3.0, 0.0, -2.0, 1.0])
    targets = np.array([1.0, 0.0, 1.0, np.nan, 0.0, np.nan])
    few = fu.record(nets, rs, targets, nets, nets, minimum=7, draws=200, seed=0)
    assert few == fu.Record(n=6, too_few=True)
    got = fu.record(nets, rs, targets, nets / 2, nets[:3], minimum=6, draws=500, seed=3)
    assert got.mean_net == pytest.approx(0.005)
    assert got.win_rate == pytest.approx(3 / 6)
    assert got.win_ci == fu.Interval(*wilson(3, 6))
    assert got.hit_rate == pytest.approx(2 / 4)
    assert got.hit_ci == fu.Interval(*wilson(2, 4))
    assert got.mean_r == pytest.approx(0.5)
    assert got.hold == pytest.approx(0.0025)
    assert (got.random, got.random_n) == (pytest.approx(0.04 / 3), 3)
    rng = np.random.default_rng(3)
    means = nets[rng.integers(0, 6, size=(500, 6))].mean(axis=1)
    low, high = np.percentile(means, (2.5, 97.5))
    assert got.mean_ci is not None
    assert (got.mean_ci.low, got.mean_ci.high) == (pytest.approx(low), pytest.approx(high))


def test_the_random_bar_is_each_bar_played_alone() -> None:
    rng = np.random.default_rng(1)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 60)))
    rows = [(c * 0.999, c * 1.006, c * 0.994, c) for c in close]
    frame = frame_of(rows)
    entries = np.arange(1, 50, dtype=np.int64)
    ends = entries + 4
    ups = np.full(len(entries), math.log(1.01))
    downs = np.full(len(entries), math.log(0.99))
    got = fu.random_bar(frame, entries, ends, ups, downs, "long", sh.Costs(commission=0.001))
    alone = [
        fu.play(
            frame, int(e), float(frame.open[e]), ups[0], downs[0], int(e) + 4, True, "long",
            sh.Costs(commission=0.001),
        ).net
        for e in entries
    ]  # fmt: skip
    np.testing.assert_allclose(got, alone, rtol=1e-12, atol=1e-15)
