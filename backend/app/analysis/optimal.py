r"""Six portfolios of one group, in sample and walked forward against 1/N (QB2a, ADR 0143).

The portfolios: **1/N**; **minimum variance**; the **mean-variance optimum** with the risk
aversion :math:`\lambda`; **tangency**; **ERC**; **HRP** (``app.analysis.frontier``,
``app.backtest.portfolio``). In sample, on the window's covariance (``app.analysis.covariance``)
and mean (the sample's or Bayes-Stein's), the optimum always wins: minimum variance has the
least variance and tangency the highest Sharpe ratio there, by construction.

So each one is also **walked forward**: from the first full window, every ``HOLD`` periods (a
month) the weights are estimated on the window ending at that close and held, rebalanced to them
each period, until the next estimate; their returns over the following periods are the
out-of-sample record. Gross of costs and of the turnover (QB2b's ``etf_lab.walk`` pays both).
Tangency is held in cash where it is not defined (:math:`B \le 0`). Its Sharpe ratio against
1/N's says whether the method beat 1/N out of sample (DeMiguel, Garlappi and Uppal 2009: often
not).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.analysis import covariance, frontier
from app.analysis.covariance import Estimator
from app.backtest.portfolio import erc_weights, hrp_weights
from app.models.bars import FloatArray

Name = Literal["equal", "min_variance", "optimum", "tangency", "erc", "hrp"]
NAMES: tuple[Name, ...] = ("equal", "min_variance", "optimum", "tangency", "erc", "hrp")
Mean = Literal["bayes_stein", "sample"]
#: Periods each walk-forward estimate is held: a month.
HOLD = {"daily": 21, "weekly": 4}


@dataclass(frozen=True, slots=True)
class Inputs:
    """What every estimate reads; ``sigma``: each symbol's Yang-Zhang volatility a period at
    each return (the hybrid's :math:`D`), the same shape as the returns."""

    names: Sequence[str]
    estimator: Estimator
    lam: float  # EWMA's
    risk_aversion: float
    mean: Mean
    sigma: FloatArray


@dataclass(frozen=True, slots=True)
class Fitted:
    cov: covariance.Estimate
    mu: FloatArray  # the mean the optimum and tangency read
    shrinkage: float | None  # Bayes-Stein's phi
    weights: dict[Name, FloatArray | None]
    scalars: frontier.Scalars


def estimate(
    r: FloatArray, at: int, x: Inputs
) -> tuple[covariance.Estimate, FloatArray, float | None]:
    """(the covariance, the mean, Bayes-Stein's phi) of the returns ``r`` (:math:`T \\times N`),
    the last of them at row ``at`` of ``x.sigma``."""
    est = covariance.estimate(r, x.estimator, x.lam, x.sigma[at])
    if x.mean == "bayes_stein" and len(r) > r.shape[1] + 2:
        mu, phi = frontier.bayes_stein(r)
        return est, mu, phi
    return est, r.mean(axis=0), None


def fit(r: FloatArray, at: int, x: Inputs) -> Fitted:
    """The six portfolios on the returns ``r`` (:math:`T \\times N`), the last of them at row
    ``at`` of ``x.sigma``."""
    est, mu, phi = estimate(r, at, x)
    n = r.shape[1]
    s = frontier.scalars(est.cov, mu)
    weights: dict[Name, FloatArray | None] = {
        "equal": np.full(n, 1 / n),
        "min_variance": frontier.min_variance(s),
        "optimum": frontier.optimum(s, x.risk_aversion),
        "tangency": frontier.tangency(s),
        "erc": erc_weights(est.cov),
        "hrp": hrp_weights(est.cov, x.names),
    }
    return Fitted(est, mu, phi, weights, s)


@dataclass(frozen=True, slots=True)
class Record:
    """A portfolio's walked-forward returns, a year: mean, volatility, Sharpe ratio."""

    mean: float
    vol: float
    sharpe: float
    periods: int
    undefined: int  # estimates where it was not defined (held in cash)


def walk_forward(
    r: FloatArray, window: int, hold: int, per_year: int, x: Inputs
) -> dict[Name, Record] | None:
    """Each portfolio's out-of-sample record (module docstring); None without one full window
    and a period after it."""
    if len(r) <= window:
        return None
    out: dict[Name, list[FloatArray]] = {k: [] for k in NAMES}
    undefined = dict.fromkeys(NAMES, 0)
    for start in range(window, len(r), hold):
        fitted = fit(r[start - window : start], start - 1, x)
        ahead = r[start : start + hold]
        for k in NAMES:
            w = fitted.weights[k]
            if w is None:
                undefined[k] += 1
                out[k].append(np.zeros(len(ahead)))
            else:
                out[k].append(ahead @ w)
    records: dict[Name, Record] = {}
    for k in NAMES:
        p = np.concatenate(out[k])
        mean, sd = float(p.mean()) * per_year, float(p.std()) * math.sqrt(per_year)
        records[k] = Record(mean, sd, mean / sd if sd > 0 else math.nan, len(p), undefined[k])
    return records
