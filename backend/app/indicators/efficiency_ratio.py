r"""Kaufman's Efficiency Ratio: the net move over the window against the path it took.

.. math:: \mathrm{ER}_t = \frac{|x_t - x_{t-n}|}{\sum_{k<n} |x_{t-k} - x_{t-k-1}|}

From 0 (the steps cancel: noise) to 1 (every step the same way: a straight line); the ratio
inside KAMA (``core.kama``). A window with no steps at all (0/0) has no value here, where KAMA
takes 1. Defaults: length 10 (Kaufman's), close. Warm-up :math:`n`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    x = core.source(frame, str(params["source"]))
    change = np.abs(x - core.lagged(x, n))
    path = core.fir(np.abs(x - core.lagged(x, 1)), np.ones(n))
    return {"er": np.divide(change, path, out=np.full_like(path, np.nan), where=path > 0)}


SPEC = IndicatorSpec(
    id="efficiency_ratio",
    version=1,
    name="Efficiency Ratio",
    short_name="ER",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(length_param(10), source_param()),
    outputs=(OutputSpec("er", "ER", "line", "#FF6D00"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="efficiency-ratio",
    description="The net move over the window as a share of the path: 1 straight, 0 noise.",
)
