"""Scalar-loop golden models of ``app.analysis.ranking`` (QB8, ADR 0155): every value by plain
Python loops over days and stocks, written from the module docstring, not from the code."""

from __future__ import annotations

import math

import numpy as np


def rank_row(v: list[float]) -> list[float]:
    """Average ranks by counting: rank = 1 + #smaller + (#equal - 1) / 2."""
    out = [math.nan] * len(v)
    finite = [x for x in v if math.isfinite(x)]
    for i, x in enumerate(v):
        if not math.isfinite(x):
            continue
        smaller = sum(1 for y in finite if y < x)
        equal = sum(1 for y in finite if y == x)
        out[i] = 1 + smaller + (equal - 1) / 2
    return out


def forward(close: np.ndarray, h: int, lag: int = 1) -> np.ndarray:
    t_, n = close.shape
    out = np.full((t_, n), np.nan)
    for t in range(t_):
        for i in range(n):
            if t + lag + h < t_:
                a, b = close[t + lag + h, i], close[t + lag, i]
                if math.isfinite(a) and math.isfinite(b) and a > 0 and b > 0:
                    out[t, i] = math.log(a / b)
    return out


def spearman(f: list[float], y: list[float]) -> float:
    pairs = [(a, b) for a, b in zip(f, y, strict=True) if math.isfinite(a) and math.isfinite(b)]
    ra = rank_row([a for a, _ in pairs])
    rb = rank_row([b for _, b in pairs])
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    num = sum((a - ma) * (b - mb) for a, b in zip(ra, rb, strict=True))
    den = math.sqrt(sum((a - ma) ** 2 for a in ra) * sum((b - mb) ** 2 for b in rb))
    return num / den if den > 0 else math.nan


def daily_ic(f: np.ndarray, y: np.ndarray, min_n: int) -> list[float]:
    out: list[float] = []
    for t in range(f.shape[0]):
        n = sum(1 for i in range(f.shape[1]) if math.isfinite(f[t, i]) and math.isfinite(y[t, i]))
        out.append(spearman(list(f[t]), list(y[t])) if n >= max(min_n, 2) else math.nan)
    return out


def newey_west(series: list[float], h: int) -> tuple[float, float, float]:
    x = [v for v in series if math.isfinite(v)]
    t_ = len(x)
    lags = min(max(h - 1, math.floor(4 * (t_ / 100) ** (2 / 9))), t_ - 1)
    mean = sum(x) / t_
    gamma = [
        sum((x[t] - mean) * (x[t - j] - mean) for t in range(j, t_)) / t_ for j in range(lags + 1)
    ]
    s = gamma[0] + 2 * sum((1 - j / (lags + 1)) * gamma[j] for j in range(1, lags + 1))
    t = mean / math.sqrt(s / t_)
    return mean, t, math.erfc(abs(t) / math.sqrt(2))


def quantiles(
    f: np.ndarray, y: np.ndarray, cost: np.ndarray, q: int, min_n: int
) -> tuple[list[float], list[float]]:
    gross, net, seen = [0.0] * q, [0.0] * q, [0] * q
    for t in range(f.shape[0]):
        idx = [i for i in range(f.shape[1]) if math.isfinite(f[t, i]) and math.isfinite(y[t, i])]
        if len(idx) < max(min_n, q):
            continue
        r = rank_row([f[t, i] for i in idx])
        for k in range(q):
            members = [
                i for i, ri in zip(idx, r, strict=True) if math.floor(q * (ri - 1) / len(idx)) == k
            ]
            if not members:
                continue
            gross[k] += sum(y[t, i] for i in members) / len(members)
            net[k] += sum(y[t, i] - cost[i] for i in members) / len(members)
            seen[k] += 1
    return (
        [g / n if n else math.nan for g, n in zip(gross, seen, strict=True)],
        [v / n if n else math.nan for v, n in zip(net, seen, strict=True)],
    )


def tranches(
    top: np.ndarray, close: np.ndarray, cost: np.ndarray, h: int, lag: int = 1
) -> list[float]:
    t_, n = close.shape
    out: list[float] = []
    for d in range(t_):
        means: list[float] = []
        for t in range(d - lag - h, d - lag):  # signals whose tranche earns day d
            if t < 0 or d < 1:
                continue
            rets: list[float] = [
                float(close[d, i] / close[d - 1, i] - 1)
                for i in range(n)
                if top[t, i] and math.isfinite(close[d, i]) and math.isfinite(close[d - 1, i])
            ]
            if rets:
                means.append(sum(rets) / len(rets))
        value = sum(means) / len(means) if means else math.nan
        e = d - lag - 1  # the signal whose tranche is entered at day d - 1
        if e >= 0:
            members = [i for i in range(n) if top[e, i]]
            if members:
                value -= sum(cost[i] for i in members) / len(members) / h
        out.append(value)
    return out


def zscores(row: list[float]) -> list[float]:
    r = rank_row(row)
    have = [v for v in r if math.isfinite(v)]
    if not have:
        return r
    m = sum(have) / len(have)
    sd = math.sqrt(sum((v - m) ** 2 for v in have) / len(have))
    return [math.nan if not math.isfinite(v) else ((v - m) / sd if sd > 0 else 0.0) for v in r]


def composite(features: list[np.ndarray], signs: list[float]) -> np.ndarray:
    t_, n = features[0].shape
    out = np.full((t_, n), np.nan)
    for t in range(t_):
        zs = [zscores(list(f[t])) for f in features]
        for i in range(n):
            vals = [s * z[i] for z, s in zip(zs, signs, strict=True)]
            if any(math.isfinite(v) for v in vals):
                out[t, i] = sum(v if math.isfinite(v) else 0.0 for v in vals) / len(vals)
    return out
