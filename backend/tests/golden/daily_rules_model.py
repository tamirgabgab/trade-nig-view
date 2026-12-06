"""Golden scalar-loop models of the scanner's five daily rules (DT6, ``app/setups``), written from
their docstrings: one plain loop per bar, no numpy windows."""

from __future__ import annotations

import math
from collections.abc import Sequence


def _ok(*xs: float) -> bool:
    return not any(math.isnan(x) for x in xs)


def golden_close_high(close: Sequence[float], n: int) -> list[bool]:
    out: list[bool] = []
    for t in range(len(close)):
        if t < n:
            out.append(False)
            continue
        prior = [close[t - j] for j in range(1, n + 1)]
        out.append(_ok(close[t], *prior) and close[t] > max(prior))
    return out


def golden_bull_flag(
    close: Sequence[float], pole: int, flag: int, rise_pct: float, range_pct: float
) -> list[bool]:
    out: list[bool] = []
    for t in range(len(close)):
        if t < flag + pole:
            out.append(False)
            continue
        flagged = [close[t - j] for j in range(1, flag + 1)]
        base, top = close[t - flag - pole], close[t - flag]
        if not _ok(close[t], base, top, *flagged) or base == 0 or min(flagged) == 0:
            out.append(False)
            continue
        rose = top / base - 1 > rise_pct / 100
        tight = max(flagged) / min(flagged) - 1 <= range_pct / 100
        out.append(rose and tight and close[t] > max(flagged))
    return out


def golden_reclaim(close: Sequence[float], mean: Sequence[float]) -> list[bool]:
    out = [False]
    for t in range(1, len(close)):
        ok = _ok(close[t - 1], mean[t - 1], close[t], mean[t])
        out.append(ok and close[t - 1] < mean[t - 1] and close[t] > mean[t])
    return out[: len(close)]


def golden_rsi_under(rsi: Sequence[float], line: float) -> list[bool]:
    return [_ok(r) and r < line for r in rsi]


def golden_bounce(close: Sequence[float], rsi: Sequence[float], line: float) -> list[bool]:
    out = [False]
    for t in range(1, len(close)):
        ok = _ok(rsi[t - 1], close[t], close[t - 1])
        out.append(ok and rsi[t - 1] < line and close[t] > close[t - 1])
    return out[: len(close)]
