"""Golden scalar-loop model of the ORB scan's trigger (DT6, ``app.analysis.orb_scan``), written
from its docstring: per session, the range bars, the range's high and low, then the first bar
after the range that closes beyond, passes the volume and ends by the window."""

from __future__ import annotations

import math
from collections.abc import Sequence

STEP = 300


def golden_triggers(
    time: Sequence[int],
    high: Sequence[float],
    low: Sequence[float],
    close: Sequence[float],
    volume: Sequence[float],
    session: Sequence[int],
    minutes: int,
    side: str,
    volume_x: float | None,
    end: float,
) -> list[bool]:
    n = len(time)
    out = [False] * n
    a = 0
    while a < n:
        e = a
        while e < n and session[e] == session[a]:
            e += 1
        span_end = time[a] + minutes * 60
        rng = [j for j in range(a, e) if time[j] < span_end]
        if rng and any(time[j] >= span_end for j in range(a, e)):
            hi = max(high[j] for j in rng)
            lo = min(low[j] for j in rng)
            vbar = sum(volume[j] for j in rng) / len(rng)
            for t in range(a, e):
                if time[t] < span_end:
                    continue
                beyond = close[t] > hi if side == "long" else close[t] < lo
                loud = volume_x is None or volume[t] >= volume_x * vbar
                if beyond and loud and time[t] + STEP <= end and not math.isnan(close[t]):
                    out[t] = True
                    break
        a = e
    return out
