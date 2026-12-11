"""Property tests of QB2b (ADR 0145): whatever the returns, every constrained portfolio keeps
its budget and its limits, a tighter limit never lowers the variance, the style weights are a
long-only mix, the walk reads no return after its day, and the costs come off only on the days
the book trades."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import constrained, covariance, etf_lab, optimal
from tests.golden.optimal_models import returns

SEEDS = st.integers(0, 2**32 - 1)
SIZES = st.integers(2, 8)
WINDOW, HOLD = 40, 10


def inputs(n: int, t: int) -> optimal.Inputs:
    return optimal.Inputs(
        [f"S{i}" for i in range(n)], "ledoit_wolf", 0.94, 3.0, "bayes_stein", np.full((t, n), 0.01)
    )


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, st.floats(0.05, 1.0), st.floats(1.0, 3.0), st.floats(0.0, 3.0))
def test_every_portfolio_keeps_its_budget_and_limits(
    seed: int, n: int, cap: float, delta: float, tau: float
) -> None:
    r = returns(seed, 120, n) * np.linspace(0.5, 2.0, n)
    fitted = etf_lab.moments(r, 119, inputs(n, 120))
    limits = etf_lab.Limits(cap, delta, 1.0, tau)
    for method in etf_lab.CONSTRAINED:
        w = etf_lab.weights(method, r, fitted, limits, 3.0, None)
        assert w is not None
        assert abs(w.sum() - 1) < 1e-9, method
        if method in ("equal", "capped", "turnover", "mad"):
            assert (w >= -1e-12).all(), method
            assert (w <= max(cap, 1 / n) + 1e-9).all(), method
        if method == "l1":
            assert np.abs(w).sum() <= delta + 1e-9


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES)
def test_a_tighter_limit_never_lowers_the_variance(seed: int, n: int) -> None:
    cov = covariance.sample(returns(seed, 120, n) * np.linspace(0.5, 2.0, n))
    var = [
        float(w @ cov @ w) for w in (constrained.l1_limited(cov, None, d).w for d in (3, 2, 1.5, 1))
    ]
    assert all(a <= b * (1 + 1e-9) + 1e-15 for a, b in zip(var, var[1:], strict=False))
    var = [float(w @ cov @ w) for w in (constrained.capped(cov, cap=c).w for c in (1, 0.6, 0.4))]
    assert all(a <= b * (1 + 1e-9) + 1e-15 for a, b in zip(var, var[1:], strict=False))


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES)
def test_the_style_weights_are_a_long_only_mix(seed: int, n: int) -> None:
    r = returns(seed, 120, n)
    w, r2 = etf_lab.style_weights(r, returns(seed + 1, 120, 1)[:, 0])
    assert abs(w.sum() - 1) < 1e-12
    assert (w >= 0).all()
    assert r2 <= 1


@settings(max_examples=20, deadline=None)
@given(SEEDS, st.integers(2, 5), st.integers(WINDOW + 1, 150), st.sampled_from(etf_lab.AGAINST))
def test_the_walk_reads_no_return_after_its_day(
    seed: int, n: int, cut: int, method: etf_lab.Method
) -> None:
    r = returns(seed, 160, n)
    bench = r.mean(axis=1)
    later = r.copy()
    later[cut:] = returns(seed + 1, 160 - cut, n)  # another future
    x = inputs(n, 160)
    a, b = (
        etf_lab.walk(v, [method], WINDOW, HOLD, WINDOW, 252, x, etf_lab.DEFAULTS, 0.0005, bench)[
            method
        ]
        for v in (r, later)
    )
    np.testing.assert_array_equal(a.returns[: cut - WINDOW], b.returns[: cut - WINDOW])


@settings(max_examples=20, deadline=None)
@given(SEEDS, st.integers(2, 5))
def test_the_costs_come_off_on_the_trading_days_only(seed: int, n: int) -> None:
    r = returns(seed, 160, n)
    x = inputs(n, 160)
    free, paid = (
        etf_lab.walk(r, ["capped"], WINDOW, HOLD, WINDOW, 252, x, etf_lab.DEFAULTS, c)["capped"]
        for c in (0.0, 0.001)
    )
    gap = free.returns - paid.returns
    days = np.arange(len(gap))
    assert (gap[days % HOLD != 0] == 0).all()
    assert (gap >= 0).all()
    assert gap[0] == 0  # the first estimate is bought for free
    np.testing.assert_allclose(gap.sum(), paid.cost * (160 - WINDOW) / 252, rtol=1e-9)
