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
* **Sizing** (B3): whole units for stocks and ETFs; the HAR volatility forecast and the 99 % VaR
  (``app.backtest.sizing``) only when the strategy's sizing reads them.
"""

from __future__ import annotations

from datetime import date

import numpy as np

from app.data.resample import period_keys
from app.data.sessions import local_wall_seconds
from app.data.trading_calendar import calendar_for, nyse_hours
from app.indicators.catalog import get_spec
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, Interval, date_to_ts
from app.models.symbols import SymbolInfo, parse_session_start

from .engine import BoolArray, Market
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
    markets."""
    none = np.zeros(len(frame), dtype=np.bool_)
    if not interval.is_intraday or info.session_start is not None or frame.session is None:
        return none, none.copy(), none.copy()
    local = local_wall_seconds(frame.time, info.timezone)
    days = local // SECONDS_PER_DAY
    friday = (days + 3) % 7 == FRIDAY  # 1970-01-01 was a Thursday

    def close_minute(hours: str | None) -> int:
        return parse_session_start((hours or US_CASH_HOURS).partition("-")[2])

    regular = close_minute(info.cash_hours)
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
) -> Market:
    """The engine's view of ``frame`` for ``profile`` (bars a year over the bars from ``start``);
    ``half_spread``: the measured one at each bar's open and close, when its fills pay it;
    ``realized``: the HAR-RV forecast of the variance of a bar, known at each close, for a sizing
    that reads it (without it such a sizing has no forecast and opens nothing)."""
    end, no_entry, first = (
        session_flags(frame, interval, info, profile.no_entry_last_minutes)
        if not profile.overnight
        else (np.zeros(len(frame), dtype=np.bool_),) * 3
    )
    years = float(frame.time[-1] - frame.time[start]) / YEAR_SECONDS if len(frame) else 0.0
    per_year = (len(frame) - start - 1) / years if years > 0 else float("nan")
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
    )
