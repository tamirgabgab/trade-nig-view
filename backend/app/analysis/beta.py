r"""Beta, residuals and residual mean reversion against the market and a sector ETF (QB1, ADR 0142).

Pure functions of arrays: nothing here reads the cache or knows a symbol. The stock's closes
:math:`P` and its two benchmarks' (the market :math:`M`, SPY, and the sector's ETF :math:`S`) are
on the stock's own bars (``align``: a bar a benchmark does not have is NaN, never filled). Their
log returns are :math:`y_t = \ln(P_t / P_{t-1})`, :math:`m_t` and :math:`s_t` the same way.

**The regression** over the window of the last :math:`w` returns ending at bar :math:`t` (every
one of the :math:`3w` returns finite; NaN otherwise), on the returns less their window means
(:math:`\tilde y = y - \bar y`, ...: the intercept :math:`\alpha`):

.. math::

    y = \alpha + \beta_m m + \beta_s s_\perp + \varepsilon, \qquad
    s_\perp = \tilde s - \gamma \tilde m, \quad
    \gamma = \frac{\sum \tilde s \tilde m}{\sum \tilde m^2}

The sector's return enters **orthogonalised** against the market's (the user's choice, 2026-12-11):
:math:`s_\perp` is the part of the sector's move the market does not explain. The two regressors
are then uncorrelated in the window, so

.. math::

    \beta_m = \frac{\sum \tilde y \tilde m}{\sum \tilde m^2}, \qquad
    \beta_s = \frac{\sum \tilde y s_\perp}{\sum s_\perp^2}

:math:`\beta_m` is the stock's whole market beta (the sector's market part included), stable
while SPY and the ETF move together; :math:`\beta_s` is its beta to the sector beyond the market.
The residual :math:`\varepsilon_k = \tilde y_k - \beta_m \tilde m_k - \beta_s s_{\perp,k}` is the
same as the plain regression's on :math:`m` and :math:`s` (both span the same columns), and so is
:math:`R^2 = 1 - \sum \varepsilon^2 / \sum \tilde y^2`. The residual's volatility is
:math:`\sigma_\varepsilon = \sqrt{\sum \varepsilon^2 / w}` a bar (population, as everywhere in
ChartLab). The window's last residual :math:`\varepsilon_t` is the day's move beyond the two
benchmarks. NaN where :math:`\sum \tilde m^2` or :math:`\sum s_\perp^2` is no spread at all (under
``NO_SPREAD`` of :math:`\sum \tilde m^2`, :math:`\sum \tilde s^2`: a flat benchmark, or a sector
ETF that is the market itself).

**Mean reversion of the residual** (Avellaneda and Lee, 2010). In the same window, the cumulative
residual :math:`X_j = \sum_{k \le j} \varepsilon_k` (:math:`j = 1 \ldots w`) is fitted as an AR(1),

.. math::

    X_{j+1} = a + b X_j + \zeta_{j+1}, \qquad
    b = \frac{\sum (X_j - \bar X)(X_{j+1} - \bar X')}{\sum (X_j - \bar X)^2}, \quad
    a = \bar X' - b \bar X

over its :math:`w-1` pairs, :math:`\operatorname{Var}(\zeta) = \sum \zeta^2 / (w-1)`. It is the
discrete Ornstein-Uhlenbeck process :math:`dX = \kappa (m - X) dt + \sigma dW` sampled once a bar:

.. math::

    \kappa = -\ln b \cdot 252, \qquad \tau_{1/2} = -\frac{\ln 2}{\ln b}, \qquad
    m = \frac{a}{1 - b}, \qquad \sigma_{eq} = \sqrt{\frac{\operatorname{Var}(\zeta)}{1 - b^2}}

(:math:`\kappa` a year of 252 daily bars; the half-life :math:`\tau_{1/2}` in bars). The
**s-score** says how far the cumulative residual is from its equilibrium, in its own standard
deviations:

.. math:: s_t = \frac{X_w - m}{\sigma_{eq}}

(:math:`X_w = \sum \varepsilon = 0` with the intercept, so :math:`s = -m / \sigma_{eq}`, as the
paper has it.) A large negative :math:`s` says the stock fell more than the market and its sector
explain, by more than it usually strays; mean reversion expects it back. Defined only where the
residual mean-reverts fast enough to trade: :math:`0 < b < 1` and the half-life inside the band
(``half_life``: 2 to 30 bars by default); NaN otherwise, where :math:`\sigma_{eq} = 0`, and where
the residual is no spread (:math:`\sum \varepsilon^2` under ``NO_SPREAD`` of
:math:`\sum \tilde y^2`: the stock is its benchmarks, and the residual only rounding).

Every value at bar :math:`t` uses the bars up to :math:`t` only.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.models.bars import FloatArray, IntArray

#: The window of returns (Avellaneda and Lee's 60 days).
WINDOW = 60
#: The half-life band, in bars, where the s-score is defined.
HALF_LIFE = (2.0, 30.0)
#: Bars a year, for :math:`\kappa`.
BARS_A_YEAR = 252
#: A sum of squares under this share of its uncentred one is no spread (rounding noise).
NO_SPREAD = 1e-12


@dataclass(frozen=True, slots=True)
class Fit:
    """Per bar of the stock (NaN where the window is not full or not defined)."""

    beta_m: FloatArray
    beta_s: FloatArray
    r2: FloatArray
    resid: FloatArray  # the window's last residual: the bar's move beyond the benchmarks
    resid_vol: FloatArray  # a bar
    b: FloatArray  # the AR(1) slope of the cumulative residual
    half_life: FloatArray  # in bars; NaN unless 0 < b < 1
    s: FloatArray  # NaN outside the half-life band


def align(time: IntArray, peer_time: IntArray, peer_close: FloatArray) -> FloatArray:
    """The peer's close at each of ``time``'s bars (both ascending); NaN where it has no bar."""
    out = np.full(len(time), np.nan)
    if len(peer_time) == 0:
        return out
    i = np.minimum(np.searchsorted(peer_time, time), len(peer_time) - 1)
    hit = peer_time[i] == time
    out[hit] = peer_close[i[hit]]
    return out


def log_returns(close: FloatArray) -> FloatArray:
    """:math:`\\ln(P_t / P_{t-1})`, NaN at bar 0 and beside a missing or non-positive close."""
    out = np.full(len(close), np.nan)
    if len(close) > 1:
        with np.errstate(divide="ignore", invalid="ignore"):
            out[1:] = np.log(close[1:] / close[:-1])
        out[~np.isfinite(out)] = np.nan
    return out


def _sums(a: FloatArray, b: FloatArray) -> FloatArray:
    return np.einsum("ij,ij->i", a, b)


def rolling_fit(
    y: FloatArray,
    m: FloatArray,
    s: FloatArray,
    window: int = WINDOW,
    half_life: tuple[float, float] = HALF_LIFE,
) -> Fit:
    """The module's regression and s-score over every window of ``window`` returns (y, m, s:
    log returns on the stock's bars, NaN where missing)."""
    n = len(y)
    nan = np.full(n, np.nan)
    if window < 3 or n < window:  # noqa: PLR2004 - an AR(1) of the cumulative sum needs 2 pairs
        return Fit(*(nan.copy() for _ in range(8)))
    yw, mw, sw = (sliding_window_view(v, window) for v in (y, m, s))
    with np.errstate(divide="ignore", invalid="ignore"):
        yc = yw - yw.mean(axis=1, keepdims=True)
        mc = mw - mw.mean(axis=1, keepdims=True)
        sc = sw - sw.mean(axis=1, keepdims=True)
        mm = _sums(mc, mc)
        gamma = _sums(sc, mc) / mm
        sp = sc - gamma[:, None] * mc
        pp = _sums(sp, sp)
        flat = (mm <= NO_SPREAD * _sums(mw, mw)) | (pp <= NO_SPREAD * _sums(sc, sc))
        beta_m = np.where(flat, np.nan, _sums(yc, mc) / mm)
        beta_s = np.where(flat, np.nan, _sums(yc, sp) / pp)
        eps = yc - beta_m[:, None] * mc - beta_s[:, None] * sp
        ee, yy = _sums(eps, eps), _sums(yc, yc)
        r2 = 1 - ee / yy
        vol = np.sqrt(ee / window)

        x = np.cumsum(eps, axis=1)
        prev, nxt = x[:, :-1], x[:, 1:]
        pc = prev - prev.mean(axis=1, keepdims=True)
        nc = nxt - nxt.mean(axis=1, keepdims=True)
        b = _sums(pc, nc) / _sums(pc, pc)
        a = nxt.mean(axis=1) - b * prev.mean(axis=1)
        zeta = nxt - a[:, None] - b[:, None] * prev
        var_zeta = _sums(zeta, zeta) / (window - 1)
        reverting = (b > 0) & (b < 1)
        hl = np.where(reverting, -math.log(2) / np.log(np.where(reverting, b, 0.5)), np.nan)
        sigma_eq = np.sqrt(var_zeta / (1 - b * b))
        mean = a / (1 - b)
        lo, hi = half_life
        # A residual of rounding noise only (the stock is its benchmarks) has nothing to fit.
        ok = reverting & (hl >= lo) & (hl <= hi) & (sigma_eq > 0) & (ee > NO_SPREAD * yy)
        score = np.where(ok, (x[:, -1] - mean) / sigma_eq, np.nan)

    def full(values: FloatArray) -> FloatArray:
        out = nan.copy()
        out[window - 1 :] = values
        out[~np.isfinite(out)] = np.nan
        return out

    return Fit(
        beta_m=full(beta_m),
        beta_s=full(beta_s),
        r2=full(r2),
        resid=full(eps[:, -1]),
        resid_vol=full(vol),
        b=full(b),
        half_life=full(hl),
        s=full(score),
    )


def kappa(b: float) -> float:
    """:math:`-\\ln b \\cdot 252`: the speed of mean reversion a year (NaN unless 0 < b < 1)."""
    return -math.log(b) * BARS_A_YEAR if 0 < b < 1 else math.nan


def fit_closes(
    close: FloatArray,
    market: FloatArray,
    sector: FloatArray,
    window: int = WINDOW,
    half_life: tuple[float, float] = HALF_LIFE,
) -> Fit:
    """``rolling_fit`` of the three closes' log returns (on the stock's bars, NaN where missing)."""
    return rolling_fit(
        log_returns(close), log_returns(market), log_returns(sector), window, half_life
    )
