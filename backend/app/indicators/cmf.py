r"""Chaikin Money Flow: the money flow volume of the last :math:`n` bars over their volume.

With each bar's money flow volume :math:`\mathrm{CLV}_t V_t` (``app.indicators.accdist``):

.. math:: \mathrm{CMF}_t = \frac{\sum_{k<n} \mathrm{CLV}_{t-k} V_{t-k}}{\sum_{k<n} V_{t-k}}

(TradingView's built-in, ``math.sum(ad, length) / math.sum(volume, length)``). It lies in -1 to +1
for bars whose close is within their range: +1 when every close was on its high. A window with no
volume at all has no CMF (0/0 is ``NaN``, never a made-up 0). Each window is summed on its own (no
running sum, so no drift). TradingView default: length 20, a zero line. Warm-up :math:`n - 1`.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.accdist import flow_volume
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def cmf(frame: BarFrame, length: int) -> FloatArray:
    """The CMF of ``frame`` (module docstring)."""
    volume = core.as_float(frame.volume)
    out = core.nan_like(volume)
    if len(volume) < length:
        return out
    flow = sliding_window_view(flow_volume(frame), length).sum(axis=1)
    total = sliding_window_view(volume, length).sum(axis=1)
    out[length - 1 :] = np.divide(flow, total, out=np.full_like(total, np.nan), where=total != 0)
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    return {"cmf": cmf(frame, int(params["length"]))}


SPEC = IndicatorSpec(
    id="cmf",
    version=1,
    name="Chaikin Money Flow",
    short_name="CMF",
    category="volume",
    overlay=False,
    inputs=("high", "low", "close", "volume"),
    params=(length_param(20),),
    outputs=(OutputSpec("cmf", "CMF", "line", "#43A047"),),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="cmf",
    description="The share of the last bars' volume that closed near the high, from -1 to +1.",
    levels=(0.0,),
    needs_volume=lambda _p: True,
)
