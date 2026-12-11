"""Golden model of ``app.analysis.beta`` (QB1): one window at a time, by ``numpy.linalg.lstsq``
on the plain regressors (not the orthogonalised ones the code uses), and planted bars for tests.

Independent of the code's route: the market beta is the simple regression of the stock on the
market alone, the sector beta and the residuals come from the regression on both raw returns
(Frisch-Waugh-Lovell: the same as the code's), and the AR(1) is its own ``lstsq``.
"""

from __future__ import annotations

import math

import numpy as np

from app.models.bars import BarFrame, FloatArray

NAMES = ("beta_m", "beta_s", "r2", "resid", "resid_vol", "b", "half_life", "s")


def _ols(y: FloatArray, *x: FloatArray) -> tuple[FloatArray, FloatArray]:
    design = np.column_stack([np.ones(len(y)), *x])
    coef = np.linalg.lstsq(design, y, rcond=None)[0]
    return coef, y - design @ coef


def window_fit(
    y: FloatArray, m: FloatArray, s: FloatArray, lo: float, hi: float
) -> dict[str, float]:
    """The module's values for one window of returns (all finite)."""
    w = len(y)
    beta_m = float(_ols(y, m)[0][1])
    coef, eps = _ols(y, m, s)
    beta_s = float(coef[2])
    yc = y - y.mean()
    r2 = 1 - float(eps @ eps) / float(yc @ yc)
    vol = math.sqrt(float(eps @ eps) / w)
    x = [0.0]
    for e in eps:
        x.append(x[-1] + float(e))
    x = x[1:]
    (a, b), zeta = _ols(np.array(x[1:]), np.array(x[:-1]))
    a, b = float(a), float(b)
    var = float(zeta @ zeta) / (w - 1)
    half = -math.log(2) / math.log(b) if 0 < b < 1 else math.nan
    score = math.nan
    if 0 < b < 1 and lo <= half <= hi and float(eps @ eps) > 1e-12 * float(yc @ yc):
        sigma = math.sqrt(var / (1 - b * b))
        if sigma > 0:
            score = (x[-1] - a / (1 - b)) / sigma
    return {
        "beta_m": beta_m,
        "beta_s": beta_s,
        "r2": r2,
        "resid": float(eps[-1]),
        "resid_vol": vol,
        "b": b,
        "half_life": half,
        "s": score,
    }


def rolling(
    y: FloatArray, m: FloatArray, s: FloatArray, window: int, lo: float, hi: float
) -> dict[str, FloatArray]:
    """Every bar's values: a window of the last ``window`` returns, NaN if one is missing."""
    n = len(y)
    out = {k: np.full(n, np.nan) for k in NAMES}
    for t in range(window - 1, n):
        sl = slice(t - window + 1, t + 1)
        if not (np.isfinite(y[sl]).all() and np.isfinite(m[sl]).all() and np.isfinite(s[sl]).all()):
            continue
        for k, v in window_fit(y[sl], m[sl], s[sl], lo, hi).items():
            out[k][t] = v
    return out


def frame_of(log_price: FloatArray, start_day: int = 17_000) -> BarFrame:
    """Daily bars (one a day from ``start_day``) whose every price is ``exp(log_price)``."""
    close = np.exp(log_price)
    return BarFrame.from_columns(
        time=(start_day + np.arange(len(close))) * 86_400,
        open=close,
        high=close,
        low=close,
        close=close,
        volume=np.full(len(close), 1e6),
    )


def planted(
    n: int = 600, seed: int = 1, b: float = 0.85, beta_m: float = 1.1, beta_s: float = 0.6
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Log prices of (stock, market, sector): the sector follows the market and its own noise,
    the stock both betas (the sector's part beyond the market) and a residual level that is an
    AR(1) of slope ``b``, so it mean-reverts with a half-life of -ln 2 / ln b bars."""
    rng = np.random.default_rng(seed)
    m = np.cumsum(rng.normal(0.0003, 0.01, n))
    own = np.cumsum(rng.normal(0, 0.006, n))
    s = 0.9 * m + own
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = b * x[i - 1] + rng.normal(0, 0.012)
    y = beta_m * m + beta_s * own + x
    return y, m, s
