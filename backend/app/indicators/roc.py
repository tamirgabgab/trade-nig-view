r"""Rate of Change: the percent move of the source over the last :math:`n` bars.

.. math:: \mathrm{ROC}_t = 100\,\left(\frac{x_t}{x_{t-n}} - 1\right)

(TradingView writes it :math:`100\,(x_t - x_{t-n}) / x_{t-n}`, the same number to the last bit or
two). ``NaN`` for the first :math:`n` bars and where :math:`x_{t-n} = 0`. One function with the
expressions' ``pct(x, k)`` (``core.pct_change``). TradingView defaults: length 9, close, a zero
line. Warm-up :math:`n`.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import length_param, source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    x = core.source(frame, str(params["source"]))
    return {"roc": core.pct_change(x, int(params["length"]))}


SPEC = IndicatorSpec(
    id="roc",
    version=1,
    name="Rate of Change",
    short_name="ROC",
    category="oscillators",
    overlay=False,
    inputs=("open", "high", "low", "close"),
    params=(length_param(9), source_param()),
    outputs=(OutputSpec("roc", "ROC", "line", "#2962FF"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="roc",
    description="The percent change of the price over the last n bars.",
    levels=(0.0,),
)
