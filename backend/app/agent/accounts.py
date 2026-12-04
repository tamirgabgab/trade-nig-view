r"""A live paper account in shekels (AG2, ADR 0090): when it decides, its pauses, and its shekels.

* **When a profile decides.** Day and Swing decide on a bar as soon as it closes, on the newest
  bars, provisional ones too: their next bar opens at once. Position and Long-term wait
  ``FINAL_S`` (16 minutes) for the final bar: their next open is the next session. An account's
  cursor is now minus its profile's wait.
* **Its state** is in its journal: a ``pause`` row stops new entries from its cursor, ``resume``
  lets them in again, ``retire`` ends the account for good (its last run is to that moment); a
  ``kill`` row (AG4, the kill switch) stops it: flat, it enters nothing again (Reset only).
* **A decision is late** when it is written after the open it was meant for (with ``GRACE_S``):
  the app was closed when its bar closed.
* **The shekels** (a dollar sleeve translated): the capital :math:`C` in shekels is converted once,
  at :math:`X_0`, the Bank of Israel's representative rate of the last day before the start:
  :math:`E_0 = C / X_0` dollars. The engine counts in dollars; the account in shekels at moment
  :math:`t` is :math:`E_t X_t` (the rate of the last BoI day on or before :math:`t`'s UTC day).
  The profit splits exactly in two:

  .. math:: E_t X_t - E_0 X_0 = \underbrace{(E_t - E_0) X_t}_{\text{trading}}
            + \underbrace{E_0 (X_t - X_0)}_{\text{the dollar}}
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import date, datetime, timedelta
from typing import Literal

import numpy as np

from app.backtest.portfolio import Limits
from app.backtest.profiles import ProfileId
from app.data.trading_calendar import nyse_hours
from app.errors import DataUnavailableError
from app.macro.series import MacroSeries
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray

from .journal import JournalRow
from .runner import Span

#: Position and Long-term wait this long after a close for the final bar (SIP is 15 min behind).
FINAL_S = 16 * 60
#: A decision written this long after the open it was for is late.
GRACE_S = 120
#: No resume yet: the pause runs to the end of time.
FOREVER = 2**62

Status = Literal["live", "paused", "stopped", "retired"]

#: A new account's limits (AG4, the user's answer 66): 100 % is no leverage; the daily loss is a
#: Day or Swing account's only.
LIMITS: dict[ProfileId, Limits] = {
    ProfileId.DAY: Limits(
        max_exposure_pct=100,
        max_symbol_pct=25,
        max_positions=8,
        daily_loss_pct=2,
        kill_drawdown_pct=10,
    ),
    ProfileId.SWING: Limits(
        max_exposure_pct=100,
        max_symbol_pct=25,
        max_positions=10,
        daily_loss_pct=3,
        kill_drawdown_pct=15,
    ),
    ProfileId.POSITION: Limits(
        max_exposure_pct=100, max_symbol_pct=25, max_positions=12, kill_drawdown_pct=20
    ),
    ProfileId.LONG_TERM: Limits(
        max_exposure_pct=100, max_symbol_pct=30, max_positions=12, kill_drawdown_pct=25
    ),
}


def strictest(profiles: Iterable[ProfileId]) -> Limits:
    """Each limit at its strictest among ``profiles``' (a portfolio's, AG4): off only where it
    is off for all of them."""
    chosen = [LIMITS[p].model_dump() for p in profiles]
    return Limits.model_validate(
        {
            k: min((v for c in chosen if (v := c[k]) is not None), default=None)
            for k in Limits.model_fields
        }
    )


def wait_of(profile: ProfileId) -> int:
    """Seconds after a bar's close the profile decides on it."""
    return 0 if profile in (ProfileId.DAY, ProfileId.SWING) else FINAL_S


def cursor_now(profile: ProfileId, now: datetime) -> int:
    """An account's cursor at ``now``: the bars closed by it are decided."""
    return int(now.timestamp()) - wait_of(profile)


def status_of(rows: Sequence[JournalRow]) -> Status:
    """Retired for good, stopped by its kill switch, or paused since its last ``pause`` row not
    resumed yet."""
    state: Status = "live"
    for r in rows:
        if r.kind == "retire":
            return "retired"
        if r.kind in ("pause", "resume"):
            state = "paused" if r.kind == "pause" else "live"
    return "stopped" if killed_at(rows) is not None else state


def killed_at(rows: Sequence[JournalRow]) -> int | None:
    """Its kill switch's close (AG4), once journaled."""
    return next((r.known_at for r in rows if r.kind == "kill"), None)


def pauses(rows: Sequence[JournalRow]) -> list[Span]:
    """Each pause: its cursor and its resume's (none yet: ``FOREVER``)."""
    spans: list[Span] = []
    start: int | None = None
    for r in rows:
        if r.kind == "pause" and start is None:
            start = r.known_at or 0
        elif r.kind == "resume" and start is not None:
            spans.append((start, r.known_at or 0))
            start = None
    return [*spans, (start, FOREVER)] if start is not None else spans


def retired_at(rows: Sequence[JournalRow]) -> int | None:
    return next((r.known_at for r in rows if r.kind == "retire"), None)


def next_open(moment: int) -> int:
    """The moment itself inside an NYSE session, else the next session's open."""
    _, opens, closes = nyse_hours()
    i = int(np.searchsorted(opens, moment, side="right")) - 1
    if i >= 0 and moment < closes[i]:
        return moment
    return int(opens[min(i + 1, len(opens) - 1)])


def late(row: JournalRow, wall: datetime) -> bool:
    """Written after the open its bar's decision was for (``GRACE_S`` allowed)."""
    known = row.known_at
    return known is not None and wall.timestamp() > next_open(known) + GRACE_S


def first_session(now: datetime) -> date:
    """The next NYSE session that has not opened by ``now``: where a new account starts flat."""
    days, opens, _ = nyse_hours()
    i = min(int(np.searchsorted(opens, now.timestamp(), side="right")), len(days) - 1)
    return date(1970, 1, 1) + timedelta(days=int(days[i]))


def rate_before(series: MacroSeries, day: date) -> tuple[float, date]:
    """The last BoI rate on a day before ``day``: an account's :math:`X_0`."""
    found = rate_at(series, (day - date(1970, 1, 1)).days * SECONDS_PER_DAY - 1)
    if found is None:
        raise DataUnavailableError(f"No Bank of Israel dollar rate before {day} yet")
    return found


def rate_at(series: MacroSeries, moment: int) -> tuple[float, date] | None:
    """The rate at ``moment`` (its UTC day's BoI rate, else the last before) and its day."""
    at = int(np.searchsorted(series.days, moment // SECONDS_PER_DAY, side="right")) - 1
    if at < 0:
        return None
    return float(series.values[at]), date(1970, 1, 1) + timedelta(days=int(series.days[at]))


def rates_at(series: MacroSeries, times: IntArray, first: float) -> FloatArray:
    """The rate at each moment: its UTC day's BoI rate, else the last before; ``first`` before
    any (the account's :math:`X_0`)."""
    at = np.searchsorted(series.days, times // SECONDS_PER_DAY, side="right") - 1
    known = at >= 0
    return np.where(known, series.values[np.maximum(at, 0)], first)


def parts(e0: float, x0: float, et: float, xt: float) -> tuple[float, float]:
    """(trading, the dollar) in shekels (module docstring); they add up to the profit."""
    return (et - e0) * xt, e0 * (xt - x0)
