r"""One calibrated probability (DT11, ADR 0130): a stacked logistic model over several sources'
signals, its sources chosen by Brier, then calibrated by isotonic regression or Platt scaling.

**Brier.** For probabilities :math:`p_i` and outcomes :math:`y_i \in \{0, 1\}`,
:math:`B = \frac1n \sum_i (p_i - y_i)^2`; the constant's is the training base rate's.

**Isotonic regression** (pool adjacent violators). Scores :math:`s` sorted, ties pooled (their mean
outcome, weighted by their count), then adjacent blocks whose means decrease are merged into
their weighted mean until the means rise (two adjacent values that decrease share a level of
the fit, so merging every decreasing run at once gives the same fit as one pair at a time):

.. math:: \hat g = \arg\min_{g \text{ non-decreasing}} \sum_j w_j (\bar y_j - g_j)^2

A new score maps by linear interpolation between the fitted knots, flat beyond the ends. An end
block under a minimum of points pools with its neighbour (``pool_ends``, DT16): three top scores
that all hit would otherwise map to exactly 1.

**Platt scaling.** :math:`\hat p = \sigma(a\, \operatorname{logit}(s) + b)`, :math:`(a, b)` by
maximum likelihood (Newton's IRLS, ``meta_models.irls``) with a ridge of ``PLATT_RIDGE`` on
:math:`a` against separation; a calibrated score gives :math:`a \approx 1, b \approx 0`.

**Stacking.** Each source :math:`k` gives columns :math:`x_{k}` (a probability as its logit, a
level as it is), standardised by the training rows' mean and deviation; an unknown value is 0
with a flag column of the source (as AG6). The model is a logistic regression

.. math:: P(y = 1 \mid x) = \sigma\Big(\beta_0 + \sum_{k \in S} (\beta_k^\top x_k + \gamma_k
   \mathbb 1[\text{unknown}_k])\Big)

with a Gaussian prior of precision ``RIDGE`` on the slopes and the flags (none on the intercept),
its mode by IRLS. A source known on under ``MIN_KNOWN`` of the training rows, or constant there,
is left out.

**Weight zero** (answer 8). Backward elimination on the training rows only: forward-chained folds
(the rows in ``FOLDS + 1`` blocks by time; block :math:`j \ge 1` is scored by the model fitted on
the rows whose label was known before it starts, purged and embargoed as the walk), the pooled
Brier :math:`B(S)`; while some source :math:`k` has :math:`B(S \setminus k) \le B(S)`, the one
whose removal scores lowest is removed (ties: the first in order). A removed source's weight is 0
exactly; with none left the model is the base rate.

**Beating the constant** (DT17, D12). The Diebold-Mariano test on the paired loss differences
:math:`d_t = (p_t - y_t)^2 - (c_t - y_t)^2` of the model and the constant, in time order: their mean
:math:`\bar d = B - B_0` and its HAC (Newey-West) variance with Bartlett weights to lag :math:`L`

.. math:: \hat\sigma^2 = \frac1n\Big(\hat\gamma_0
   + 2\sum_{l=1}^{L}\big(1-\tfrac{l}{L+1}\big)\hat\gamma_l\Big), \qquad
   \hat\gamma_l = \frac1n\sum_{t=l+1}^{n}(d_t-\bar d)(d_{t-l}-\bar d)

(never negative). :math:`L = h - 1` rows: a label's window of :math:`h` bars overlaps the next
:math:`h - 1` firings' at most. The skill :math:`1 - B/B_0 = -\bar d / B_0`; its one-sided lower
bound at confidence :math:`c` is :math:`-(\bar d + z_c\hat\sigma)/B_0`, and the model beats the
constant when that bound is above 0.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import NormalDist
from typing import Literal

import numpy as np

from app.analysis import meta_models as mm
from app.models.bars import FloatArray, IntArray

Method = Literal["auto", "isotonic", "platt"]

#: The slopes' prior precision on standardised columns (light: against separation only).
RIDGE = 1.0
PLATT_RIDGE = 1e-6
#: Folds scored in the backward elimination (the first of ``FOLDS + 1`` blocks only trains).
FOLDS = 3
#: A probability's logit is taken inside [EPS, 1 - EPS].
EPS = 1e-4
MIN_KNOWN = mm.MIN_KNOWN


def brier(p: FloatArray, y: FloatArray) -> float:
    return float(np.mean((p - y) ** 2)) if len(p) else math.nan


def hac_mean_se(d: FloatArray, lag: int) -> float:
    """The standard error of ``d``'s mean, Newey-West with Bartlett weights to ``lag`` (module
    docstring); NaN under two values."""
    n = len(d)
    if n < 2:  # noqa: PLR2004 - a deviation needs two values
        return math.nan
    x = d - d.mean()
    var = float(x @ x) / n
    for lag_l in range(1, min(lag, n - 1) + 1):
        var += 2 * (1 - lag_l / (lag + 1)) * float(x[lag_l:] @ x[:-lag_l]) / n
    return math.sqrt(max(var, 0.0) / n)


def skill_lower_bound(
    p: FloatArray, c: FloatArray, y: FloatArray, lag: int, confidence: float
) -> float:
    """The one-sided lower bound of the Brier skill of ``p`` over the constant ``c`` (module
    docstring, Diebold-Mariano); NaN when it cannot be computed."""
    d = (p - y) ** 2 - (c - y) ** 2
    b0 = brier(c, y)
    se = hac_mean_se(d, lag)
    if not (b0 > 0 and math.isfinite(se)):
        return math.nan
    z = NormalDist().inv_cdf(confidence)
    return -(float(d.mean()) + z * se) / b0


def skill_p_value(p: FloatArray, c: FloatArray, y: FloatArray, lag: int) -> float:
    r"""The one-sided Diebold-Mariano p-value of ``p`` beating the constant ``c``:
    :math:`\Phi(\bar d / \mathrm{se}_{HAC})` with :math:`d_i = (p_i - y_i)^2 - (c_i - y_i)^2`
    (small when ``p``'s losses are lower; QB3, ADR 0146); NaN when it cannot be computed."""
    d = (p - y) ** 2 - (c - y) ** 2
    se = hac_mean_se(d, lag)
    if not (math.isfinite(se) and se > 0):
        return math.nan
    return NormalDist().cdf(float(d.mean()) / se)


def logit(p: FloatArray) -> FloatArray:
    q = np.clip(p, EPS, 1 - EPS)
    return np.log(q / (1 - q))


# --- isotonic -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Isotonic:
    x: FloatArray  # the knots, ascending
    y: FloatArray  # their fitted values, non-decreasing


def pava(v: FloatArray, w: FloatArray) -> FloatArray:
    """The weighted non-decreasing fit of ``v``: each pass pools every maximal decreasing run of
    blocks into its weighted mean, until the blocks' means rise (each pass merges at least two
    blocks, so the passes end)."""
    means, weights, sizes = v.astype(np.float64), w.astype(np.float64), np.ones(len(v), np.int64)
    while len(means) > 1:
        rises = means[1:] >= means[:-1]
        if rises.all():
            break
        group = np.cumsum(np.concatenate(([True], rises))) - 1
        total = np.bincount(group, weights=weights)
        means = np.bincount(group, weights=means * weights) / total
        weights, sizes = total, np.bincount(group, weights=sizes).astype(np.int64)
    return np.repeat(means, sizes)


def isotonic_fit(s: FloatArray, y: FloatArray) -> Isotonic:
    x, inverse, count = np.unique(s, return_inverse=True, return_counts=True)
    mean = np.bincount(inverse, weights=y) / count
    return Isotonic(x, pava(mean, count.astype(np.float64)))


def pool_ends(m: Isotonic, s: FloatArray, min_end: int) -> Isotonic:
    r"""The fit with each end block pooled inward until it holds ``min_end`` of the points ``s``
    (DT16, ADR 0140): the weighted mean of the two outermost blocks replaces both, which keeps the
    fit non-decreasing and its weighted mean. A thin end block of all hits (or misses) maps to
    exactly 1 (or 0); pooled, it reads the rate of the points around it."""
    if min_end <= 0 or len(m.y) == 0:
        return m
    weight = np.bincount(np.searchsorted(m.x, s), minlength=len(m.x)).astype(np.float64)
    starts = np.flatnonzero(np.concatenate(([True], np.diff(m.y) != 0)))
    sizes = np.diff(np.append(starts, len(m.y)))
    means = m.y[starts].astype(np.float64)
    weights = np.add.reduceat(weight, starts)
    blocks = [[float(a), float(b), int(c)] for a, b, c in zip(means, weights, sizes, strict=True)]

    def merge(i: int, j: int) -> list[float | int]:
        (ma, wa, na), (mb, wb, nb) = blocks[i], blocks[j]
        total = wa + wb
        return [(ma * wa + mb * wb) / total if total else ma, total, int(na) + int(nb)]

    while len(blocks) > 1 and blocks[0][1] < min_end:
        blocks[:2] = [merge(0, 1)]
    while len(blocks) > 1 and blocks[-1][1] < min_end:
        blocks[-2:] = [merge(-2, -1)]
    y = np.concatenate([np.full(int(n), mean) for mean, _, n in blocks])
    return Isotonic(m.x, y)


def isotonic_predict(m: Isotonic, s: FloatArray) -> FloatArray:
    return np.interp(s, m.x, m.y)


# --- Platt --------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Platt:
    a: float
    b: float


def platt_fit(s: FloatArray, y: FloatArray) -> Platt:
    x = np.column_stack((np.ones(len(s)), logit(s)))
    b, _ = mm.irls(x, y, np.ones(len(s)), np.diag([0.0, PLATT_RIDGE]))
    return Platt(float(b[1]), float(b[0]))


def platt_predict(m: Platt, s: FloatArray) -> FloatArray:
    return mm.expit(m.b + m.a * logit(s))


@dataclass(frozen=True, slots=True)
class Calibrator:
    kind: Literal["isotonic", "platt"]
    model: Isotonic | Platt

    def __call__(self, s: FloatArray) -> FloatArray:
        if isinstance(self.model, Isotonic):
            return isotonic_predict(self.model, s)
        return platt_predict(self.model, s)


def calibrator(
    s: FloatArray, y: FloatArray, method: Method, platt_below: int, min_end: int = 0
) -> Calibrator:
    """Isotonic, Platt, or (auto) isotonic from ``platt_below`` points and Platt under it; an
    isotonic end block holds ``min_end`` points at least (``pool_ends``)."""
    if method == "isotonic" or (method == "auto" and len(s) >= platt_below):
        return Calibrator("isotonic", pool_ends(isotonic_fit(s, y), s, min_end))
    return Calibrator("platt", platt_fit(s, y))


# --- stacking -----------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Stack:
    """A fitted stacked model: its sources, their columns' scaling, the coefficients."""

    sources: tuple[int, ...]
    columns: tuple[IntArray, ...]  # each source's raw columns
    flagged: tuple[bool, ...]  # a source with an unknown value in training has a flag column
    mean: tuple[FloatArray, ...]
    scale: tuple[FloatArray, ...]
    beta: FloatArray  # intercept, then each source's slopes and its flag

    def design(self, raw: mm.Matrix) -> mm.Matrix:
        parts = [np.ones((len(raw), 1))]
        for cols, flag, mu, sd in zip(
            self.columns, self.flagged, self.mean, self.scale, strict=True
        ):
            x = (raw[:, cols] - mu) / sd
            unknown = ~np.isfinite(x).all(axis=1)
            parts.append(np.where(unknown[:, None], 0.0, x))
            if flag:
                parts.append(unknown[:, None].astype(np.float64))
        return np.hstack(parts)

    def predict(self, raw: mm.Matrix) -> FloatArray:
        return mm.expit(self.design(raw) @ self.beta)

    def weights(self) -> list[FloatArray]:
        """Each source's slopes (its flag's left out), in its columns' order."""
        out: list[FloatArray] = []
        at = 1
        for cols, flag in zip(self.columns, self.flagged, strict=True):
            out.append(self.beta[at : at + len(cols)])
            at += len(cols) + int(flag)
        return out


def usable(raw: mm.Matrix, columns: Sequence[IntArray]) -> tuple[int, ...]:
    """The sources known on at least ``MIN_KNOWN`` of the rows and not constant there."""
    out: list[int] = []
    for k, cols in enumerate(columns):
        x = raw[:, cols]
        known = np.isfinite(x).all(axis=1)
        if len(x) and known.mean() >= MIN_KNOWN and bool((np.ptp(x[known], axis=0) > 0).any()):
            out.append(k)
    return tuple(out)


def fit_stack(
    raw: mm.Matrix, y: FloatArray, columns: Sequence[IntArray], sources: Sequence[int]
) -> Stack:
    cols = tuple(columns[k] for k in sources)
    means: list[FloatArray] = []
    scales: list[FloatArray] = []
    flags: list[bool] = []
    for c in cols:
        x = raw[:, c]
        known = np.isfinite(x).all(axis=1)
        mu = x[known].mean(axis=0) if known.any() else np.zeros(len(c))
        sd = x[known].std(axis=0) if known.any() else np.ones(len(c))
        means.append(mu)
        scales.append(np.where(sd > 0, sd, 1.0))
        flags.append(not bool(known.all()))
    shell = Stack(tuple(sources), cols, tuple(flags), tuple(means), tuple(scales), np.zeros(0))
    x = shell.design(raw)
    penalty = np.full(x.shape[1], RIDGE)
    penalty[0] = 0.0
    beta, _ = mm.irls(x, y, np.ones(len(y)), np.diag(penalty))
    return Stack(shell.sources, cols, shell.flagged, shell.mean, shell.scale, beta)


def folds(start: IntArray) -> list[int]:
    """The first row of each scored block: ``FOLDS + 1`` blocks of equal count by time."""
    n = len(start)
    return [n * j // (FOLDS + 1) for j in range(1, FOLDS + 1)]


def cv_brier(
    raw: mm.Matrix,
    y: FloatArray,
    start: IntArray,
    known: IntArray,
    columns: Sequence[IntArray],
    sources: Sequence[int],
) -> float:
    """The pooled Brier of forward-chained, purged folds (module docstring); NaN with no fold
    that can be fitted (a class missing from its training rows)."""
    cuts = [*folds(start), len(start)]
    squares: list[FloatArray] = []
    for lo, hi in itertools.pairwise(cuts):
        if hi <= lo:
            continue
        train = known < start[lo]
        yt = y[train]
        if not (0 < yt.sum() < len(yt)):
            continue
        model = fit_stack(raw[train], yt, columns, sources)
        squares.append((model.predict(raw[lo:hi]) - y[lo:hi]) ** 2)
    return float(np.concatenate(squares).mean()) if squares else math.nan


def eliminate(
    raw: mm.Matrix,
    y: FloatArray,
    start: IntArray,
    known: IntArray,
    columns: Sequence[IntArray],
    sources: Sequence[int],
) -> tuple[int, ...]:
    """Backward elimination by ``cv_brier`` (module docstring): the sources kept."""
    kept = tuple(sources)
    best = cv_brier(raw, y, start, known, columns, kept)
    if math.isnan(best):
        return kept
    while kept:
        trials = [
            cv_brier(raw, y, start, known, columns, tuple(s for s in kept if s != k)) for k in kept
        ]
        i = int(np.argmin(trials))
        if not trials[i] <= best:
            break
        best = trials[i]
        kept = tuple(s for s in kept if s != kept[i])
    return kept
