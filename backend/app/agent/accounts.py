r"""A live paper account in shekels (AG2, ADR 0090): when it decides, its pauses, and its shekels.

* **When a profile decides.** Day and Swing decide on a bar as soon as it closes, on the newest
  bars, provisional ones too: their next bar opens at once. Position and Long-term wait
  ``FINAL_S`` (16 minutes) for the final bar: their next open is the next session. An account's
  cursor is now minus its profile's wait.
* **Its state** is in its journal: a ``pause`` row stops new entries from its cursor, ``resume``
  lets them in again, ``retire`` ends the account for good (its last run is to that moment); a
  ``kill`` row (AG4, the kill switch) stops it: flat, it enters nothing again (Reset only). The
  stop rule's ``pause`` row (BT4, ``app.agent.service``) has the reason ``BELOW_BAND``.
* **Its versions** (ADR 0332): a run writes the versions it was computed with, the engine's and each
  indicator's it read, where they are not the last run's, and a ``version`` row for each that
  changed. The account goes on, its curve and trades computed with the new one from its start; its
  journal keeps what it decided then.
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

from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, Literal, cast

import numpy as np
from pydantic import BaseModel, Field

from app.backtest.engine import ENGINE_VERSION
from app.backtest.portfolio import Limits
from app.backtest.profiles import ProfileId
from app.data.trading_calendar import nyse_hours
from app.errors import DataUnavailableError
from app.indicators.catalog import CATALOG
from app.macro.series import MacroSeries
from app.models.agents import LIMITS
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray

from .definition import AgentDefinition
from .journal import ENGINE, JournalRow
from .runner import Span

#: Position and Long-term wait this long after a close for the final bar (SIP is 15 min behind).
FINAL_S = 16 * 60
#: A decision written this long after the open it was for is late.
GRACE_S = 120
#: No resume yet: the pause runs to the end of time.
FOREVER = 2**62

Status = Literal["live", "paused", "stopped", "retired"]
#: A pause's ``reason`` when the stop rule wrote it; the user's has none.
BELOW_BAND = "below_band"


def strictest(profiles: Iterable[ProfileId], table: Mapping[ProfileId, Limits] = LIMITS) -> Limits:
    """Each limit at its strictest among ``profiles``' in ``table`` (Settings > Agents'; a
    portfolio's, AG4): off only where it is off for all of them."""
    chosen = [table[p].model_dump() for p in profiles]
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


def rule_since(definition: AgentDefinition, rows: Sequence[JournalRow]) -> str | None:
    """When its stop rule was set (UTC, ISO 8601): as it opened, or added later; None: it has
    none."""
    if definition.stop_below_band:
        return rows[0].wall if rows else ""
    return next((r.wall for r in rows if r.kind == "rule"), None)


def paused_by_rule(rows: Sequence[JournalRow]) -> bool:
    """Whether the last pause is the stop rule's."""
    last = next((r for r in reversed(rows) if r.kind == "pause"), None)
    return last is not None and last.reason == BELOW_BAND


def sessions_since(start: date, cursor: int) -> int:
    """NYSE sessions from ``start``'s that closed by ``cursor``."""
    days, _, closes = nyse_hours()
    first = int(np.searchsorted(days, (start - date(1970, 1, 1)).days))
    return max(int(np.searchsorted(closes, cursor, side="right")) - first, 0)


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


def retired_why(rows: Sequence[JournalRow]) -> str | None:
    """The user's words when it was retired (BT4; None: retired before they were asked)."""
    row = next((r for r in rows if r.kind == "retire"), None)
    return None if row is None else cast("str | None", (row.detail or {}).get("reason"))


def computed_with(rows: Iterable[JournalRow]) -> dict[str, int]:
    """The versions its last run was computed with (empty: no run since ADR 0332)."""
    found: dict[str, int] = {}
    for r in rows:
        if r.kind == "run":
            found = cast("dict[str, int]", (r.detail or {}).get("versions", found))
    return found


class Moved(BaseModel):
    """An indicator, or the backtest engine, and its version before and after."""

    name: str
    before: int
    after: int


class VersionChange(BaseModel):
    """What an account is computed with that changed between two of its runs."""

    wall: str | None = Field(
        description="When its journal took it (UTC, ISO 8601); null: since its last run"
    )
    moved: list[Moved]
    gone: int = Field(description="Its journal's rows that the run no longer gives")
    added: int = Field(description="The rows before the run that it gives and its journal had not")


def version_changes(rows: Sequence[JournalRow]) -> list[VersionChange]:
    """Each change the journal holds, then that since its last run, which its next one writes (a
    retired account has none, and its curve is computed with it all the same)."""
    names = {k: spec.name for k, spec in CATALOG.items()} | {ENGINE: "The backtest engine"}
    now = {k: spec.version for k, spec in CATALOG.items()} | {ENGINE: ENGINE_VERSION}
    out: list[VersionChange] = []
    moved: list[Moved] = []
    for r in rows:
        detail = cast("dict[str, Any]", r.detail or {})
        if r.kind == "version":
            name = str(names.get(detail["id"], detail["id"]))
            moved.append(Moved(name=name, before=detail["from"], after=detail["to"]))
        elif r.kind == "run" and moved:  # written with them
            gone, added = len(detail["gone"]), detail["late"]
            out.append(VersionChange(wall=r.wall, moved=moved, gone=gone, added=added))
            moved = []
    for k, v in computed_with(rows).items():
        if now.get(k, v) != v:
            moved.append(Moved(name=names[k], before=v, after=now[k]))
    return [*out, VersionChange(wall=None, moved=moved, gone=0, added=0)] if moved else out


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
