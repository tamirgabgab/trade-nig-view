"""Scalar golden models of DT4/DT5 (ADR 0126), written apart from the vectorised code: plain loops,
a water level found by bisection for the split, Pearson's correlation as sums."""

from __future__ import annotations

import math
from collections.abc import Sequence


def stricter(pct: float | None, usd: float | None, account: float) -> float | None:
    out: float | None = None
    if pct is not None:
        out = pct * account / 100
    if usd is not None and (out is None or usd < out):
        out = usd
    return out


def floor_units(x: float, fractional: bool) -> float:
    if fractional:
        return max(x, 0.0)
    n = 0
    while n + 1 <= x * (1 + 1e-12):
        n += 1
    return float(n)


def kelly(p: float, w: float, loss: float, fraction: float) -> float:
    b = w / abs(loss)
    edge = p - (1 - p) / b
    return fraction * edge if edge > 0 else 0.0


def level(
    n: int,
    width: float | None,
    recent_hit: float | None,
    recent_n: int,
    low: float | None,
    high: float | None,
    pbo: float | None,
    t: dict[str, float],
) -> str:
    agree = (
        recent_hit is not None
        and recent_n >= t["recent_min"]
        and low is not None
        and high is not None
        and low <= recent_hit <= high
    )
    strong = n >= t["strong_n"] and width is not None and width <= t["strong_width"] and agree
    moderate = n >= t["moderate_n"] and width is not None and width <= t["moderate_width"] and agree
    if pbo is not None:
        strong = strong and pbo <= t["strong_pbo"]
        moderate = moderate and pbo <= t["moderate_pbo"]
    if strong and moderate:
        return "strong"
    return "moderate" if moderate else "thin"


def units_by_limits(
    risk: float, price: float, limits: Sequence[tuple[float | None, bool]], fractional: bool
) -> tuple[float, int | None]:
    """The smallest units over (money, per risk) limits, and its index (the first of ties)."""
    best, at = math.inf, None
    for i, (m, per_risk) in enumerate(limits):
        if m is None:
            continue
        u = floor_units(m / (risk if per_risk else price), fractional)
        if u < best:
            best, at = u, i
    return (0.0 if at is None else best), at


def split(
    budget: float, weights: Sequence[float], buffer_pct: float, cap: float | None, minimum: float
) -> list[float]:
    room = budget * (1 - buffer_pct / 100)
    active = [i for i, w in enumerate(weights) if w > 0]
    while True:
        out = [0.0] * len(weights)
        total_cap = math.inf if cap is None else cap * len(active)
        if active and total_cap <= room:
            for i in active:
                out[i] = cap or 0.0
        elif active:
            lo, hi = 0.0, room / min(weights[i] for i in active) + 1.0
            for _ in range(200):
                mid = (lo + hi) / 2
                s = sum(min(cap if cap is not None else math.inf, mid * weights[i]) for i in active)
                lo, hi = (mid, hi) if s < room else (lo, mid)
            for i in active:
                out[i] = min(cap if cap is not None else math.inf, lo * weights[i])
        small = [i for i in active if out[i] < minimum]
        if not small:
            return out
        drop = small[0]
        for i in small:
            if out[i] < out[drop]:
                drop = i
        active.remove(drop)


def pearson(x: Sequence[float], y: Sequence[float]) -> float:
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    return sxy / math.sqrt(sxx * syy)


def correlated(
    side: int, sides: Sequence[int], losses: Sequence[float], rho: Sequence[float]
) -> float:
    total = 0.0
    for s, loss, r in zip(sides, losses, rho, strict=True):
        c = side * s * r
        if c > 0:
            total += c * loss
    return total
