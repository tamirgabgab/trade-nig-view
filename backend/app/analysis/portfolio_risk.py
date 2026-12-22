r"""A portfolio's Value at Risk and Expected Shortfall, with each holding's part (QB2a, ADR 0143).

Weights :math:`w`, the returns' means :math:`\mu` and covariance :math:`\Sigma` a period; the loss
of a period is :math:`L = -w^\top R`, at the level :math:`\alpha` (0.95: the loss exceeded one
period in twenty).

**Normal.** With :math:`\sigma_p = \sqrt{w^\top\Sigma w}` and :math:`z = \Phi^{-1}(\alpha)`:

.. math::

    \mathrm{VaR} = -w^\top\mu + z\sigma_p, \qquad
    \mathrm{ES} = -w^\top\mu + \sigma_p \frac{\varphi(z)}{1 - \alpha}

Both are homogeneous of degree one in :math:`w`, so Euler's theorem splits them exactly: the
**marginal** VaR :math:`\partial\mathrm{VaR}/\partial w_i = -\mu_i + z(\Sigma w)_i/\sigma_p`, the
**component** VaR :math:`w_i\,\partial\mathrm{VaR}/\partial w_i`, and the components add up to
the VaR (the ES's the same way).

**Filtered historical simulation.** Each asset's returns are divided by their EWMA volatility
known the period before (:math:`\sigma^2_t = \lambda\sigma^2_{t-1} + (1-\lambda)R^2_{t-1}`,
started at the window's mean square) and multiplied by today's forecast :math:`\sigma_{T+1}`:
:math:`T` scenarios of today's market with the past's shape, fat tails and co-movement kept. The
VaR is the scenarios' loss quantile (numpy's linear one, as ``app.analysis.risk``), the ES the
mean loss at or beyond it. The component VaR is each holding's loss in the scenarios at the
quantile, interpolated as the quantile is, so the components add up to the VaR exactly; the
component ES is each holding's mean loss in the tail scenarios.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

from app.analysis.covariance import EWMA_LAMBDA
from app.models.bars import FloatArray

_N = NormalDist()
BLOCK = 500


@dataclass(frozen=True, slots=True)
class Risk:
    var: float
    es: float
    marginal: FloatArray  # dVaR/dw_i (normal); the scenario's loss per unit held (FHS)
    component: FloatArray  # sums to var
    component_es: FloatArray  # sums to es


def normal(w: FloatArray, mu: FloatArray, cov: FloatArray, level: float) -> Risk:
    z = _N.inv_cdf(level)
    tail = math.exp(-z * z / 2) / math.sqrt(2 * math.pi) / (1 - level)
    sw = cov @ w
    sp = math.sqrt(float(w @ sw))
    marginal = -mu + z * sw / sp
    marginal_es = -mu + tail * sw / sp
    return Risk(
        var=float(-w @ mu + z * sp),
        es=float(-w @ mu + tail * sp),
        marginal=marginal,
        component=w * marginal,
        component_es=w * marginal_es,
    )


def ewma_sigma(r: FloatArray, lam: float = EWMA_LAMBDA) -> tuple[FloatArray, FloatArray]:
    """(each period's volatility known the period before, :math:`T \\times N`; the forecast for
    the next period, :math:`N`)."""
    var = np.empty((len(r) + 1, r.shape[1]))
    var[0] = (r * r).mean(axis=0)
    # The recursion solved: v_{a+k} = lam^k (v_a + (1 - lam) sum_{j<=k} lam^-j r_{a+j-1}^2), in
    # blocks short enough that lam^-j stays a number at any lam from 0.5.
    for a in range(0, len(r), BLOCK):
        x = r[a : a + BLOCK]
        decay = lam ** np.arange(1.0, len(x) + 1)[:, None]
        grown = np.cumsum(x * x / decay, axis=0)
        var[a + 1 : a + len(x) + 1] = decay * (var[a] + (1 - lam) * grown)
    return np.sqrt(var[:-1]), np.sqrt(var[-1])


def scenarios(r: FloatArray, lam: float = EWMA_LAMBDA) -> FloatArray:
    """The returns rescaled to today's volatility (module docstring); one that never moved stays
    still."""
    past, now = ewma_sigma(r, lam)
    return np.divide(r, past, out=np.zeros_like(r), where=past > 0) * now


def historical(w: FloatArray, scenario: FloatArray, level: float) -> Risk:
    """VaR and ES of the ``scenario`` returns (:math:`T \\times N`) under ``w``."""
    parts = -scenario * w  # each holding's loss in each scenario
    loss = parts.sum(axis=1)
    order = np.argsort(loss, kind="stable")
    h = (len(loss) - 1) * level
    i = min(math.floor(h), len(loss) - 2)
    f = h - i
    lo, hi = order[i], order[i + 1]
    component = (1 - f) * parts[lo] + f * parts[hi]
    var = float(component.sum())
    beyond = loss >= var
    component_es = parts[beyond].mean(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        marginal = np.where(w != 0, component / w, np.nan)
    return Risk(var, float(component_es.sum()), marginal, component, component_es)
