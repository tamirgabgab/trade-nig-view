"""What a profile adds to the bars for the engine: the trade cap's period, the Day session close.

* **Period** of each bar, in the exchange's calendar: its (session) day, ISO week, month or year.
* **Session end** (Day profile only): a bar that ends at or after the cash session's close
  (``SymbolInfo.cash_hours``, ``friday_hours`` on Fridays, else US 09:30-16:00) is the session's
  last: the engine is flat at its close. A signal on a bar that ends within
  ``no_entry_last_minutes`` of the close opens nothing (it would fill that late). On the NYSE
  calendar the close is each session's own (``exchange_calendars``: 13:00 on half days, B3);
  elsewhere early closes are not known in advance: a position still held when a new session starts
  is closed at that session's first open (``session_open``). Markets without a cash session
  (futures, forex: a ``session_start``) have no session end.
* **Sizing** (B3): whole units for stocks and ETFs; the HAR volatility forecast and the 99% VaR
  (``app.backtest.sizing``) only when the strategy's sizing reads them.
* **Auction fills** (E7, ``auction_fills``): each session's official open and close from the bars'
  auctions (``BarFrame.auction``), and why a session's end has none: not a market with auctions,
  a day before Alpaca's first (2016), or not downloaded yet.
"""

from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd

from app.data.auction_service import FIRST_DAY
from app.data.auctions import CLOSE_PRICE, OPEN_PRICE, ends, has_auctions
from app.data.resample import period_keys
from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import calendar_for, nyse_hours, sessions
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval, date_to_ts
from app.models.symbols import MINUTES_PER_DAY, SymbolInfo, parse_session_start

from .engine import AuctionFills, BoolArray, Market
from .profiles import TraderProfile
from .signals import bar_days
from .sizing import har_volatility, var99
from .strategy import Sizing

US_CASH_HOURS = "09:30-16:00"
FRIDAY = 4  # Monday = 0
YEAR_SECONDS = 365.25 * SECONDS_PER_DAY


def first_bar(frame: BarFrame, interval: Interval, day: date) -> int:
    """Index of the first bar of ``day``'s session or later (a start date is a session date)."""
    return int(np.searchsorted(bar_days(frame, interval), date_to_ts(day) // SECONDS_PER_DAY))


def cap_periods(frame: BarFrame, interval: Interval, period: str) -> np.ndarray:
    """Integer key of each bar's period (equal keys: the same day, week, month or year)."""
    days = bar_days(frame, interval)
    if period == "day":
        return days
    if period == "week":
        return period_keys(days * SECONDS_PER_DAY, Interval.W1)
    months = period_keys(days * SECONDS_PER_DAY, Interval.M1)
    return months if period == "month" else months // 12


def session_flags(
    frame: BarFrame, interval: Interval, info: SymbolInfo, no_entry_minutes: int
) -> tuple[BoolArray, BoolArray, BoolArray]:
    """(session end, no entry, session open) per bar; all false for daily bars and 24-hour
    markets with a session start (futures, forex). A market that never closes (crypto) ends its
    day at midnight of its time zone, UTC: the day's last bar is its session end (ADR 0070)."""
    none = np.zeros(len(frame), dtype=np.bool_)
    if not interval.is_intraday or info.session_start is not None or frame.session is None:
        return none, none.copy(), none.copy()
    local = local_wall_seconds(frame.time, info.timezone)
    days = local // SECONDS_PER_DAY
    friday = (days + 3) % 7 == FRIDAY  # 1970-01-01 was a Thursday

    def close_minute(hours: str | None) -> int:
        return parse_session_start((hours or US_CASH_HOURS).partition("-")[2])

    regular = MINUTES_PER_DAY if info.never_closes else close_minute(info.cash_hours)
    closes = np.where(
        friday & (info.friday_hours is not None), close_minute(info.friday_hours), regular
    )
    ends = (local % SECONDS_PER_DAY + interval.seconds) / 60  # minutes after local midnight
    first = np.concatenate(([False], frame.session[1:] != frame.session[:-1]))
    end, no_entry = ends >= closes, ends >= closes - no_entry_minutes
    own_hours = info.cash_hours is not None or info.friday_hours is not None
    if calendar_for(info) == "nyse" and not own_hours:  # each session's close (half days 13:00)
        days, _, close = nyse_hours()
        at = np.minimum(np.searchsorted(days, frame.session), len(days) - 1)
        known = days[at] == frame.session
        bar_end = frame.time + interval.seconds
        end = np.where(known, bar_end >= close[at], end)
        no_entry = np.where(known, bar_end >= close[at] - 60 * no_entry_minutes, no_entry)
    return end, no_entry, first


def whole_units(info: SymbolInfo) -> bool:
    """Stocks and ETFs trade in whole units; indices, futures, FX and synthetics in fractions."""
    return info.type in ("stock", "etf")


def auction_fills(frame: BarFrame, interval: Interval, info: SymbolInfo) -> AuctionFills:
    """The prices of fills at a session's open and close with the auction fills on."""
    stored = frame.auction if frame.auction is not None else np.full((len(frame), 4), np.nan)
    offered = has_auctions(info)

    def side(
        day: IntArray, price: FloatArray, bar: FloatArray
    ) -> tuple[FloatArray, BoolArray, IntArray]:
        official = (day >= 0) & np.isfinite(price)
        why = np.where(day < FIRST_DAY, 2, 3) if offered else np.ones_like(day)
        return np.where(official, price, bar), official, np.where(official | (day < 0), 0, why)

    open_day, close_day = ends(frame, interval)
    o, o_ok, o_miss = side(open_day, stored[:, OPEN_PRICE], frame.open)
    c, c_ok, c_miss = side(close_day, stored[:, CLOSE_PRICE], frame.close)
    return AuctionFills(o, c, (o_ok, c_ok), (o_miss, c_miss))


def build_market(
    frame: BarFrame,
    interval: Interval,
    profile: TraderProfile,
    info: SymbolInfo,
    atr_length: int,
    start: int,
    sizing: Sizing | None = None,
    half_spread: tuple[FloatArray, FloatArray] | None = None,
    realized: FloatArray | None = None,
    auctions: bool = False,
    bars_per_year: float | None = None,
) -> Market:
    """The engine's view of ``frame`` for ``profile`` (bars a year over the bars from ``start``);
    ``half_spread``: the measured one at each bar's open and close, when its fills pay it;
    ``realized``: the HAR-RV forecast of the variance of a bar, known at each close, for a sizing
    that reads it (without it such a sizing has no forecast and opens nothing); ``auctions``: a
    session's open and close fill at its official auctions; ``bars_per_year``: a fixed one (a live
    account's, AG2: the estimate over the bars traded moves with every new bar, and with it each
    past bar's borrow)."""
    end, no_entry, first = (
        session_flags(frame, interval, info, profile.no_entry_last_minutes)
        if not profile.overnight
        else (np.zeros(len(frame), dtype=np.bool_),) * 3
    )
    years = float(frame.time[-1] - frame.time[start]) / YEAR_SECONDS if len(frame) else 0.0
    per_year = (len(frame) - start - 1) / years if years > 0 else float("nan")
    if bars_per_year is not None:
        per_year = bars_per_year
    size = sizing or Sizing()
    long_var, short_var = var99(frame) if size.var_cap is not None else (None, None)
    vol = None
    if size.kind == "volatility" and size.forecast == "har":
        vol = har_volatility(frame, per_year)
    elif size.kind == "volatility":
        vol = np.full(len(frame), np.nan) if realized is None else np.sqrt(realized * per_year)
    return Market(
        frame=frame,
        atr=get_spec("atr").run(frame, {"length": atr_length})["atr"],
        period=cap_periods(frame, interval, profile.cap_period),
        session_end=end,
        no_entry=no_entry,
        session_open=first,
        bars_per_year=per_year,
        whole_units=whole_units(info),
        vol=vol,
        var_long=long_var,
        var_short=short_var,
        half_spread=half_spread,
        auction=auction_fills(frame, interval, info) if auctions else None,
    )


def _session_minutes(info: SymbolInfo, days: IntArray) -> tuple[IntArray, IntArray]:
    """The local minutes a session of each day starts and ends (from its day's midnight): its
    Friday hours on a Friday, else its cash hours (the US 09:30-16:00 by default); a session that
    spans midnight runs from where the day before's starts to where the next one starts (CME
    futures 18:00, forex 17:00: a little late, never early); a market that never closes runs its
    day from midnight to midnight."""
    n = len(days)
    if info.never_closes:
        return np.zeros(n, dtype=np.int64), np.full(n, MINUTES_PER_DAY)
    if info.session_start is not None:
        start = parse_session_start(info.session_start)
        return np.full(n, start - MINUTES_PER_DAY), np.full(n, start)

    def edges(hours: str | None) -> tuple[int, int]:
        start, _, end = (hours or US_CASH_HOURS).partition("-")
        return parse_session_start(start), parse_session_start(end)

    friday = (days + 3) % 7 == FRIDAY  # 1970-01-01 was a Thursday
    usual = edges(info.cash_hours)
    short = edges(info.friday_hours) if info.friday_hours else usual
    return np.where(friday, short[0], usual[0]), np.where(friday, short[1], usual[1])


def _utc(wall: IntArray, timezone: str) -> IntArray:
    """Wall-clock seconds in ``timezone`` (as if that clock were UTC) -> UTC epoch seconds."""
    local = pd.DatetimeIndex(pd.to_datetime(wall, unit="s"))
    standard = np.zeros(len(wall), dtype=np.bool_)  # an hour that comes twice: its later one
    utc = local.tz_localize(timezone, ambiguous=standard, nonexistent="shift_forward")
    return utc.as_unit("s").asi8.astype(np.int64)


def session_hours(info: SymbolInfo) -> tuple[IntArray, IntArray, IntArray] | None:
    """(session day numbers, open, close) of ``info``'s sessions in UTC epoch seconds: the NYSE's
    own (its early closes), else its calendar's days at its cash hours (``_session_minutes``);
    None for a market that never closes."""
    name = calendar_for(info)
    if name == "always" or info.never_closes:
        return None
    if name == "nyse":
        return nyse_hours()
    days = sessions(name)[0]
    begin, end = _session_minutes(info, days)
    wall = days * SECONDS_PER_DAY
    return days, _utc(wall + 60 * begin, info.timezone), _utc(wall + 60 * end, info.timezone)


def close_times(times: IntArray, interval: Interval, info: SymbolInfo) -> IntArray:
    """When each bar closes (UTC epoch seconds): an intraday bar at its end, or at its session's
    close if that comes first; a daily bar at its session's close (its day's, in the exchange's
    time zone); a weekly or monthly bar when its period ends (shortcut: not its last session's
    close). Bar ``j`` has closed at ``now`` when ``close_times[j] <= now``."""
    if interval.is_intraday:
        end = times + interval.seconds
        # A session within the day: its close ends its last bar (never, where no bar crosses
        # midnight: a market that never closes).
        if info.session_start is not None or info.never_closes:
            return end
        wall = local_wall_seconds(times, info.timezone)
        days = wall // SECONDS_PER_DAY
        close = days * SECONDS_PER_DAY + 60 * _session_minutes(info, days)[1]
        return np.where(close > wall, np.minimum(end, times + (close - wall)), end)
    days = times // SECONDS_PER_DAY
    if interval is Interval.D1:
        wall = days * SECONDS_PER_DAY + 60 * _session_minutes(info, days)[1]
    elif interval is Interval.W1:  # the next Monday's midnight
        wall = (days - (days + 3) % 7 + 7) * SECONDS_PER_DAY
    else:  # the next month's first midnight
        month = days.astype("datetime64[D]").astype("datetime64[M]")
        first = (month + np.timedelta64(1, "M")).astype("datetime64[D]")
        wall = first.astype(np.int64) * SECONDS_PER_DAY
    return _utc(wall, info.timezone)


def open_times(times: IntArray, interval: Interval, info: SymbolInfo) -> IntArray:
    """When each bar opens (UTC epoch seconds): an intraday bar at its time; a daily bar at its
    session's start (a CME future's: the evening before); a weekly or monthly bar at its first
    day's (its time)."""
    if interval.is_intraday:
        return times
    days = times // SECONDS_PER_DAY
    return _utc(days * SECONDS_PER_DAY + 60 * _session_minutes(info, days)[0], info.timezone)


def last_closed(times: IntArray, interval: Interval, info: SymbolInfo, now: datetime) -> int:
    """The index of the last bar that has closed by ``now`` (-1: none; the bars before the last
    have closed): ``close_times``."""
    last = len(times) - 1
    if last < 0:
        return last
    closed = close_times(times[last:], interval, info)[0] <= now.timestamp()
    return last if closed else last - 1
