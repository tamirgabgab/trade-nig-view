r"""Drawdown: how far the close is under its highest close of the last :math:`n` bars, in %.

.. math:: D_t = 100\,\Big(\frac{C_t}{\max_{0 \le k < n} C_{t-k}} - 1\Big) \le 0

0 is a new high of the window. It is ``high_52w``'s nearness of closes (:math:`R_t`) read from the
top, :math:`100\,(R_t - 1)`. The peak is the window's and not all of history's, so the value does
not depend on how much history was loaded and alerts can read it; a peak older than :math:`n` bars
is forgotten, which makes a long fall look shallower. ``NaN`` where the peak is not positive.
Default :math:`n = 252` (a year of daily bars). Warm-up :math:`n - 1` bars.
"""

from __future__ import annotations

from app.indicators.high_52w import nearness
from app.indicators.ma import length_param
from app.indicators.registry import MIN_LOOKBACK, IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    return {"drawdown": 100 * (nearness(frame.close, frame.close, int(params["length"])) - 1)}


SPEC = IndicatorSpec(
    id="drawdown",
    version=1,
    name="Drawdown from the Peak",
    short_name="DD",
    category="volatility",
    overlay=False,
    inputs=("close",),
    params=(length_param(252, label="Peak of the last, bars"),),
    outputs=(OutputSpec("drawdown", "Drawdown %", "line", "#F23645"),),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="drawdown",
    description="How far the close is under its highest close of the last 252 bars, in %.",
    levels=(0.0, -10.0, -20.0),
    lookback=lambda p: max(MIN_LOOKBACK, int(p["length"])),
)
