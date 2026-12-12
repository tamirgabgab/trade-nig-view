"""Scalar-loop golden models for QB5 (ADR 0149): the panel's correlation, the denoised matrix
rebuilt eigenpair by eigenpair from an SVD, Kruskal's tree, average linkage recomputed from the
members, the break's range and p-value, and the regression with Newey-West's S, each from its
definition, as plain Python loops."""

from __future__ import annotations

import math

import numpy as np

from app.models.bars import FloatArray, IntArray


def correlation(panel: FloatArray) -> FloatArray:
    t, n = panel.shape
    z = np.zeros((t, n))
    for i in range(n):
        days = [r for r in range(t) if math.isfinite(panel[r, i])]
        mean = sum(panel[r, i] for r in days) / len(days)
        sd = math.sqrt(sum((panel[r, i] - mean) ** 2 for r in days) / len(days))
        for r in days:
            z[r, i] = (panel[r, i] - mean) / sd
    e = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            e[i, j] = sum(z[r, i] * z[r, j] for r in range(t)) / t
    out = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            out[i, j] = e[i, j] / math.sqrt(e[i, i] * e[j, j])
    return out


def denoise(c: FloatArray, t: int) -> FloatArray:
    n = len(c)
    u, s, _ = np.linalg.svd(c)  # a symmetric PSD matrix: its eigenpairs, descending
    sigma2 = max(1 - s[0] / n, 0.0)
    edge = sigma2 * (1 + math.sqrt(n / t)) ** 2
    noise = [k for k in range(n) if s[k] <= edge]
    kept = list(s)
    if noise:
        mean = sum(s[k] for k in noise) / len(noise)
        for k in noise:
            kept[k] = mean
    m = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            m[i, j] = sum(kept[k] * u[i, k] * u[j, k] for k in range(n))
    out = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            out[i, j] = 1.0 if i == j else m[i, j] / math.sqrt(m[i, i] * m[j, j])
    return out


def kruskal(dist: FloatArray) -> tuple[float, set[frozenset[int]]]:
    n = len(dist)
    parent = list(range(n))

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    pairs = sorted((dist[i, j], i, j) for i in range(n) for j in range(i + 1, n))
    total, edges = 0.0, set[frozenset[int]]()
    for d, i, j in pairs:
        a, b = root(i), root(j)
        if a != b:
            parent[b] = a
            total += d
            edges.add(frozenset((i, j)))
    return total, edges


def average_linkage(dist: FloatArray, k: int) -> IntArray:
    n = len(dist)
    groups = [[i] for i in range(n)]
    while len(groups) > k:
        best = None
        for a in range(len(groups)):
            for b in range(a + 1, len(groups)):
                d = sum(dist[i, j] for i in groups[a] for j in groups[b])
                d /= len(groups[a]) * len(groups[b])
                if best is None or d < best[0]:
                    best = (d, a, b)
        assert best is not None
        _, a, b = best
        groups[a] = groups[a] + groups[b]
        del groups[b]
    groups.sort(key=lambda g: (-len(g), min(g)))
    label = np.zeros(n, dtype=np.int64)
    for c, g in enumerate(groups):
        for i in g:
            label[i] = c
    return label


def walk(
    z: FloatArray, window: int, coverage: float, cap: int, min_n: int
) -> tuple[FloatArray, FloatArray]:
    t = len(z)
    lower, p = np.full(t, np.nan), np.full(t, np.nan)
    for day in range(t):
        span = range(max(0, day - window - cap + 1), day - window + 1)
        rows = [z[i] for i in span if math.isfinite(z[i])]
        n = len(rows)
        k = math.ceil((n + 1) * coverage - 1e-12)
        if n < min_n or k > n or k < 1:
            continue
        rows.sort()
        lower[day] = rows[n - k]
        if math.isfinite(z[day]):
            p[day] = (1 + sum(1 for x in rows if x <= z[day])) / (n + 1)
    return lower, p


def regress(y: FloatArray, f: FloatArray, lags: int) -> tuple[FloatArray, FloatArray]:
    t, kf = f.shape
    x = np.column_stack([np.ones(t), f])
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    e = [y[r] - sum(x[r, c] * coef[c] for c in range(kf + 1)) for r in range(t)]
    k = kf + 1
    s = np.zeros((k, k))
    for a in range(k):
        for b in range(k):
            total = sum(e[r] ** 2 * x[r, a] * x[r, b] for r in range(t))
            for lag in range(1, lags + 1):
                w = 1 - lag / (lags + 1)
                total += w * sum(
                    e[r] * e[r - lag] * (x[r, a] * x[r - lag, b] + x[r - lag, a] * x[r, b])
                    for r in range(lag, t)
                )
            s[a, b] = total
    inv = np.linalg.inv(x.T @ x)
    v = inv @ s @ inv
    return coef, np.array([coef[c] / math.sqrt(v[c, c]) for c in range(k)])
