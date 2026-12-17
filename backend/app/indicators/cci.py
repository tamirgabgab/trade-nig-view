r"""Commodity Channel Index (Lambert, 1980): how far the source is from its average, in units of
its mean absolute deviation, with an average of the CCI on it.

.. math:: \mu_t = \frac1n \sum_{k<n} x_{t-k}, \quad
   \mathrm{MD}_t = \frac1n \sum_{k<n} \lvert x_{t-k} - \mu_t \rvert, \quad
   \mathrm{CCI}_t = \frac{x_t - \mu_t}{0.015\,\mathrm{MD}_t}

(Pine ``ta.cci``: ``ta.dev`` is the mean absolute deviation, not the standard deviation). The
constant 0.015 is Lambert's, chosen so that about 70 to 80% of the values fall within ±100. A
flat window has no deviation: ``NaN`` where :math:`\mathrm{MD}_t \le 10^{-12}\,\lvert\mu_t\rvert`
(the mean of equal numbers is not always that number to the last bit; TA-Lib gives 0). Optional:
``cci_ma`` :math:`= \mathrm{MA}^{\text{type}}_m(\mathrm{CCI})`, seeded on the first CCI values.
TradingView defaults: length 20, hlc3, levels +100 / 0 / -100, the smoothing line SMA 5.
Warm-up: CCI :math:`n - 1`, its average :math:`n - 1` plus the average's.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.ma import (
    MA_TYPE_IDS,
    MA_TYPES,
    apply_ma_valid,
    length_param,
    ma_lookback,
    ma_warmup,
    source_param,
)
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec, length_lookback
from app.indicators.rsi import NO_SMOOTHING
from app.models.bars import BarFrame, FloatArray

LAMBERT = 0.015
#: A deviation at or below this share of the mean is a flat window (no CCI).
FLAT = 1e-12
BLOCK = 1 << 20  # values per block of windows


def cci(x: FloatArray, length: int) -> FloatArray:
    """The CCI of ``x`` (module docstring); ``NaN`` before bar ``length - 1`` and on flat
    windows."""
    x = core.as_float(x)
    out = core.nan_like(x)
    if len(x) < length:
        return out
    windows = sliding_window_view(x, length)
    mean = windows.mean(axis=1)
    md = np.empty_like(mean)
    rows = max(1, BLOCK // length)  # a long length on a long history: in blocks of rows
    for lo in range(0, len(windows), rows):
        block = windows[lo : lo + rows]
        md[lo : lo + len(block)] = np.abs(block - mean[lo : lo + len(block), None]).mean(axis=1)
    last = x[length - 1 :]
    ok = md > FLAT * np.abs(mean)
    out[length - 1 :][ok] = (last[ok] - mean[ok]) / (LAMBERT * md[ok])
    return out


def _smoothing(params: Params) -> str | None:
    ma_type = str(params["ma_type"])
    return None if ma_type == NO_SMOOTHING else ma_type


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    value = cci(core.source(frame, str(params["source"])), int(params["length"]))
    ma_type = _smoothing(params)
    smooth = (
        core.nan_like(value)
        if ma_type is None
        else apply_ma_valid(ma_type, value, int(params["ma_length"]), frame.volume)
    )
    return {"cci": value, "cci_ma": smooth}


def warmup(params: Params) -> int:
    n = int(params["length"])
    ma_type = _smoothing(params)
    return n - 1 if ma_type is None else n - 1 + ma_warmup(ma_type, int(params["ma_length"]))


def lookback(params: Params) -> int:
    """The CCI reads ``n`` bars; an average on it needs its own lookback on top."""
    ma_type = _smoothing(params)
    own = length_lookback({"length": params["length"]})
    return own if ma_type is None else own + ma_lookback(ma_type, int(params["ma_length"]))


SPEC = IndicatorSpec(
    id="cci",
    version=1,
    name="Commodity Channel Index",
    short_name="CCI",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close", "volume"),
    params=(
        length_param(20, minimum=2),  # one bar has no deviation
        source_param("hlc3"),
        ParamSpec(
            "ma_type",
            "enum",
            "sma",
            "Smoothing",
            options=(NO_SMOOTHING, *MA_TYPE_IDS),
            option_labels=("None", *(t.label for t in MA_TYPES.values())),
        ),
        replace(length_param(5, "ma_length", "Smoothing length"), requires="ma_type"),
    ),
    outputs=(
        OutputSpec("cci", "CCI", "line", "#2962FF"),
        OutputSpec("cci_ma", "CCI-based MA", "line", "#FDD835", line_width=1, requires="ma_type"),
    ),
    warmup=warmup,
    compute=compute,
    learn_slug="cci",
    description="How far the price is from its average, in mean deviations (±100 the usual band).",
    levels=(100.0, 0.0, -100.0),
    level_fill=(-100.0, 100.0),
    lookback=lookback,
)
