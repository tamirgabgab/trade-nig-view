r"""TRIX (Hutson): the one-bar change of a triple EMA of the log close, as TradingView's built-in.

.. math:: T_t = \mathrm{EMA}_n(\mathrm{EMA}_n(\mathrm{EMA}_n(\ln C)))_t, \qquad
   \mathrm{TRIX}_t = 10\,000\,(T_t - T_{t-1})

A change of the log is a return, so TRIX is about the triple-smoothed return per bar in basis
points (:math:`10\,000\,\Delta\ln \approx` 100 times the percent change). TA-Lib's ``TRIX`` is the
percent change of a triple EMA of the price itself: the same shape, other values. Each EMA has an
SMA seed (as every EMA here). A close at or below 0 has no log: ``NaN``. Default length 18, zero
line. Warm-up :math:`3n - 2`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    close = core.as_float(frame.close)
    log = np.log(close, out=np.full_like(close, np.nan), where=close > 0)
    triple = core.ema(core.ema(core.ema(log, n), n), n)
    return {"trix": 10_000.0 * (triple - core.lagged(triple, 1))}


SPEC = IndicatorSpec(
    id="trix",
    version=1,
    name="TRIX",
    short_name="TRIX",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(length_param(18),),
    outputs=(OutputSpec("trix", "TRIX", "line", "#F23645"),),
    warmup=lambda p: 3 * int(p["length"]) - 2,
    compute=compute,
    learn_slug="trix",
    description="The change of a triple-smoothed EMA of the log price: the trend's slope.",
    levels=(0.0,),
)
