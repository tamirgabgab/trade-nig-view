"""Golden models of QB2b's solvers (ADR 0145): ``app.analysis.constrained``, as scalar loops in
plain floats, by **enumeration** instead of iteration.

The capped problem (and the turnover cost) and the L1 limit are strictly convex quadratics on a
polyhedron: the optimum is the solution of the equality system of its own active set. So every
active set is tried (each weight at 0, at the cap, at ``p``, or free on one side of it; each
weight positive, negative or zero), its system solved by Gaussian elimination, and the cheapest
answer that keeps its own pattern wins. No KKT test, no gradient step: independent of the code's
route. The mean absolute deviation is a linear program: its optimum is a vertex, so every vertex
of the arrangement (the budget with ``N - 1`` of the planes ``a_t . w = 0``, ``w_i = 0``,
``w_i = cap``) is tried. Exponential in ``N``: for ``N <= 5`` (the LP's for ``N <= 3``).
"""

from __future__ import annotations

import itertools
import math

from tests.golden.optimal_models import Matrix, solve

#: A free weight may sit on its bound by rounding.
EDGE = 1e-13


def objective(
    cov: Matrix, q: list[float], w: list[float], p: list[float] | None = None, k: float = 0.0
) -> float:
    n = len(w)
    quad = sum(w[i] * cov[i][j] * w[j] for i in range(n) for j in range(n)) / 2
    lin = sum(q[i] * w[i] for i in range(n))
    cost = k * sum(abs(w[i] - p[i]) for i in range(n)) if p is not None else 0.0
    return quad - lin + cost


def _singular(a: Matrix, b: list[float]) -> list[float] | None:
    try:
        x = solve(a, b)
    except ZeroDivisionError:
        return None
    return x if all(math.isfinite(v) for v in x) else None


def capped(
    cov: Matrix, q: list[float], cap: float, p: list[float] | None = None, k: float = 0.0
) -> list[float]:
    n = len(q)
    cap = max(cap, 1.0 / n)
    anchor = p if p is not None else [0.0] * n
    states = ("low", "high", "kink", "up", "down") if k > 0 else ("low", "high", "free")
    best: list[float] | None = None
    best_value = math.inf
    for pattern in itertools.product(states, repeat=n):
        fixed = {
            i: (0.0 if s == "low" else cap if s == "high" else anchor[i])
            for i, s in enumerate(pattern)
            if s in ("low", "high", "kink")
        }
        free = [i for i in range(n) if i not in fixed]
        sign = {
            i: (1.0 if pattern[i] == "up" else -1.0 if pattern[i] == "down" else 0.0) for i in free
        }
        rest = 1.0 - sum(fixed.values())
        w = [fixed.get(i, 0.0) for i in range(n)]
        if free:
            m = len(free)
            a = [[cov[i][j] for j in free] + [1.0] for i in free] + [[1.0] * m + [0.0]]
            b = [
                q[i] - sum(cov[i][j] * v for j, v in fixed.items()) - k * sign[i] for i in free
            ] + [rest]
            x = _singular(a, b)
            if x is None:
                continue
            for idx, i in enumerate(free):
                w[i] = x[idx]
        elif abs(rest) > 1e-12:
            continue
        if any(v < -EDGE or v > cap + EDGE for v in w):
            continue
        if k > 0 and any(sign[i] * (w[i] - anchor[i]) < -EDGE for i in free):
            continue
        value = objective(cov, q, w, p, k)
        if value < best_value:
            best, best_value = w, value
    assert best is not None
    return best


def l1_limited(cov: Matrix, q: list[float], delta: float) -> list[float]:
    n = len(q)
    candidates: list[list[float]] = []
    a = [[*cov[i], 1.0] for i in range(n)] + [[1.0] * n + [0.0]]
    free = _singular(a, [*q, 1.0])
    if free is not None:
        candidates.append(free[:n])
    for pattern in itertools.product((1.0, -1.0, 0.0), repeat=n):
        on = [i for i in range(n) if pattern[i] != 0.0]
        m = len(on)
        if m < 2:
            continue
        rows = [[cov[i][j] for j in on] + [1.0, pattern[i]] for i in on]
        rows += [[1.0] * m + [0.0, 0.0], [pattern[i] for i in on] + [0.0, 0.0]]
        x = _singular(rows, [q[i] for i in on] + [1.0, delta])
        if x is None or x[m + 1] < -EDGE:
            continue
        w = [0.0] * n
        for idx, i in enumerate(on):
            w[i] = x[idx]
        if any(pattern[i] * w[i] < -EDGE for i in on):
            continue
        candidates.append(w)
    feasible = [w for w in candidates if sum(abs(v) for v in w) <= delta + 1e-12]
    return min(feasible, key=lambda w: objective(cov, q, w))


def mad_value(r: Matrix, w: list[float]) -> float:
    t, n = len(r), len(w)
    mean = [sum(r[s][i] for s in range(t)) / t for i in range(n)]
    return sum(abs(sum((r[s][i] - mean[i]) * w[i] for i in range(n))) for s in range(t)) / t


def mad(r: Matrix, cap: float) -> tuple[list[float], float]:
    """(a vertex with the least MAD, that MAD): every vertex of the arrangement tried."""
    t, n = len(r), len(r[0])
    cap = max(cap, 1.0 / n)
    mean = [sum(r[s][i] for s in range(t)) / t for i in range(n)]
    planes: list[tuple[list[float], float]] = [
        ([r[s][i] - mean[i] for i in range(n)], 0.0) for s in range(t)
    ]
    for i in range(n):
        unit = [1.0 if j == i else 0.0 for j in range(n)]
        planes += [(unit, 0.0), (unit, cap)]
    best: list[float] | None = None
    best_value = math.inf
    for chosen in itertools.combinations(planes, n - 1):
        a = [[1.0] * n] + [row for row, _ in chosen]
        x = _singular(a, [1.0] + [v for _, v in chosen])
        if x is None or any(v < -EDGE or v > cap + EDGE for v in x):
            continue
        value = mad_value(r, x)
        if value < best_value:
            best, best_value = x, value
    assert best is not None
    return best, best_value
