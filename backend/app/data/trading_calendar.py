"""Exchange trading calendars: which days are sessions, known in advance (holidays are published).

* ``nyse``: the NYSE calendar of ``exchange_calendars`` (holidays and early closes), from 1990 to
  about a year ahead; days outside it are unknown.
* ``tase``: Tel Aviv by its weekdays only (Sunday to Thursday, Monday to Friday from 2026-01-05),
  **without holidays**: the library's XTAE calendar did not build in 4.13.3 (the 2026 change).
  XTAE builds from 4.13.4 and only counts a series' unpriced days (:func:`open_days`, AB4,
  ADR 0178) and names the calendar's days off (:func:`tase_days_off`, DH3, ADR 0293):
  ``sessions("tase")`` stays as it was, so nothing that reads it changes.
  The days around a year's end, for a sale's tax year, are XTAE's, XNYS's and XLON's
  (:func:`year_end_sessions`, TX1, ADR 0310).
* ``weekdays``: Monday to Friday, for 24-hour markets (futures, forex) and synthetic symbols.
* ``always``: every day, for a market that never closes (crypto, E5): a day is a UTC day.

Only this module imports ``exchange_calendars``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import cache
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.models.bars import SECONDS_PER_DAY, IntArray
from app.models.symbols import Calendar, SymbolInfo

CALENDARS = ("nyse", "tase", "weekdays", "always")
TIMEZONES = {
    "nyse": "America/New_York",
    "tase": "Asia/Jerusalem",
    "weekdays": "America/New_York",
    "always": "UTC",
}
#: Exchanges trading on the NYSE calendar (US stocks, ETFs and cash indices).
US_EXCHANGES = frozenset(
    {"NYSE", "NASDAQ", "NYSE Arca", "NYSEARCA", "AMEX", "CBOE", "Cboe BZX", "DJI", "SNP"}
)
NYSE_FROM = date(1990, 1, 1)
TASE_MONDAY_TO_FRIDAY = date(2026, 1, 5)
_EPOCH = date(1970, 1, 1).toordinal()
_LAST = date(2100, 1, 1).toordinal() - _EPOCH


def calendar_for(info: SymbolInfo) -> Calendar:
    """The calendar of a symbol, from its exchange (a market that never closes: ``always``; a
    pair: its first leg's, stored with it)."""
    if info.calendar is not None:
        return info.calendar
    if info.always_open:
        return "always"
    if info.exchange in US_EXCHANGES and info.session_start is None:
        return "nyse"
    return "tase" if info.exchange == "TASE" else "weekdays"


def _day(d: date) -> int:
    return d.toordinal() - _EPOCH


def _weekmask_days(start: int, end: int, weekdays: tuple[int, ...]) -> IntArray:
    """Day numbers in [start, end) whose ISO weekday (Monday = 1) is in ``weekdays``."""
    days = np.arange(start, end, dtype=np.int64)
    iso = (days + 3) % 7 + 1  # 1970-01-01 was a Thursday
    return days[np.isin(iso, weekdays)]


@cache
def _nyse() -> Any:  # noqa: ANN401 - exchange_calendars ships no types
    import exchange_calendars as xc  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    return xc.get_calendar("XNYS", start=NYSE_FROM.isoformat())


@cache
def _nyse_schedule() -> pd.DataFrame:
    """The NYSE schedule (session index; ``open``, ``close`` in UTC), early closes included."""
    schedule: pd.DataFrame = _nyse().schedule
    return schedule


@cache
def _tel_aviv() -> Any:  # noqa: ANN401 - exchange_calendars ships no types
    import exchange_calendars as xc  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    return xc.get_calendar("XTAE", start=NYSE_FROM.isoformat())


@cache
def tel_aviv_days() -> IntArray:
    """XTAE's session days (Tel Aviv's holidays and the 2026 switch to Monday to Friday)."""
    stamps: np.ndarray = _tel_aviv().sessions.to_numpy()
    return stamps.astype("datetime64[D]").astype(np.int64)


@cache
def year_end_sessions(exchange: Literal["XNYS", "XTAE", "XLON"], year: int) -> tuple[date, ...]:
    """The sessions of December of ``year`` and of the January after it, by the exchange's own
    holidays. Asked for by their dates, so they do not end a year from today as the rest do."""
    import exchange_calendars as xc  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    found = xc.get_calendar(exchange, start=f"{year}-12-01", end=f"{year + 1}-01-31")
    return tuple(d.date() for d in found.sessions)


def open_days(info: SymbolInfo) -> IntArray | None:
    """The day numbers ``info``'s exchange was open, holidays included (the NYSE, Tel Aviv's
    XTAE), or None for a calendar whose holidays are not known (``weekdays``, ``always``)."""
    name = calendar_for(info)
    if name == "nyse":
        return sessions("nyse")[0]
    return tel_aviv_days() if name == "tase" else None


def unpriced_days(open_: IntArray, bar_days: IntArray) -> tuple[int, int]:
    """(open days from the first bar's day to the last's, those of them with no bar).

    Only the days ``open_`` knows count: a bar's day outside them adds nothing, and nothing is
    counted before the calendar's first day or after the last bar."""
    if len(bar_days) == 0 or len(open_) == 0:
        return 0, 0
    lo, hi = max(int(bar_days.min()), int(open_[0])), int(bar_days.max())
    span = open_[(open_ >= lo) & (open_ <= hi)]
    return len(span), int(np.count_nonzero(~np.isin(span, bar_days)))


@dataclass(frozen=True, slots=True)
class DayOff:
    """A weekday an exchange is closed (``holiday``) or closes early (``early_close``, its local
    ``close`` 'HH:MM')."""

    day: date
    kind: Literal["holiday", "early_close"]
    name: str
    close: str | None = None


@cache
def _nyse_holiday_names() -> dict[date, str]:
    _, _, last = sessions("nyse")
    names: pd.Series = _nyse().regular_holidays.holidays(
        NYSE_FROM.isoformat(), date.fromordinal(last + _EPOCH).isoformat(), return_name=True
    )
    return {d.date(): str(v) for d, v in zip(pd.DatetimeIndex(names.index), names, strict=True)}


def nyse_days_off(start: date, end: date) -> list[DayOff]:
    """The NYSE's holidays and early closes in ``start..end`` (inclusive), oldest first: a weekday
    without a session is a holiday (named when it is a regular one), a session closing before
    16:00 New York an early close. Nothing outside the calendar's known days (before 1990, or
    past about a year ahead, where every weekday would look closed)."""
    days, first, last = sessions("nyse")
    lo, hi = max(_day(start), first), min(_day(end), last)
    if lo > hi:
        return []
    weekdays = _weekmask_days(lo, hi + 1, (1, 2, 3, 4, 5))
    closed = weekdays[~np.isin(weekdays, days)]
    names = _nyse_holiday_names()
    out = [
        DayOff(d, "holiday", names.get(d, "Market closed"))
        for d in (date.fromordinal(int(n) + _EPOCH) for n in closed)
    ]
    schedule = _nyse_schedule()
    window = schedule.loc[start.isoformat() : end.isoformat()]
    local = window["close"].dt.tz_convert(TIMEZONES["nyse"])
    hours, minutes = local.dt.hour.to_numpy(), local.dt.minute.to_numpy()
    for stamp, h, m in zip(window.index, hours, minutes, strict=True):
        if (h, m) < (16, 0):
            close = f"{int(h):02d}:{int(m):02d}"
            out.append(DayOff(pd.Timestamp(stamp).date(), "early_close", "Early close", close))
    return sorted(out, key=lambda d: d.day)


#: XTAE's names that are not the usual ones here.
_TASE_NAMES = {
    "Passover II Eve": "Last day of Passover, eve",
    "Passover II": "Last day of Passover",
    "Pentecost Eve": "Shavuot eve",
    "Pentecost": "Shavuot",
    "New Year's Eve": "Rosh Hashanah eve",
    "New Year": "Rosh Hashanah",
    "New Year II": "Rosh Hashanah",
    "Market Holiday": "Market closed",
}


@cache
def _all_tase_days_off() -> tuple[DayOff, ...]:
    """Every one XTAE knows. A day it closes early closes before most of its year's days of that
    weekday: a Friday's session is always shorter, and is no half day. An unplanned closure (an
    election day) is not known."""
    calendar = _tel_aviv()
    open_ = tel_aviv_days()
    first, last, switch = int(open_[0]), int(open_[-1]), _day(TASE_MONDAY_TO_FRIDAY)
    weekdays = np.concatenate(
        [
            _weekmask_days(first, switch, (7, 1, 2, 3, 4)),
            _weekmask_days(switch, last + 1, (1, 2, 3, 4, 5)),
        ]
    )
    names: pd.Series = calendar.regular_holidays.holidays(
        date.fromordinal(first + _EPOCH).isoformat(),
        date.fromordinal(last + _EPOCH).isoformat(),
        return_name=True,
    )
    named = {d.date(): str(v) for d, v in zip(pd.DatetimeIndex(names.index), names, strict=True)}
    out: list[DayOff] = []
    for n in weekdays[~np.isin(weekdays, open_)]:
        day = date.fromordinal(int(n) + _EPOCH)
        name = named.get(day, "Market closed")
        out.append(DayOff(day, "holiday", _TASE_NAMES.get(name, name)))
    closes: pd.Series = calendar.schedule["close"].dt.tz_convert(TIMEZONES["tase"])
    at = closes.dt.strftime("%H:%M")
    index = pd.DatetimeIndex(closes.index)
    # The usual close of a weekday in a year is its commonest.
    usual = at.groupby([index.year, index.day_of_week]).transform(_commonest)
    for stamp, close in at[at < usual].items():
        out.append(
            DayOff(pd.Timestamp(str(stamp)).date(), "early_close", "Early close", str(close))
        )
    return tuple(sorted(out, key=lambda d: d.day))


def _commonest(values: pd.Series) -> str:
    return str(values.mode().iloc[0])


def tase_days_off(start: date, end: date) -> list[DayOff]:
    """Tel Aviv's holidays and early closes in ``start..end`` (inclusive), oldest first."""
    return [d for d in _all_tase_days_off() if start <= d.day <= end]


def days_off_until() -> date:
    """The last day the days off of both exchanges are known for (about a year ahead)."""
    last = min(sessions("nyse")[2], int(tel_aviv_days()[-1]))
    return date.fromordinal(last + _EPOCH)


@cache
def nyse_hours() -> tuple[IntArray, IntArray, IntArray]:
    """(session day numbers, open, close) of the NYSE's regular sessions, in UTC epoch seconds.

    Half days close early (13:00 New York the day after Thanksgiving): bars after the close are
    extended hours, whatever the clock says.
    """
    schedule = _nyse_schedule()
    days = schedule.index.to_numpy().astype("datetime64[D]").astype(np.int64)

    def seconds(column: str) -> IntArray:
        utc = schedule[column].dt.tz_convert(None).to_numpy()
        return utc.astype("datetime64[s]").astype(np.int64)

    return days, seconds("open"), seconds("close")


def nyse_last_close(ts: float) -> int:
    """The last NYSE regular close at or before ``ts`` (UTC seconds; 0: none known)."""
    _, _, closes = nyse_hours()
    k = int(np.searchsorted(closes, ts, side="right"))
    return int(closes[k - 1]) if k else 0


@cache
def utc_days() -> tuple[IntArray, IntArray, IntArray]:
    """``nyse_hours``' shape for a market that never closes: every UTC day, open at its midnight
    and closed at the next."""
    days = np.arange(_LAST, dtype=np.int64)
    opens = days * SECONDS_PER_DAY
    return days, opens, opens + SECONDS_PER_DAY


def hours_of(info: SymbolInfo) -> tuple[IntArray, IntArray, IntArray]:
    """(session day numbers, open, close) of the sessions Alpaca serves ``info`` in: the NYSE's
    regular ones, or (crypto) the UTC days."""
    return utc_days() if info.never_closes else nyse_hours()


def nyse_session_at(ts: float) -> tuple[int, int] | None:
    """(open, close) of the NYSE regular session holding the instant ``ts`` (UTC s), or None."""
    _, opens, closes = nyse_hours()
    i = int(np.searchsorted(opens, ts, side="right")) - 1
    return (int(opens[i]), int(closes[i])) if i >= 0 and ts < closes[i] else None


@cache
def sessions(name: str) -> tuple[IntArray, int, int]:
    """(session day numbers, first known day, last known day) of a calendar."""
    if name == "nyse":
        stamps: np.ndarray = _nyse_schedule().index.to_numpy()
        days = stamps.astype("datetime64[D]").astype(np.int64)
        return days, _day(NYSE_FROM), int(days[-1])
    if name == "tase":
        switch = _day(TASE_MONDAY_TO_FRIDAY)
        days = np.concatenate(
            (
                _weekmask_days(0, switch, (7, 1, 2, 3, 4)),
                _weekmask_days(switch, _LAST, (1, 2, 3, 4, 5)),
            )
        )
        return days, 0, _LAST - 1
    if name == "weekdays":
        return _weekmask_days(0, _LAST, (1, 2, 3, 4, 5)), 0, _LAST - 1
    if name == "always":
        return np.arange(_LAST, dtype=np.int64), 0, _LAST - 1
    raise ValueError(f"Unknown calendar {name!r} (one of {', '.join(CALENDARS)})")
