r"""Rolling correlation with a benchmark (QB6, ADR 0150): how closely the symbol's moves follow it.

Over the last :math:`w` log returns (``length``, 60) of the symbol, :math:`y`, and of the
benchmark on the same bars, :math:`m` (Pearson, population sums):

.. math::
    \rho_t = \frac{\sum_k \tilde y_k \tilde m_k}{\sqrt{\sum_k \tilde y_k^2 \sum_k \tilde m_k^2}}

(``sectors.rolling_correlation``, the Sectors view's own). 1 always the same way, 0 unrelated,
-1 opposite. NaN with a missing return in the window and where either did not move. Beta is
:math:`\rho\,\sigma_y/\sigma_m`: a high beta with a low correlation is a volatile symbol, not one
that follows the benchmark. Warm-up :math:`w`.
"""

from __future__ import annotations

from app.analysis.sectors import log_returns, rolling_correlation
from app.indicators import benchmark
from app.indicators.core import as_float, nan_like
from app.indicators.ma import length_param
from app.indicators.registry import ComputeFn, IndicatorSpec, OutputSpec, Params, PeerFrames
from app.models.bars import BarFrame, FloatArray


def compute(frame: BarFrame, params: Params) -> dict[str, FloatArray]:
    """No benchmark bars: no value."""
    return run(frame, params, None)


def run(frame: BarFrame, params: Params, frames: PeerFrames | None) -> dict[str, FloatArray]:
    other = benchmark.aligned(frame, frames, params)
    if other is None:
        return {"corr": nan_like(frame.close)}
    y, m = log_returns(as_float(frame.close)), log_returns(other)
    return {"corr": rolling_correlation(y, m, int(params["length"]))}


def with_peers(frames: PeerFrames) -> ComputeFn:
    return lambda frame, params: run(frame, params, frames)


SPEC = IndicatorSpec(
    id="corr_vs",
    version=1,
    name="Rolling Correlation",
    short_name="Corr",
    category="benchmark",
    overlay=False,
    inputs=("close",),
    params=(benchmark.benchmark_param(), length_param(60, label="Window, bars", minimum=2)),
    outputs=(OutputSpec("corr", "Correlation", "line", "#7E57C2"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="corr-vs",
    description="How closely the symbol's moves follow the benchmark's (1 = always, 0 = "
    "unrelated; log returns, 60 bars).",
    levels=(-1.0, 0.0, 1.0),
    lookback=lambda p: int(p["length"]) + 1,
    for_symbol=benchmark.for_symbol,
    peers=benchmark.peers,
    with_peers=with_peers,
)
