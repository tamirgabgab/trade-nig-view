r"""Chaikin Oscillator: a fast EMA of the A/D line minus a slow one.

.. math:: \mathrm{CO}_t = \mathrm{EMA}_f(\mathrm{AD})_t - \mathrm{EMA}_s(\mathrm{AD})_t

with the A/D line of ``app.indicators.accdist`` and the EMAs of ``core.ema`` (SMA seed, as every
EMA here). TradingView's built-in (``ta.ema(ta.accdist, short) - ta.ema(ta.accdist, long)``);
defaults fast 3, slow 10, a zero line. The A/D line's level depends on where the history starts,
but a constant added to it cancels in the difference, so the oscillator does not (only the seed's
fading error does). TA-Lib's ``ADOSC`` seeds both EMAs with the first A/D value instead: the two
agree once the seeds have faded. Warm-up :math:`\max(f, s) - 1`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.accdist import accdist
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    ad = accdist(frame)
    fast = core.ema(ad, int(params["fast_length"]))
    slow = core.ema(ad, int(params["slow_length"]))
    return {"osc": fast - slow}


SPEC = IndicatorSpec(
    id="chaikin_osc",
    version=1,
    name="Chaikin Oscillator",
    short_name="Chaikin Osc",
    category="volume",
    overlay=False,
    inputs=("high", "low", "close", "volume"),
    params=(
        length_param(3, "fast_length", "Fast length"),
        length_param(10, "slow_length", "Slow length"),
    ),
    outputs=(OutputSpec("osc", "Chaikin Osc", "line", "#EC407A", style={"format": "volume"}),),
    warmup=lambda p: max(int(p["fast_length"]), int(p["slow_length"])) - 1,
    compute=compute,
    learn_slug="chaikin-oscillator",
    description="A fast average of the A/D line minus a slow one: the A/D line's momentum.",
    levels=(0.0,),
    needs_volume=lambda _p: True,
)
