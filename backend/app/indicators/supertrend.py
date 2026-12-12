r"""Supertrend: a trailing line a multiple of the ATR away from the price, below it in an up trend
(support) and above it in a down trend (resistance).

With the source :math:`x` (hl2), Wilder's ATR of length :math:`n` (``core.true_range``, RMA) and
the factor :math:`k`, the raw bands are :math:`x_t \pm k\,ATR_t`; each only tightens while the
trend lasts (Pine ``ta.supertrend``, ``nz`` = 0 before the first band):

.. math::

    L_t = \begin{cases} x_t - k\,ATR_t & x_t - k\,ATR_t > L_{t-1} \text{ or } C_{t-1} < L_{t-1}
          \\ L_{t-1} & \text{otherwise} \end{cases}, \qquad
    U_t = \begin{cases} x_t + k\,ATR_t & x_t + k\,ATR_t < U_{t-1} \text{ or } C_{t-1} > U_{t-1}
          \\ U_{t-1} & \text{otherwise} \end{cases}

The direction flips up when the close crosses above the upper band and down when it crosses
below the lower one; the first bar with an ATR starts down. The line is :math:`L_t` in an up
trend (output ``up``, green) and :math:`U_t` in a down trend (``down``, red); the other output is
``NaN``, so the line breaks where the trend flips. TradingView defaults: ATR 10, factor 3, hl2.
Warm-up :math:`n - 1`. The bands depend on the previous bar's, so the core is a scalar loop over
the bars (a recursion cannot be vectorised), like ``core.ema_recursive``.
"""

from __future__ import annotations

import math

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def supertrend(
    x: FloatArray, close: FloatArray, atr: FloatArray, factor: float
) -> tuple[FloatArray, FloatArray]:
    """(the line in an up trend, the line in a down trend), each NaN where the other is drawn."""
    up, down = core.nan_like(x), core.nan_like(x)
    lower = upper = 0.0
    line = math.nan  # the previous bar's supertrend
    started = False
    prev_close = math.nan
    for t, (src, c, a) in enumerate(zip(x.tolist(), close.tolist(), atr.tolist(), strict=True)):
        if math.isnan(a):
            prev_close = c
            continue
        low_band, high_band = src - factor * a, src + factor * a
        if not (low_band > lower or prev_close < lower):
            low_band = lower
        if not (high_band < upper or prev_close > upper):
            high_band = upper
        if not started:
            rising = False
        elif line == upper:
            rising = c > high_band
        else:
            rising = not c < low_band
        line = low_band if rising else high_band
        (up if rising else down)[t] = line
        lower, upper, prev_close, started = low_band, high_band, c, True
    return up, down


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    atr = core.rma(core.true_range(frame.high, frame.low, frame.close), int(params["atr_length"]))
    up, down = supertrend(x, core.as_float(frame.close), atr, float(params["factor"]))
    return {"up": up, "down": down}


SPEC = IndicatorSpec(
    id="supertrend",
    version=1,
    name="Supertrend",
    short_name="Supertrend",
    category="bands",
    overlay=True,
    inputs=("high", "low", "close"),
    params=(
        length_param(10, name="atr_length", label="ATR length"),
        ParamSpec("factor", "float", 3.0, "Factor", min=0.01, max=100.0, step=0.1),
        source_param("hl2"),
    ),
    outputs=(
        OutputSpec("up", "Up trend", "line", "#089981"),
        OutputSpec("down", "Down trend", "line", "#F23645"),
    ),
    warmup=lambda p: int(p["atr_length"]) - 1,
    compute=compute,
    learn_slug="supertrend",
    description="A trailing stop line factor x ATR from the price: green below it in an up "
    "trend, red above it in a down trend.",
)
