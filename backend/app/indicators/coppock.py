r"""Coppock Curve (Coppock, 1962): a weighted average of two rates of change, as TradingView's
built-in.

.. math:: \mathrm{CC}_t = \mathrm{WMA}_w\big(\mathrm{ROC}_{l}(x) + \mathrm{ROC}_{s}(x)\big)_t

with :math:`\mathrm{ROC}_r(x)_t = 100\,(x_t / x_{t-r} - 1)`. Coppock built it for monthly bars
(14 and 11 months, a 10-month WMA), as a sign of a market bottom when it turns up below 0; on
daily bars the same lengths are days. Defaults WMA 10, long ROC 14, short ROC 11, close, zero
line. Warm-up :math:`\max(l, s) + w - 1`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    rocs = core.pct_change(x, int(params["long_length"])) + core.pct_change(
        x, int(params["short_length"])
    )
    return {"coppock": core.wma(rocs, int(params["wma_length"]))}


SPEC = IndicatorSpec(
    id="coppock",
    version=1,
    name="Coppock Curve",
    short_name="Coppock",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(
        length_param(10, "wma_length", "WMA length"),
        length_param(14, "long_length", "Long RoC length"),
        length_param(11, "short_length", "Short RoC length"),
        source_param(),
    ),
    outputs=(OutputSpec("coppock", "Coppock", "line", "#2962FF"),),
    warmup=lambda p: max(int(p["long_length"]), int(p["short_length"])) + int(p["wma_length"]) - 1,
    compute=compute,
    learn_slug="coppock",
    description="A weighted average of a 14- and an 11-bar rate of change (built for months).",
    levels=(0.0,),
)
