"""QB2a (ADR 0143): covariance, the closed forms, ERC, HRP and the portfolio's VaR against the
scalar-loop golden models (``tests/golden/optimal_models.py``), ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import covariance, frontier, portfolio_risk
from app.backtest.portfolio import erc_weights, hrp_weights
from tests.golden import optimal_models as g

RTOL, ATOL = 1e-9, 1e-12
CASES = [(1, 60, 2), (2, 80, 3), (3, 120, 7), (4, 252, 12)]


def close(got: object, want: object) -> None:
    np.testing.assert_allclose(np.asarray(got), np.asarray(want), rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
def test_the_estimators_match_the_loops(seed: int, t: int, n: int) -> None:
    r = g.returns(seed, t, n)
    close(covariance.sample(r), g.sample(r))
    cov, delta = covariance.ledoit_wolf(r)
    want, want_delta = g.ledoit_wolf(r)
    close(cov, want)
    assert delta == pytest.approx(want_delta, rel=RTOL, abs=ATOL)
    close(covariance.ewma(r, 0.94), g.ewma(r, 0.94))
    close(covariance.ewma(r, 0.8), g.ewma(r, 0.8))


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
def test_the_closed_forms_match_gaussian_elimination(seed: int, t: int, n: int) -> None:
    r = g.returns(seed, t, n)
    cov = covariance.ledoit_wolf(r)[0]
    for mu in (r.mean(axis=0), frontier.bayes_stein(r)[0]):
        s = frontier.scalars(cov, mu)
        want = g.closed_forms(cov.tolist(), mu.tolist(), 3.0)
        close(frontier.min_variance(s), want["min_variance"])
        close(frontier.optimum(s, 3.0), want["optimum"])
        tan = frontier.tangency(s)
        assert (tan is None) == (want["tangency"] is None)
        if tan is not None:
            close(tan, want["tangency"])
    mu, phi = frontier.bayes_stein(r)
    want_mu, want_phi = g.bayes_stein(r)
    close(mu, want_mu)
    assert phi == pytest.approx(want_phi, rel=RTOL)


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
def test_erc_and_hrp_match_the_loops(seed: int, t: int, n: int) -> None:
    r = g.returns(seed, t, n)
    cov = covariance.ledoit_wolf(r)[0]
    names = [f"S{i:02d}" for i in range(n)]
    close(erc_weights(cov), g.erc(cov.tolist()))
    close(hrp_weights(cov, names), g.hrp(cov.tolist(), names))
    sample = covariance.sample(r)  # unshrunk: distinct correlations, a real dendrogram
    close(hrp_weights(sample, names), g.hrp(sample.tolist(), names))


@pytest.mark.parametrize("n", [4, 5, 8])
@pytest.mark.parametrize("rho", [0.3, 0.8])
def test_hrp_of_one_correlation_matches_the_loops(n: int, rho: float) -> None:
    """All the correlations equal (Ledoit-Wolf shrunk the whole way): every distance is a tie, and
    the names decide (ADR 0333)."""
    names = [f"S{i:02d}" for i in range(n)]
    for seed in range(20):
        var = np.random.default_rng(seed).uniform(2e-5, 1e-3, n)  # no square of a float
        cov = rho * np.sqrt(np.outer(var, var))
        np.fill_diagonal(cov, var)
        close(hrp_weights(cov, names), g.hrp(cov.tolist(), names))


@pytest.mark.parametrize(("seed", "t", "n"), CASES)
@pytest.mark.parametrize("level", [0.9, 0.95, 0.99])
def test_the_tails_match_the_loops(seed: int, t: int, n: int, level: float) -> None:
    r = g.returns(seed, t, n)
    cov = covariance.ledoit_wolf(r)[0]
    mu = r.mean(axis=0)
    w = erc_weights(cov)
    got = portfolio_risk.normal(w, mu, cov, level)
    var, es, component = g.var_normal(w.tolist(), mu.tolist(), cov.tolist(), level)
    assert (got.var, got.es) == pytest.approx((var, es), rel=RTOL)
    close(got.component, component)
    sc = portfolio_risk.scenarios(r, 0.94)
    close(sc, g.scenarios(r, 0.94))
    hist = portfolio_risk.historical(w, sc, level)
    assert (hist.var, hist.es) == pytest.approx(
        g.var_historical(w.tolist(), sc.tolist(), level), rel=RTOL
    )
