r"""Choppiness Index (E. W. Dreiss): how much of the bars' travel the window's range kept.

.. math:: \mathrm{CHOP}_t = 100\,\frac{\log_{10}\!\left(\sum_{k<n} TR_{t-k}
   \,/\, (\mathrm{HH}_n - \mathrm{LL}_n)\right)}{\log_{10} n}

with the true range :math:`TR` (``core.true_range``, :math:`TR_0 = H_0 - L_0`, Pine's
``ta.atr(1)``) and the window's highest high and lowest low (TradingView's built-in). The bars'
travel is at least the range, so it is never below 0; a straight run gives about 0, a range that
the bars cross back and forth about 100 (it can pass 100 when the first bar gaps from the close
before the window). A window with no range has no value. Defaults: length 14, levels 61.8 and
38.2. Warm-up :math:`n - 1`.
"""

from __future__ import annotations

import math

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    travel = core.fir(core.true_range(frame.high, frame.low, frame.close), np.ones(n))
    span = core.highest(frame.high, n) - core.lowest(frame.low, n)
    ratio = np.divide(travel, span, out=np.full_like(span, np.nan), where=span > 0)
    return {"chop": 100.0 * np.log10(ratio) / math.log10(n)}


SPEC = IndicatorSpec(
    id="chop",
    version=1,
    name="Choppiness Index",
    short_name="CHOP",
    category="volatility",
    overlay=False,
    inputs=("high", "low", "close"),
    params=(length_param(14, minimum=2),),
    outputs=(OutputSpec("chop", "CHOP", "line", "#2962FF"),),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="choppiness",
    description="Near 100 the bars go back and forth inside their range; near 0 they trend.",
    levels=(61.8, 38.2),
    level_fill=(38.2, 61.8),
)
