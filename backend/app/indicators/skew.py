r"""Rolling skewness of the returns: which side of the last :math:`n` moves has the longer tail.

Of the log returns :math:`r_t = \ln(C_t/C_{t-1})` in the window, with the population central
moments :math:`m_p = \frac1n\sum(r-\bar r)^p` (``core.moments``):

.. math:: g_1 = \frac{m_3}{m_2^{3/2}}, \qquad G_1 = \frac{\sqrt{n(n-1)}}{n-2}\,g_1

:math:`G_1` is the sample skewness adjusted for its bias (Excel ``SKEW``, pandas ``skew``), the
line drawn. Below 0 the falls are sharper than the rises, above 0 the rises; a symmetric window
is 0. It is bounded by the window, :math:`|G_1| \le \sqrt n`, reached by one bar that moved alone.
``NaN`` where the returns did not vary (:math:`\sqrt{m_2} \le` ``core.FLAT``: no shape to read)
and with a price that is not positive in the window. Default :math:`n = 63` (a quarter of daily
bars), at least 3. Warm-up :math:`n` bars (the first return needs a previous close).
"""

from __future__ import annotations

import math

import numpy as np

from app.analysis.sectors import log_returns
from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    m2, m3, _ = core.moments(log_returns(core.as_float(frame.close)), n)
    sigma = np.sqrt(m2)
    out = core.nan_like(m2)
    np.divide(m3, sigma**3, out=out, where=sigma > core.FLAT)
    return {"skew": math.sqrt(n * (n - 1)) / (n - 2) * out}


SPEC = IndicatorSpec(
    id="skew",
    version=1,
    name="Rolling Skewness",
    short_name="Skew",
    category="volatility",
    overlay=False,
    inputs=("close",),
    params=(length_param(63, label="Window, bars", minimum=3),),
    outputs=(OutputSpec("skew", "Skew", "line", "#7E57C2"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="rolling-skewness",
    description="Below 0 the falls are sharper than the rises, above 0 the rises (log returns).",
    levels=(0.0,),
    lookback=lambda p: max(MIN_LOOKBACK, int(p["length"]) + 1),
)
