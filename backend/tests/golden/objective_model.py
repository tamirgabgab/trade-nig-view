"""The scalar model of TY0's objectives (``app.planner.objective``): plain loops over one
realization, read straight from the module docstring."""

from __future__ import annotations

import math
from collections.abc import Sequence


def g_yearly(income: Sequence[float]) -> list[float]:
    whole = len(income) // 12
    if whole == 0:
        return [sum(income) / len(income)]
    return [sum(income[12 * y : 12 * y + 12]) / 12 for y in range(whole)]


def g_average(times: Sequence[float], worth: Sequence[float]) -> float:
    span = times[-1] - times[0]
    if span <= 0:
        return worth[0]
    area = 0.0
    for k in range(1, len(times)):
        area += 0.5 * (worth[k - 1] + worth[k]) * (times[k] - times[k - 1])
    return area / span


def g_drawdown(worth: Sequence[float]) -> float:
    peak, deepest = 0.0, 0.0
    for w in worth:
        v = max(w, 0.0)
        peak = max(peak, v)
        if peak > 0:
            deepest = max(deepest, (peak - v) / peak)
    return deepest


def g_slope(times: Sequence[float], worth: Sequence[float], years: float) -> float:
    picked = [(t, w) for t, w in zip(times, worth, strict=True) if t >= times[-1] - years]
    if len(picked) < 2:
        picked = list(zip(times, worth, strict=True))
    if len(picked) < 2:
        return 0.0
    t_mean = sum(t for t, _ in picked) / len(picked)
    w_mean = sum(w for _, w in picked) / len(picked)
    num = sum((t - t_mean) * (w - w_mean) for t, w in picked)
    den = sum((t - t_mean) ** 2 for t, _ in picked)
    return num / den


def g_consumption(income: Sequence[float], gamma: float) -> float:
    years = [max(c, 0.0) for c in g_yearly(income)]
    if gamma >= 1 and any(c <= 0 for c in years):
        return 0.0
    if gamma == 1:
        return math.exp(sum(math.log(c) for c in years) / len(years))
    mean = sum(c ** (1 - gamma) for c in years) / len(years)
    return mean ** (1 / (1 - gamma))


def g_score(  # noqa: PLR0911 - one branch per objective, as the docstring lists them
    kind: str,
    times: Sequence[float],
    worth: Sequence[float],
    income: Sequence[float],
    *,
    discount: float,
    bequest: float,
    gamma: float,
    penalty: float,
    years: float,
    goal: float,
    end: float | None = None,
) -> float:
    """``worth`` is the path before the exit; ``end`` the net end value (``worth[-1]`` if None)."""
    if end is None:
        end = worth[-1]
    if kind == "end_value":
        return end
    if kind == "average":
        return g_average(times, [*worth[:-1], end])
    if kind == "goal":
        return 1.0 if end >= goal else 0.0
    if kind == "drawdown":
        if end <= 0:
            return end
        return end * max(1 - penalty * g_drawdown(worth), 0.0)
    if kind == "slope":
        return g_slope(times, worth, years)
    if kind == "withdrawals":
        return sum(income)
    if kind == "present_value":
        total = 0.0
        for k, n in enumerate(income):
            total += n / (1 + discount) ** times[k + 1]
        return total + bequest * end / (1 + discount) ** times[-1]
    if kind == "consumption":
        return g_consumption(income, gamma)
    return min(g_yearly(income))
