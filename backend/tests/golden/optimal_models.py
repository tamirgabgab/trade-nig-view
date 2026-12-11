"""Golden models of QB2a (ADR 0143): ``app.analysis.covariance``, ``frontier``,
``portfolio_risk`` and ERC/HRP in ``app.backtest.portfolio``, as scalar loops in plain floats.

Independent of the code's route where one exists: Ledoit-Wolf's rho in the paper's symmetric form
(the code has the authors' one-sided sum), ERC by cyclical coordinate descent (Griveau-Billion,
Richard and Roncalli 2013; the code uses Newton), the closed forms by Gaussian elimination (the
code: ``np.linalg.solve``), the quantile by ``sorted``.
"""

from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np

from app.models.bars import FloatArray

Matrix = list[list[float]]


def returns(seed: int, t: int, n: int) -> FloatArray:
    """Correlated daily returns with a drift each and fat tails (Student t, 4 dof)."""
    rng = np.random.default_rng(seed)
    mix = rng.normal(size=(n, n)) * 0.4 + np.eye(n)
    shocks = rng.standard_t(4, size=(t, n)) * 0.006
    return shocks @ mix + rng.normal(0.0004, 0.0003, n)


def _rows(r: FloatArray) -> Matrix:
    return [[float(v) for v in row] for row in r]


def _means(x: Matrix) -> list[float]:
    t, n = len(x), len(x[0])
    return [sum(x[k][i] for k in range(t)) / t for i in range(n)]


def sample(r: FloatArray) -> Matrix:
    x = _rows(r)
    t, n = len(x), len(x[0])
    m = _means(x)
    return [
        [sum((x[k][i] - m[i]) * (x[k][j] - m[j]) for k in range(t)) / t for j in range(n)]
        for i in range(n)
    ]


def ledoit_wolf(r: FloatArray) -> tuple[Matrix, float]:
    x = _rows(r)
    t, n = len(x), len(x[0])
    m = _means(x)
    y = [[x[k][i] - m[i] for i in range(n)] for k in range(t)]
    s = sample(r)
    sd = [math.sqrt(s[i][i]) for i in range(n)]
    rbar = sum(s[i][j] / (sd[i] * sd[j]) for i in range(n) for j in range(n) if i != j) / (
        n * (n - 1)
    )
    f = [[s[i][i] if i == j else rbar * sd[i] * sd[j] for j in range(n)] for i in range(n)]

    def pi(i: int, j: int) -> float:
        return sum((y[k][i] * y[k][j] - s[i][j]) ** 2 for k in range(t)) / t

    def theta(i: int, j: int) -> float:  # vartheta_{ii,ij}
        return sum((y[k][i] ** 2 - s[i][i]) * (y[k][i] * y[k][j] - s[i][j]) for k in range(t)) / t

    pi_hat = sum(pi(i, j) for i in range(n) for j in range(n))
    rho = sum(pi(i, i) for i in range(n))
    for i in range(n):
        for j in range(n):
            if i != j:
                rho += (
                    rbar
                    / 2
                    * (
                        math.sqrt(s[j][j] / s[i][i]) * theta(i, j)
                        + math.sqrt(s[i][i] / s[j][j]) * theta(j, i)
                    )
                )
    gamma = sum((f[i][j] - s[i][j]) ** 2 for i in range(n) for j in range(n))
    norm = sum(s[i][j] ** 2 for i in range(n) for j in range(n))
    delta = 0.0 if gamma <= 1e-24 * norm else max(0.0, min(1.0, (pi_hat - rho) / gamma / t))
    return [[delta * f[i][j] + (1 - delta) * s[i][j] for j in range(n)] for i in range(n)], delta


def ewma(r: FloatArray, lam: float) -> Matrix:
    x = _rows(r)
    t, n = len(x), len(x[0])
    a = [lam ** (t - 1 - k) for k in range(t)]
    total = sum(a)
    return [
        [sum(a[k] * x[k][i] * x[k][j] for k in range(t)) / total for j in range(n)]
        for i in range(n)
    ]


def solve(a: Matrix, b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [[*a[i], b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            k = m[r][c] / m[c][c]
            for j in range(c, n + 1):
                m[r][j] -= k * m[c][j]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][j] * x[j] for j in range(r + 1, n))) / m[r][r]
    return x


def closed_forms(cov: Matrix, mu: list[float], lam: float) -> dict[str, list[float] | None]:
    n = len(mu)
    x1, xm = solve(cov, [1.0] * n), solve(cov, mu)
    a, b = sum(x1), sum(xm)
    mv = [v / a for v in x1]
    opt = [mv[i] + (xm[i] - b / a * x1[i]) / lam for i in range(n)]
    tan = [v / b for v in xm] if b > 0 else None
    return {"min_variance": mv, "optimum": opt, "tangency": tan}


def bayes_stein(r: FloatArray) -> tuple[list[float], float]:
    x = _rows(r)
    t, n = len(x), len(x[0])
    mu = _means(x)
    s = [
        [
            sum((x[k][i] - mu[i]) * (x[k][j] - mu[j]) for k in range(t)) / (t - n - 2)
            for j in range(n)
        ]
        for i in range(n)
    ]
    x1 = solve(s, [1.0] * n)
    mu0 = sum(x1[i] * mu[i] for i in range(n)) / sum(x1)  # 1'S^-1 mu / 1'S^-1 1, S symmetric
    gap = [m - mu0 for m in mu]
    q = sum(g * v for g, v in zip(gap, solve(s, gap), strict=True))
    phi = min(1.0, (n + 2) / ((n + 2) + t * q))
    return [(1 - phi) * m + phi * mu0 for m in mu], phi


def erc(cov: Matrix) -> list[float]:
    """Cyclical coordinate descent: y_i the positive root of s_ii y^2 + c_i y - 1/N = 0."""
    n = len(cov)
    y = [1 / math.sqrt(cov[i][i]) for i in range(n)]
    for _ in range(10_000):
        before = list(y)
        for i in range(n):
            c = sum(cov[i][j] * y[j] for j in range(n) if j != i)
            y[i] = (-c + math.sqrt(c * c + 4 * cov[i][i] / n)) / (2 * cov[i][i])
        if max(abs(y[i] - before[i]) / y[i] for i in range(n)) < 1e-15:
            break
    total = sum(y)
    return [v / total for v in y]


def _variance(cov: Matrix, members: list[int]) -> float:
    inv = [1 / cov[i][i] for i in members]
    total = sum(inv)
    u = [v / total for v in inv]
    return sum(
        u[a] * u[b] * cov[i][j] for a, i in enumerate(members) for b, j in enumerate(members)
    )


def hrp(cov: Matrix, names: list[str]) -> list[float]:
    n = len(cov)
    d = [
        [
            math.sqrt(max((1 - cov[i][j] / math.sqrt(cov[i][i] * cov[j][j])) / 2, 0.0))
            for j in range(n)
        ]
        for i in range(n)
    ]
    e = [
        [math.sqrt(sum((d[k][i] - d[k][j]) ** 2 for k in range(n))) for j in range(n)]
        for i in range(n)
    ]
    clusters: dict[int, list[int]] = {i: [i] for i in range(n)}
    dist = {(i, j): e[i][j] for i in range(n) for j in range(i + 1, n)}
    while len(clusters) > 1:
        least = min(dist.values())
        tied = [p for p, v in dist.items() if v <= least + 1e-12 * abs(least)]
        a, b = min(
            tied, key=lambda p: tuple(sorted((names[clusters[p[0]][0]], names[clusters[p[1]][0]])))
        )
        if names[clusters[b][0]] < names[clusters[a][0]]:
            a, b = b, a
        merged = clusters[a] + clusters.pop(b)
        clusters[a] = merged
        for k in list(clusters):
            if k != a:
                key = (min(a, k), max(a, k))
                other = (min(b, k), max(b, k))
                dist[key] = min(dist[key], dist[other])
        dist = {p: v for p, v in dist.items() if b not in p}
    order = next(iter(clusters.values()))
    w = [1.0] * n
    parts = [order]
    while parts:
        parts = [h for p in parts if len(p) > 1 for h in (p[: len(p) // 2], p[len(p) // 2 :])]
        for k in range(0, len(parts), 2):
            v1, v2 = _variance(cov, parts[k]), _variance(cov, parts[k + 1])
            alpha = 1 - v1 / (v1 + v2)
            for i in parts[k]:
                w[i] *= alpha
            for i in parts[k + 1]:
                w[i] *= 1 - alpha
    return w


def var_normal(
    w: list[float], mu: list[float], cov: Matrix, level: float
) -> tuple[float, float, list[float]]:
    n = len(w)
    z = NormalDist().inv_cdf(level)
    sw = [sum(cov[i][j] * w[j] for j in range(n)) for i in range(n)]
    sp = math.sqrt(sum(w[i] * sw[i] for i in range(n)))
    mean = sum(w[i] * mu[i] for i in range(n))
    tail = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) / (1 - level)
    return -mean + z * sp, -mean + tail * sp, [w[i] * (-mu[i] + z * sw[i] / sp) for i in range(n)]


def scenarios(r: FloatArray, lam: float) -> Matrix:
    x = _rows(r)
    t, n = len(x), len(x[0])
    out = [[0.0] * n for _ in range(t)]
    for i in range(n):
        var = sum(x[k][i] ** 2 for k in range(t)) / t
        past: list[float] = []
        for k in range(t):
            past.append(math.sqrt(var))
            var = lam * var + (1 - lam) * x[k][i] ** 2
        for k in range(t):
            out[k][i] = x[k][i] / past[k] * math.sqrt(var)
    return out


def var_historical(w: list[float], sc: Matrix, level: float) -> tuple[float, float]:
    losses = sorted(-sum(w[i] * row[i] for i in range(len(w))) for row in sc)
    h = (len(losses) - 1) * level
    i = min(math.floor(h), len(losses) - 2)
    var = losses[i] + (h - i) * (losses[i + 1] - losses[i])
    beyond = [v for v in losses if v >= var]
    return var, sum(beyond) / len(beyond)
