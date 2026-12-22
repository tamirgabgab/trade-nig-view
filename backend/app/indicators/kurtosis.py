r"""Rolling excess kurtosis of the returns: how heavy the tails of the last :math:`n` moves are.

Of the log returns in the window, with the population central moments :math:`m_p`
(``core.moments``):

.. math:: g_2 = \frac{m_4}{m_2^2} - 3, \qquad
    G_2 = \frac{n-1}{(n-2)(n-3)}\,\big[(n+1)\,g_2 + 6\big]

:math:`G_2` is the sample excess kurtosis adjusted for its bias (Excel ``KURT``, pandas
``kurt``), the line drawn. 0 is a normal distribution's; above 0 a few moves carry most of the
variance and :math:`\sigma` alone understates the large ones. It is bounded by the window,
:math:`-2\frac{n-1}{n-3} \le G_2 \le n`, the top reached by one bar that moved alone. ``NaN``
where the returns did not vary (:math:`\sqrt{m_2} \le` ``core.FLAT``) and with a price that is not
positive in the window. Default :math:`n = 63`, at least 4. Warm-up :math:`n` bars.
"""

from __future__ import annotations

import numpy as np

from app.analysis.sectors import log_returns
from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    m2, _, m4 = core.moments(log_returns(core.as_float(frame.close)), n)
    ratio = core.nan_like(m2)
    np.divide(m4, m2 * m2, out=ratio, where=np.sqrt(m2) > core.FLAT)
    return {"kurtosis": (n - 1) / ((n - 2) * (n - 3)) * ((n + 1) * (ratio - 3) + 6)}


SPEC = IndicatorSpec(
    id="kurtosis",
    version=1,
    name="Rolling Kurtosis (excess)",
    short_name="Kurt",
    category="volatility",
    overlay=False,
    inputs=("close",),
    params=(length_param(63, label="Window, bars", minimum=4),),
    outputs=(OutputSpec("kurtosis", "Excess kurtosis", "line", "#D81B60"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="rolling-kurtosis",
    description="Above 0 the tails are heavier than a normal distribution's (log returns).",
    levels=(0.0,),
    lookback=lambda p: max(MIN_LOOKBACK, int(p["length"]) + 1),
)
