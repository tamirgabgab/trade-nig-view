r"""Klinger Volume Oscillator, as TradingView's built-in: signed volume's fast EMA minus its slow.

Each bar's volume takes the sign of its typical price's change (an unchanged one counts as a
rise), then:

.. math:: s_t = \begin{cases} +V_t & p_t \ge p_{t-1} \\ -V_t & p_t < p_{t-1} \end{cases}, \quad
   p_t = \tfrac13 (H_t + L_t + C_t)

.. math:: \mathrm{KVO}_t = \mathrm{EMA}_f(s)_t - \mathrm{EMA}_s(s)_t, \qquad
   \mathrm{Signal}_t = \mathrm{EMA}_g(\mathrm{KVO})_t

(``sv = ta.change(hlc3) >= 0 ? volume : -volume``; ``core.ema``, SMA seed). This is TradingView's
simplification, not Klinger's 1997 volume force with its trend, daily and cumulative measurement.
Bar 0 has no change: we leave it out, so the EMAs start on bar 1 (Pine's ``na >= 0`` is false and
counts it as -V; the difference fades within a few dozen bars). Defaults fast 34, slow 55, signal
13, a zero line. Warm-up: KVO :math:`\max(f, s)`, the signal :math:`\max(f, s) + g - 1`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    p = core.source(frame, "hlc3")
    volume = core.as_float(frame.volume)
    signed = core.nan_like(p)
    signed[1:] = np.where(np.diff(p) >= 0, volume[1:], -volume[1:])
    kvo = core.ema(signed, int(params["fast_length"])) - core.ema(
        signed, int(params["slow_length"])
    )
    return {"kvo": kvo, "signal": core.ema(kvo, int(params["signal_length"]))}


def _line_warmup(params: Params) -> int:
    return max(int(params["fast_length"]), int(params["slow_length"]))


SPEC = IndicatorSpec(
    id="klinger",
    version=1,
    name="Klinger Oscillator",
    short_name="KVO",
    category="volume",
    overlay=False,
    inputs=("high", "low", "close", "volume"),
    params=(
        length_param(34, "fast_length", "Fast length"),
        length_param(55, "slow_length", "Slow length"),
        length_param(13, "signal_length", "Signal length"),
    ),
    outputs=(
        OutputSpec("kvo", "KVO", "line", "#2962FF", style={"format": "volume"}),
        OutputSpec("signal", "Signal", "line", "#43A047", style={"format": "volume"}),
    ),
    warmup=lambda p: _line_warmup(p) + int(p["signal_length"]) - 1,
    compute=compute,
    learn_slug="klinger",
    description="Volume signed by the typical price's direction: a fast average minus a slow one.",
    levels=(0.0,),
    needs_volume=lambda _p: True,
)
