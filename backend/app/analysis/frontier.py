r"""The closed-form optimal weights and the efficient frontier (QB2a, ADR 0143; the derivations:
``docs/QB2_RESEARCH.md`` §1).

:math:`N` assets with mean returns :math:`\mu` and covariance :math:`\Sigma` (a period each),
weights :math:`w` with :math:`\mathbf 1^\top w = 1` (shorts allowed: no constraint but the budget;
QB2b adds them). With :math:`x_1 = \Sigma^{-1}\mathbf 1` and :math:`x_\mu = \Sigma^{-1}\mu`, both
from one ``np.linalg.solve`` (never an explicit inverse),

.. math::

    A = \mathbf 1^\top x_1, \quad B = \mathbf 1^\top x_\mu, \quad C = \mu^\top x_\mu, \quad
    D = AC - B^2

* **minimum variance**: :math:`w_{mv} = x_1 / A`, :math:`\sigma^2_{mv} = 1/A`;
* **mean-variance** with the risk aversion :math:`\lambda`, :math:`\max_w w^\top\mu -
  \tfrac\lambda2 w^\top\Sigma w`: :math:`w^* = w_{mv} + \tfrac1\lambda(x_\mu - \tfrac BA x_1)`
  (two-fund separation; :math:`\lambda\to\infty` leaves :math:`w_{mv}`; :math:`\lambda` has no
  unit: :math:`\Sigma^{-1}\mu` is the same a day or a year);
* **the frontier**: the least variance for a mean :math:`m`,
  :math:`\sigma^2(m) = (Am^2 - 2Bm + C)/D`, its efficient branch :math:`m \ge B/A`;
* **tangency** (the highest Sharpe ratio, no risk-free rate: ChartLab's cash earns nothing):
  :math:`w_{tan} = x_\mu / B`, defined when :math:`B > 0` (the minimum-variance portfolio's mean
  is above zero; otherwise the line from the origin touches the inefficient branch), with
  :math:`S^2_{max} = C` a period.

**The mean.** :math:`\mu` can hardly be estimated (a year's mean has a standard error of
:math:`\sigma/\sqrt{\text{years}}`), and :math:`\Sigma^{-1}` bets most on the largest errors. So
the mean is either the sample's or the **Bayes-Stein** one (Jorion 1986): shrunk towards the
minimum-variance portfolio's mean :math:`\mu_0 = \mathbf 1^\top S^{-1}\hat\mu /
\mathbf 1^\top S^{-1}\mathbf 1`,

.. math::

    \hat\mu_{BS} = (1 - \phi)\hat\mu + \phi\mu_0\mathbf 1, \qquad
    \phi = \frac{N + 2}{(N + 2) + T q}, \qquad
    q = (\hat\mu - \mu_0\mathbf 1)^\top S^{-1}(\hat\mu - \mu_0\mathbf 1)

with Jorion's :math:`S = X^\top X / (T - N - 2)` of the demeaned returns (defined for
:math:`T > N + 2`). Checked against three reproductions (DeMiguel, Garlappi and Uppal's
replication code, a textbook, an R package); the paper itself was not reachable.

**The in-sample Sharpe ratio is biased up** (Kan and Zhou 2007): with the sample mean and the
sample covariance (divided by :math:`T`) of :math:`T` normal returns,
:math:`E[\hat\theta^2] = (T\theta^2 + N)/(T - N - 2)` a period, so the bias is about
:math:`N/T`, and :math:`\hat\theta^2_u = ((T - N - 2)\hat\theta^2 - N)/T` is unbiased
(``unbiased``; checked against two reproductions and a simulation, the paper itself not
reachable). With a shrunk mean or covariance the formula is only a guide.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray

#: Points on the frontier's curve.
POINTS = 60


@dataclass(frozen=True, slots=True)
class Scalars:
    x1: FloatArray  # Sigma^-1 1
    xmu: FloatArray  # Sigma^-1 mu
    a: float
    b: float
    c: float

    @property
    def d(self) -> float:
        return self.a * self.c - self.b * self.b


def scalars(cov: FloatArray, mu: FloatArray) -> Scalars:
    """:math:`A, B, C` and the two solves (module docstring)."""
    x = np.linalg.solve(cov, np.column_stack([np.ones(len(mu)), mu]))
    x1, xmu = x[:, 0], x[:, 1]
    return Scalars(x1, xmu, float(x1.sum()), float(xmu.sum()), float(mu @ xmu))


def min_variance(s: Scalars) -> FloatArray:
    return s.x1 / s.a


def optimum(s: Scalars, risk_aversion: float) -> FloatArray:
    """:math:`w_{mv} + (x_\\mu - (B/A) x_1)/\\lambda`."""
    return s.x1 / s.a + (s.xmu - s.b / s.a * s.x1) / risk_aversion


def tangency(s: Scalars) -> FloatArray | None:
    """:math:`x_\\mu / B`; None when :math:`B \\le 0` (no tangency from the origin)."""
    return s.xmu / s.b if s.b > 0 else None


def frontier(s: Scalars, top: float, points: int = POINTS) -> tuple[FloatArray, FloatArray]:
    """(means, standard deviations) of the efficient branch from the minimum variance's mean
    :math:`B/A` to ``top`` (both a period)."""
    m = np.linspace(s.b / s.a, max(top, s.b / s.a), points)
    var = (s.a * m * m - 2 * s.b * m + s.c) / s.d if s.d > 0 else np.full(points, 1 / s.a)
    return m, np.sqrt(np.maximum(var, 0.0))


def bayes_stein(r: FloatArray) -> tuple[FloatArray, float]:
    """(Jorion's shrunk mean, the shrinkage :math:`\\phi`) of the returns ``r``
    (:math:`T \\times N`, :math:`T > N + 2`; module docstring)."""
    t, n = r.shape
    mu = r.mean(axis=0)
    xc = r - mu
    cov: FloatArray = xc.T @ xc / (t - n - 2)
    x: FloatArray = np.linalg.solve(cov, np.column_stack([np.ones(n), mu]))
    mu0 = float(x[:, 1].sum() / x[:, 0].sum())
    gap = mu - mu0
    q = float(gap @ np.linalg.solve(cov, gap))
    phi = min(1.0, (n + 2) / ((n + 2) + t * q))
    return (1 - phi) * mu + phi * mu0, phi


def unbiased(theta2: float, n: int, t: int) -> float:
    """Kan and Zhou's unbiased :math:`\\theta^2` from the in-sample one (NaN when
    :math:`T \\le N + 2`)."""
    return ((t - n - 2) * theta2 - n) / t if t > n + 2 else math.nan
