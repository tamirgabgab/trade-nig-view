"""LP11: every number in Phase LP's learn pages' worked examples, computed by the app's own code.

A page that quotes a number this file does not check is a page that can drift; each test names the
page and the lines it holds.
"""

from __future__ import annotations

import itertools
from collections.abc import Sequence
from datetime import UTC, date, datetime
from statistics import NormalDist
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from app.analysis import lessons as ls
from app.analysis import screen
from app.api.screens import indicator_label
from app.backtest.signals import align_context, take_aligned
from app.data.calendar_events import CalendarEvent, alpaca_calendar, merge_earnings
from app.data.earnings import EarningsDate
from app.data.pairs import Rate, in_dollars, pair_bars
from app.data.trading_calendar import nyse_days_off
from app.indicators.catalog import get_spec
from app.indicators.core import sma
from app.indicators.registry import resolve_params
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.screens import ScreenIndicator

# ------------------------------------------------------------ decision-journal.md, The lessons

R = np.array([-1, -1, -1, -0.5, -1, 2, -1, 1.5, 2, -1, 2, 0.5], dtype=np.float64)
FIRST = np.array([0, 0, 0, -1, 0, 1, 0, 1, 1, 0, 1, -1], dtype=np.int64)  # target 1, stop 0
MOVED = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0], dtype=np.bool_)
BREAKOUT = np.array([0, 0, 1, 0, 1, 1, 1, 1, 0, 0, 1, 0], dtype=np.bool_)
FOMO = np.array([1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0], dtype=np.bool_)


def test_the_lessons_worked_example() -> None:
    z = NormalDist().inv_cdf(0.975)
    moved, breakout, fomo = ls.compare(
        R, FIRST, np.array([MOVED, BREAKOUT, FOMO]), 5, z, 0.10, "bh", 1000, 0
    )
    assert moved.tagged is not None
    assert moved.other is not None
    assert (moved.tagged.hits, moved.tagged.sided) == (0, 4)
    assert moved.tagged.high == pytest.approx(0.4899, abs=5e-5)
    assert (moved.tagged.mean, moved.tagged.total) == (pytest.approx(-0.9), -4.5)
    assert (moved.other.hits, moved.other.sided) == (4, 6)
    assert (moved.other.low, moved.other.high) == (
        pytest.approx(0.3000, abs=5e-5),
        pytest.approx(0.9032, abs=5e-5),
    )
    assert (moved.other.mean, moved.other.total) == (pytest.approx(6 / 7), 6.0)
    assert moved.p == pytest.approx(35 / 1001)  # 34 of the 1000 shuffles as far
    assert moved.q == pytest.approx(0.0699, abs=5e-5)
    assert moved.flag == "worse"
    assert breakout.tagged is not None
    assert breakout.other is not None
    assert (breakout.tagged.mean, breakout.other.mean) == (pytest.approx(2.5 / 6), -1 / 6)
    assert breakout.p == pytest.approx(0.5445, abs=5e-5)
    assert breakout.q == breakout.p
    assert breakout.flag is None
    assert fomo.count == 3
    assert fomo.tagged is None
    assert fomo.p is None


def test_the_lessons_exact_p() -> None:
    def gap(m: np.ndarray) -> float:
        return float(R[m].mean() - R[~m].mean())

    d = gap(MOVED)
    far = 0
    picks = list(itertools.combinations(range(len(R)), 5))
    for pick in picks:
        m = np.zeros(len(R), dtype=np.bool_)
        m[list(pick)] = True
        far += abs(gap(m)) >= abs(d) - 1e-9
    assert (far, len(picks)) == (30, 792)


# --------------------------------------------------------------------------- higher-interval.md

NY = ZoneInfo("America/New_York")


def _frame(times: Sequence[int], closes: Sequence[float], session: bool = False) -> BarFrame:
    c = np.array(closes, dtype=np.float64)
    t = np.array(times, dtype=np.int64)
    day = None
    if session:  # each bar's New York session day
        day = np.array(
            [datetime.fromtimestamp(x, NY).date().toordinal() - 719_163 for x in times],
            dtype=np.int64,
        )
    return BarFrame(t, c, c, c, c, c, np.ones(len(c)), day)


def _ny(day: int, hour: int, minute: int = 30) -> int:
    return int(datetime(2026, 12, day, hour, minute, tzinfo=NY).timestamp())


def _midnight(day: int) -> int:
    return int(datetime(2026, 12, day, tzinfo=UTC).timestamp())


def test_the_daily_sma_on_an_hourly_chart() -> None:
    daily = _frame([_midnight(d) for d in (7, 8, 9, 10, 11)], [100, 102, 104, 106, 108])
    y = sma(daily.close, 3)
    hours = [_ny(d, h) for d in (7, 8, 9, 10, 11, 14) for h in (9, 15)]
    hourly = _frame(hours, [1.0] * len(hours), session=True)
    shown = take_aligned(y, align_context(hourly, Interval.H1, daily, Interval.D1))
    per_day = shown[::2]  # a day's hours all show the same value
    assert np.array_equal(shown[::2], shown[1::2], equal_nan=True)
    np.testing.assert_allclose(per_day, [np.nan, np.nan, np.nan, 102, 104, 106], rtol=0, atol=1e-12)


def test_the_4h_block_reaches_the_bar_it_ends_with() -> None:
    four = _frame([_ny(10, 9), _ny(10, 13), _ny(11, 9)], [1.0, 2.0, 3.0])
    hours = [_ny(10, h) for h in (9, 10, 11, 12, 13, 14, 15)] + [_ny(11, 9)]
    k = align_context(_frame(hours, [1.0] * 8, session=True), Interval.H1, four, Interval.H4)
    assert k.tolist() == [-1, -1, -1, 0, 0, 0, 0, 1]


def test_a_week_reaches_the_next_iso_weeks_first_bar() -> None:
    weekly = _frame([_midnight(7)], [1.0])  # the week of Monday 7 December
    days = [_midnight(d) for d in (11, 14)]  # its Friday, the next Monday
    k = align_context(_frame(days, [1.0, 1.0]), Interval.D1, weekly, Interval.W1)
    assert k.tolist() == [-1, 0]


# --------------------------------------------------------------------------------- screener.md


def test_the_screens_join_table() -> None:
    t, f, u = True, False, None
    assert screen._join("xor", [t, f, f]) is True  # pyright: ignore[reportPrivateUsage]  # A
    assert screen._join("xor", [t, t, t]) is True  # pyright: ignore[reportPrivateUsage]  # B
    assert screen._join("xor", [t, t, f]) is False  # pyright: ignore[reportPrivateUsage]  # C
    assert screen._join("xor", [u, u, f]) is None  # pyright: ignore[reportPrivateUsage]  # D
    assert screen._join("xor", [f, u, f]) is None  # pyright: ignore[reportPrivateUsage]  # E
    assert screen._join("and", [t, u]) is None  # pyright: ignore[reportPrivateUsage]
    assert screen._join("and", [f, u]) is False  # pyright: ignore[reportPrivateUsage]
    assert screen._join("or", [t, u]) is True  # pyright: ignore[reportPrivateUsage]
    assert screen._join("or", [f, u]) is None  # pyright: ignore[reportPrivateUsage]


def test_the_screens_arithmetic_and_bar_counts() -> None:
    pct = screen._pct  # pyright: ignore[reportPrivateUsage]
    assert pct(np.array([105.0, 101.0]), np.array([100.0, 100.0])).tolist() == pytest.approx(
        [5.0, 1.0]
    )
    assert 3_000_000 / 1_500_000 == 2  # the volume ratio, and 2 > 2 is false
    fields = screen.FIELDS
    assert (fields["volume_ratio"].bars, fields["regime"].bars) == (21, 253)
    assert fields["volatility_percentile"].bars == 274
    rsi = get_spec("rsi")
    params = resolve_params(rsi, {})
    assert rsi.warmup(params) + 1 == 15
    assert indicator_label(rsi, ScreenIndicator(id="rsi"), params) == "RSI 14"


# ---------------------------------------------------------------------------- events-calendar.md


def test_the_calendars_days_off_in_late_2026() -> None:
    off = [
        (d.day.isoformat(), d.kind, d.close)
        for d in nyse_days_off(date(2026, 11, 20), date(2026, 12, 31))
    ]
    assert off == [
        ("2026-11-26", "holiday", None),
        ("2026-11-27", "early_close", "13:00"),
        ("2026-12-24", "early_close", "13:00"),
        ("2026-12-25", "holiday", None),
    ]


def test_your_earnings_date_wins_its_quarter() -> None:
    def yahoo(day: str) -> CalendarEvent:
        return CalendarEvent(date.fromisoformat(day), "earnings", "yahoo", "AAA", "Earnings")

    merged = merge_earnings(
        {"AAA": EarningsDate(date="2027-02-02")}, [yahoo("2026-10-29"), yahoo("2027-01-28")]
    )
    assert [(e.day.isoformat(), e.source) for e in merged] == [
        ("2026-10-29", "yahoo"),
        ("2027-02-02", "user"),
    ]


def test_a_split_and_a_reverse_split() -> None:
    raw = {
        "forward_splits": [
            {"symbol": "AAA", "new_rate": 4, "old_rate": 1, "ex_date": "2026-03-02"}
        ],
        "reverse_splits": [
            {"symbol": "AAA", "new_rate": 1, "old_rate": 10, "ex_date": "2026-04-01"}
        ],
    }
    split, reverse = alpaca_calendar(raw, "AAA", "AAA")
    assert (split.ratio, split.title) == (4.0, "Split")
    assert (reverse.ratio, reverse.title) == (0.1, "Reverse split")


# -------------------------------------------------------------- synthetic-symbols.md, A pair


def _legs(days: list[int], opens: list[float], closes: list[float]) -> BarFrame:
    return BarFrame.from_columns(
        time=[d * SECONDS_PER_DAY for d in days],
        open=opens,
        high=[max(o, c) + 1 for o, c in zip(opens, closes, strict=True)],
        low=[min(o, c) - 1 for o, c in zip(opens, closes, strict=True)],
        close=closes,
        adj_close=closes,
        volume=[1.0] * len(days),
    )


def test_the_pair_example() -> None:
    a = _legs([1, 2, 3], [200, 204, 206], [202, 205, 203])
    b = _legs([1, 3], [100, 104], [101, 102])
    ratio, spread = pair_bars(a, b, "ratio"), pair_bars(a, b, "spread")
    assert (ratio.time // SECONDS_PER_DAY).tolist() == [1, 3]  # Tuesday missing in B
    assert ratio.open.tolist() == pytest.approx([2.0, 1.9808], abs=5e-5)
    assert ratio.close.tolist() == pytest.approx([2.0, 1.9902], abs=5e-5)
    assert (ratio.high[1], ratio.low[1]) == (ratio.close[1], ratio.open[1])
    assert (spread.open.tolist(), spread.close.tolist()) == ([100.0, 102.0], [101.0, 101.0])


def test_the_shekel_leg_in_dollars() -> None:
    leg = _legs([10, 11], [37.0, 37.4], [37.4, 38.85])
    rate = Rate(np.array([9, 10], dtype=np.int64), np.array([3.74, 3.70]))
    dollars = in_dollars(leg, leg.time // SECONDS_PER_DAY, rate)
    assert dollars.close.tolist() == pytest.approx([10.00, 10.50], abs=1e-12)
