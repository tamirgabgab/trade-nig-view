r"""Ranking across stocks (QB8, ADR 0154): a feature's rank information coefficient by horizon,
its quantile returns net of costs, the composite of the features that pass, and the board's limit
on correlated candidates.

Pure functions of arrays: nothing here reads the cache or knows a symbol. A panel is :math:`T`
days by :math:`N` stocks, NaN where a stock has no value that day (no bar, its warm-up, or it was
not in the index that day: the caller masks the membership, point in time).

**The forward return** of a signal at day :math:`t`, over :math:`h` days, is entered at the next
close (``LAG`` = 1 day, so a signal never trades at the close that made it; at :math:`h = 1` this
keeps the bid-ask bounce out of a mean-reversion feature's IC):

.. math:: y^{(h)}_{t,i} = \ln \frac{C_{t+1+h,i}}{C_{t+1,i}}

known at day :math:`t + 1 + h`; NaN where either close is missing (``forward_returns``).

**Ranks.** Each day, the finite values get their average ranks :math:`1 \ldots n_t` (ties share
the mean of their ranks: many stocks sit at exactly 1.0 of their 52-week high), NaN elsewhere
(``ranks``).

**The rank-IC** of day :math:`t` is Spearman's correlation over the :math:`n_t` stocks with both
values: Pearson's correlation of their ranks among those stocks,

.. math:: IC_t = \frac{\sum (R^f_i - \bar R)(R^y_i - \bar R)}
          {\sqrt{\sum (R^f_i - \bar R)^2 \sum (R^y_i - \bar R)^2}}, \qquad \bar R = \frac{n_t+1}2

NaN when :math:`n_t` is under ``min_n`` or either side has no spread (``daily_ic``).

**Newey-West** (1987). Over the :math:`T'` days with an IC (in order; a day without one closes up),
:math:`\overline{IC}`, the autocovariances :math:`\gamma_j = \tfrac1{T'} \sum_t (IC_t -
\overline{IC})(IC_{t-j} - \overline{IC})` and

.. math:: S = \gamma_0 + 2 \sum_{j=1}^{L} \left(1 - \frac{j}{L+1}\right) \gamma_j, \qquad
          t = \frac{\overline{IC}}{\sqrt{S / T'}}, \qquad p = \operatorname{erfc}(|t| / \sqrt2)

with :math:`L = \max(h - 1, \lfloor 4 (T'/100)^{2/9} \rfloor)`: the overlapping :math:`h`-day
returns make neighbouring ICs correlated for :math:`h - 1` days. :math:`p` is two-sided for a
feature alone, from the normal (``newey_west``); the pre-registered composite, whose direction is
set before the data, reads the one-sided :math:`p_1 = \tfrac12 \operatorname{erfc}(t / \sqrt2)`
(``one_sided``).

**Quantiles.** Each day the :math:`n_t` stocks with both values fall in :math:`q` groups by the
feature's rank, :math:`g = \lfloor q (R^f - 1) / n_t \rfloor` (group 0 the lowest); each group's
mean :math:`y` that day; the groups' means over the days it has stocks (ties share a rank, so a
block of them can leave a group empty that day); net, less the mean round-trip cost
:math:`c_i` (a log return) of the group's stocks that day (``quantiles``).

**Tranches** (the trial's return series). Each day a tranche of the top group (by the IC's sign) is
opened at the next close and held :math:`h` days; the book is the mean of the open tranches (at
most :math:`h`), each the mean of its stocks' simple daily returns, less :math:`c / h` a day for a
tranche replaced each day (the whole tranche turned over: an upper bound on the cost). Its annual
Sharpe :math:`\sqrt{252}\,\bar r / s_r` (population :math:`s`) is what the trials registry keeps
(``tranches``, ``sharpe``).

**The composite.** Each passing feature's ranks as a z-score that day, :math:`z = (R - \bar R) /
s_R` (population), signed by its IC; the composite is their mean, a stock with some but not every
feature counting the missing ones as 0 (no view: an s-score is only defined where the residual
mean-reverts); NaN with none (``composite``).

**The board's limit** (``pick``). In the board's order, a candidate is taken only when its
correlation with every candidate already taken is under ``max_rho``; at most ``k``.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray, IntArray

#: Days between a signal's close and its entry close.
LAG = 1
BARS_A_YEAR = 252.0

BoolArray = np.ndarray


def forward_returns(close: FloatArray, h: int, lag: int = LAG) -> FloatArray:
    r""":math:`\ln(C_{t+lag+h} / C_{t+lag})` on every row of a days x stocks panel (NaN past the
    end and beside a missing or non-positive close)."""
    out = np.full(close.shape, np.nan)
    t = close.shape[0]
    if t > lag + h:
        with np.errstate(divide="ignore", invalid="ignore"):
            out[: t - lag - h] = np.log(close[lag + h :] / close[lag : t - h])
        out[~np.isfinite(out)] = np.nan
    return out


def _row_ranks(v: FloatArray) -> FloatArray:
    out = np.full(len(v), np.nan)
    ok = np.isfinite(v)
    x = v[ok]
    if len(x) == 0:
        return out
    order = np.argsort(x, kind="mergesort")
    xs = x[order]
    starts = np.concatenate(([True], xs[1:] != xs[:-1]))
    first = np.flatnonzero(starts)
    counts = np.diff(np.concatenate((first, [len(xs)])))
    mean = first + (counts + 1) / 2
    r = np.empty(len(xs))
    r[order] = mean[np.cumsum(starts) - 1]
    out[ok] = r
    return out


def ranks(x: FloatArray) -> FloatArray:
    """Each row's average ranks of its finite values (1-based), NaN elsewhere."""
    return np.vstack([_row_ranks(row) for row in x]) if len(x) else np.zeros_like(x)


@dataclass(frozen=True, slots=True)
class DailyIc:
    ic: FloatArray  # a day's (NaN: not counted)
    n: IntArray  # stocks with both values


def daily_ic(f: FloatArray, y: FloatArray, min_n: int) -> DailyIc:
    """Each day's Spearman correlation of ``f`` and ``y`` over the stocks with both (module
    docstring)."""
    both = np.isfinite(f) & np.isfinite(y)
    n = both.sum(axis=1)
    ic = np.full(len(f), np.nan)
    for t in np.flatnonzero(n >= max(min_n, 2)):
        a, b = _row_ranks(f[t, both[t]]), _row_ranks(y[t, both[t]])
        a, b = a - a.mean(), b - b.mean()
        den = math.sqrt(float(a @ a) * float(b @ b))
        if den > 0:
            ic[t] = float(a @ b) / den
    return DailyIc(ic, n.astype(np.int64))


@dataclass(frozen=True, slots=True)
class Inference:
    mean: float
    t: float
    p: float
    days: int
    lags: int


def nw_lags(days: int, h: int) -> int:
    """:math:`\\max(h - 1, \\lfloor 4 (T/100)^{2/9} \\rfloor)`."""
    return max(h - 1, math.floor(4 * (days / 100) ** (2 / 9))) if days > 0 else 0


def newey_west(series: FloatArray, h: int) -> Inference:
    """The mean of the finite values, its Newey-West t and two-sided p (module docstring); NaN
    with under 2 values or no spread."""
    x = series[np.isfinite(series)]
    t_ = len(x)
    lags = min(nw_lags(t_, h), max(t_ - 1, 0))
    if t_ < 2:  # noqa: PLR2004 - a variance needs two
        return Inference(float(x.mean()) if t_ else math.nan, math.nan, math.nan, t_, lags)
    d = x - x.mean()
    s = float(d @ d) / t_
    for j in range(1, lags + 1):
        s += 2 * (1 - j / (lags + 1)) * float(d[j:] @ d[:-j]) / t_
    if not s > 0:
        return Inference(float(x.mean()), math.nan, math.nan, t_, lags)
    t = float(x.mean()) / math.sqrt(s / t_)
    return Inference(float(x.mean()), t, math.erfc(abs(t) / math.sqrt(2)), t_, lags)


def one_sided(t: float) -> float:
    """:math:`P(Z > t)`: the p-value of a positive mean (NaN stays NaN)."""
    return 0.5 * math.erfc(t / math.sqrt(2))


@dataclass(frozen=True, slots=True)
class Quantiles:
    gross: FloatArray  # each group's mean over the days (q,)
    net: FloatArray
    days: int


def groups(f: FloatArray, q: int) -> FloatArray:
    """Each value's group :math:`\\lfloor q (R - 1) / n \\rfloor` among the finite (NaN else)."""
    r = _row_ranks(f)
    n = int(np.isfinite(r).sum())
    return np.floor(q * (r - 1) / n) if n else r


def quantiles(f: FloatArray, y: FloatArray, cost: FloatArray, q: int, min_n: int) -> Quantiles:
    """The groups' mean forward return, gross and net of the round trip ``cost`` (a stock's,
    a log return; module docstring), over the days with ``min_n`` stocks."""
    both = np.isfinite(f) & np.isfinite(y)
    gross, net, seen = np.zeros(q), np.zeros(q), np.zeros(q)
    days = 0
    for t in np.flatnonzero(both.sum(axis=1) >= max(min_n, q)):
        g = groups(f[t, both[t]], q)
        yy, cc = y[t, both[t]], cost[both[t]]
        for k in range(q):
            m = g == k
            if m.any():  # a block of ties can leave a group empty that day
                gross[k] += yy[m].mean()
                net[k] += yy[m].mean() - cc[m].mean()
                seen[k] += 1
        days += 1
    with np.errstate(invalid="ignore", divide="ignore"):
        return Quantiles(gross / seen, net / seen, days)


def top(f: FloatArray, sign: float, q: int, min_n: int) -> BoolArray:
    """Each day's top group by ``sign`` (group q - 1, or 0 for a negative IC), on the days with
    ``min_n`` finite values."""
    out = np.zeros(f.shape, dtype=bool)
    ok = np.isfinite(f)
    for t in np.flatnonzero(ok.sum(axis=1) >= max(min_n, q)):
        g = groups(f[t], q)
        out[t] = g == (q - 1 if sign > 0 else 0)
    return out


def tranches(
    top: BoolArray, close: FloatArray, cost: FloatArray, h: int, lag: int = LAG
) -> FloatArray:
    """The daily net return of the book of top tranches (module docstring); NaN on a day with
    no open tranche. ``top``: days x stocks, the tranche each signal day opens."""
    t_ = close.shape[0]
    r1 = np.full(close.shape, np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        r1[1:] = close[1:] / close[:-1] - 1
    r1[~np.isfinite(r1)] = np.nan
    fin = np.isfinite(r1)
    rz = np.where(fin, r1, 0.0)
    w = top.astype(np.float64)
    size = w.sum(axis=1)
    total, count = np.zeros(t_), np.zeros(t_)
    # A signal at t enters at the close t + lag and earns days t + lag + 1 ... t + lag + h.
    for j in range(lag + 1, lag + h + 1):
        if j >= t_:
            break
        held = w[: t_ - j]
        s = np.einsum("ij,ij->i", held, rz[j:])
        k = np.einsum("ij,ij->i", held, fin[j:].astype(np.float64))
        ok = k > 0
        total[j:][ok] += s[ok] / k[ok]
        count[j:][ok] += 1
    out = np.full(t_, np.nan)
    have = count > 0
    out[have] = total[have] / count[have]
    # The tranche entered each day pays its round trip over its h days (none entered: nothing).
    opened = (w * cost).sum(axis=1) / np.maximum(size, 1)
    paid = np.zeros(t_)
    if t_ > lag + 1:
        paid[lag + 1 :] = opened[: t_ - lag - 1] / h
    return out - paid


def sharpe(r: FloatArray) -> float:
    """:math:`\\sqrt{252}\\,\\bar r / s_r` over the finite values (NaN with under 2 or no
    spread: no trial to record)."""
    x = r[np.isfinite(r)]
    if len(x) < 2 or not x.std() > 0:  # noqa: PLR2004 - a spread needs two
        return math.nan
    return float(math.sqrt(BARS_A_YEAR) * x.mean() / x.std())


def zscores(x: FloatArray) -> FloatArray:
    """Each row's ranks as z-scores (population), NaN where ``x`` is; 0 on a row with no spread."""
    out = np.full(x.shape, np.nan)
    for t, row in enumerate(x):
        r = _row_ranks(row)
        ok = np.isfinite(r)
        if not ok.any():
            continue
        sd = float(r[ok].std())
        out[t, ok] = (r[ok] - r[ok].mean()) / sd if sd > 0 else 0.0
    return out


def composite(features: Sequence[FloatArray], signs: Sequence[float]) -> FloatArray:
    """The mean of the signed z-scores; a missing one counts 0 beside a finite one, NaN with none
    (module docstring)."""
    z = [s * zscores(f) for f, s in zip(features, signs, strict=True)]
    have = np.any([np.isfinite(v) for v in z], axis=0)
    total = np.sum([np.nan_to_num(v, nan=0.0) for v in z], axis=0)
    return np.where(have, total / len(z), np.nan)


def pick(order: Sequence[int], rho: FloatArray, max_rho: float, k: int) -> list[int]:
    """The board's candidates: ``order``'s first ``k`` whose correlation (``rho``, a matrix on
    the same indices) with each one taken is under ``max_rho``; a NaN correlation counts as
    above (the cautious side)."""
    taken: list[int] = []
    for i in order:
        if len(taken) == k:
            break
        if all(rho[i, j] < max_rho for j in taken):
            taken.append(i)
    return taken


def trend(a: FloatArray, b: FloatArray | None, days: int) -> FloatArray:
    r"""The change of :math:`\ln(a / b)` (or :math:`\ln a`) over ``days`` rows, at each row:
    :math:`\ln(a_t / b_t) - \ln(a_{t-d} / b_{t-d})`; NaN in the warm-up and beside a gap."""
    with np.errstate(divide="ignore", invalid="ignore"):
        x = np.log(a if b is None else a / b)
    out = np.full(len(x), np.nan)
    if len(x) > days:
        out[days:] = x[days:] - x[:-days]
    out[~np.isfinite(out)] = np.nan
    return out
