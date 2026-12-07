"""Scalar golden models of DT11 (ADR 0130): pool adjacent violators one pair at a time, Platt
and the stacked logistic model by a plain Newton loop, the forward-chained elimination, split and
normalised conformal, and the walk with its nested calibration, all loops over rows. Written from
the docstrings of ``app.analysis.calibration``, ``conformal`` and ``odds``, not from their code."""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Sequence

RIDGE = 1.0
PLATT_RIDGE = 1e-6
EPS = 1e-4
FOLDS = 3
MIN_KNOWN = 0.3
NEVER = 2**63 - 1


def expit(eta: float) -> float:
    eta = min(max(eta, -35.0), 35.0)
    return 1.0 / (1.0 + math.exp(-eta))


def logit(p: float) -> float:
    q = min(max(p, EPS), 1 - EPS)
    return math.log(q / (1 - q))


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    n = len(b)
    m = [[*row[:], b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))) / m[r][r]
    return x


def newton(x: list[list[float]], y: list[float], penalty: list[float]) -> list[float]:
    """The penalised logistic mode: Newton steps halved until the objective does not fall."""
    n, p = len(y), len(x[0])
    mean = sum(y) / n
    b = [0.0] * p
    b[0] = math.log(mean / (1 - mean)) if 0 < mean < 1 else 0.0

    def objective(beta: list[float]) -> float:
        total = 0.0
        for i in range(n):
            eta = sum(x[i][j] * beta[j] for j in range(p))
            total += y[i] * eta - (max(eta, 0) + math.log1p(math.exp(-abs(eta))))
        return total - 0.5 * sum(penalty[j] * beta[j] ** 2 for j in range(p))

    value = objective(b)
    for _ in range(200):
        g = [-penalty[j] * b[j] for j in range(p)]
        h = [[penalty[j] if j == k else 0.0 for k in range(p)] for j in range(p)]
        for i in range(n):
            mu = expit(sum(x[i][j] * b[j] for j in range(p)))
            for j in range(p):
                g[j] += x[i][j] * (y[i] - mu)
                for k in range(p):
                    h[j][k] += x[i][j] * x[i][k] * mu * (1 - mu)
        step = solve(h, g)
        for _ in range(30):
            new = [b[j] + step[j] for j in range(p)]
            got = objective(new)
            if got >= value - 1e-12 * abs(value):
                break
            step = [s / 2 for s in step]
        else:
            break
        b, value = new, got
        if max(abs(s) for s in step) <= 1e-12 * (1 + max(abs(v) for v in b)):
            break
    return b


# --- isotonic and Platt -------------------------------------------------------------------------


def golden_isotonic(s: Sequence[float], y: Sequence[float]) -> tuple[list[float], list[float]]:
    """Knots and values: ties pooled, then the first decreasing adjacent pair merged, again and
    again, until the blocks rise."""
    knots = sorted(set(s))
    blocks = [
        [sum(yi for si, yi in zip(s, y, strict=True) if si == k), float(s.count(k)), 1]
        for k in knots
    ]  # [sum, weight, knots]
    while True:
        for i in range(len(blocks) - 1):
            if blocks[i][0] / blocks[i][1] > blocks[i + 1][0] / blocks[i + 1][1]:
                a, b = blocks[i], blocks.pop(i + 1)
                blocks[i] = [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
                break
        else:
            break
    values: list[float] = []
    for total, weight, count in blocks:
        values += [total / weight] * int(count)
    return knots, values


def golden_interp(knots: Sequence[float], values: Sequence[float], s: float) -> float:
    if s <= knots[0]:
        return values[0]
    if s >= knots[-1]:
        return values[-1]
    for i in range(len(knots) - 1):
        if knots[i] <= s <= knots[i + 1]:
            t = (s - knots[i]) / (knots[i + 1] - knots[i])
            return values[i] + t * (values[i + 1] - values[i])
    raise AssertionError


def golden_platt(s: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    b = newton([[1.0, logit(v)] for v in s], list(y), [0.0, PLATT_RIDGE])
    return b[1], b[0]


def golden_calibrate(
    s: Sequence[float], y: Sequence[float], method: str, platt_below: int, new: Sequence[float]
) -> list[float]:
    if method == "isotonic" or (method == "auto" and len(s) >= platt_below):
        knots, values = golden_isotonic(s, y)
        return [golden_interp(knots, values, v) for v in new]
    a, b = golden_platt(s, y)
    return [expit(b + a * logit(v)) for v in new]


# --- stacking -----------------------------------------------------------------------------------


Raw = list[list[float]]


def known_row(row: Sequence[float], cols: Sequence[int]) -> bool:
    return all(math.isfinite(row[c]) for c in cols)


def golden_usable(raw: Raw, columns: Sequence[Sequence[int]]) -> list[int]:
    out: list[int] = []
    for k, cols in enumerate(columns):
        known = [r for r in raw if known_row(r, cols)]
        if not raw or len(known) / len(raw) < MIN_KNOWN:
            continue
        if any(max(r[c] for r in known) > min(r[c] for r in known) for c in cols):
            out.append(k)
    return out


def golden_stack(
    raw: Raw, y: Sequence[float], columns: Sequence[Sequence[int]], sources: Sequence[int]
) -> tuple[Callable[[Sequence[float]], float], list[float]]:
    layout: list[tuple[list[int], list[float], list[float], bool]] = []
    for k in sources:
        cols = list(columns[k])
        known = [r for r in raw if known_row(r, cols)]
        mu: list[float] = []
        sd: list[float] = []
        for c in cols:
            vals = [r[c] for r in known]
            m = sum(vals) / len(vals) if vals else 0.0
            v = sum((x - m) ** 2 for x in vals) / len(vals) if vals else 1.0
            mu.append(m)
            sd.append(math.sqrt(v) if v > 0 else 1.0)
        layout.append((cols, mu, sd, len(known) < len(raw)))

    def design(row: Sequence[float]) -> list[float]:
        out = [1.0]
        for cols, mu, sd, flag in layout:
            unknown = not known_row(row, cols)
            out += [
                0.0 if unknown else (row[c] - m) / d for c, m, d in zip(cols, mu, sd, strict=False)
            ]
            if flag:
                out.append(1.0 if unknown else 0.0)
        return out

    x = [design(r) for r in raw]
    beta = newton(x, list(y), [0.0] + [RIDGE] * (len(x[0]) - 1))

    def predict(row: Sequence[float]) -> float:
        return expit(sum(a * b for a, b in zip(design(row), beta, strict=False)))

    return predict, beta


def golden_cv(
    raw: Raw,
    y: Sequence[float],
    start: Sequence[int],
    known: Sequence[int],
    columns: Sequence[Sequence[int]],
    sources: Sequence[int],
) -> float:
    n = len(y)
    cuts = [n * j // (FOLDS + 1) for j in range(1, FOLDS + 1)] + [n]
    squares: list[float] = []
    for lo, hi in itertools.pairwise(cuts):
        if hi <= lo:
            continue
        train = [i for i in range(n) if known[i] < start[lo]]
        yt = [y[i] for i in train]
        if not 0 < sum(yt) < len(yt):
            continue
        predict, _ = golden_stack([raw[i] for i in train], yt, columns, sources)
        squares += [(predict(raw[i]) - y[i]) ** 2 for i in range(lo, hi)]
    return sum(squares) / len(squares) if squares else math.nan


def golden_eliminate(
    raw: Raw,
    y: Sequence[float],
    start: Sequence[int],
    known: Sequence[int],
    columns: Sequence[Sequence[int]],
    sources: Sequence[int],
) -> list[int]:
    kept = list(sources)
    best = golden_cv(raw, y, start, known, columns, kept)
    if math.isnan(best):
        return kept
    while kept:
        scores = [
            golden_cv(raw, y, start, known, columns, [s for s in kept if s != k]) for k in kept
        ]
        lowest = min(
            range(len(kept)), key=lambda i: (math.inf if math.isnan(scores[i]) else scores[i], i)
        )
        if not scores[lowest] <= best:
            break
        best = scores[lowest]
        kept.pop(lowest)
    return kept


# --- the walk -----------------------------------------------------------------------------------


def golden_walk(
    start: Sequence[int],
    known: Sequence[int],
    y: Sequence[float],
    raw: Raw,
    columns: Sequence[Sequence[int]],
    firsts: Sequence[int],
    method: str,
    platt_below: int,
    min_events: int,
    cap: int,
) -> tuple[list[float], dict[int, list[float]], list[float]]:
    """The combined and each source's calibrated out-of-sample probability, and the constant."""
    n, nan = len(y), math.nan
    stacked = [nan] * n
    single = {k: [nan] * n for k in range(len(columns))}
    constant = [nan] * n
    bounds = [(f, firsts[i + 1] if i + 1 < len(firsts) else NEVER) for i, f in enumerate(firsts)]
    for first, end in bounds:
        train = [i for i in range(n) if known[i] < first][-cap:]
        yt = [y[i] for i in train]
        if min(sum(yt), len(yt) - sum(yt)) < min_events:
            continue
        r = [raw[i] for i in train]
        usable = golden_usable(r, columns)
        kept = golden_eliminate(
            r, yt, [start[i] for i in train], [known[i] for i in train], columns, usable
        )
        model, _ = golden_stack(r, yt, columns, kept)
        alone = {k: golden_stack(r, yt, columns, [k])[0] for k in usable}
        for i in range(n):
            if first <= start[i] < end:
                stacked[i] = model(raw[i])
                constant[i] = sum(yt) / len(yt)
                for k, m in alone.items():
                    single[k][i] = m(raw[i])

    def calibrate(p: list[float]) -> list[float]:
        out = [nan] * n
        for first, end in bounds:
            calib = [i for i in range(n) if math.isfinite(p[i]) and known[i] < first][-cap:]
            yc = [y[i] for i in calib]
            if min(sum(yc), len(yc) - sum(yc)) < min_events:
                continue
            rows = [i for i in range(n) if first <= start[i] < end]
            got = golden_calibrate(
                [p[i] for i in calib], yc, method, platt_below, [p[i] for i in rows]
            )
            for i, v in zip(rows, got, strict=False):
                out[i] = v
        return out

    return calibrate(stacked), {k: calibrate(v) for k, v in single.items()}, constant


# --- conformal ----------------------------------------------------------------------------------


def golden_conformal(
    y: Sequence[float],
    centre: Sequence[float],
    scale: Sequence[float] | None,
    known: Sequence[int],
    firsts: Sequence[int],
    coverage: float,
    min_n: int,
    cap: int,
) -> tuple[list[float], list[float]]:
    n, nan = len(y), math.nan
    lo, hi = [nan] * n, [nan] * n
    for w, first in enumerate(firsts):
        end = firsts[w + 1] if w + 1 < len(firsts) else n
        scores: list[float] = []
        for i in range(n):
            s = abs(y[i] - centre[i]) / (1.0 if scale is None else scale[i])
            if known[i] < first and math.isfinite(s):
                scores.append(s)
        scores = scores[-cap:]
        k = math.ceil((len(scores) + 1) * coverage - 1e-12)
        q = sorted(scores)[k - 1] if len(scores) >= min_n and 1 <= k <= len(scores) else nan
        for t in range(first, end):
            width = q * (1.0 if scale is None else scale[t])
            lo[t], hi[t] = centre[t] - width, centre[t] + width
    return lo, hi
