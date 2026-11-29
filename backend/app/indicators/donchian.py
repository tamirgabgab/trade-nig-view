r"""Donchian Channels: the highest high and the lowest low of the last ``n`` bars, and their mean.

.. math:: U_t = \max_{0 \le k < n} H_{t-k}, \quad L_t = \min_{0 \le k < n} L^{\text{low}}_{t-k},
   \quad B_t = \tfrac12\,(U_t + L_t)

TradingView's "Donchian Channels" (Pine ``ta.highest(length)``, ``ta.lowest(length)``): the window
includes the current bar, so the close can never be above its own bar's upper channel. A breakout
rule reads the channel of the bars before: the upper channel one bar ago (``ago: 1``). First valid
value at bar ``n - 1``.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, length_lookback
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    n = int(params["length"])
    upper, lower = core.highest(frame.high, n), core.lowest(frame.low, n)
    return {"upper": upper, "basis": (upper + lower) / 2, "lower": lower}


SPEC = IndicatorSpec(
    id="donchian",
    version=1,
    name="Donchian Channels",
    short_name="DC",
    category="bands",
    overlay=True,
    inputs=("high", "low"),
    params=(length_param(20),),
    outputs=(
        OutputSpec("upper", "Upper", "line", "#2962FF", line_width=1),
        OutputSpec("basis", "Basis", "line", "#FF6D00", line_width=1),
        OutputSpec("lower", "Lower", "line", "#2962FF", line_width=1),
    ),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="donchian-channels",
    description="The highest high and lowest low of the last N bars: the range breakouts leave.",
    lookback=length_lookback,
)
