r"""Rolling beta against a benchmark (QB6, ADR 0150): how much the symbol moves for each 1 % of the
benchmark's move.

Over the last :math:`w` log returns (``length``, 60) of the symbol, :math:`y_t = \ln(P_t/P_{t-1})`,
and of the benchmark on the same bars, :math:`m_t`:

.. math:: \beta_t = \frac{\sum_k \tilde y_k \tilde m_k}{\sum_k \tilde m_k^2}, \qquad
          \tilde y = y - \bar y, \quad \tilde m = m - \bar m

the least-squares slope of :math:`y` on :math:`m` with an intercept (``benchmark.rolling_beta``).
1 moves with the benchmark, 2 twice as much, 0 not with it. NaN with a missing return in the
window (a bar the benchmark does not have) and where the benchmark did not move. The benchmark is
a param (``benchmark.benchmark_param``; ``auto`` = the sector ETF, else SPY). Warm-up :math:`w`
(bar 0 has no return).
"""

from __future__ import annotations

from app.analysis.sectors import log_returns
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
        return {"beta": nan_like(frame.close)}
    y, m = log_returns(as_float(frame.close)), log_returns(other)
    return {"beta": benchmark.rolling_beta(y, m, int(params["length"]))}


def with_peers(frames: PeerFrames) -> ComputeFn:
    return lambda frame, params: run(frame, params, frames)


SPEC = IndicatorSpec(
    id="beta_vs",
    version=1,
    name="Rolling Beta",
    short_name="Beta",
    category="benchmark",
    overlay=False,
    inputs=("close",),
    params=(benchmark.benchmark_param(), length_param(60, label="Window, bars", minimum=2)),
    outputs=(OutputSpec("beta", "Beta", "line", "#2962FF"),),
    warmup=lambda p: int(p["length"]),
    compute=compute,
    learn_slug="beta-vs",
    description="How much the symbol moves for each 1% of the benchmark's move (log returns, "
    "60 bars).",
    levels=(0.0, 1.0),
    lookback=lambda p: int(p["length"]) + 1,
    for_symbol=benchmark.for_symbol,
    peers=benchmark.peers,
    with_peers=with_peers,
)
