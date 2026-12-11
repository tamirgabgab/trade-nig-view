r"""The opening-range scan and its trigger (DT6, ADR 0127): each symbol's state on today's closed 5m
bars, in two stages, ranked by how much it trades.

**The range.** Session :math:`d` opens at :math:`O_d`; its range bars start before
:math:`O_d + 60m` (``opening_range``, the indicator DT1's ORB reads). :math:`H^{OR}_d` and
:math:`L^{OR}_d` are their highest high and lowest low.

**Stage 1, closes only (a necessary condition).** With :math:`\bar C_d = \max` of the range bars'
closes (long; the min for a short), a session can trigger only if a closed bar after the range has
:math:`C_t \ge \bar C_d` (long; :math:`\le` short): :math:`H^{OR}_d \ge \bar C_d`, so a close above
the range's high is above every range close. A session that fails it is never searched; one that
passes is a *candidate*. Shortcut, stated: ChartLab's bars arrive with their highs and lows, so the
two stages split the work, not the requests (the pack's first stage is a cheaper download).

**Stage 2, highs and lows: the trigger.** The first closed bar :math:`t` of the session after the
range with

.. math:: C_t > H^{OR}_d \ (\text{long}),\qquad C_t < L^{OR}_d \ (\text{short}),\qquad
   V_t \ge x\,\bar V_d,\qquad \tau_t + \Delta \le E_d

(:math:`\bar V_d` the mean volume of the range bars, :math:`x` the volume multiple, off by default;
:math:`E_d` the end of DT5's entry window, an early close's included). A close beyond the range
that fails the volume is not a trigger; a later bar may be. With the volume off and no window it
is DT1's ``orb_firings``, bar for bar.

**States** at ``now``: *not open yet* (before the session's open), *forming* (the range has not
closed), *triggered* (the bar and its close), *expired* (no trigger by the window's end, with
its last bar in or a bar late), *waiting* (the distance, in %, from the last close to the range's
edge), *no data* (no bar of today: a halt, a thin stock, or no data).

**Most traded.** Relative volume: today's volume to the last closed bar over the mean, over the
``n`` sessions before, of the volume in the same span from their open; or today's dollar volume
:math:`\sum C_t V_t`. The liquidity filter is the mean daily dollar volume of the ``n`` daily bars
before today.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.indicators import opening_range
from app.models.bars import BarFrame, FloatArray, IntArray

Side = Literal["long", "short"]
State = Literal["not_open", "forming", "waiting", "triggered", "expired", "no_data"]
Bools = np.ndarray[tuple[int], np.dtype[np.bool_]]
STEP = 300  # 5m bars
BARS_A_DAY = 78  # 5m bars in a regular session


def _sessions(session: IntArray) -> list[tuple[int, int]]:
    starts: list[int] = np.flatnonzero(
        np.concatenate(([True], session[1:] != session[:-1]))
    ).tolist()
    return list(zip(starts, [*starts[1:], len(session)], strict=True))


def _range_mask(frame: BarFrame, minutes: int) -> Bools:
    """The range bars: those of each session starting before its first bar + ``minutes``."""
    assert frame.session is not None  # noqa: S101 - callers check
    mask = np.zeros(len(frame), dtype=np.bool_)
    for a, e in _sessions(frame.session):
        mask[a:e] = frame.time[a:e] < frame.time[a] + minutes * 60
    return mask


def candidates(frame: BarFrame, minutes: int, side: Side) -> Bools:
    """Stage 1 (closes only), per bar: whether a bar of its session after the range, up to this
    one, closed at or beyond the range's extreme close (module docstring). All False without
    sessions."""
    out = np.zeros(len(frame), dtype=np.bool_)
    if frame.session is None:
        return out
    in_range = _range_mask(frame, minutes)
    c = frame.close
    for a, e in _sessions(frame.session):
        rng = c[a:e][in_range[a:e]]
        if not len(rng):
            continue
        edge = rng.max() if side == "long" else rng.min()
        beyond = (c[a:e] >= edge) if side == "long" else (c[a:e] <= edge)
        out[a:e] = np.logical_or.accumulate(beyond & ~in_range[a:e])
    return out


def triggers(
    frame: BarFrame,
    minutes: int,
    side: Side,
    volume_x: float | None = None,
    ends: FloatArray | None = None,
) -> Bools:
    """Stage 2: the trigger bar of each session (module docstring), searched in the candidates
    only; ``ends`` is each bar's session's window end (UTC s; None: no window)."""
    out = np.zeros(len(frame), dtype=np.bool_)
    if frame.session is None:
        return out
    rng = opening_range.compute(frame, {"minutes": minutes})
    c = frame.close
    beyond = c > rng["high"] if side == "long" else c < rng["low"]  # NaN compares False
    beyond &= candidates(frame, minutes, side)
    if volume_x is not None:
        in_range = _range_mask(frame, minutes)
        mean = np.full(len(frame), np.nan)
        for a, e in _sessions(frame.session):
            vols = frame.volume[a:e][in_range[a:e]]
            mean[a:e] = vols.mean() if len(vols) else np.nan
        beyond &= frame.volume >= volume_x * mean
    if ends is not None:
        beyond &= frame.time + STEP <= ends
    hits = np.flatnonzero(beyond)
    out[hits[np.unique(frame.session[hits], return_index=True)[1]]] = True  # each session's first
    return out


@dataclass(frozen=True, slots=True)
class OrbState:
    side: Side
    state: State
    candidate: bool = False
    level: float | None = None  # the range's high (long) or low (short)
    last: float | None = None  # the last closed bar's close
    last_time: int | None = None
    distance_pct: float | None = None  # the move from the last close to the level, in %
    trigger_time: int | None = None
    trigger_price: float | None = None
    volume_low: bool = False  # a close beyond the range whose volume fell short


def orb_state(
    frame: BarFrame,
    *,
    opens: float,
    window_end: float,
    now: float,
    minutes: int,
    side: Side,
    volume_x: float | None,
) -> OrbState:
    """The state at ``now`` of the session opening at ``opens`` (UTC s), on ``frame``'s closed 5m
    bars (earlier sessions may be in it; nothing after ``now`` is)."""
    if now < opens:
        return OrbState(side, "not_open")
    today = frame.time >= opens
    if frame.session is None or not today.any():
        state: State = "forming" if now < opens + minutes * 60 else "no_data"
        return OrbState(side, state)
    rng = opening_range.compute(frame, {"minutes": minutes})["high" if side == "long" else "low"]
    k = len(frame) - 1
    last, level = float(frame.close[k]), float(rng[k])
    at = int(frame.time[k])
    if np.isnan(level):
        return OrbState(side, "forming", last=last, last_time=at)
    s = 1 if side == "long" else -1
    distance = (level / last - 1) * 100 * s
    ends = np.full(len(frame), window_end, dtype=np.float64)
    hit = np.flatnonzero(triggers(frame, minutes, side, volume_x, ends) & today)
    candidate = bool(candidates(frame, minutes, side)[k])
    if len(hit):
        t = int(hit[0])
        return OrbState(side, "triggered", candidate, level, distance_pct=distance,
                        trigger_time=int(frame.time[t]), trigger_price=float(frame.close[t]),
                        last=last, last_time=at)  # fmt: skip
    beyond = (frame.close > level) if side == "long" else (frame.close < level)
    after = today & (frame.time >= opens + minutes * 60)
    low = volume_x is not None and bool((beyond & after & (frame.time + STEP <= window_end)).any())
    # The window's last whole bar lands a few seconds after its close: a bar's grace while it is
    # due (the window may end off the 5m grid: its last bar closes at or before the end).
    last_close = opens + (window_end - opens) // STEP * STEP
    due = at + STEP < last_close <= at + 2 * STEP and now < last_close + STEP
    state = "expired" if now >= window_end and not due else "waiting"
    return OrbState(
        side,
        state,
        candidate,
        level,
        distance_pct=distance,
        volume_low=low,
        last=last,
        last_time=at,
    )


def relative_volume(frame: BarFrame, opens: IntArray, today_open: float, days: int) -> float | None:
    """Today's volume to the last bar over the mean volume of the ``days`` sessions before, each
    over the same span from its open (``opens``: the calendar's session opens, UTC s); None
    without a full set of earlier sessions or with no volume in them."""
    t, v = frame.time, frame.volume
    today = t >= today_open
    if not today.any():
        return None
    span = float(t[today][-1] + STEP - today_open)
    i = int(np.searchsorted(opens, today_open))
    past = opens[max(i - days, 0) : i]
    if len(past) < days:
        return None
    sums = [float(v[(t >= o) & (t + STEP <= o + span)].sum()) for o in past]
    if not all(x > 0 for x in sums):
        return None  # a session missing from the bars: no fair mean
    return float(v[today].sum()) / (sum(sums) / days)


def dollar_volume(frame: BarFrame, today_open: float) -> float:
    today = frame.time >= today_open
    return float((frame.close[today] * frame.volume[today]).sum())
