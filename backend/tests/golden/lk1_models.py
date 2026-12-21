"""Golden scalar models of LK1's money flow indicators: plain loops over the bars, written from
the formulas in each module's docstring (TradingView's built-ins), sharing no code with
``app.indicators``."""

from __future__ import annotations

import math
from collections.abc import Sequence

NAN = math.nan


def _ema(x: Sequence[float], n: int) -> list[float]:
    """EMA, alpha = 2/(n+1), seeded by the SMA of the first n finite values in a row; a NaN input
    is NaN out and the recursion starts again after it."""
    alpha = 2 / (n + 1)
    out: list[float] = []
    run, level = 0, NAN
    for t, v in enumerate(x):
        if math.isnan(v):
            run = 0
            out.append(NAN)
            continue
        run += 1
        if run < n:
            out.append(NAN)
            continue
        level = sum(x[t - n + 1 : t + 1]) / n if run == n else level + alpha * (v - level)
        out.append(level)
    return out


def _flow(h: float, lo: float, c: float, v: float) -> float:
    return 0.0 if h == lo else ((c - lo) - (h - c)) / (h - lo) * v


def golden_accdist(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], v: Sequence[float]
) -> list[float]:
    out: list[float] = []
    total = 0.0
    for t in range(len(c)):
        total += _flow(h[t], lo[t], c[t], v[t])
        out.append(total)
    return out


def golden_cmf(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], v: Sequence[float], n: int
) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        if t < n - 1:
            out.append(NAN)
            continue
        flow = sum(_flow(h[i], lo[i], c[i], v[i]) for i in range(t - n + 1, t + 1))
        volume = sum(v[t - n + 1 : t + 1])
        out.append(NAN if volume == 0 else flow / volume)
    return out


def golden_chaikin_osc(
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    v: Sequence[float],
    fast: int,
    slow: int,
) -> list[float]:
    ad = golden_accdist(h, lo, c, v)
    return [f - s for f, s in zip(_ema(ad, fast), _ema(ad, slow), strict=True)]


def golden_efi(c: Sequence[float], v: Sequence[float], n: int) -> list[float]:
    force = [NAN] + [(c[t] - c[t - 1]) * v[t] for t in range(1, len(c))]
    return _ema(force, n)


def golden_klinger(
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    v: Sequence[float],
    fast: int,
    slow: int,
    signal: int,
) -> dict[str, list[float]]:
    p = [(h[t] + lo[t] + c[t]) / 3 for t in range(len(c))]
    signed = [NAN] + [v[t] if p[t] >= p[t - 1] else -v[t] for t in range(1, len(c))]
    kvo = [f - s for f, s in zip(_ema(signed, fast), _ema(signed, slow), strict=True)]
    return {"kvo": kvo, "signal": _ema(kvo, signal)}
