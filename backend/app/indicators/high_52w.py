r"""Nearness to the 52-week high (George and Hwang, 2004): the price over its highest of the last
year.

.. math:: R_t = \frac{C_t}{\max_{0 \le k < n} X_{t-k}}

with :math:`n` = ``length`` (252 daily bars, a year, the current bar included) and :math:`X` the
closes (default, as in the paper's daily closing prices) or the bars' highs (``basis = high``, the
"52-week high" quotes show). :math:`R \le 1` with closes; 1 is a new high. George and Hwang found
that stocks near their 52-week high outperform those far from it, and that this nearness explains
much of the 12-1 momentum profit; the lengths are in bars of the chart. NaN where the high is not
positive. Warm-up :math:`n - 1`.
"""

from __future__ import annotations

import numpy as np

from app.indicators import core
from app.indicators.ma import length_param
from app.indicators.registry import IndicatorSpec, OutputSpec, Params, ParamSpec
from app.models.bars import BarFrame, FloatArray


def nearness(close: FloatArray, peak_of: FloatArray, length: int) -> FloatArray:
    """:math:`C_t / \\max(X_{t-n+1..t})` (``NaN`` for the first ``length - 1`` bars)."""
    peak = core.highest(peak_of, length)
    out = core.nan_like(close)
    with np.errstate(invalid="ignore"):
        np.divide(core.as_float(close), peak, out=out, where=peak > 0)
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    peak_of = frame.high if params["basis"] == "high" else frame.close
    return {"ratio": nearness(frame.close, core.as_float(peak_of), int(params["length"]))}


SPEC = IndicatorSpec(
    id="high_52w",
    version=1,
    name="52-Week High Nearness",
    short_name="52w high",
    category="oscillators",
    overlay=False,
    inputs=("high", "close"),
    params=(
        length_param(252, label="Window, bars"),
        ParamSpec(
            "basis",
            "enum",
            "close",
            "High of",
            options=("close", "high"),
            option_labels=("Closes", "Highs"),
        ),
    ),
    outputs=(OutputSpec("ratio", "Of high", "line", "#00897B", style={"format": "fraction"}),),
    warmup=lambda p: int(p["length"]) - 1,
    compute=compute,
    learn_slug="high-52w",
    description="The price as a share of its highest of the last 52 weeks (100% = a new high); "
    "near the high, stocks did better (George & Hwang 2004).",
    levels=(1.0,),
    lookback=lambda p: int(p["length"]),
)
