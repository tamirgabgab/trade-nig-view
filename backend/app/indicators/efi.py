r"""Elder Force Index: an EMA of the close's change times the volume.

.. math:: \mathrm{EFI}_t = \mathrm{EMA}_n\big((C_t - C_{t-1})\,V_t\big)

(TradingView's built-in, ``ta.ema(ta.change(close) * volume, length)``; default length 13, a zero
line). Bar 0 has no change, so the EMA (``core.ema``, SMA seed) starts on bar 1 and its first value
is bar :math:`n`. A big move on heavy volume pushes it far from 0; a move on thin volume barely
moves it. On a symbol without volume every force is 0. Warm-up :math:`n`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    close = core.as_float(frame.close)
    force = core.nan_like(close)
    force[1:] = np.diff(close) * core.as_float(frame.volume)[1:]
    return {"efi": core.ema(force, int(params["length"]))}


SPEC = IndicatorSpec(
    id="efi",
    version=1,
    name="Elder Force Index",
    short_name="EFI",
    category="volume",
    overlay=False,
    inputs=("close", "volume"),
    params=(length_param(13),),
    outputs=(OutputSpec("efi", "EFI", "line", "#F44336", style={"format": "volume"}),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="efi",
    description="An average of each bar's price change times its volume: the force behind a move.",
    levels=(0.0,),
    needs_volume=lambda _p: True,
)
