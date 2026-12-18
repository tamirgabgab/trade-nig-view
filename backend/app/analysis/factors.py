r"""Factor exposure (QB5, ADR 0149): a stock's, a strategy's or a paper account's daily returns
regressed on the market and the factor ETFs' tilts, with Newey-West t-statistics.

Pure functions of arrays: nothing here reads the cache or knows a symbol.

**The factors** (the user's choice, 2026-12-12): the market :math:`m = r_{SPY}` and each factor
ETF's return less SPY's, the tilt beyond the market: momentum :math:`r_{MTUM} - r_{SPY}`,
quality (QUAL), value (VLUE), low volatility (USMV) and size (IWM, the Russell 2000). These are
**long-only** ETFs: their excess over SPY measures a tilt, not the academic long-short factors
(Fama-French's), and it holds the ETFs' own costs and rebalancing. Returns are simple daily
returns :math:`P_t / P_{t-1} - 1` (they add across a portfolio); no risk-free rate is taken off,
so :math:`\alpha` holds the cash rate.

**The regression** on the :math:`T` days every series has, :math:`X = [1, f_1, \ldots, f_K]`:

.. math:: y = X b + e, \qquad \hat b = (X^\top X)^{-1} X^\top y, \qquad
   R^2 = 1 - \frac{\sum e^2}{\sum (y - \bar y)^2}

**HAC standard errors** (Newey and West, 1987), robust to heteroskedasticity and to
autocorrelation up to :math:`L` days, with the Bartlett weights and the lag of Newey and West
(1994):

.. math::

    S = \sum_t e_t^2 x_t x_t^\top + \sum_{l=1}^{L} w_l \sum_{t=l+1}^{T} e_t e_{t-l}
        \left(x_t x_{t-l}^\top + x_{t-l} x_t^\top\right), \quad
    w_l = 1 - \frac{l}{L+1}, \quad L = \left\lfloor 4 (T/100)^{2/9} \right\rfloor

.. math:: V = (X^\top X)^{-1} S (X^\top X)^{-1}, \qquad t_k = \hat b_k / \sqrt{V_{kk}}

with no small-sample scaling (statsmodels' default multiplies :math:`V` by :math:`T/(T-K-1)`).

**Where the return comes from.** With an intercept the mean return splits exactly,
:math:`\bar y = \hat\alpha + \sum_k \hat\beta_k \bar f_k`; each part a year is
:math:`a\,\hat\beta_k \bar f_k` (``contributions``), :math:`a` the periods a year (252 for
daily returns; a weekly backtest's returns are weekly). The sentence (``sentence``), in this order:

1. under ``min_days`` days (``MIN_DAYS``): too few to say;
2. a mean return at or below 0: it made no money on average, nothing to explain;
3. the largest positive part whose :math:`|t| \ge 2` (the market and the tilts) at least half of
   the mean: "mostly" that factor;
4. :math:`\hat\alpha > 0` with :math:`|t| \ge 2`: it earns beyond the market and the tilts;
5. any tilt or the market with :math:`|t| \ge 2`: it leans to them, but they explain less than
   half;
6. otherwise: no factor is significant, the regression cannot tell.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from app.display import fmt
from app.models.bars import FloatArray

Factor = Literal["market", "momentum", "quality", "value", "low_volatility", "size"]
#: Each factor's ETF; every one but the market is taken less SPY's return.
ETFS: dict[Factor, str] = {
    "market": "SPY",
    "momentum": "MTUM",
    "quality": "QUAL",
    "value": "VLUE",
    "low_volatility": "USMV",
    "size": "IWM",
}
NAMES: dict[Factor, str] = {
    "market": "the market",
    "momentum": "momentum",
    "quality": "quality",
    "value": "value",
    "low_volatility": "low volatility",
    "size": "size (small caps)",
}
#: Days below this, no regression (a quarter); Settings > Quant's ``factor_min_days`` (DEF13).
MIN_DAYS = 60
#: |t| from this, significant (about 5 % two-sided); Settings > Quant's ``factor_t``.
SIGNIFICANT = 2.0
BARS_A_YEAR = 252.0


@dataclass(frozen=True, slots=True)
class Fit:
    coef: FloatArray  # [alpha, beta_1 .. beta_K], a day
    t: FloatArray
    r2: float
    lags: int
    days: int
    mean: float  # of y, a day


def lags_for(t: int) -> int:
    """Newey and West's (1994) :math:`\\lfloor 4 (T/100)^{2/9} \\rfloor`."""
    return math.floor(4 * (t / 100) ** (2 / 9))


def hac(x: FloatArray, e: FloatArray, lags: int) -> FloatArray:
    """The Newey-West :math:`S` of the regressors ``x`` (with the intercept) and residuals."""
    xe = x * e[:, None]
    s = xe.T @ xe
    for lag in range(1, lags + 1):
        g = xe[lag:].T @ xe[:-lag]
        s += (1 - lag / (lags + 1)) * (g + g.T)
    return s


def regress(
    y: FloatArray, f: FloatArray, lags: int | None = None, min_days: int = MIN_DAYS
) -> Fit | None:
    """The module's regression of ``y`` on the columns of ``f`` (rows with any NaN dropped);
    None under ``min_days`` rows or with a regressor that has no spread."""
    ok = np.isfinite(y) & np.isfinite(f).all(axis=1)
    y, f = y[ok], f[ok]
    t = len(y)
    if t < min_days:
        return None
    x = np.column_stack([np.ones(t), f])
    xtx = x.T @ x
    if np.linalg.matrix_rank(xtx) < x.shape[1]:
        return None
    inv = np.linalg.inv(xtx)
    coef = inv @ (x.T @ y)
    e = y - x @ coef
    lags = lags_for(t) if lags is None else lags
    v = inv @ hac(x, e, lags) @ inv
    with np.errstate(divide="ignore", invalid="ignore"):
        tstat = coef / np.sqrt(np.diag(v))
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - float(e @ e) / sst if sst > 0 else math.nan
    return Fit(coef, tstat, r2, lags, t, float(y.mean()))


def contributions(
    fit: Fit, y: FloatArray, f: FloatArray, per_year: float = BARS_A_YEAR
) -> FloatArray:
    """Each part of the mean return a year: :math:`[\\alpha, \\beta_1 \\bar f_1, \\ldots]` times
    ``per_year``, on the regression's rows (``y`` and ``f`` as given to ``regress``)."""
    ok = np.isfinite(y) & np.isfinite(f).all(axis=1)
    return per_year * np.concatenate([[fit.coef[0]], fit.coef[1:] * f[ok].mean(axis=0)])


def sentence(
    fit: Fit | None,
    parts: FloatArray | None,
    factors: list[Factor],
    subject: str,
    per_year: float = BARS_A_YEAR,
    rows: int = 0,
    min_days: int = MIN_DAYS,
    significant: float = SIGNIFICANT,
) -> str:
    """The module's plain-words reading, in the order its docstring lists (``rows``: the returns
    the regression had, to tell too few of them from a regressor with no spread)."""
    if fit is None or parts is None:
        return (
            f"A factor did not move over these days: no regression of {subject}'s return."
            if rows >= min_days
            else f"Too few days to say where {subject}'s return comes from (at least {min_days})."
        )
    total = fit.mean * per_year
    if total <= 0:
        return (
            f"{subject.capitalize()} made no money on average over these days: nothing to explain."
        )
    sig = np.abs(fit.t) >= significant
    best: tuple[float, Factor] | None = None
    for k, name in enumerate(factors, start=1):
        if sig[k] and parts[k] > 0 and (best is None or parts[k] > best[0]):
            best = (float(parts[k]), name)
    if best is not None and best[0] >= total / 2:
        share = fmt(100 * best[0] / total, "percent")
        return f"{subject.capitalize()}'s return is mostly {NAMES[best[1]]}: {share} of it."
    if sig[0] and fit.coef[0] > 0:
        alpha = fmt(100 * float(parts[0]), "percent")
        return (
            f"{subject.capitalize()} earns beyond the market and the tilts: alpha {alpha} a year "
            f"(t {fmt(float(fit.t[0]), 'number')})."
        )
    leaning = [NAMES[n] for k, n in enumerate(factors, start=1) if sig[k]]
    if leaning:
        return (
            f"{subject.capitalize()} leans to {', '.join(leaning)}, but they explain less than "
            "half of its return."
        )
    return (
        f"No factor is significant for {subject} (|t| under {fmt(significant, 'number')}): the "
        "regression cannot tell where its return comes from."
    )
