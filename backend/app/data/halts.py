r"""Trading halts of US stocks and ETFs (E8, ADR 0075): what a status message says, and where a
halt keeps a bar's fills from its price.

**A status message** of Alpaca's stream (``{"T":"s","S","sc","sm","rc","rm","t","z"}``) halts a
symbol when its code is a halt (``2`` on the NYSE's tapes, ``H`` on Nasdaq's) or a volatility
pause (``P``), and resumes it when it is a resumption (``3``, ``T``); the rest (imbalances, price
indications, a quotation resumption while trading is still halted) change nothing. A halt is a
**LULD pause** when its code is ``P`` or its reason is one (``M`` on the NYSE's tapes, ``LUDP`` or
``LUDS`` on Nasdaq's); otherwise it is a halt (news pending, a regulatory halt...). Its time is
the message's own (the SIP's), never this machine's clock. ``scripts/alpaca_auctions_probe.py``
records the codes on the user's machine; the constants change with its output if it disagrees.

**Where a bar meets a halt** (``place``, ``BarFrame.halt``): each bar spans
:math:`[s_t, e_t)`, an intraday bar from its time for its interval (to its session's close at
most), a daily or longer bar from its first session's open to its last session's close. With a
halt :math:`[h_0, h_1]` (one without a recorded resumption ends at its session's close):

- **frozen**: :math:`h_0 \le s_t` and :math:`h_1 \ge e_t`, nothing traded in the bar;
- **held close**: :math:`h_0 < e_t \le h_1`, the bar ended halted: its close is the last price
  before the halt, and nothing could fill there;
- **a gap inside**: :math:`s_t < h_0` and :math:`h_1 < e_t`, the price jumped from the last trade
  before the halt (:math:`b`) to the first after it (:math:`a`) inside the bar; the first such
  halt of a bar is kept (shortcut: one a bar; a daily bar of a day of several LULD pauses keeps
  the first's). A bar that opens in a halt needs nothing: its open is the first trade after it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.data.auctions import ends
from app.data.seconds import NS
from app.data.trading_calendar import nyse_hours
from app.models.bars import BarFrame, FloatArray, IntArray, Interval

HALTED = frozenset({"2", "H", "P"})
RESUMED = frozenset({"3", "T"})
LULD_REASONS = frozenset({"M", "LUDP", "LUDS"})
FROZEN, HELD_CLOSE, BEFORE, AFTER = range(4)  # BarFrame.halt's columns


@dataclass(frozen=True, slots=True)
class Change:
    """A halt or a resumption of a symbol (Alpaca's spelling), at the SIP's time."""

    symbol: str
    time: float  # UTC epoch seconds
    halted: bool
    kind: str  # halt | luld; "" for a resumption
    reason: str


@dataclass(frozen=True, slots=True)
class Halt:
    """A recorded halt; the prices are split-adjusted like the bars (``NaN``: not known)."""

    start: float  # UTC epoch seconds
    end: float  # NaN: no resumption recorded
    kind: str
    reason: str
    before: float = math.nan  # the last price before it
    after: float = math.nan  # the first price after it


def change(m: Mapping[str, Any]) -> Change | None:
    """A status message as a halt or a resumption; None for any other message."""
    code = str(m.get("sc", ""))
    if m.get("T") != "s" or code not in HALTED | RESUMED:
        return None
    try:
        at = int(np.datetime64(str(m["t"]).rstrip("Z"), "ns").astype(np.int64)) / NS
    except (KeyError, ValueError):
        return None
    rc = str(m.get("rc") or "")
    halted = code in HALTED
    kind = ("luld" if code == "P" or rc in LULD_REASONS else "halt") if halted else ""
    return Change(str(m.get("S", "")), at, halted, kind, str(m.get("rm") or m.get("sm") or rc))


def changes(frame: Sequence[Mapping[str, Any]]) -> list[Change]:
    """The halts and resumptions of a frame's messages, in the order they came."""
    found = (change(m) for m in frame)
    return [c for c in found if c is not None]


def spans(frame: BarFrame, interval: Interval) -> tuple[IntArray, IntArray]:
    """Each bar's span ``[start, end)`` in UTC seconds; (0, 0) where a daily or longer bar has no
    session (a holiday of synthetic bars)."""
    days, opens, closes = nyse_hours()
    t = frame.time
    if interval.is_intraday:
        at = np.maximum(np.searchsorted(opens, t, side="right") - 1, 0)
        inside = (t >= opens[at]) & (t < closes[at])
        step = t + interval.seconds
        return t, np.where(inside, np.minimum(step, closes[at]), step)
    first, last = ends(frame, interval)
    i, j = np.searchsorted(days, first), np.searchsorted(days, last)
    i, j = np.minimum(i, len(days) - 1), np.minimum(j, len(days) - 1)
    return np.where(first >= 0, opens[i], 0), np.where(last >= 0, closes[j], 0)


def place(frame: BarFrame, interval: Interval, halts: Sequence[Halt]) -> FloatArray:
    """``BarFrame.halt`` of ``frame`` (bars of ``interval``) from ``halts``, in time order."""
    out = np.zeros((len(frame), 4))
    out[:, [BEFORE, AFTER]] = np.nan
    if not halts or not len(frame):
        return out
    start, end = spans(frame, interval)
    closes = nyse_hours()[2]
    taken = np.zeros(len(frame), dtype=np.bool_)
    for h in halts:  # few: a loop over the halts, each over every bar at once
        last = h.end
        if math.isnan(last):  # no resumption recorded: it ends with its session
            last = float(closes[min(int(np.searchsorted(closes, h.start)), len(closes) - 1)])
        out[(h.start <= start) & (last >= end) & (end > start), FROZEN] = 1.0
        out[(h.start < end) & (last >= end), HELD_CLOSE] = 1.0
        inside = (start < h.start) & (last < end) & ~taken
        out[inside, BEFORE], out[inside, AFTER] = h.before, h.after
        taken |= inside
    return out
