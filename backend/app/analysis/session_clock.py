r"""The session clock (DT2, ADR 0124): each session's flat-by time, a bar's place in its session and
the last bar that ends by flat-by. Only the exchange calendar is read (early closes included), never
the bars after a bar, so nothing here looks ahead.

**Flat-by.** Session :math:`d` opens at :math:`O_d` and closes at :math:`C_d` (UTC s,
``trading_calendar.hours_of``). With no time of the user's own, :math:`F_d = C_d`; with a time
:math:`\tau` on the exchange's clock, :math:`F_d = \min(C_d, \tau \text{ on } d\text{'s date})`.

**A bar's end.** A bar opening at :math:`t` in session :math:`d` ends at
:math:`\min(t + \Delta, C_d)` (:math:`\Delta` the shortest step between bars; a regular session's
last bar ends at its close, so the last 1h bar of a day is half an hour). A bar is *inside*
flat-by when it ends by :math:`F_d`.

**Place in the session.** :math:`q_t = \text{round}((t - O_d) / \Delta)`, the bar's number from the
session's open; two bars are at the same time of day when their :math:`q` differ by at most k.
"""

from __future__ import annotations

import re
from functools import cache

import numpy as np
import pandas as pd

from app.data.trading_calendar import TIMEZONES, calendar_for, nyse_hours, utc_days
from app.models.bars import SECONDS_PER_DAY, IntArray
from app.models.symbols import SymbolInfo

Hours = tuple[IntArray, IntArray, IntArray]
HHMM = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")


def parse_time(text: str) -> tuple[int, int]:
    """'HH:MM' (24 hours) as (hours, minutes); ValueError otherwise."""
    found = HHMM.fullmatch(text)
    if found is None:
        raise ValueError(f"{text!r} is not a time of day as HH:MM")
    return int(found[1]), int(found[2])


def flat_times(opens: IntArray, closes: IntArray, zone: str, mine: str | None) -> IntArray:
    """Each session's flat-by (UTC s): its close, or the earlier of the close and ``mine`` ('HH:MM'
    on the clock of ``zone``) on the session's local date."""
    if mine is None:
        return closes
    hh, mm = parse_time(mine)
    local = pd.to_datetime(opens, unit="s", utc=True).tz_convert(zone).tz_localize(None)
    wall = local.normalize() + pd.Timedelta(hours=hh, minutes=mm)
    utc = wall.tz_localize(zone, ambiguous=True, nonexistent="shift_forward").tz_convert("UTC")
    at = utc.tz_localize(None).to_numpy().astype("datetime64[s]").astype(np.int64)
    return np.minimum(closes, at)


@cache
def _hours(always_open: bool, zone: str, mine: str | None) -> Hours:
    _, opens, closes = utc_days() if always_open else nyse_hours()
    return opens, closes, flat_times(opens, closes, zone, mine)


def supported(info: SymbolInfo) -> bool:
    """Whether ``hours`` holds ``info``'s sessions: the NYSE's regular ones or a coin's UTC days
    (futures, forex and Tel Aviv keep sessions of their own, which it does not model)."""
    return calendar_for(info) in ("nyse", "always")


def hours(info: SymbolInfo, mine: str | None) -> Hours:
    """(opens, closes, flat-by) of the sessions ``info`` trades in (``hours_of``: the NYSE's, or a
    coin's UTC days), UTC s; ``mine`` on the exchange's clock (UTC for a coin)."""
    zone = "UTC" if info.always_open else TIMEZONES[calendar_for(info)]
    return _hours(info.always_open, zone, mine)


def step_of(time: IntArray) -> int:
    """The shortest step between two bars (s); 0 with fewer than two bars."""
    return int(np.diff(time).min()) if len(time) > 1 else 0


def session_index(time: IntArray, opens: IntArray) -> IntArray:
    """The row of each bar's session in the calendar (the last open at or before the bar)."""
    return np.clip(np.searchsorted(opens, time, side="right") - 1, 0, None).astype(np.int64)


def bar_ends(time: IntArray, step: int, closes: IntArray, day: IntArray) -> IntArray:
    """Each bar's end: ``time + step``, at its session's close at the latest (a bar opening after
    the close, in the extended hours, keeps its full step)."""
    close = closes[day]
    return np.where(time < close, np.minimum(time + step, close), time + step)


def place(time: IntArray, step: int, opens: IntArray, day: IntArray) -> IntArray:
    """Each bar's number from its session's open, ``round((t - O) / step)``."""
    return np.rint((time - opens[day]) / max(step, 1)).astype(np.int64)


def last_inside(session: IntArray, ends: IntArray, flats: IntArray) -> IntArray:
    """For each bar, the index of the last bar of its session that ends by the session's flat-by
    (``flats``, per bar); the bar before the session's first when none does. The bars inside
    flat-by are a prefix of their session (times rise, flat-by is fixed)."""
    n = len(session)
    starts = np.flatnonzero(np.concatenate(([True], session[1:] != session[:-1])))
    first = starts[np.searchsorted(starts, np.arange(n), side="right") - 1]
    inside = (ends <= flats).astype(np.int64)
    count = np.add.reduceat(inside, starts) if n else np.zeros(0, dtype=np.int64)
    per = np.repeat(count, np.diff(np.concatenate((starts, [n]))))
    return (first + per - 1).astype(np.int64)


def bars_left(t0: int, step: int, close: int, flat: int) -> int:
    """Bars after the one opening at ``t0`` that end by ``flat`` in the same session (the origin's
    horizon to flat-by, from the calendar alone)."""
    if step <= 0 or step >= SECONDS_PER_DAY:
        return 0
    count, t = 0, t0 + step
    while t < close and min(t + step, close) <= flat:
        count += 1
        t += step
    return count
