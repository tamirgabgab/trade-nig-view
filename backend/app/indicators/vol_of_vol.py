r"""Volatility of volatility: how much the volatility itself jumped about lately, in % of its level.

With :math:`\sigma_t` the population deviation of the last :math:`v` log returns (a bar's, not
annualised: ``hv``'s "close" estimator, Pine ``ta.stdev``):

.. math:: VoV_t = 100\,\frac{\mathrm{stdev}_n(\sigma)_t}{\mathrm{SMA}_n(\sigma)_t}

(both over the last :math:`n` values of :math:`\sigma`, population), a coefficient of variation:
a calm and a wild symbol are on one scale, and a volatility that stays at any level gives 0.
Neighbouring :math:`\sigma` share :math:`v - 1` returns, so the line moves slowly and one large
move holds it up for about :math:`v + n` bars. ``NaN`` where the mean volatility is at most
``core.FLAT`` (the price did not move) and with a price that is not positive in the windows.
Defaults :math:`v = 21`, :math:`n = 63`, each at least 2. Warm-up :math:`v + n - 1` bars.
"""

from __future__ import annotations

import numpy as np

from app.analysis.sectors import log_returns
from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    v, n = int(params["vol_length"]), int(params["length"])
    sigma = core.stdev(log_returns(core.as_float(frame.close)), v)
    level = core.sma(sigma, n)
    out = core.nan_like(sigma)
    np.divide(100 * core.stdev(sigma, n), level, out=out, where=level > core.FLAT)
    return {"vov": out}


SPEC = IndicatorSpec(
    id="vol_of_vol",
    version=1,
    name="Volatility of Volatility",
    short_name="VoV",
    category="volatility",
    overlay=False,
    inputs=("close",),
    params=(
        length_param(21, name="vol_length", label="Volatility window, bars", minimum=2),
        length_param(63, label="Window, bars", minimum=2),
    ),
    outputs=(OutputSpec("vov", "VoV %", "line", "#EF6C00"),),
    warmup=lambda p: int(p["vol_length"]) + int(p["length"]) - 1,
    compute=compute,
    learn_slug="volatility-of-volatility",
    description="How unsteady the volatility is, in % of its average: high = an unstable regime.",
    lookback=lambda p: max(MIN_LOOKBACK, int(p["vol_length"]) + int(p["length"])),
)
