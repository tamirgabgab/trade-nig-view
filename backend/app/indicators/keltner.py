r"""Keltner Channels, and the squeeze: the bars where the Bollinger Bands sit inside them.

.. math:: B_t = \mathrm{MA}_n(x)_t, \qquad U_t = B_t + k\,R_t, \qquad L_t = B_t - k\,R_t

with :math:`\mathrm{MA}` an EMA (default) or an SMA of length :math:`n`, and the range :math:`R`
by the bands' style (TradingView's script): Wilder's ATR of length :math:`m` (default), the true
range itself (``core.true_range``, :math:`TR_0 = H_0 - L_0`), or the RMA of :math:`H - L` over
:math:`n`. TradingView defaults: 20, x2, close, EMA, ATR 10.

**The squeeze** (switch ``squeeze``, on by default): the Bollinger Bands of the same source, an
SMA of length :math:`b` and :math:`\pm\,s\,\sigma` (population :math:`\sigma`, ``core.stdev``, as
the BB indicator), both strictly inside this channel:

.. math:: Q_t = 1 \iff B^{BB}_t + s\,\sigma_t < U_t \ \text{ and } \ B^{BB}_t - s\,\sigma_t > L_t

drawn as the chart's background on those bars (1; 0 elsewhere). The bands are as wide as the
range's spread allows: a squeeze is volatility unusually low for the trend's range, which tends
to end in a larger move (Carter's TTM Squeeze, with a 1.5 channel; here against the channel on
the screen). Warm-up: the later of the basis's, the range's and (with the squeeze) :math:`b - 1`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import MAX_LENGTH, length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray

#: The bands' styles (TradingView's), id -> label.
STYLES = {"atr": "Average True Range", "tr": "True Range", "range": "Range"}


def _range(frame: BarFrame, params: Params) -> FloatArray:
    style = str(params["bands_style"])
    if style == "atr":
        return core.rma(
            core.true_range(frame.high, frame.low, frame.close), int(params["atr_length"])
        )
    if style == "tr":
        return core.true_range(frame.high, frame.low, frame.close)
    return core.rma(core.as_float(frame.high) - core.as_float(frame.low), int(params["length"]))


def _basis(x: FloatArray, params: Params) -> FloatArray:
    n = int(params["length"])
    return core.ema(x, n) if params["basis"] == "ema" else core.sma(x, n)


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    basis = _basis(x, params)
    width = float(params["mult"]) * _range(frame, params)
    upper, lower = basis + width, basis - width
    squeeze = core.nan_like(x)
    if params["squeeze"]:
        b = int(params["bb_length"])
        mid, dev = core.sma(x, b), float(params["bb_mult"]) * core.stdev(x, b)
        known = ~np.isnan(mid + dev + upper + lower)
        inside = (mid + dev < upper) & (mid - dev > lower)
        squeeze[known] = inside[known].astype(np.float64)
    return {"upper": upper, "basis": basis, "lower": lower, "squeeze": squeeze}


def warmup(params: Params) -> int:
    n = int(params["length"])
    style = str(params["bands_style"])
    ranged = int(params["atr_length"]) - 1 if style == "atr" else 0 if style == "tr" else n - 1
    channel = max(n - 1, ranged)
    return max(channel, int(params["bb_length"]) - 1) if params["squeeze"] else channel


SPEC = IndicatorSpec(
    id="keltner",
    version=1,
    name="Keltner Channels",
    short_name="KC",
    category="bands",
    overlay=True,
    inputs=("high", "low", "close"),
    params=(
        length_param(20),
        ParamSpec("mult", "float", 2.0, "Multiplier", min=0.01, max=50.0, step=0.1),
        source_param(),
        ParamSpec(
            "basis", "enum", "ema", "Basis", options=("ema", "sma"), option_labels=("EMA", "SMA")
        ),
        ParamSpec(
            "bands_style",
            "enum",
            "atr",
            "Bands style",
            options=tuple(STYLES),
            option_labels=tuple(STYLES.values()),
        ),
        length_param(10, name="atr_length", label="ATR length"),
        ParamSpec("squeeze", "bool", True, "Mark squeeze"),
        ParamSpec(
            "bb_length", "int", 20, "BB length", min=1, max=MAX_LENGTH, step=1, requires="squeeze"
        ),
        ParamSpec(
            "bb_mult", "float", 2.0, "BB StdDev", min=0.001, max=50.0, step=0.1, requires="squeeze"
        ),
    ),
    outputs=(
        OutputSpec("upper", "Upper", "line", "#2962FF", line_width=1),
        OutputSpec("basis", "Basis", "line", "#2962FF", line_width=1),
        OutputSpec("lower", "Lower", "line", "#2962FF", line_width=1),
        OutputSpec(
            "squeeze",
            "Squeeze",
            "background",
            "#FF6D00",
            requires="squeeze",
        ),
    ),
    warmup=warmup,
    compute=compute,
    learn_slug="keltner",
    description="EMA ± multiplier x ATR; the background marks the squeeze (the Bollinger Bands "
    "inside the channel: unusually quiet).",
)
