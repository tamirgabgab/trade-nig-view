r"""The meta-label filter's two models (AG6, ADR 0097): numpy only.

Both are one **penalised logistic regression** with prior weights :math:`w_i` (the trades'
uniqueness), a design :math:`X` (an unpenalised intercept first) and a penalty
:math:`S_\lambda = \sum_j \lambda_j S_j` of blocks that do not overlap.

**The fit** (IRLS, Newton's method with step halving) maximises

.. math::
    \ell_p(b) = \sum_i w_i\big(y_i\eta_i - \ln(1 + e^{\eta_i})\big) - \tfrac12 b^\top S_\lambda b,
    \qquad \eta = Xb,

by :math:`b \leftarrow b + H^{-1}g`, with :math:`\mu = \sigma(\eta)`,
:math:`g = X^\top w(y - \mu) - S_\lambda b` and :math:`H = X^\top \mathrm{diag}(w\mu(1-\mu))X +
S_\lambda`: the posterior mode of :math:`b` under the Gaussian prior :math:`N(0, S_\lambda^-)` (flat
on the penalty's null space), and :math:`H^{-1}` the Laplace posterior's covariance.

**The penalties** come from the Laplace approximation of the restricted marginal likelihood

.. math::
    V(\lambda) = \ell(\hat b) - \tfrac12 \hat b^\top S_\lambda \hat b
    + \tfrac12 \sum_j \big(r_j \ln\lambda_j + \ln|S_j|_+\big) - \tfrac12 \ln|H|

(:math:`r_j` the rank of :math:`S_j`, :math:`|S_j|_+` the product of its positive eigenvalues), by
the Fellner-Schall update (Wood and Fasiolo, 2017) with the weights held at the mode,

.. math::
    \lambda_j \leftarrow \frac{r_j - \lambda_j\,\mathrm{tr}(H^{-1}S_j)}{\hat b^\top S_j \hat b},

from :math:`\lambda = 1`, each :math:`\lambda_j` in :math:`[10^{-6}, 10^{8}]`, until no
:math:`\ln\lambda_j` moves more than :math:`10^{-7}` or :math:`V` moves less than
:math:`10^{-10}(1 + |V|)` (a :math:`\lambda` that grows towards a straight curve moves it no more).
Its fixed point is where :math:`\partial V / \partial \lambda = 0` with the weights
:math:`w\mu(1-\mu)` held at the mode (PQL's): for a Gaussian response the maximum of :math:`V`,
for this logistic one within what the weights move. Read from the training rows only: no
out-of-sample trial is spent.
The effective degrees of freedom are :math:`\operatorname{tr}(H^{-1}X^\top W X)`.

**The prediction** is the Laplace posterior's (MacKay's moderated output): with
:math:`m = x^\top \hat b` and :math:`v = x^\top H^{-1} x`,
:math:`P = \sigma\big(m / \sqrt{1 + \pi v / 8}\big)`, pulled towards one half where the evidence
is thin.

**The features** enter as ranks: :math:`\rho(x) = (\#\{t < x\} + \tfrac12\#\{t = x\}) / n` among
the training window's :math:`n` known values :math:`t` (unknown: none). A model on ranks is
unchanged by any increasing map of a feature.

1. **Linear** (Bayesian logistic regression): each rank standardised over the training window,
   :math:`z = (\rho - \bar\rho) / s_\rho` (unknown: 0), one :math:`\lambda` on every slope
   (:math:`S = I`: an L2 prior).
2. **GAM** (P-splines, Eilers and Marx 1996): each feature a curve
   :math:`f_j(\rho) = \sum_k \beta_{jk} B_k(\rho)`, ten cubic B-splines on equal knots over
   :math:`[0, 1]`, the penalty :math:`\lambda_j \lVert D_2 \beta_j \rVert^2` (second differences),
   under :math:`\sum_i f_j(\rho_{ij}) = 0` over the window's known values (``basis`` :math:`BZ`).
   A large :math:`\lambda_j` leaves a line: the linear model is its limit.

In both, a feature unknown on some training rows has a 0/1 "unknown" column, penalised as one
block of its own (an identity) in the GAM and with the slopes in the linear model.

**The rule** (``choose``, answer 91), read at each refit from its training rows only: fewer than
``Minimums.events`` trades of the smaller class, **no filter**; a feature known on fewer than
``MIN_KNOWN`` of the trades is left out; the events per parameter :math:`\text{EPV} =
\min(\text{wins}, \text{losses}) / \text{edf}_{GAM}` pick the GAM from ``epv_gam`` (from
``epv_up`` after the linear model, down to the linear one under ``epv_down`` after the GAM).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt

from app.models.bars import FloatArray

Matrix = npt.NDArray[np.float64]
Choice = Literal["none", "linear", "gam"]
Kind = Literal["linear", "gam"]

MIN_KNOWN = 0.3


@dataclass(frozen=True, slots=True)
class Minimums:
    """The rule's thresholds (Settings > Agents, DEF7): ``events`` trades of the smaller class
    before a filter; the GAM from ``epv_gam`` EPV, from ``epv_up`` after the linear model, down
    under ``epv_down`` after the GAM."""

    events: int = 50
    epv_gam: float = 10.0
    epv_up: float = 12.0
    epv_down: float = 8.0


DEFAULT_MINIMUMS = Minimums()

BASIS = 10  # cubic B-splines a feature
DEGREE = 3
LAMBDA_MIN, LAMBDA_MAX = 1e-6, 1e8
LAMBDA_START = 1.0
MAX_IRLS = 200
TOL_IRLS = 1e-12
MAX_REML = 200
TOL_REML = 1e-7
TOL_EVIDENCE = 1e-10
HALVINGS = 30
ETA_MAX = 35.0  # sigma(35) = 1 - 6e-16: further only rounds


def expit(eta: FloatArray) -> FloatArray:
    return 1.0 / (1.0 + np.exp(-np.clip(eta, -ETA_MAX, ETA_MAX)))


def loglik(x: Matrix, y: FloatArray, w: FloatArray, b: FloatArray) -> float:
    eta = x @ b
    return float(np.sum(w * (y * eta - np.logaddexp(0.0, eta))))


# --- The fit ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Fit:
    beta: FloatArray
    cov: Matrix  # H^{-1}: the Laplace posterior's covariance
    lambdas: FloatArray  # one a block
    edf: float
    evidence: float  # V at ``lambdas``


def irls(
    x: Matrix, y: FloatArray, w: FloatArray, s: Matrix, start: FloatArray | None = None
) -> tuple[FloatArray, Matrix]:
    """The posterior mode :math:`\\hat b` and :math:`H` at it (module docstring)."""
    b = np.zeros(x.shape[1]) if start is None else start.copy()
    if start is None:
        mean = float(np.sum(w * y) / np.sum(w))
        b[0] = math.log(mean / (1 - mean)) if 0 < mean < 1 else 0.0

    def objective(beta: FloatArray) -> float:
        return loglik(x, y, w, beta) - 0.5 * float(beta @ s @ beta)

    value = objective(b)
    for _ in range(MAX_IRLS):
        mu = expit(x @ b)
        g = x.T @ (w * (y - mu)) - s @ b
        h = (x.T * (w * mu * (1 - mu))) @ x + s
        step = np.linalg.solve(h, g)
        for _ in range(HALVINGS):
            new = b + step
            got = objective(new)
            if got >= value - 1e-12 * abs(value):
                break
            step = step / 2
        else:
            break  # no step up: at the mode as far as floats go
        b, value = new, got
        if np.max(np.abs(step)) <= TOL_IRLS * (1 + np.max(np.abs(b))):
            break
    mu = expit(x @ b)
    return b, (x.T * (w * mu * (1 - mu))) @ x + s


def _logdet(m: Matrix) -> float:
    sign, value = np.linalg.slogdet(m)
    return float(value) if sign > 0 else -math.inf


@dataclass(frozen=True, slots=True)
class Penalty:
    """A block :math:`S_j` on columns ``lo:hi``, its rank and :math:`\\ln|S_j|_+`."""

    lo: int
    hi: int
    s: Matrix
    rank: int
    logdet: float


def penalty(lo: int, s: Matrix) -> Penalty:
    values = np.linalg.eigvalsh(s)
    positive = values[values > 1e-9 * max(float(values.max()), 1e-300)]
    return Penalty(lo, lo + len(s), s, len(positive), float(np.sum(np.log(positive))))


def total(blocks: Sequence[Penalty], lambdas: FloatArray, p: int) -> Matrix:
    out = np.zeros((p, p))
    for k, blk in zip(lambdas, blocks, strict=True):
        out[blk.lo : blk.hi, blk.lo : blk.hi] += k * blk.s
    return out


def evidence(
    x: Matrix,
    y: FloatArray,
    w: FloatArray,
    b: FloatArray,
    h: Matrix,
    blocks: Sequence[Penalty],
    lambdas: FloatArray,
) -> float:
    """V(lambda) at the mode ``b`` with ``h`` (module docstring)."""
    s = total(blocks, lambdas, x.shape[1])
    prior = sum(blk.rank * math.log(k) + blk.logdet for k, blk in zip(lambdas, blocks, strict=True))
    return loglik(x, y, w, b) - 0.5 * float(b @ s @ b) + 0.5 * prior - 0.5 * _logdet(h)


def fellner_schall(
    b: FloatArray, cov: Matrix, blocks: Sequence[Penalty], lambdas: FloatArray
) -> FloatArray:
    """One update of every lambda (module docstring), clipped to its range."""
    out = np.empty(len(blocks))
    for j, (k, blk) in enumerate(zip(lambdas, blocks, strict=True)):
        bj = b[blk.lo : blk.hi]
        quad = float(bj @ blk.s @ bj)
        trace = float(np.sum(cov[blk.lo : blk.hi, blk.lo : blk.hi] * blk.s))
        out[j] = (blk.rank - k * trace) / quad if quad > 0 else LAMBDA_MAX
    return np.clip(out, LAMBDA_MIN, LAMBDA_MAX)


def fit(x: Matrix, y: FloatArray, w: FloatArray, blocks: Sequence[Penalty]) -> Fit:
    """The mode at the Fellner-Schall fixed point of the penalties (module docstring)."""
    p = x.shape[1]
    lambdas = np.full(len(blocks), LAMBDA_START)
    b, h = irls(x, y, w, total(blocks, lambdas, p))
    value = evidence(x, y, w, b, h, blocks, lambdas)
    for _ in range(MAX_REML if blocks else 0):
        new = fellner_schall(b, np.linalg.inv(h), blocks, lambdas)
        step = float(np.max(np.abs(np.log(new) - np.log(lambdas))))
        lambdas = new
        b, h = irls(x, y, w, total(blocks, lambdas, p), b)
        got = evidence(x, y, w, b, h, blocks, lambdas)
        # A lambda growing towards a line moves V no more: stop where V stops moving.
        flat = abs(got - value) <= TOL_EVIDENCE * (1 + abs(got))
        value = got
        if step <= TOL_REML or flat:
            break
    cov = np.linalg.inv(h)
    s = total(blocks, lambdas, p)
    return Fit(b, cov, lambdas, float(p - np.sum(cov * s)), value)


def predict(x: Matrix, f: Fit) -> FloatArray:
    """The moderated probability of each row (module docstring)."""
    m = x @ f.beta
    v = np.maximum(np.einsum("ij,jk,ik->i", x, f.cov, x), 0.0)
    return expit(m / np.sqrt(1 + math.pi * v / 8))


# --- The features as columns -------------------------------------------------------------------


def ranks(reference: FloatArray, x: FloatArray) -> FloatArray:
    """:math:`\\rho(x)` among the sorted known ``reference`` values (NaN where x is unknown)."""
    lo = np.searchsorted(reference, x, side="left")
    hi = np.searchsorted(reference, x, side="right")
    with np.errstate(invalid="ignore"):
        return np.where(np.isfinite(x), (lo + 0.5 * (hi - lo)) / len(reference), np.nan)


def bspline(r: FloatArray) -> Matrix:
    """n x BASIS cubic B-splines on equal knots over [0, 1] (Cox-de Boor; a row of an unknown
    rank is 0)."""
    h = 1.0 / (BASIS - DEGREE)
    knots = (np.arange(BASIS + DEGREE + 1) - DEGREE) * h
    x = np.where(np.isfinite(r), r, -1.0)[:, None]
    b = ((knots[:-1] <= x) & (x < knots[1:])).astype(np.float64)
    for k in range(1, DEGREE + 1):
        left = (x - knots[: -k - 1]) / (k * h) * b[:, :-1]
        right = (knots[k + 1 :] - x) / (k * h) * b[:, 1:]
        b = left + right
    return b


def second_differences(k: int) -> Matrix:
    d = np.diff(np.eye(k), n=2, axis=0)
    return d.T @ d


def null_basis(c: FloatArray) -> Matrix:
    """K x (K-1) columns spanning the vectors orthogonal to ``c`` (QR, as mgcv's constraint)."""
    q, _ = np.linalg.qr(c.reshape(-1, 1), mode="complete")
    return q[:, 1:]


@dataclass(frozen=True, slots=True)
class Design:
    """How a refit turns raw features (n x F, NaN unknown) into its columns."""

    kind: Kind
    kept: tuple[int, ...]  # the features used, columns of the raw matrix
    reference: tuple[FloatArray, ...]  # each one's sorted known training values
    flagged: tuple[bool, ...]  # each one with an "unknown" column
    center: FloatArray  # linear: each rank's mean and deviation over the window
    scale: FloatArray
    bases: tuple[Matrix, ...]  # GAM: each curve's constraint basis Z (K x K-1)

    def columns(self, raw: Matrix) -> Matrix:
        n = len(raw)
        cols: list[Matrix] = [np.ones((n, 1))]
        flags: list[FloatArray] = []
        for i, f in enumerate(self.kept):
            r = ranks(self.reference[i], raw[:, f])
            unknown = ~np.isfinite(r)
            if self.kind == "linear":
                cols.append(np.where(unknown, 0.0, (r - self.center[i]) / self.scale[i])[:, None])
            else:
                cols.append(bspline(r) @ self.bases[i])
            if self.flagged[i]:
                flags.append(unknown.astype(np.float64))
        if flags:
            cols.append(np.column_stack(flags))
        return np.hstack(cols)

    def penalties(self) -> list[Penalty]:
        """The linear model's one block over every slope; the GAM's one a curve, then the
        flags'."""
        flags = sum(self.flagged)
        if self.kind == "linear":
            k = len(self.kept) + flags
            return [penalty(1, np.eye(k))] if k else []
        out: list[Penalty] = []
        at, d = 1, second_differences(BASIS)
        for z in self.bases:
            out.append(penalty(at, z.T @ d @ z))
            at += z.shape[1]
        if flags:
            out.append(penalty(at, np.eye(flags)))
        return out


def design(kind: Kind, raw: Matrix, kept: Sequence[int]) -> Design:
    """``kind``'s design from the training rows ``raw``."""
    reference: list[FloatArray] = []
    flagged: list[bool] = []
    center: list[float] = []
    scale: list[float] = []
    bases: list[Matrix] = []
    for f in kept:
        known = raw[:, f][np.isfinite(raw[:, f])]
        ref = np.sort(known)
        reference.append(ref)
        flagged.append(len(known) < len(raw))
        r = ranks(ref, known)
        center.append(float(r.mean()))
        scale.append(float(r.std()) or 1.0)
        if kind == "gam":
            bases.append(null_basis(bspline(r).sum(axis=0)))
    return Design(
        kind,
        tuple(kept),
        tuple(reference),
        tuple(flagged),
        np.asarray(center),
        np.asarray(scale),
        tuple(bases),
    )


@dataclass(frozen=True, slots=True)
class Model:
    design: Design
    fit: Fit

    def predict(self, raw: Matrix) -> FloatArray:
        return predict(self.design.columns(raw), self.fit)


def effect(model: Model, i: int, values: FloatArray) -> tuple[FloatArray, FloatArray]:
    r"""The ``i``-th kept feature's term in the log-odds at its raw ``values``, and its posterior
    deviation: :math:`f_j(\rho(x))` (the GAM's curve; the linear model's slope times the
    standardised rank) and :math:`\sqrt{c^\top H^{-1} c}` for the term's columns :math:`c`."""
    d, f = model.design, model.fit
    r = ranks(d.reference[i], values)
    if d.kind == "linear":
        at, c = 1 + i, ((r - d.center[i]) / d.scale[i])[:, None]
    else:
        at, c = 1 + i * (BASIS - 1), bspline(r) @ d.bases[i]
    cols = slice(at, at + c.shape[1])
    sd = np.sqrt(np.maximum(np.einsum("ij,jk,ik->i", c, f.cov[cols, cols], c), 0.0))
    return c @ f.beta[cols], sd


def train(kind: Kind, raw: Matrix, y: FloatArray, w: FloatArray, kept: Sequence[int]) -> Model:
    d = design(kind, raw, kept)
    return Model(d, fit(d.columns(raw), y, w, d.penalties()))


# --- The rule ----------------------------------------------------------------------------------


def choose(epv: float, previous: Choice | None, m: Minimums = DEFAULT_MINIMUMS) -> Kind:
    """The GAM from ``m.epv_gam``; after the linear model from ``m.epv_up``, after the GAM down
    to the linear one under ``m.epv_down`` (answer 91's hysteresis)."""
    if previous == "gam":
        return "gam" if epv >= m.epv_down else "linear"
    if previous == "linear":
        return "gam" if epv >= m.epv_up else "linear"
    return "gam" if epv >= m.epv_gam else "linear"


@dataclass(frozen=True, slots=True)
class Refit:
    """A refit's decision, from its training rows only."""

    choice: Choice
    why: str | None  # no filter: why
    n: int
    wins: int
    losses: int
    kept: tuple[int, ...]
    left_out: tuple[int, ...]  # known on fewer than MIN_KNOWN of the trades, or constant
    epv: float | None
    edf: float | None  # the GAM's
    model: Model | None  # the chosen one, fitted
    win: float  # the mean net return of the winners (weighted as the fit), and of the losers
    loss: float

    def take(self, p: FloatArray) -> npt.NDArray[np.bool_]:
        """A trade is taken when its expected net return is above 0: p W - (1 - p) L > 0."""
        return p * self.win - (1 - p) * self.loss > 0


def refit(
    raw: Matrix,
    y: FloatArray,
    w: FloatArray,
    ret: FloatArray,
    previous: Choice | None,
    m: Minimums = DEFAULT_MINIMUMS,
) -> Refit:
    """The rule on the training rows (module docstring); ``previous``: the last refit's choice."""
    n = len(y)
    wins = int(np.count_nonzero(y == 1))
    losses = n - wins
    win = float(w[y == 1] @ ret[y == 1] / w[y == 1].sum()) if wins else 0.0
    loss = -float(w[y == 0] @ ret[y == 0] / w[y == 0].sum()) if losses else 0.0
    known = np.isfinite(raw).mean(axis=0) if n else np.zeros(raw.shape[1])
    kept = tuple(
        f
        for f in range(raw.shape[1])
        if known[f] >= MIN_KNOWN and np.ptp(raw[:, f][np.isfinite(raw[:, f])]) > 0
    )
    left = tuple(f for f in range(raw.shape[1]) if f not in kept)

    def none(why: str) -> Refit:
        return Refit("none", why, n, wins, losses, kept, left, None, None, None, win, loss)

    if min(wins, losses) < m.events:
        return none(f"Not enough yet ({min(wins, losses)} of {m.events} events)")
    if not kept:
        return none("No feature is known on enough of the trades")
    gam = train("gam", raw, y, w, kept)
    epv = min(wins, losses) / gam.fit.edf
    kind = choose(epv, previous, m)
    model = gam if kind == "gam" else train("linear", raw, y, w, kept)
    return Refit(kind, None, n, wins, losses, kept, left, epv, gam.fit.edf, model, win, loss)
