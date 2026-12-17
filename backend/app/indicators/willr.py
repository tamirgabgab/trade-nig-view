r"""Williams %R (Larry Williams): where the source sits in the recent high-low range, from -100
(at the lowest low) to 0 (at the highest high).

.. math:: \%R_t = 100\,\frac{x_t - HH_t}{HH_t - LL_t}, \quad
   HH_t = \max_{k<n} H_{t-k}, \quad LL_t = \min_{k<n} L_{t-k}

The stochastic's raw %K moved down by 100 (:math:`\%R = \%K^{raw} - 100` for the close). A flat
range (:math:`HH = LL`) divides by zero: ``NaN`` there, as Pine's ``na`` (TA-Lib gives 0).
TradingView defaults: length 14, close, levels -20 / -50 / -80. Warm-up :math:`n - 1`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def williams_r(frame: BarFrame, x: FloatArray, length: int) -> FloatArray:
    """%R of ``x`` against the high-low range of ``length`` bars; ``NaN`` where it is flat."""
    hh = core.highest(frame.high, length)
    ll = core.lowest(frame.low, length)
    span = hh - ll
    out = core.nan_like(span)
    ok = span > 0
    out[ok] = 100.0 * (x[ok] - hh[ok]) / span[ok]
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    return {"percent_r": williams_r(frame, x, int(params["length"]))}


SPEC = IndicatorSpec(
    id="willr",
    version=1,
    name="Williams %R",
    short_name="%R",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(length_param(14), source_param()),
    outputs=(OutputSpec("percent_r", "%R", "line", "#7E57C2"),),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="williams-r",
    description="Where the close sits in the recent range, from -100 (the low) to 0 (the high).",
    levels=(-20.0, -50.0, -80.0),
    level_fill=(-80.0, -20.0),
)
