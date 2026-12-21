r"""Ultimate Oscillator (Williams, 1985): buying pressure over the true range on three spans,
weighted 4, 2 and 1, as TradingView's built-in and TA-Lib's ``ULTOSC``.

.. math:: BP_t = C_t - \min(L_t, C_{t-1}), \qquad TR_t = \max(H_t, C_{t-1}) - \min(L_t, C_{t-1})

.. math:: A^{(n)}_t = \frac{\sum_{k<n} BP_{t-k}}{\sum_{k<n} TR_{t-k}}, \qquad
   \mathrm{UO}_t = 100\,\frac{4A^{(f)}_t + 2A^{(m)}_t + A^{(s)}_t}{7}

Bar 0 has no previous close (Pine's ``na``), so the sums start on bar 1. A window with no range
has no value. From 0 to 100; Williams's levels 70 / 30. Defaults 7, 14, 28. Warm-up the longest
length.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray

NAMES = ("fast_length", "middle_length", "slow_length")
WEIGHTS = (4.0, 2.0, 1.0)


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    high, low, close = (core.as_float(x) for x in (frame.high, frame.low, frame.close))
    before = core.lagged(close, 1)
    floor = np.minimum(low, before)
    bp, tr = close - floor, np.maximum(high, before) - floor
    uo = np.zeros_like(close)
    for name, w in zip(NAMES, WEIGHTS, strict=True):
        ones = np.ones(int(params[name]))
        span = core.fir(tr, ones)
        uo = uo + w * np.divide(
            core.fir(bp, ones), span, out=np.full_like(span, np.nan), where=span > 0
        )
    return {"uo": 100.0 * uo / 7.0}


SPEC = IndicatorSpec(
    id="ultimate",
    version=1,
    name="Ultimate Oscillator",
    short_name="UO",
    category="oscillators",
    overlay=False,
    inputs=("high", "low", "close"),
    params=(
        length_param(7, NAMES[0], "Fast length"),
        length_param(14, NAMES[1], "Middle length"),
        length_param(28, NAMES[2], "Slow length"),
    ),
    outputs=(OutputSpec("uo", "UO", "line", "#F23645"),),
    warmup=lambda p: max(int(p[name]) for name in NAMES),
    compute=compute,
    learn_slug="ultimate-oscillator",
    description="Buying pressure over the true range on three spans, weighted 4, 2 and 1.",
    levels=(70.0, 30.0),
)
