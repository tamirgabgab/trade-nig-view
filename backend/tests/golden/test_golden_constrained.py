"""QB2b (ADR 0145): the constrained solvers against the enumeration golden models
(``tests/golden/constrained_models.py``), ``rtol=1e-9, atol=1e-12``, on covariances where the
constraints bind and where they do not."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import constrained, covariance
from tests.golden import constrained_models as g
from tests.golden.optimal_models import returns

RTOL, ATOL = 1e-9, 1e-12
CASES = [(1, 60, 2), (2, 80, 3), (3, 120, 4), (4, 252, 5)]


def close(got: object, want: object) -> None:
    np.testing.assert_allclose(np.asarray(got), np.asarray(want), rtol=RTOL, atol=ATOL)


def problem(seed: int, t: int, n: int) -> tuple[np.ndarray, np.ndarray]:
    """A sample covariance with a common factor and uneven volatilities (minimum variance shorts
    some, so the limits bind), and a mean."""
    base = returns(seed, t, n)
    r = (base + 1.5 * base[:, :1]) * np.linspace(0.5, 3.0, n)
    return covariance.sample(r), r.mean(axis=0)


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
@pytest.mark.parametrize("cap", [1.0, 0.45, 0.3])
@pytest.mark.parametrize("lam", [np.inf, 3.0, 0.5])
def test_capped_matches_the_enumeration(seed: int, t: int, n: int, cap: float, lam: float) -> None:
    cov, mu = problem(seed, t, n)
    q = constrained.frontier_q(mu, lam)
    got = constrained.capped(cov, q, cap)
    assert got.exact
    close(got.w, g.capped(cov.tolist(), q.tolist(), cap))


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
@pytest.mark.parametrize("cost", [0.05, 0.5, 2.0])
@pytest.mark.parametrize("above", [False, True])
def test_the_turnover_cost_matches_the_enumeration(
    seed: int, t: int, n: int, cost: float, above: bool
) -> None:
    """``above``: the weights held have drifted over the cap (the walk's case)."""
    cov, mu = problem(seed, t, n)
    k = cost * float(np.diag(cov).mean())  # in the covariance's units: some weights stay at p
    q = constrained.frontier_q(mu, 3.0)
    p = np.random.default_rng(seed).dirichlet(np.ones(n))
    if above:
        p = np.r_[0.7, 0.3 * p[1:] / p[1:].sum()]
    cap = 0.5 if above else max(0.6, float(p.max()))
    got = constrained.capped(cov, q, cap, p, k)
    assert got.exact
    close(got.w, g.capped(cov.tolist(), q.tolist(), cap, p.tolist(), k))


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
@pytest.mark.parametrize("delta", [1.0, 1.3, 1.6, 3.0])
@pytest.mark.parametrize("lam", [np.inf, 3.0])
def test_the_l1_limit_matches_the_enumeration(
    seed: int, t: int, n: int, delta: float, lam: float
) -> None:
    cov, mu = problem(seed, t, n)
    q = constrained.frontier_q(mu, lam)
    got = constrained.l1_limited(cov, q, delta)
    assert got.exact
    want = (
        g.capped(cov.tolist(), q.tolist(), 1.0)
        if delta == 1.0
        else g.l1_limited(cov.tolist(), q.tolist(), delta)
    )
    close(got.w, want)


@pytest.mark.parametrize(("seed", "t", "n"), [(1, 30, 2), (2, 40, 2), (3, 30, 3), (4, 45, 3)])
@pytest.mark.parametrize("cap", [1.0, 0.6, 0.4])
def test_mad_matches_every_vertex(seed: int, t: int, n: int, cap: float) -> None:
    r = returns(seed, t, n) * np.linspace(0.6, 2.5, n)
    got = constrained.mad(r, cap)
    assert got.exact
    _, want = g.mad(r.tolist(), cap)
    assert constrained.mad_of(r, got.w) == pytest.approx(want, rel=RTOL, abs=ATOL)
    assert g.mad_value(r.tolist(), got.w.tolist()) == pytest.approx(want, rel=RTOL, abs=ATOL)
