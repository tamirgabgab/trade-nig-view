"""Exchange trading calendars: which days are sessions, known in advance (holidays are published).

* ``nyse``: the NYSE calendar of ``exchange_calendars`` (holidays and early closes), from 1990 to
  about a year ahead; days outside it are unknown.
* ``tase``: Tel Aviv by its weekdays only (Sunday to Thursday, Monday to Friday from 2026-01-05),
  **without holidays**: the library's XTAE calendar fails to build (4.13.3, the 2026 change).
* ``weekdays``: Monday to Friday, for 24-hour markets (futures, forex) and synthetic symbols.
* ``always``: every day, for a market that never closes (crypto, E5): a day is a UTC day.

Only this module imports ``exchange_calendars``.
"""

from __future__ import annotations

from datetime import date
from functools import cache

import numpy as np
import pandas as pd

from app.models.bars import SECONDS_PER_DAY, IntArray
from app.models.symbols import SymbolInfo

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


def calendar_for(info: SymbolInfo) -> str:
    """The calendar of a symbol, from its exchange (a market that never closes: ``always``)."""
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
def _nyse_schedule() -> pd.DataFrame:
    """The NYSE schedule (session index; ``open``, ``close`` in UTC), early closes included."""
    import exchange_calendars as xc  # noqa: PLC0415  # pyright: ignore[reportMissingTypeStubs]

    cal = xc.get_calendar("XNYS", start=NYSE_FROM.isoformat())
    schedule: pd.DataFrame = cal.schedule
    return schedule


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
    return utc_days() if info.always_open else nyse_hours()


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
