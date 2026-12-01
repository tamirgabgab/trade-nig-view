"""Golden scalar model of where a bar meets a trading halt (E8): a plain loop over each bar and
each halt, the bar's span from the sessions' list (no searchsorted, no period keys)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import timedelta

from tests.golden.auction_models import EPOCH, NAN, _same_period  # pyright: ignore[reportPrivateUsage]


def golden_span(
    t: int, interval: str, sessions: Sequence[tuple[int, int, int]], seconds: int = 0
) -> tuple[int, int]:
    """The bar's [start, end): an intraday bar of ``seconds`` cut at its session's close; a
    daily or longer one from its first session's open to its last's close; (0, 0) without one."""
    if interval == "intraday":
        end = t + seconds
        for _, opened, closed in sessions:
            if opened <= t < closed:
                end = min(end, closed)
        return t, end
    bar = EPOCH + timedelta(days=t // 86_400)
    mine = [
        (opened, closed)
        for day, opened, closed in sessions
        if _same_period(bar, EPOCH + timedelta(days=day), interval)
    ]
    return (mine[0][0], mine[-1][1]) if mine else (0, 0)


def golden_halts(
    times: Sequence[int],
    interval: str,
    sessions: Sequence[tuple[int, int, int]],
    halts: Sequence[tuple[float, float, float, float]],
    seconds: int = 0,
) -> list[tuple[float, float, float, float]]:
    """(frozen, held close, before, after) of each bar. ``halts``: (start, end, before, after)
    in time order, ``end`` NaN for a halt that ends with its session."""
    out: list[tuple[float, float, float, float]] = []
    for t in times:
        start, end = golden_span(t, interval, sessions, seconds)
        frozen = held = 0.0
        before = after = NAN
        taken = False
        for h0, ended, b, a in halts:
            h1 = ended
            if math.isnan(h1):
                h1 = float(next(closed for _, _, closed in sessions if closed >= h0))
            if end > start and h0 <= start and h1 >= end:
                frozen = 1.0
            if h0 < end <= h1:
                held = 1.0
            if not taken and start < h0 and h1 < end:
                before, after, taken = b, a, True
        out.append((frozen, held, before, after))
    return out
