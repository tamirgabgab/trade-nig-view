r"""Rotation against a benchmark (LK5, ADR 0214): the two numbers of the Sectors page's map
bar by bar, by its own function (``app.analysis.sectors.rotation``, where the formulas are derived).

With :math:`R_t = P_t / B_t`, the close over the benchmark's on the same bar:

.. math::

    X_t = 100 \cdot \frac{R_t}{\mathrm{EMA}_n(R)_t}, \qquad
    Y_t = 100 \cdot \frac{X_t}{\mathrm{EMA}_m(X)_t}

:math:`X` is the relative strength (``strength``, :math:`n = 63`) and :math:`Y` the relative
momentum (``momentum``, :math:`m = 21`). ``quadrant`` is where the pair stands around (100, 100),
100 counting as above:

.. math::

    Q_t = \begin{cases}
      1 & X \ge 100,\ Y \ge 100 \ \text{(leading)} \\
      2 & X \ge 100,\ Y < 100 \ \text{(weakening)} \\
      3 & X < 100,\ Y < 100 \ \text{(lagging)} \\
      4 & X < 100,\ Y \ge 100 \ \text{(improving)}
    \end{cases}

numbered clockwise, the usual order. ``normalized`` divides both distances from 100 by
:math:`\sigma_t = 100\,\mathrm{std}_n(\ln(R_t / R_{t-1}))`, so symbols of different volatility
compare; it never changes the quadrant.

Warm-up: :math:`X` from bar :math:`n - 1` (:math:`n` normalised), :math:`Y` and :math:`Q` from bar
:math:`n + m - 2` (:math:`m \ge 2`, so never before :math:`n`), counted in the bars both have.
A bar the benchmark lacks is NaN and is passed over, not a gap the averages start again after: on
an intraday chart a coin has 24 bars a day and SPY 7.
"""

from __future__ import annotations

import numpy as np

from app.analysis.sectors import MOMENTUM_LENGTH, STRENGTH_LENGTH, rotation
from app.indicators import benchmark
from app.indicators.core import as_float, nan_like
from app.indicators.ma import ma_lookback
from app.indicators.registry import (
    ComputeFn,
    IndicatorSpec,
    OutputSpec,
    Params,
    ParamSpec,
    PeerFrames,
)
from app.models.bars import BarFrame, FloatArray


def quadrants(x: FloatArray, y: FloatArray) -> FloatArray:
    """:math:`Q_t`, ``sectors.quadrant`` as a number a bar; NaN while either value is."""
    out = np.where(x >= 100, np.where(y >= 100, 1.0, 2.0), np.where(y >= 100, 4.0, 3.0))  # noqa: PLR2004
    out[np.isnan(x) | np.isnan(y)] = np.nan
    return out


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    """No benchmark bars: no value."""
    return run(frame, params, None)


def run(frame: BarFrame, params: Params, frames: PeerFrames | None) -> dict[str, FloatArray]:
    other = benchmark.aligned(frame, frames, params)
    if other is None:
        return {name: nan_like(frame.close) for name in ("strength", "momentum", "quadrant")}
    x, y = nan_like(other), nan_like(other)
    both = ~np.isnan(other)
    x[both], y[both] = rotation(
        as_float(frame.close)[both],
        other[both],
        int(params["strength"]),
        int(params["momentum"]),
        bool(params["normalized"]),
    )
    return {"strength": x, "momentum": y, "quadrant": quadrants(x, y)}


def with_peers(frames: PeerFrames) -> ComputeFn:
    return lambda frame, params: run(frame, params, frames)


SPEC = IndicatorSpec(
    id="rotation",
    version=1,
    name="Rotation",
    short_name="Rotation",
    category="benchmark",
    overlay=False,
    inputs=("close",),
    params=(
        benchmark.benchmark_param(),
        # The map's ranges (``GET /sectors/rotation``).
        ParamSpec("strength", "int", STRENGTH_LENGTH, "Strength over", min=5, max=252, step=1),
        ParamSpec("momentum", "int", MOMENTUM_LENGTH, "Momentum over", min=2, max=126, step=1),
        ParamSpec("normalized", "bool", False, "In the symbol's own moves"),
    ),
    outputs=(
        OutputSpec("strength", "Strength", "line", "#2962FF"),
        OutputSpec("momentum", "Momentum", "line", "#F57C00"),
        OutputSpec(
            "quadrant",
            "Quadrant (1 leading, 2 weakening, 3 lagging, 4 improving)",
            "line",
            "#787B86",
            style={"display": "legend"},
        ),
    ),
    warmup=lambda p: int(p["strength"]) + int(p["momentum"]) - 2,
    compute=compute,
    learn_slug="relative-rotation",
    description="How strong the symbol is against a benchmark and whether that strength grows, "
    "both around 100, and the quadrant they make.",
    levels=(100.0,),
    # Five times: a coin's hours hold about one of SPY's in five.
    lookback=lambda p: (
        5 * (ma_lookback("ema", int(p["strength"])) + ma_lookback("ema", int(p["momentum"])))
    ),
    for_symbol=benchmark.for_symbol,
    peers=benchmark.peers,
    with_peers=with_peers,
)
