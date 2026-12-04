"""AG5 (ADR 0095): properties of the expectation band, its simultaneous lower band and the
reliability."""

from __future__ import annotations

import math

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from app.backtest.evaluation import band, reliability, simultaneous
from app.models.bars import FloatArray

_returns = arrays(
    np.float64, st.integers(2, 60), elements=st.floats(-0.2, 0.2, allow_subnormal=False)
)
_paths = arrays(
    np.float64,
    st.tuples(st.integers(1, 80), st.integers(1, 12)),
    elements=st.floats(0.1, 10, allow_subnormal=False),
)


@settings(max_examples=40, deadline=None)
@given(_returns, st.integers(1, 30))
def test_the_points_are_in_order(returns: FloatArray, horizon: int) -> None:
    b = band(returns, horizon, block=3, draws=120)
    assert b is not None
    assert len(b.p5) == horizon
    assert np.all(b.p5 <= b.p50 + 1e-12)
    assert np.all(b.p50 <= b.p95 + 1e-12)


@settings(max_examples=60, deadline=None)
@given(_paths, st.sampled_from([0.05, 0.1, 0.25]))
def test_at_most_alpha_of_the_paths_ever_cross(paths: FloatArray, alpha: float) -> None:
    lower = simultaneous(paths, alpha)
    crossed = np.any(paths < lower, axis=1)
    assert crossed.sum() <= math.floor(alpha * len(paths))
    # never above the pointwise order statistic the same share allows
    allowed = min(math.floor(alpha * len(paths)), len(paths) - 1)
    assert np.all(lower <= np.sort(paths, axis=0)[allowed])


@settings(max_examples=60, deadline=None)
@given(_paths)
def test_a_longer_record_never_raises_the_band(paths: FloatArray) -> None:
    if paths.shape[1] < 2:
        return
    shorter = simultaneous(paths[:, :-1])
    assert np.all(simultaneous(paths)[:-1] <= shorter)


@settings(max_examples=40, deadline=None)
@given(arrays(np.float64, st.integers(1, 200), elements=st.floats(0, 1)), st.integers(0, 2**31))
def test_reliability_counts_every_forecast(f: FloatArray, seed: int) -> None:
    o = (np.random.default_rng(seed).random(len(f)) < 0.5).astype(np.float64)
    r = reliability(f, o)
    assert sum(r.count) == len(f) == r.n
    assert 0 <= r.brier <= 1
    assert r.brier_base <= 0.25 + 1e-12
