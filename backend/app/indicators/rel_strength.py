r"""Relative strength against a benchmark (QB6, ADR 0152): the symbol's price over the benchmark's,
or that ratio's slope.

.. math:: RS_t = \frac{P_t}{B_t}

on the chart's bars (the benchmark's close on the same bar; NaN where either is not positive).
Not rebased to 100 at the first bar, so a value does not depend on where the loaded history
starts. A rising line: the symbol is beating the benchmark. ``show = slope`` draws instead the
ratio's trend over the last :math:`w` bars (``slope_length``, 63, the Sectors view's
``sectors.trend``): the change of the least-squares line through :math:`\ln RS` across the window,

.. math::
    T_t = e^{\,b_t (w-1)} - 1, \qquad
    b_t = \frac{\sum_k (k - \bar k)\ln RS_{t-w+1+k}}{\sum_k (k - \bar k)^2}

as a fraction (0.05: the symbol gained 5 % on the benchmark over the window, by the fitted line).
Warm-up: 0 for the ratio, :math:`w - 1` for the slope.
"""

from __future__ import annotations

import numpy as np

from app.analysis.sectors import trend
from app.indicators import benchmark
from app.indicators.core import as_float, nan_like
from app.indicators.ma import length_param
from app.indicators.registry import (
    ComputeFn,
    IndicatorSpec,
    OutputSpec,
    Params,
    ParamSpec,
    PeerFrames,
)
from app.models.bars import BarFrame, FloatArray


def ratio(price: FloatArray, other: FloatArray) -> FloatArray:
    """:math:`P_t / B_t`, NaN where either is not positive (or the benchmark has no bar)."""
    out = nan_like(price)
    with np.errstate(invalid="ignore"):
        np.divide(price, other, out=out, where=(price > 0) & (other > 0))
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    """No benchmark bars: no value."""
    return run(frame, params, None)


def run(frame: BarFrame, params: Params, frames: PeerFrames | None) -> dict[str, FloatArray]:
    other = benchmark.aligned(frame, frames, params)
    empty = nan_like(frame.close)
    if other is None:
        return {"ratio": empty, "slope": empty.copy()}
    rs = ratio(as_float(frame.close), other)
    if params["show"] == "slope":
        return {"ratio": empty, "slope": trend(rs, int(params["slope_length"]))}
    return {"ratio": rs, "slope": empty}


def with_peers(frames: PeerFrames) -> ComputeFn:
    return lambda frame, params: run(frame, params, frames)


SPEC = IndicatorSpec(
    id="rel_strength",
    version=1,
    name="Relative Strength",
    short_name="RS",
    category="benchmark",
    overlay=False,
    inputs=("close",),
    params=(
        benchmark.benchmark_param(),
        ParamSpec(
            "show",
            "enum",
            "ratio",
            "Show",
            options=("ratio", "slope"),
            option_labels=("The ratio", "Its slope"),
        ),
        length_param(63, name="slope_length", label="Slope window, bars", minimum=2),
    ),
    outputs=(
        OutputSpec("ratio", "RS", "line", "#F57C00"),
        OutputSpec("slope", "RS slope", "line", "#F57C00", style={"format": "fraction"}),
    ),
    warmup=lambda p: int(p["slope_length"]) - 1 if p["show"] == "slope" else 0,
    compute=compute,
    learn_slug="rel-strength",
    description="The symbol's price over the benchmark's (rising = beating it), or the slope of "
    "that ratio over 63 bars.",
    lookback=lambda p: int(p["slope_length"]),
    for_symbol=benchmark.for_symbol,
    peers=benchmark.peers,
    with_peers=with_peers,
)
