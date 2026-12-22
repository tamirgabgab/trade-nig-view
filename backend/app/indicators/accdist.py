r"""Accumulation/Distribution line (Chaikin): the running sum of each bar's money flow volume.

The close location value says where the close sits in the bar's range, from -1 (on the low) to
+1 (on the high), and weights the bar's volume:

.. math:: \mathrm{CLV}_t = \begin{cases}
   \dfrac{(C_t - L_t) - (H_t - C_t)}{H_t - L_t} & H_t \ne L_t \\
   0 & H_t = L_t
   \end{cases}, \qquad
   \mathrm{AD}_t = \sum_{i \le t} \mathrm{CLV}_i\, V_i

(Pine ``ta.accdist``, TA-Lib ``AD``: the sum starts with bar 0's own flow). A bar with no range
(high = low) adds nothing. As OBV, the level depends on where the history starts; only the shape
(slope, divergences from the price) means something. On a symbol without volume every flow is 0,
so the line stays at 0 and the chart's note says why. Warm-up 0.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.obv import WHOLE_HISTORY
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def flow_volume(frame: BarFrame) -> FloatArray:
    r"""Each bar's money flow volume :math:`\mathrm{CLV}_t V_t` (0 where high = low)."""
    high, low, close = (core.as_float(x) for x in (frame.high, frame.low, frame.close))
    span = high - low
    clv = np.divide(2.0 * close - low - high, span, out=np.zeros_like(span), where=span != 0)
    return clv * core.as_float(frame.volume)


def accdist(frame: BarFrame) -> FloatArray:
    """The A/D line (``np.cumsum`` adds sequentially, like the scalar definition)."""
    return np.cumsum(flow_volume(frame))


def compute(frame: BarFrame, _params: Params) -> dict[str, FloatArray]:
    return {"ad": accdist(frame)}


SPEC = IndicatorSpec(
    id="accdist",
    version=1,
    name="Accumulation/Distribution",
    short_name="A/D",
    category="volume",
    overlay=False,
    inputs=("high", "low", "close", "volume"),
    params=(),
    outputs=(OutputSpec("ad", "A/D", "line", "#999915", style={"format": "volume"}),),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="accdist",
    description="Running total of volume, weighted by where each close sits in its bar's range.",
    lookback=lambda _p: WHOLE_HISTORY,
    needs_volume=lambda _p: True,
)
