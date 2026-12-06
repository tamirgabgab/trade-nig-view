"""Scalar golden model of the session clock (DT2, ``app.analysis.session_clock`` and the clock's
paths in ``app.analysis.trade_plan``): one bar and one path at a time, straight from the
docstrings. Entries at the origin's close; the two-level bars split by the Trade plan's
``bridge_lookup`` (the bridge itself has its own tests)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.analysis.trade_plan import RANGE_SIGMAS, TINY, bridge_lookup


def golden_flat(close: int, mine_utc: int | None) -> int:
    return close if mine_utc is None else min(close, mine_utc)


@dataclass(frozen=True)
class Start:
    bar: int
    length: int
    at_flat: bool


def golden_starts(
    time: Sequence[int],
    session: Sequence[int],
    sigma: Sequence[float],
    calendar: tuple[Sequence[int], Sequence[int], Sequence[int]],
    origin: int,
    k: int,
    h: int,
) -> list[Start]:
    """The paths' starts: bars of earlier sessions within k places of the origin's, each to the
    h-th bar after it or its session's last bar ending by flat-by, whichever comes first."""
    opens, closes, flats = calendar
    n = len(time)
    step = min(time[i + 1] - time[i] for i in range(n - 1))

    def day(t: int) -> int:
        return max(i for i in range(len(opens)) if opens[i] <= time[t])

    def end(t: int) -> int:
        c = closes[day(t)]
        return min(time[t] + step, c) if time[t] < c else time[t] + step

    def place(t: int) -> int:
        return round((time[t] - opens[day(t)]) / step)

    out: list[Start] = []
    for s in range(origin):
        if session[s] >= session[origin] or abs(place(s) - place(origin)) > k:
            continue
        if not (math.isfinite(sigma[s]) and sigma[s] > 0):
            continue
        same = [j for j in range(n) if session[j] == session[s]]
        inside = [j for j in same if end(j) <= flats[day(s)]]
        last = max(inside) if inside else same[0] - 1
        length = min(h, last - s)
        if length >= 1 and s + length <= n - 1:
            out.append(Start(s, length, last - s <= h))
    return out


@dataclass(frozen=True)
class Outcome:
    target: float
    stop: float
    neither: float
    flat: bool
    r_target: float
    r_stop: float
    r_neither: float


def golden_path(
    o: Sequence[float],
    hi: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    start: Start,
    sigma_s: float,
    scale: float,
    up: float,
    down: float,
    sign: int,
) -> Outcome:
    """One path entered at its start close: levels ``up`` > 0 > ``down`` in oriented log ratios;
    the bars as log ratios to the start close over ``sigma_s`` times ``scale``, a short's high
    its low."""
    s = start.bar
    base = c[s]

    def x(p: float) -> float:
        return sign * math.log(p / base) / sigma_s * scale

    def money(v: float) -> float:
        return sign * math.exp(sign * v)

    risk = money(0.0) - money(down)
    for j in range(s + 1, s + 1 + start.length):
        bo, bc = x(o[j]), x(c[j])
        bh, bl = (x(hi[j]), x(lo[j])) if sign > 0 else (x(lo[j]), x(hi[j]))
        t_hit, s_hit = bh >= up, bl <= down
        if not (t_hit or s_hit):
            continue
        r_t = (money(bo if bo >= up else up) - money(0.0)) / risk
        r_s = (money(bo if bo <= down else down) - money(0.0)) / risk
        if t_hit and s_hit:
            if bo >= up:
                w = 1.0
            elif bo <= down:
                w = 0.0
            else:
                width = max((bh - bl) / RANGE_SIGMAS, TINY)
                w = float(
                    bridge_lookup(
                        np.array([(up - bo) / width]),
                        np.array([(bo - down) / width]),
                        np.array([(bc - bo) / width]),
                    )[0]
                )
            return Outcome(w, 1 - w, 0.0, False, r_t, r_s, math.nan)
        return Outcome(float(t_hit), float(s_hit), 0.0, False, r_t, r_s, math.nan)
    last = x(c[s + start.length])
    r_n = (money(last) - money(0.0)) / risk
    return Outcome(0.0, 0.0, 1.0, start.at_flat, math.nan, math.nan, r_n)
