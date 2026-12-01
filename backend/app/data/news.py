r"""News headlines of US stocks and ETFs (E9, ADR 0080): what one is, and which bar it counts in.

Alpaca serves Benzinga's headlines (``/v1beta1/news``) with the time each was created and the
symbols it names. Only counts are made of them: no sentiment score, no guessed direction.

**The bar a headline counts in.** Each bar :math:`i` has a close time :math:`e_i` (``ends``):
the session's close for a daily bar (13:00 New York on a half day), the close of the period's last
session for a weekly or monthly one, and :math:`\min(t_i + \Delta, \text{close})` for an intraday
bar of the regular session (:math:`t_i + \Delta` outside it). A headline at time :math:`h` counts
in the first bar that closes at or after it,

.. math:: e_{i-1} < h \le e_i,

so a headline after the close, or over a weekend, counts in the next session's bar: it was not
known when this one closed. The count of bar :math:`i` is the number of such headlines,
:math:`n_i`; bar :math:`i` only reads headlines up to its own close, so a value at bar :math:`t`
uses nothing after bar :math:`t`.

**Never a made-up zero.** :math:`n_i` is ``NaN`` unless the headlines of its window,
:math:`(e_{i-1}, e_i]`, were all asked of the provider: the covered span :math:`[a, b]` holds
them, :math:`e_{i-1} + 1 \ge a` and :math:`e_i \le b`. A bar still open (:math:`e_i > now`)
counts what has come so far while the span is fresh (:math:`b \ge now - \text{GRACE\_S}`). The
first bar of a frame has no :math:`e_{i-1}` and so no count.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, cast

import numpy as np

from app.data.resample import period_keys
from app.data.trading_calendar import nyse_hours
from app.models.bars import SECONDS_PER_DAY, BarFrame, FloatArray, IntArray, Interval

#: Alpaca's headlines begin in 2015.
NEWS_START = date(2015, 1, 1)
#: A bar still open counts its headlines while the covered span is this fresh (the poll runs
#: every five minutes).
GRACE_S = 15 * 60


@dataclass(frozen=True, slots=True)
class Headline:
    id: int
    time: int  # when it was created, UTC epoch seconds
    headline: str
    source: str
    url: str
    symbols: tuple[str, ...]  # ChartLab's spelling (BRK-B)


def _seconds(text: str) -> int:
    return int(datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp())


def parse(item: Mapping[str, Any]) -> Headline:
    """One headline of Alpaca's ``news`` list."""
    symbols = cast("list[object]", item.get("symbols") or [])
    return Headline(
        id=int(item["id"]),
        time=_seconds(str(item["created_at"])),
        headline=str(item.get("headline") or ""),
        source=str(item.get("source") or ""),
        url=str(item.get("url") or ""),
        symbols=tuple(str(s).replace(".", "-") for s in symbols),
    )


def ends(frame: BarFrame, interval: Interval) -> IntArray:
    """When each bar closes, UTC epoch seconds; -1 for a weekly or monthly bar without a
    session."""
    t = frame.time
    if not len(frame):
        return t.copy()
    days, opens, closes = nyse_hours()
    if interval.is_intraday:
        at = np.maximum(np.searchsorted(opens, t, side="right") - 1, 0)
        inside = (t >= opens[at]) & (t < closes[at])
        return np.where(inside, np.minimum(t + interval.seconds, closes[at]), t + interval.seconds)
    if interval is Interval.D1:
        day = t // SECONDS_PER_DAY
        at = np.minimum(np.searchsorted(days, day), len(days) - 1)
        return np.where(days[at] == day, closes[at], t + SECONDS_PER_DAY)
    keys, session_keys = period_keys(t, interval), period_keys(days * SECONDS_PER_DAY, interval)
    lo = np.searchsorted(session_keys, keys, side="left")
    hi = np.searchsorted(session_keys, keys, side="right") - 1
    return np.where(hi >= lo, closes[np.maximum(hi, 0)], -1)


def counts(
    close: IntArray, times: IntArray, span: tuple[int, int] | None, now: float
) -> FloatArray:
    """:math:`n_i` of each bar closing at ``close`` (``ends``) from the headline ``times``
    (sorted) and the covered ``span`` (first, last; None: nothing asked)."""
    out = np.full(len(close), np.nan)
    if span is None or len(close) < 2:  # noqa: PLR2004 - the first bar has no window
        return out
    first, last = span
    start, end = close[:-1], close[1:]
    live = (end > now) & (last >= now - GRACE_S)
    covered = (start >= 0) & (end >= 0) & (start + 1 >= first) & ((end <= last) | live)
    n = np.searchsorted(times, end, side="right") - np.searchsorted(times, start, side="right")
    out[1:] = np.where(covered, n, np.nan)
    return out


def bar_of(close: IntArray, times: IntArray) -> IntArray:
    """The bar each headline counts in (index into ``close``); -1 for one before the first bar's
    window or after the last bar's close. A bar without a session (a close of -1) gets none."""
    at = np.searchsorted(np.maximum.accumulate(close), times, side="left")
    return np.where((at >= 1) & (at < len(close)), at, -1)
