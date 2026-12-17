"""The Tel Aviv ETFs and bond funds (AB4, ADR 0178): their unit, their calendar and their gaps.

The recordings in ``tests/fixtures/tase_funds`` are Yahoo's raw daily answer (prices in agorot),
2025-12-01 to 2026-10-09, saved from ``yfinance.Ticker(symbol).history(..., auto_adjust=False)``
on 2026-12-17. They hold the gaps as Yahoo has them: no Sunday before 2026-01-05, and the days a
fund had no price.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.config import get_settings
from app.data.providers.yahoo import YahooProvider, in_agorot
from app.data.ratelimit import TokenBucket
from app.data.trading_calendar import calendar_for, open_days, sessions, unpriced_days
from app.data.universe import Universe
from app.data.validate import validate_bars
from app.models.bars import SECONDS_PER_DAY, IntArray, ts_to_iso_dates
from app.models.symbols import SymbolInfo

RECORDED = Path(__file__).parents[2] / "fixtures" / "tase_funds"
GROUP = "Tel Aviv funds"
EPOCH = date(1970, 1, 1)
JERUSALEM = ZoneInfo("Asia/Jerusalem")


def funds() -> list[SymbolInfo]:
    return Universe.load(get_settings().universe_file).search(group=GROUP)


def recorded(symbol: str) -> pd.DataFrame:
    """A recording, shaped as ``Ticker.history`` gives it (a daily index at local midnight)."""
    frame = pd.read_csv(RECORDED / f"{symbol}.csv", index_col="Date")
    frame.index = pd.to_datetime(frame.index, utc=True).tz_convert(JERUSALEM)
    return frame


def provider(symbol: str) -> YahooProvider:
    return YahooProvider(
        history=lambda _t, _s, _e: recorded(symbol),
        bucket=TokenBucket(rate=1e9, capacity=1e9),
        today=lambda: date(2026, 12, 17),
    )


def xtae(info: SymbolInfo) -> IntArray:
    """The days Tel Aviv was open (the count's calendar, holidays known)."""
    days = open_days(info)
    assert days is not None
    return days


def day(d: date) -> int:
    return (d - EPOCH).days


# ---------------------------------------------------------------- the universe


def test_every_fund_is_in_its_group_and_resolves() -> None:
    universe = Universe.load(get_settings().universe_file)
    found = funds()
    assert [f.symbol for f in found] == [
        "KSM-F74.TA",
        "HRL-F2.TA",
        "TCH-F1.TA",
        "TCH-F76.TA",
        "MTF-F23.TA",
        "HRL-F25.TA",
        "IBI-F65.TA",
        "MTF-F52.TA",
        "HRL-F4.TA",
        "MTF-F115.TA",
    ]
    for info in found:
        assert universe.resolve(info.symbol) == info
        assert universe.resolve(info.symbol.lower()) == info
        assert (info.type, info.exchange, info.currency) == ("etf", "TASE", "ILS")
        assert info.timezone == "Asia/Jerusalem"
        assert calendar_for(info) == "tase"
        assert in_agorot(info)  # the one conversion, as for the Tel Aviv shares
        assert (RECORDED / f"{info.symbol}.csv").is_file()


# ---------------------------------------------------------------- the unit


def test_a_fund_is_read_in_shekels_against_a_published_close() -> None:
    # Bizportal, "קסם ETF ת"א 125" (security 1146356), the fund Yahoo calls "KSM ETF (4A) TA-125":
    # closing rate 38,440 agorot, value date 07/10/2026 (bizportal.co.il/tradedfund/quote/
    # generalview/1146356, read 2026-12-17).
    info = next(f for f in funds() if f.symbol == "KSM-F74.TA")
    frame = provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    at = ts_to_iso_dates(frame.time).index("2026-10-07")
    assert frame.close[at] == pytest.approx(384.40, rel=1e-12)


@pytest.mark.parametrize("info", funds(), ids=lambda f: f.symbol)
def test_every_fund_is_a_hundredth_of_yahoos_number(info: SymbolInfo) -> None:
    raw = recorded(info.symbol)
    frame = provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    np.testing.assert_allclose(frame.close, raw["Close"].to_numpy() / 100, rtol=1e-15)
    np.testing.assert_allclose(frame.open, raw["Open"].to_numpy() / 100, rtol=1e-15)
    np.testing.assert_array_equal(frame.volume, raw["Volume"].to_numpy())


def test_a_bond_fund_costs_shekels_not_hundreds() -> None:
    # A unit error is plain on a low price: Tel-Bond 60 and Tel-Gov trade near 4 shekels.
    for symbol in ("HRL-F4.TA", "MTF-F115.TA"):
        info = next(f for f in funds() if f.symbol == symbol)
        frame = provider(symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
        assert frame.close.min() > 3.5
        assert frame.close.max() < 4.5


# ---------------------------------------------------------------- the gaps


@pytest.mark.parametrize("info", funds(), ids=lambda f: f.symbol)
def test_a_day_with_no_price_is_a_day_with_no_bar(info: SymbolInfo) -> None:
    raw = recorded(info.symbol)
    frame = provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    clean, report = validate_bars(frame, symbol=info.symbol)
    days = set(ts_to_iso_dates(clean.time))
    # Only Yahoo's own days, each once: none carried, none made up.
    assert days <= {str(d.date()) for d in raw.index}
    assert len(days) == len(raw) - report.invalid_dropped
    # Yahoo has no Sunday before the switch: 2026-01-04 was a session (XTAE) with no bar.
    assert "2026-01-04" not in days
    assert day(date(2026, 1, 4)) in xtae(info).tolist()


def test_a_bar_whose_open_is_outside_its_range_is_dropped_as_before() -> None:
    # Answer 3 before AB4: no change to validate_bars. Yahoo's open of a fund is often TASE's
    # base price, outside the day's high-low range; such a bar is dropped and counted.
    info = next(f for f in funds() if f.symbol == "HRL-F4.TA")
    frame = provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    clean, report = validate_bars(frame, symbol=info.symbol)
    outside = (frame.open > frame.high * (1 + 1e-6)) | (frame.open < frame.low * (1 - 1e-6))
    assert report.invalid_dropped >= int(outside.sum()) > 0
    assert len(clean) == len(frame) - report.invalid_dropped


# ---------------------------------------------------------------- the calendar


def test_tel_aviv_opens_monday_to_friday_from_2026_01_05_with_its_holidays() -> None:
    info = funds()[0]
    opened = set(xtae(info).tolist())
    open_on = {
        date(2025, 12, 28): True,  # a Sunday, before the switch
        date(2026, 1, 1): True,  # a Thursday
        date(2026, 1, 2): False,  # a Friday, before the switch
        date(2026, 1, 4): True,  # the last Sunday
        date(2026, 1, 9): True,  # the first Friday
        date(2026, 1, 11): False,  # a Sunday after the switch
        date(2026, 9, 21): False,  # Yom Kippur, a Monday
        date(2026, 9, 22): True,
    }
    assert {d: day(d) in opened for d in open_on} == open_on
    # The count's calendar knows the holidays; sessions("tase") stays weekdays only (unchanged).
    assert day(date(2026, 9, 21)) in set(sessions("tase")[0].tolist())


@pytest.mark.parametrize("info", funds(), ids=lambda f: f.symbol)
def test_every_bar_of_a_fund_is_on_an_open_day(info: SymbolInfo) -> None:
    frame = provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    assert np.isin(frame.time // SECONDS_PER_DAY, xtae(info)).all()


def test_a_fund_closes_at_14_on_a_short_friday() -> None:
    from app.backtest.market import session_hours  # noqa: PLC0415

    found = session_hours(funds()[0])
    assert found is not None
    days, opens, closes = found

    def wall(d: date) -> tuple[str, str]:
        i = int(np.searchsorted(days, day(d)))
        assert days[i] == day(d)
        clock = [
            datetime.fromtimestamp(int(t), JERUSALEM).strftime("%H:%M")
            for t in (opens[i], closes[i])
        ]
        return clock[0], clock[1]

    assert wall(date(2026, 1, 9)) == ("10:00", "14:00")  # a Friday
    assert wall(date(2026, 1, 8)) == ("09:59", "17:14")  # a Thursday


# ---------------------------------------------------------------- the count


def test_the_count_spans_the_first_bar_to_the_last() -> None:
    open_ = np.array([1, 2, 3, 5, 6, 8, 9], dtype=np.int64)
    assert unpriced_days(open_, np.array([2, 3, 6, 8], dtype=np.int64)) == (5, 1)  # 5 is unpriced
    assert unpriced_days(open_, np.array([4, 6], dtype=np.int64)) == (2, 1)  # 4 is not open: 5, 6
    assert unpriced_days(open_, np.array([], dtype=np.int64)) == (0, 0)
    assert unpriced_days(open_, np.array([-5, 2], dtype=np.int64)) == (
        2,
        1,
    )  # from its first day: 1


def test_the_count_of_a_recorded_fund() -> None:
    info = next(f for f in funds() if f.symbol == "KSM-F74.TA")
    clean, _ = validate_bars(
        provider(info.symbol).fetch_daily(info, date(2025, 12, 1), date(2026, 10, 9))
    )
    days = clean.time // SECONDS_PER_DAY
    calendar = xtae(info)
    opened, unpriced = unpriced_days(calendar, days)
    span = calendar[(calendar >= days.min()) & (calendar <= days.max())]
    assert opened == len(span)
    assert unpriced == opened - len(clean)  # every bar is on an open day
    assert unpriced >= 5  # the five Sundays of December 2025 and 2026-01-04, at least


@given(
    open_=st.sets(st.integers(0, 400), max_size=120),
    bars=st.sets(st.integers(0, 400), max_size=120),
)
def test_the_count_adds_up(open_: set[int], bars: set[int]) -> None:
    calendar = np.array(sorted(open_), dtype=np.int64)
    days = np.array(sorted(bars), dtype=np.int64)
    opened, unpriced = unpriced_days(calendar, days)
    assert 0 <= unpriced <= opened
    if len(days) and len(calendar):
        lo, hi = max(days.min(), calendar[0]), days.max()
        span = {d for d in open_ if lo <= d <= hi}
        assert opened == len(span)
        assert opened - unpriced == len(span & bars)
