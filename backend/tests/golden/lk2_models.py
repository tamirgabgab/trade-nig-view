"""Golden scalar models of LK2's indicators: plain loops over the bars, written from the formulas
in each module's docstring (LazyBear's script, TradingView's built-ins, Kaufman), sharing no code
with ``app.indicators``."""

from __future__ import annotations

import math
from collections.abc import Sequence

NAN = math.nan
#: A gap this small a share of the price is a tie: the last bit of each sum decides it.
ROUNDING = 1e-12


def _tr(h: Sequence[float], lo: Sequence[float], c: Sequence[float], t: int) -> float:
    if t == 0:
        return h[0] - lo[0]
    return max(h[t] - lo[t], abs(h[t] - c[t - 1]), abs(lo[t] - c[t - 1]))


def _mean(x: Sequence[float]) -> float:
    return sum(x) / len(x)


def _linreg_end(y: Sequence[float]) -> float:
    """The least-squares line through ``(i, y_i)``, i = 0..n-1, at i = n-1."""
    n = len(y)
    if n == 1:
        return y[0]
    xm, ym = (n - 1) / 2, _mean(y)
    slope = sum((i - xm) * (v - ym) for i, v in enumerate(y)) / sum((i - xm) ** 2 for i in range(n))
    return ym + slope * (n - 1 - xm)


def golden_squeeze(
    h: Sequence[float],
    lo: Sequence[float],
    c: Sequence[float],
    b: int,
    mult: float,
    k: int,
    kc_mult: float,
    true_range: bool,
) -> dict[str, list[float]]:
    span = [
        (NAN if t == 0 else _tr(h, lo, c, t)) if true_range else h[t] - lo[t] for t in range(len(c))
    ]
    state: list[float] = []
    tie: list[bool] = []  # a band and a channel line equal up to rounding: either state is right
    resid: list[float] = []
    for t in range(len(c)):
        if t >= k - 1:
            hh, ll = max(h[t - k + 1 : t + 1]), min(lo[t - k + 1 : t + 1])
            resid.append(c[t] - ((hh + ll) / 2 + _mean(c[t - k + 1 : t + 1])) / 2)
        else:
            resid.append(NAN)
        if t < b - 1 or t < k - 1:
            state.append(NAN)
            tie.append(False)
            continue
        win = c[t - b + 1 : t + 1]
        mid = _mean(win)
        dev = mult * math.sqrt(sum((v - mid) ** 2 for v in win) / b)
        centre = _mean(c[t - k + 1 : t + 1])
        width = kc_mult * _mean(span[t - k + 1 : t + 1])
        gaps = (mid - dev - centre + width, mid + dev - centre - width)
        tie.append(any(abs(g) <= ROUNDING * abs(centre) for g in gaps))
        if math.isnan(width):
            state.append(NAN)
        elif mid - dev > centre - width and mid + dev < centre + width:
            state.append(1.0)
        elif mid - dev < centre - width and mid + dev > centre + width:
            state.append(-1.0)
        else:
            state.append(0.0)
    momentum = [
        NAN if t < 2 * k - 2 else _linreg_end(resid[t - k + 1 : t + 1]) for t in range(len(c))
    ]
    return {"momentum": momentum, "state": state, "tie": [float(x) for x in tie]}


def golden_chop(h: Sequence[float], lo: Sequence[float], c: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(c)):
        if t < n - 1:
            out.append(NAN)
            continue
        travel = sum(_tr(h, lo, c, i) for i in range(t - n + 1, t + 1))
        span = max(h[t - n + 1 : t + 1]) - min(lo[t - n + 1 : t + 1])
        out.append(NAN if span <= 0 else 100 * math.log10(travel / span) / math.log10(n))
    return out


def golden_vortex(
    h: Sequence[float], lo: Sequence[float], c: Sequence[float], n: int
) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {"plus": [], "minus": []}
    for t in range(len(c)):
        if t < n:
            out["plus"].append(NAN)
            out["minus"].append(NAN)
            continue
        window = range(t - n + 1, t + 1)
        travel = sum(_tr(h, lo, c, i) for i in window)
        plus = sum(abs(h[i] - lo[i - 1]) for i in window)
        minus = sum(abs(lo[i] - h[i - 1]) for i in window)
        out["plus"].append(NAN if travel <= 0 else plus / travel)
        out["minus"].append(NAN if travel <= 0 else minus / travel)
    return out


def golden_efficiency_ratio(x: Sequence[float], n: int) -> list[float]:
    out: list[float] = []
    for t in range(len(x)):
        if t < n:
            out.append(NAN)
            continue
        path = sum(abs(x[i] - x[i - 1]) for i in range(t - n + 1, t + 1))
        out.append(NAN if path <= 0 else abs(x[t] - x[t - n]) / path)
    return out
