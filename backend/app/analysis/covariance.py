r"""Covariance of several symbols' returns: sample, Ledoit-Wolf, EWMA and a Yang-Zhang hybrid (QB2a,
ADR 0143).

Pure functions of arrays. **The returns** are simple close-to-close returns on adjusted closes,
:math:`R_{t,i} = P_{t,i} / P_{t-1,i} - 1`: a portfolio's return is then exactly :math:`w^\top R_t`.
The symbols are put on the days every one of them has (``grid``): a day one symbol lacks is
dropped for all, never filled, and the next return spans both days. A group across markets
(Tel Aviv against New York: different trading days, so a daily correlation is biased low) is on
weekly returns instead, each symbol's last close of each Monday-to-Sunday week. One grid for the
whole group keeps every estimate positive semi-definite (a matrix built pair by pair, each pair on
its own days, need not be).

With the window's :math:`T` returns :math:`R` (:math:`T \times N`), :math:`\bar R` their means
and :math:`X = R - \bar R`:

* **sample**: :math:`S = X^\top X / T` (population, as everywhere in ChartLab);
* **Ledoit-Wolf** (2004, "Honey, I shrunk the sample covariance matrix"), towards the constant
  correlation :math:`F`: :math:`f_{ii} = s_{ii}`, :math:`f_{ij} = \bar r \sqrt{s_{ii} s_{jj}}`
  with :math:`\bar r` the mean of the sample correlations :math:`r_{ij}`, :math:`i \ne j`;
  :math:`\hat\Sigma = \delta F + (1 - \delta) S` with
  :math:`\delta = \max(0, \min(1, \kappa / T))`, :math:`\kappa = (\pi - \rho) / \gamma` and

  .. math::

      \pi_{ij} = \tfrac1T \textstyle\sum_t (x_{ti} x_{tj} - s_{ij})^2, \quad
      \vartheta_{ii,ij} = \tfrac1T \textstyle\sum_t (x_{ti}^2 - s_{ii})(x_{ti} x_{tj} - s_{ij}),

      \pi = \textstyle\sum_{ij} \pi_{ij}, \quad
      \rho = \textstyle\sum_i \pi_{ii}
          + \bar r \sum_{i \ne j} \sqrt{\tfrac{s_{jj}}{s_{ii}}}\,\vartheta_{ii,ij}, \quad
      \gamma = \textstyle\sum_{ij} (f_{ij} - s_{ij})^2

  (two symbols: :math:`F = S`, :math:`\gamma = 0`, and :math:`\delta = 0`). As the authors' own
  code has it (``covCor.m``, 2014): the returns demeaned, every moment divided by :math:`T`;
* **EWMA** (RiskMetrics 1996): :math:`\hat\Sigma = \sum_t a_t R_t R_t^\top` with
  :math:`a_t \propto \lambda^{T-t}` summing to 1 over the window (zero mean, as RiskMetrics);
* **hybrid** :math:`\hat\Sigma = D C D`: :math:`D = \operatorname{diag}(\sigma_i)` from each
  symbol's Yang-Zhang volatility (``app.indicators.hv``: the range is 5 to 14 times as efficient
  as close-to-close for a variance; no range estimator exists for a pair), :math:`C` the
  correlation of the Ledoit-Wolf matrix.

**The condition number** :math:`\kappa(\hat\Sigma) = \lambda_{max} / \lambda_{min}` says how much
:math:`\hat\Sigma^{-1}` amplifies an error in the inputs (Michaud's "error maximiser"); above
``ILL_CONDITIONED`` the optimal weights are not to be trusted.

Every value at day :math:`t` uses the closes up to :math:`t` only.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.models.bars import FloatArray, IntArray

Estimator = Literal["sample", "ledoit_wolf", "ewma", "hybrid"]
ESTIMATORS: tuple[Estimator, ...] = ("sample", "ledoit_wolf", "ewma", "hybrid")
#: Daily returns in the window: a year.
WINDOW = 252
#: RiskMetrics' daily decay.
EWMA_LAMBDA = 0.94
#: Above this the inverse amplifies the inputs' errors too much to trust the optimal weights.
ILL_CONDITIONED = 1e4
#: Ledoit-Wolf's gamma under this share of the sample's squared norm is rounding: F is S.
NO_GAP = 1e-24
#: Periods a year of each grid.
PERIODS_A_YEAR = {"daily": 252, "weekly": 52}
#: Trading days a week, for a window in days on the weekly grid.
DAYS_A_WEEK = 5

Grid = Literal["daily", "weekly"]


def week_of(days: IntArray) -> IntArray:
    """The Monday-to-Sunday week of each epoch day (day 0, 1970-01-01, was a Thursday)."""
    return (days + 3) // 7


def last_per(keys: IntArray) -> IntArray:
    """Indices of the last element of each run of equal ``keys`` (ascending)."""
    if len(keys) == 0:
        return np.zeros(0, dtype=np.int64)
    return np.flatnonzero(np.r_[keys[1:] != keys[:-1], True]).astype(np.int64)


def grid(
    days: Sequence[IntArray], closes: Sequence[FloatArray], kind: Grid
) -> tuple[IntArray, FloatArray]:
    """(the periods every symbol has, ascending; their closes, a column a symbol). ``days``: each
    symbol's epoch days, ascending. Weekly: each symbol's last close of each week."""
    keys: list[IntArray] = []
    values: list[FloatArray] = []
    for d, c in zip(days, closes, strict=True):
        last = last_per(week_of(d)) if kind == "weekly" else np.arange(len(d))
        keys.append((week_of(d) if kind == "weekly" else d)[last])
        values.append(c[last])
    shared = keys[0]
    for k in keys[1:]:
        shared = np.intersect1d(shared, k, assume_unique=True)
    prices = np.column_stack(
        [v[np.searchsorted(k, shared)] for k, v in zip(keys, values, strict=True)]
    )
    return shared.astype(np.int64), prices


def simple_returns(prices: FloatArray) -> FloatArray:
    """:math:`P_t / P_{t-1} - 1` along the first axis; NaN where either price is not positive."""
    out = np.full((max(len(prices) - 1, 0), *prices.shape[1:]), np.nan)
    if len(prices) > 1:
        now, before = prices[1:], prices[:-1]
        ok = (now > 0) & (before > 0)
        np.divide(now, before, out=out, where=ok)
        out -= 1
    return out


def sample(r: FloatArray) -> FloatArray:
    """:math:`X^\\top X / T`."""
    x = r - r.mean(axis=0)
    return x.T @ x / len(r)


def ledoit_wolf(r: FloatArray) -> tuple[FloatArray, float]:
    """(the shrunk matrix, its intensity :math:`\\delta`), towards the constant correlation."""
    t, n = r.shape
    x = r - r.mean(axis=0)
    s = x.T @ x / t
    var = np.diag(s).copy()
    sd = np.sqrt(var)
    if n < 2 or not (sd > 0).all():  # noqa: PLR2004 - a correlation needs two
        return s, 0.0
    corr = s / np.outer(sd, sd)
    rbar = (corr.sum() - n) / (n * (n - 1))
    f = rbar * np.outer(sd, sd)
    np.fill_diagonal(f, var)
    y2 = x * x
    pi_mat = y2.T @ y2 / t - s * s
    theta = (x**3).T @ x / t - var[:, None] * s  # theta[i, j] = vartheta_{ii,ij}
    ratio = np.outer(1 / sd, sd)  # ratio[i, j] = sqrt(s_jj / s_ii)
    np.fill_diagonal(theta, 0.0)
    rho = float(np.trace(pi_mat) + rbar * (ratio * theta).sum())
    gamma = float(((f - s) ** 2).sum())
    if not gamma > NO_GAP * float((s * s).sum()):  # F = S but for rounding (two symbols)
        return s, 0.0
    delta = max(0.0, min(1.0, (float(pi_mat.sum()) - rho) / gamma / t))
    return delta * f + (1 - delta) * s, delta


def ewma(r: FloatArray, lam: float = EWMA_LAMBDA) -> FloatArray:
    """:math:`\\sum_t a_t R_t R_t^\\top`, :math:`a_t \\propto \\lambda^{T-t}` summing to 1."""
    a = lam ** np.arange(len(r) - 1, -1, -1, dtype=np.float64)
    a /= a.sum()
    return (r * a[:, None]).T @ r


def correlation_of(cov: FloatArray) -> FloatArray:
    """The correlations; 0 with a series that did not move."""
    sd = np.sqrt(np.diag(cov))
    out = np.zeros_like(cov)
    np.divide(cov, np.outer(sd, sd), out=out, where=np.outer(sd > 0, sd > 0))
    return out


def condition(cov: FloatArray) -> float:
    """:math:`\\lambda_{max} / \\lambda_{min}` (inf when not positive definite)."""
    eig = np.linalg.eigvalsh(cov)
    return float(eig[-1] / eig[0]) if eig[0] > 0 else math.inf


@dataclass(frozen=True, slots=True)
class Estimate:
    cov: FloatArray
    shrinkage: float | None  # Ledoit-Wolf's delta (the hybrid's correlation's too)
    condition: float

    @property
    def ill_conditioned(self) -> bool:
        return not self.condition < ILL_CONDITIONED


def estimate(
    r: FloatArray,
    estimator: Estimator,
    lam: float = EWMA_LAMBDA,
    sigma: FloatArray | None = None,
) -> Estimate:
    """``r``'s covariance by ``estimator``. The hybrid reads ``sigma``, each symbol's volatility a
    period, as :math:`D` (where it is missing, the window's close-to-close one)."""
    shrinkage = None
    match estimator:
        case "sample":
            cov = sample(r)
        case "ledoit_wolf":
            cov, shrinkage = ledoit_wolf(r)
        case "ewma":
            cov = ewma(r, lam)
        case "hybrid":
            cov, shrinkage = ledoit_wolf(r)
            sd = np.sqrt(np.diag(cov))
            if sigma is not None:  # a volatility not known stands in by the window's own
                sd = np.where(np.isfinite(sigma) & (sigma > 0), sigma, sd)
            cov = correlation_of(cov) * np.outer(sd, sd)
    return Estimate(cov, shrinkage, condition(cov))
