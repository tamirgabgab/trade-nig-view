r"""Price: one field of the bar (or an average of fields) as a line over the chart.

.. math:: y_t = x_t, \quad x \in \{O, H, L, C, \tfrac{H+L}{2}, \tfrac{H+L+C}{3},
   \tfrac{O+H+L+C}{4}, \tfrac{H+L+2C}{4}\}

The simplest indicator: no smoothing, no warm-up, the value at bar t is bar t's own field.
Added with several of them (one per source, or the same source on compared symbols' charts),
the chart shows only the fields chosen. TradingView has no such indicator (a "Price" study is
its ``plot(source)``); default source close.
"""

from __future__ import annotations

from app.indicators import core
from app.indicators.ma import source_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    return {"price": core.source(frame, str(params["source"]))}


SPEC = IndicatorSpec(
    id="price",
    version=1,
    name="Price",
    short_name="Price",
    category="structure",
    overlay=True,
    inputs=("open", "high", "low", "close"),
    params=(source_param(),),
    outputs=(OutputSpec("price", "Price", "line", "#2962FF"),),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="price",
    description="One field of the bar (open, high, low, close or an average) as a line.",
    lookback=lambda _p: 0,
)
