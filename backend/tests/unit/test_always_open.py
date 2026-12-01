"""A market that never closes (crypto, E5, ADR 0070): the calendar has no gaps on weekends, a
day is a UTC day (its 4h bars, its last bar, its bar still forming), a year has 365 days of
bars, units are fractional, and its intraday bars are never Yahoo's."""

from __future__ import annotations

from datetime import UTC, date, datetime

import numpy as np
import pytest

from app.api.watchlist_runs import last_closed
from app.backtest.market import build_market, session_flags, whole_units
from app.backtest.profiles import PROFILES, ProfileId
from app.data.providers.yahoo import YahooProvider
from app.data.resample import resample, resample_intraday
from app.data.sessions import session_days, session_offsets
from app.data.trading_calendar import TIMEZONES, calendar_for, sessions
from app.models.bars import SECONDS_PER_DAY, BarFrame, Interval
from app.models.symbols import SymbolInfo

BTC = SymbolInfo.model_validate(
    {
        "symbol": "BTC-USD",
        "display": "BTC",
        "name": "Bitcoin",
        "type": "crypto",
        "group": "Crypto",
        "exchange": "CRYPTO",
        "timezone": "UTC",
    }
)
SATURDAY = date(2026, 11, 21)
START = int(datetime(2026, 11, 20, tzinfo=UTC).timestamp())  # a Friday, 00:00 UTC


def _frame(interval: Interval, days: int) -> BarFrame:
    """``days`` whole UTC days of flat bars from Friday 2026-11-20, weekend included."""
    step = interval.seconds if interval.is_intraday else SECONDS_PER_DAY
    times = START + step * np.arange(days * SECONDS_PER_DAY // step, dtype=np.int64)
    one = np.ones(len(times))
    session = session_days(times, BTC.timezone) if interval.is_intraday else None
    return BarFrame(times, one, one, one, one, one, one, session=session)


def test_the_calendar_has_no_gaps_on_weekends() -> None:
    assert (calendar_for(BTC), TIMEZONES["always"]) == ("always", "UTC")
    days, first, last = sessions("always")
    assert np.all(np.diff(days) == 1)
    assert (first, int(days[0]), last) == (0, 0, int(days[-1]))
    saturday = SATURDAY.toordinal() - date(1970, 1, 1).toordinal()
    assert {saturday, saturday + 1} <= set(days[saturday - 2 : saturday + 3].tolist())
    assert saturday not in sessions("weekdays")[0]  # the other 24-hour markets rest


def test_a_day_is_a_utc_day_with_six_4h_bars() -> None:
    hours = _frame(Interval.H1, 3)
    assert hours.session is not None
    assert np.unique(hours.session).tolist() == [START // SECONDS_PER_DAY + k for k in range(3)]
    four = resample_intraday(
        hours, hours.session, Interval.H4, session_offsets(hours.time, BTC.timezone)
    )
    starts = (four.time - START) // 3600
    assert starts.tolist() == [4 * k for k in range(18)]  # 00, 04, ..., 20 of each day
    assert set(four.volume.tolist()) == {4.0}


def test_a_week_runs_monday_to_sunday() -> None:
    weeks = resample(_frame(Interval.D1, 10), Interval.W1)  # Fri..Sun, Mon..Sun
    assert weeks.volume.tolist() == [3.0, 7.0]
    assert (weeks.time[1] - START) // SECONDS_PER_DAY == 3  # keyed by its Monday


@pytest.mark.parametrize(("interval", "per_year"), [(Interval.D1, 365.25), (Interval.H1, 8766.0)])
def test_a_year_has_365_days_of_bars(interval: Interval, per_year: float) -> None:
    market = build_market(_frame(interval, 366), interval, PROFILES[ProfileId.SWING], BTC, 14, 0)
    assert market.bars_per_year == pytest.approx(per_year, rel=2e-3)
    assert not market.whole_units
    assert not whole_units(BTC)


def test_the_day_profile_is_flat_on_the_day_s_last_bar() -> None:
    f = _frame(Interval.MIN5, 2)
    end, no_entry, first = session_flags(f, Interval.MIN5, BTC, 15)
    minutes = ((f.time - START) % SECONDS_PER_DAY) // 60
    assert minutes[end].tolist() == [1435, 1435]  # the 23:55 bar of each day, Saturday too
    # No entry on a bar that ends in the day's last 15 minutes (as on a stock's close).
    assert sorted(set(minutes[no_entry].tolist())) == [1420, 1425, 1430, 1435]
    assert minutes[first].tolist() == [
        0
    ]  # the second day opens at 00:00 (the first has no bar before)
    # A profile that holds overnight has no session end at all.
    market = build_market(f, Interval.MIN5, PROFILES[ProfileId.SWING], BTC, 14, 0)
    assert not market.session_end.any()
    day = build_market(f, Interval.MIN5, PROFILES[ProfileId.DAY], BTC, 14, 0)
    assert day.session_end.sum() == 2


def test_today_s_bar_is_forming_until_midnight_utc() -> None:
    days = _frame(Interval.D1, 3).time
    last_day = int(days[-1])

    def at(seconds: int) -> datetime:
        return datetime.fromtimestamp(last_day + seconds, UTC)

    assert last_closed(days, Interval.D1, BTC, at(0)) == 1
    assert last_closed(days, Interval.D1, BTC, at(SECONDS_PER_DAY - 1)) == 1
    assert last_closed(days, Interval.D1, BTC, at(SECONDS_PER_DAY)) == 2
    hours = _frame(Interval.H1, 1).time  # the last bar opens at 23:00 and ends at midnight
    last_hour = int(hours[-1])
    assert last_closed(hours, Interval.H1, BTC, datetime.fromtimestamp(last_hour + 3599, UTC)) == 22
    assert last_closed(hours, Interval.H1, BTC, datetime.fromtimestamp(last_hour + 3600, UTC)) == 23


def test_intraday_bars_are_never_yahoo_s() -> None:
    yahoo = YahooProvider()
    stock = BTC.model_copy(update={"type": "stock", "exchange": "NASDAQ"})
    for base in (Interval.MIN1, Interval.MIN5, Interval.H1):
        assert not yahoo.supports_intraday(BTC, base)
        assert yahoo.supports_intraday(stock, base)
    assert yahoo.supports(BTC)  # its daily bars are
