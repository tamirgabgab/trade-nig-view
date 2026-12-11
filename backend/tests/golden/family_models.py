"""QB3 (ADR 0146): plain-loop golden models of the family tests (``app.backtest.evaluation``),
on the same stationary-bootstrap indices (``stationary_index``, ``CHUNK`` draws at a time)."""

from __future__ import annotations

import math

import numpy as np

from app.backtest.evaluation import CHUNK, stationary_index


def indices(n: int, block: int, draws: int, seed: int) -> list[list[int]]:
    rng = np.random.default_rng(seed)
    rows: list[list[int]] = []
    for done in range(0, draws, CHUNK):
        chunk = stationary_index(rng, min(CHUNK, draws - done), n, block)
        rows += [[int(v) for v in row] for row in chunk]
    return rows


def means(d: np.ndarray, rows: list[list[int]]) -> list[list[float]]:
    """Each draw's mean of each column, summing the drawn bars one by one."""
    n, k = d.shape
    return [[math.fsum(float(d[t, j]) for t in row) / n for j in range(k)] for row in rows]


def bh(p: list[float], by: bool = False) -> list[float]:
    m = len(p)
    c = math.fsum(1 / i for i in range(1, m + 1)) if by else 1.0
    q = [1.0] * m
    for i in range(m):
        # q_i = min over every p_j >= p_i of c m p_j / rank_j (rank: 1 + those below, ties after)
        best = 1.0
        for j in range(m):
            rank = sum(1 for x in range(m) if p[x] < p[j] or (p[x] == p[j] and x <= j))
            if p[j] >= p[i]:
                best = min(best, c * m * p[j] / rank)
        q[i] = best
    return q


def family(
    d: np.ndarray, star: list[list[float]], alpha: float, level: float, by: bool
) -> dict[str, object]:
    n, k = d.shape
    b = len(star)
    mean = [math.fsum(float(d[t, j]) for t in range(n)) / n for j in range(k)]
    omega: list[float] = []
    valid: list[bool] = []
    for j in range(k):
        omega.append(math.sqrt(n * math.fsum((star[i][j] - mean[j]) ** 2 for i in range(b)) / b))
        spread = max(abs(float(d[t, j]) - mean[j]) for t in range(n))
        scale = max(abs(float(d[t, j])) for t in range(n))
        valid.append(spread > 1e-10 * scale and omega[j] > 1e-9 * math.sqrt(n) * spread)
    root = math.sqrt(n)
    t = [root * mean[j] / omega[j] if valid[j] else math.nan for j in range(k)]

    def z(i: int, j: int, centre: float) -> float:
        return root * (star[i][j] - centre) / omega[j]

    def tail(draws: list[float], x: float) -> float:
        return (1 + sum(1 for v in draws if v >= x)) / (len(draws) + 1)

    p = [tail([z(i, j, mean[j]) for i in range(b)], t[j]) if valid[j] else 1.0 for j in range(k)]
    q = bh(p, by)

    def spa(g: list[float]) -> float:
        if not any(valid):
            return 1.0
        stat = max(*(t[j] for j in range(k) if valid[j]), 0.0)
        return tail(
            [max(*(z(i, j, g[j]) for j in range(k) if valid[j]), 0.0) for i in range(b)], stat
        )

    low = [max(m, 0.0) for m in mean]
    cons: list[float] = []
    for j in range(k):
        floor = -omega[j] * math.sqrt(2 * math.log(math.log(n)) / n) if n > math.e else -math.inf
        cons.append(mean[j] if mean[j] >= floor else 0.0)
    kept = [False] * k
    active = list(valid)
    while any(active):
        tops = [max(z(i, j, mean[j]) for j in range(k) if active[j]) for i in range(b)]
        new = [j for j in range(k) if active[j] and tail(tops, t[j]) <= alpha]
        if not new:
            break
        for j in new:
            kept[j], active[j] = True, False
    return {
        "mean": mean,
        "t": t,
        "p": p,
        "q": q,
        "fdr_kept": [x <= level for x in q],
        "stepm_kept": kept,
        "spa_lower": spa(low),
        "spa_consistent": spa(cons),
        "spa_upper": spa(mean),
    }
