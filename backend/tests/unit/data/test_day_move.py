"""The move from yesterday's close (DT7, DT8, ADR 0128): the reference across a weekend, a holiday
and a half day; the day a moment belongs to; a day's move closed, open, before its open and with
no price, on a fixed clock (no network)."""

from __future__ import annotations

from datetime import UTC, date, datetime

import numpy as np
import pytest

from app.data import day_move as dm
from app.models.bars import BarFrame, date_to_ts


def daily(closes: dict[str, float]) -> BarFrame:
    times = [date_to_ts(date.fromisoformat(d)) for d in closes]
    values = list(closes.values())
    return BarFrame.from_columns(
        time=times, open=values, high=values, low=values, close=values, volume=[1.0] * len(values)
    )


def utc(*args: int) -> int:
    return int(datetime(*args, tzinfo=UTC).timestamp())


def session(day: str) -> int:
    days = dm.nyse_hours()[0]
    k = int(np.searchsorted(days, np.datetime64(day, "D").astype(np.int64)))
    assert str(np.datetime64(int(days[k]), "D")) == day
    return k


# Wed 25 Nov 2026, Thanksgiving on Thu 26 (closed), a half day on Fri 27 (13:00 New York),
# a weekend, then Mon 30.
BARS = daily({"2026-11-24": 100.0, "2026-11-25": 102.0, "2026-11-27": 104.0, "2026-11-30": 99.0})


def test_yesterdays_close_skips_the_weekend_and_the_holiday() -> None:
    assert dm.previous_close(BARS, "2026-11-30") == 104.0  # Friday's, over the weekend
    assert dm.previous_close(BARS, "2026-11-27") == 102.0  # Wednesday's, over Thanksgiving
    assert dm.previous_close(BARS, "2026-11-24") is None  # nothing before
    assert dm.close_on(BARS, "2026-11-27") == 104.0
    assert dm.close_on(BARS, "2026-11-26") is None


def test_a_moment_belongs_to_the_next_session_after_a_close_or_a_weekend() -> None:
    assert dm.session_of(utc(2026, 11, 27, 17, 59)) == session("2026-11-27")  # in the half day
    assert dm.session_of(utc(2026, 11, 27, 18, 1)) == session("2026-11-30")  # after its 13:00
    assert dm.session_of(utc(2026, 11, 28, 12)) == session("2026-11-30")  # Saturday
    assert dm.session_of(utc(2026, 11, 26, 15)) == session("2026-11-27")  # Thanksgiving


def test_a_closed_day_moves_by_its_own_close() -> None:
    m = dm.day_move(BARS, session("2026-11-27"), utc(2026, 11, 27, 18), None)  # at the half close
    assert (m.day, m.state, m.age_s) == ("2026-11-27", "closed", None)
    assert m.move == pytest.approx(100 * (104 / 102 - 1))


def test_saturday_reads_fridays_move_never_a_made_up_zero() -> None:
    k = dm.session_of(utc(2026, 11, 28, 15))  # a headline on Saturday: Monday's session
    assert k is not None
    m = dm.day_move(BARS, k, utc(2026, 11, 28, 15), (104.0, 60.0))
    assert (m.day, m.state, m.move) == ("2026-11-30", "not_open", None)
    friday = dm.day_move(BARS, session("2026-11-27"), utc(2026, 11, 28, 15), (104.0, 60.0))
    assert friday.state == "closed"
    assert friday.move == pytest.approx(100 * (104 / 102 - 1))


def test_an_open_day_moves_by_the_fresh_price_with_its_age() -> None:
    now = utc(2026, 11, 30, 15)  # 10:00 New York
    m = dm.day_move(BARS, session("2026-11-30"), now, (106.08, 30.0))
    assert (m.state, m.age_s) == ("live", 30.0)
    assert m.move == pytest.approx(2.0)  # from Friday's 104


def test_a_price_from_before_the_open_is_no_price_regular_hours_only() -> None:
    now = utc(2026, 11, 30, 14, 40)  # ten minutes after the open
    m = dm.day_move(BARS, session("2026-11-30"), now, (106.0, 30 * 60.0))  # 09:10 pre-market
    assert (m.state, m.move) == ("no_price", None)
    assert dm.day_move(BARS, session("2026-11-30"), now, None).state == "no_price"


def test_before_the_open_is_not_open_yet() -> None:
    m = dm.day_move(BARS, session("2026-11-30"), utc(2026, 11, 30, 13), (99.0, 5.0))
    assert (m.state, m.move, m.age_s) == ("not_open", None, None)


def test_a_closed_day_without_its_bar_is_no_price() -> None:
    m = dm.day_move(BARS, session("2026-12-01"), utc(2026, 12, 2, 12), None)
    assert (m.state, m.move) == ("no_price", None)


def test_a_closed_day_without_its_daily_bar_takes_its_last_price() -> None:
    """Just after the close the daily bar may not be in yet: the session's last price stands in."""
    k = session("2026-11-30")  # Monday, with no daily bar of its own yet
    bars = daily({"2026-11-27": 104.0})
    now = utc(2026, 11, 30, 21, 5)  # 16:05 New York
    last = (106.08, now - utc(2026, 11, 30, 20, 59))  # the 15:59 minute
    m = dm.day_move(bars, k, now, last)
    assert m.state == "closed"
    assert m.move == pytest.approx(2.0)
    assert dm.day_move(bars, k, now, None).state == "no_price"
    before = (106.08, now - utc(2026, 11, 27, 17, 0))  # Friday's price is not Monday's
    assert dm.day_move(bars, k, now, before).state == "no_price"
