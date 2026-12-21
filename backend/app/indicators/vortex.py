r"""Vortex Indicator (Botes and Siepman): the upward and downward vortex movement over the bars'
travel.

.. math:: \mathrm{VI}^+_t = \frac{\sum_{k<n} |H_{t-k} - L_{t-k-1}|}{\sum_{k<n} TR_{t-k}}, \qquad
   \mathrm{VI}^-_t = \frac{\sum_{k<n} |L_{t-k} - H_{t-k-1}|}{\sum_{k<n} TR_{t-k}}

with the true range :math:`TR` (``core.true_range``, Pine's ``ta.atr(1)``), as TradingView's
built-in. Each movement needs the bar before, so the first value is bar :math:`n`. A window
whose travel is 0 has no value. VI+ above VI- reads as an up trend. Default length 14.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    high, low = core.as_float(frame.high), core.as_float(frame.low)
    ones = np.ones(n)
    travel = core.fir(core.true_range(high, low, frame.close), ones)
    out: dict[str, FloatArray] = {}
    for name, move in (("plus", high - core.lagged(low, 1)), ("minus", low - core.lagged(high, 1))):
        total = core.fir(np.abs(move), ones)
        out[name] = np.divide(total, travel, out=np.full_like(travel, np.nan), where=travel > 0)
    return out


SPEC = IndicatorSpec(
    id="vortex",
    version=1,
    name="Vortex Indicator",
    short_name="VI",
    category="oscillators",
    overlay=False,
    inputs=("high", "low", "close"),
    params=(length_param(14),),
    outputs=(
        OutputSpec("plus", "VI+", "line", "#2962FF"),
        OutputSpec("minus", "VI-", "line", "#E91E63"),
    ),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="vortex",
    description="The highs' reach above the prior lows against the lows' below the prior highs.",
)
