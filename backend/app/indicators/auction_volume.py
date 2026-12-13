r"""Auction volume: the share of a day's volume that traded in its opening and closing auctions.

With :math:`O_t` and :math:`C_t` the sizes of the listing exchange's opening and closing auction
prints of day t (``app.data.auctions``) and :math:`V_t` the day's volume:

.. math::
    \text{open}_t = 100\,\frac{O_t}{V_t}, \qquad \text{close}_t = 100\,\frac{C_t}{V_t}

A measure of liquidity at the two ends of the day: the larger the closing share, the more of the
day's trading meets at the close (index funds, market-on-close orders), and the less an order
there moves the price. The sizes and the volume are split-adjusted alike, so the share is free of
splits.

``NaN`` wherever a day's auction is not stored (a symbol without auctions: Tel Aviv, indices,
futures, currencies; a day before 2016 or not downloaded yet), on bars that are not daily (an
intraday bar holds a part of the day, a weekly one several auctions), and where the volume is 0.
Never a made-up value. No warm-up.
"""

from __future__ import annotations

import numpy as np

from app.data.auctions import CLOSE_SIZE, OPEN_SIZE
from app.indicators import core
from app.indicators.registry import IndicatorSpec, OutputSpec, Params
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, _params: Params) -> dict[str, FloatArray]:
    nan = core.nan_like(frame.close)
    if frame.auction is None:
        return {"open": nan, "close": nan.copy()}
    v = frame.volume
    with np.errstate(divide="ignore", invalid="ignore"):
        share = {
            name: np.where(v > 0, 100 * frame.auction[:, col] / v, np.nan)
            for name, col in (("open", OPEN_SIZE), ("close", CLOSE_SIZE))
        }
    return share


SPEC = IndicatorSpec(
    id="auction_volume",
    higher_interval=False,
    version=1,
    name="Auction Volume (opening and closing share of the day)",
    short_name="Auction",
    category="volume",
    overlay=False,
    inputs=("volume",),
    params=(),
    outputs=(
        OutputSpec("open", "Opening auction %", "line", "#2962FF", line_width=1),
        OutputSpec("close", "Closing auction %", "line", "#FF6D00", line_width=1),
    ),
    warmup=lambda _p: 0,
    compute=compute,
    learn_slug="auction-volume",
    description="The opening and the closing auction's share of the day's volume, in percent: "
    "daily bars of US stocks and ETFs whose auctions are downloaded (from 2016).",
    lookback=lambda _p: 0,
)
