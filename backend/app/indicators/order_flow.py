r"""Order flow: the volume that bought against the volume that sold, and their imbalance.

Each price-setting trade of a bar is a buy or a sell by the quote in force at its time
(``app.data.order_flow``: above the midpoint a buy, below it a sell, at it the tick test). With
:math:`B_t`, :math:`S_t` and :math:`U_t` the buy, sell and unclassified volume of bar t, over the
last n bars:

.. math::
    B^{(n)}_t = \sum_{k=0}^{n-1} B_{t-k}, \qquad S^{(n)}_t = \sum_{k=0}^{n-1} S_{t-k}, \qquad
    U^{(n)}_t = \sum_{k=0}^{n-1} U_{t-k}

.. math::
    \text{imbalance}_t = 100\,\frac{B^{(n)}_t - S^{(n)}_t}{B^{(n)}_t + S^{(n)}_t}, \qquad
    \text{unclassified}_t = 100\,\frac{U^{(n)}_t}{B^{(n)}_t + S^{(n)}_t + U^{(n)}_t}

The sell volume is drawn below zero. The imbalance runs from -100 (every classified share sold)
to +100 (every one bought) and is ``NaN`` when none was classified; the unclassified share is of
the bar's whole volume (odd lots, auction prints, late reports and trades the tick test could not
place).

``NaN`` wherever a bar of the window has no order flow: a symbol not marked for it, a bar whose
trades are not downloaded yet, a bar outside the regular session, a daily bar. Never a made-up
value. Warm-up :math:`n - 1`.
"""

from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray

BUY, SELL = "#089981", "#F23645"


def _sum(x: FloatArray, n: int) -> FloatArray:
    """The sum of the last n values (``NaN`` in warm-up and where one of them is)."""
    out = core.nan_like(x)
    if len(x) >= n:
        out[n - 1 :] = sliding_window_view(x, n).sum(axis=1)
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    nan = core.nan_like(frame.close)
    if frame.flow is None:
        return {"buy": nan, "sell": nan.copy(), "imbalance": nan.copy(), "unclassified": nan.copy()}
    buy, sell, other = (_sum(frame.flow[:, k], int(params["length"])) for k in range(3))
    with np.errstate(divide="ignore", invalid="ignore"):
        imbalance = np.where(buy + sell > 0, 100 * (buy - sell) / (buy + sell), np.nan)
        total = buy + sell + other
        unclassified = np.where(total > 0, 100 * other / total, np.nan)
    # (0 - sell, not -sell: a bar without a sale reads 0, not -0.)
    return {"buy": buy, "sell": 0.0 - sell, "imbalance": imbalance, "unclassified": unclassified}


SPEC = IndicatorSpec(
    id="order_flow",
    higher_interval=False,
    version=1,
    name="Order Flow (buy against sell volume)",
    short_name="Flow",
    category="volume",
    overlay=False,
    inputs=("volume",),
    params=(length_param(1),),
    outputs=(
        OutputSpec(
            "buy",
            "Buy volume",
            "histogram",
            BUY,
            style={"price_scale": "volume", "up": BUY, "up_weak": BUY},
        ),
        OutputSpec(
            "sell",
            "Sell volume",
            "histogram",
            SELL,
            style={"price_scale": "volume", "down": SELL, "down_weak": SELL},
        ),
        OutputSpec("imbalance", "Imbalance %", "line", "#2962FF", line_width=1),
        OutputSpec("unclassified", "Unclassified %", "line", "#787B86", line_width=1),
    ),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="order-flow",
    description="Buy and sell volume of each bar, classified against the quote, and their "
    "imbalance in percent. Only for the symbols whose order flow is downloaded.",
    levels=(0.0,),
    intraday_only=True,
)
