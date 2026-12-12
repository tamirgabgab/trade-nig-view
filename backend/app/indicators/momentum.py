r"""12-1 momentum: the return from a year ago to a month ago, skipping the last month.

.. math:: M_t = \frac{P_{t-s}}{P_{t-n}} - 1

with :math:`n` = ``length`` (252 daily bars, a year) and :math:`s` = ``skip`` (21, a month). The
skipped month leaves out the short-term reversal that the last month's return carries (Jegadeesh
1990); the 12-1 return is the momentum factor of Jegadeesh and Titman (1993) and Carhart (1997),
measured on daily (or monthly) closes. The lengths are in bars of the chart: on weekly bars 52 and
4 say the same. NaN where either price is not positive. Warm-up :math:`\max(n, s)` (a skip past
the lookback is allowed: the return runs the other way, nothing is made up).
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def momentum(close: FloatArray, length: int, skip: int) -> FloatArray:
    """:math:`P_{t-s}/P_{t-n} - 1` (``NaN`` for the first ``max(length, skip)`` bars)."""
    recent, old = core.lagged(close, skip), core.lagged(close, length)
    out = core.nan_like(close)
    with np.errstate(invalid="ignore"):
        np.divide(recent, old, out=out, where=(recent > 0) & (old > 0))
    return out - 1.0


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    close = core.as_float(frame.close)
    return {"momentum": momentum(close, int(params["length"]), int(params["skip"]))}


SPEC = IndicatorSpec(
    id="momentum_12_1",
    version=1,
    name="12-1 Momentum",
    short_name="Mom 12-1",
    category="oscillators",
    overlay=False,
    inputs=("close",),
    params=(
        length_param(252, label="Lookback, bars", minimum=2),
        length_param(21, name="skip", label="Skip, bars", minimum=0),
    ),
    outputs=(OutputSpec("momentum", "12-1", "line", "#7E57C2", style={"format": "fraction"}),),
    warmup=lambda p: max(int(p["length"]), int(p["skip"])),
    compute=compute,
    learn_slug="momentum-12-1",
    description="The return from a year ago to a month ago (the last month skipped): the "
    "momentum factor, on daily bars.",
    levels=(0.0,),
    lookback=lambda p: max(int(p["length"]), int(p["skip"])) + 1,
)
