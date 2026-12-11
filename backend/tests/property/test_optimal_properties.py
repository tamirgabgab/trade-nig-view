"""Property tests of QB2a (ADR 0143): whatever the returns, every covariance is symmetric and
positive semi-definite, every portfolio's weights add up to 1, ERC's risk contributions are
equal, the components add up to the VaR and the ES, the order of the symbols changes nothing but
the order, minimum variance has the least variance, the optimum tends to it as lambda grows, and
a covariance weight at an entry reads nothing from its day on."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import covariance, frontier, optimal, portfolio_risk
from app.backtest.portfolio import (
    AGENT_CAP,
    by_covariance,
    erc_weights,
    hrp_weights,
    risk_contributions,
)
from tests.golden.optimal_models import returns

SEEDS = st.integers(0, 2**32 - 1)
SIZES = st.integers(2, 8)
LENGTHS = st.integers(40, 160)


def inputs(n: int, t: int, estimator: covariance.Estimator = "ledoit_wolf") -> optimal.Inputs:
    names = [f"S{i}" for i in range(n)]
    sigma = np.full((t, n), 0.01)
    return optimal.Inputs(names, estimator, 0.94, 3.0, "bayes_stein", sigma)


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, LENGTHS, st.sampled_from(covariance.ESTIMATORS))
def test_every_covariance_is_symmetric_and_psd(
    seed: int, n: int, t: int, estimator: covariance.Estimator
) -> None:
    r = returns(seed, t, n)
    sigma = np.random.default_rng(seed).uniform(0.005, 0.03, n)
    cov = covariance.estimate(r, estimator, 0.94, sigma).cov
    np.testing.assert_allclose(cov, cov.T, rtol=1e-12, atol=1e-18)
    assert np.linalg.eigvalsh(cov)[0] >= -1e-12 * np.trace(cov)


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, LENGTHS, st.sampled_from(covariance.ESTIMATORS))
def test_the_weights_add_up_and_erc_shares_the_risk(
    seed: int, n: int, t: int, estimator: covariance.Estimator
) -> None:
    r = returns(seed, t, n)
    fitted = optimal.fit(r, t - 1, inputs(n, t, estimator))
    for name, w in fitted.weights.items():
        if w is not None:
            assert abs(w.sum() - 1) < 1e-9, name
    erc = fitted.weights["erc"]
    assert erc is not None
    np.testing.assert_allclose(risk_contributions(fitted.cov.cov, erc), 1 / n, rtol=1e-8)
    assert (erc > 0).all()
    hrp = fitted.weights["hrp"]
    assert hrp is not None
    assert (hrp > 0).all()


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, LENGTHS, st.sampled_from([0.9, 0.95, 0.99]))
def test_the_components_add_up_to_the_var_and_the_es(
    seed: int, n: int, t: int, level: float
) -> None:
    r = returns(seed, t, n)
    cov = covariance.ledoit_wolf(r)[0]
    w = np.random.default_rng(seed).uniform(-0.5, 1.5, n)
    w /= w.sum()
    for risk in (
        portfolio_risk.normal(w, r.mean(axis=0), cov, level),
        portfolio_risk.historical(w, portfolio_risk.scenarios(r), level),
    ):
        assert abs(risk.component.sum() - risk.var) < 1e-12 * (1 + abs(risk.var))
        assert abs(risk.component_es.sum() - risk.es) < 1e-12 * (1 + abs(risk.es))
        assert risk.es >= risk.var - 1e-12


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, LENGTHS, st.data())
def test_the_order_of_the_symbols_changes_only_the_order(
    seed: int, n: int, t: int, data: st.DataObject
) -> None:
    r = returns(seed, t, n)
    order: list[int] = data.draw(st.permutations(list(range(n))))
    perm = np.array(order)
    names = [f"S{i}" for i in range(n)]
    cov = covariance.ledoit_wolf(r)[0]
    cov_p = covariance.ledoit_wolf(r[:, perm])[0]
    np.testing.assert_allclose(cov_p, cov[np.ix_(perm, perm)], rtol=1e-10, atol=1e-16)
    np.testing.assert_allclose(erc_weights(cov_p), erc_weights(cov)[perm], rtol=1e-8)
    np.testing.assert_allclose(
        hrp_weights(cov_p, [names[i] for i in order]), hrp_weights(cov, names)[perm], rtol=1e-8
    )
    mu = r.mean(axis=0)
    s, s_p = frontier.scalars(cov, mu), frontier.scalars(cov_p, mu[perm])
    np.testing.assert_allclose(
        frontier.min_variance(s_p), frontier.min_variance(s)[perm], rtol=1e-7
    )
    np.testing.assert_allclose(
        frontier.optimum(s_p, 3.0), frontier.optimum(s, 3.0)[perm], rtol=1e-7
    )


@settings(max_examples=40, deadline=None)
@given(SEEDS, SIZES, LENGTHS)
def test_minimum_variance_is_the_least_and_the_optimum_tends_to_it(
    seed: int, n: int, t: int
) -> None:
    r = returns(seed, t, n)
    fitted = optimal.fit(r, t - 1, inputs(n, t))
    cov = fitted.cov.cov
    mv = fitted.weights["min_variance"]
    assert mv is not None
    least = float(mv @ cov @ mv)
    rng = np.random.default_rng(seed)
    others = [w for w in fitted.weights.values() if w is not None]
    others += [w / w.sum() for w in rng.uniform(0.01, 1, (20, n))]
    for w in others:
        assert least <= float(w @ cov @ w) * (1 + 1e-9)
    far = frontier.optimum(fitted.scalars, 1e9)
    np.testing.assert_allclose(far, mv, atol=1e-6 * max(1.0, float(np.abs(mv).max())))


@settings(max_examples=25, deadline=None)
@given(SEEDS, st.integers(2, 5), st.integers(70, 140), st.data())
def test_a_covariance_weight_reads_nothing_from_its_entry_day_on(
    seed: int, n: int, t: int, data: st.DataObject
) -> None:
    rng = np.random.default_rng(seed)
    days = np.arange(t, dtype=np.int64) + 20_000
    closes = 100 * np.cumprod(1 + returns(seed, t, n), axis=0)
    entry = int(data.draw(st.integers(62, t - 1)))
    names = [f"S{i}" for i in range(n)]
    changed = closes.copy()
    changed[entry:] *= rng.uniform(0.5, 2.0, (t - entry, n))
    for spread in ("erc", "hrp", "capped"):
        weights: list[list[float | None]] = []
        for c in (closes, changed):
            w = by_covariance(spread, names, [(days, c[:, i]) for i in range(n)], [days] * n)
            weights.append([w(i, entry) for i in range(n)])
        assert weights[0] == weights[1]
        if spread == "capped":  # QB2b: long-only, each under the cap (raised to 1/N)
            assert all(v is not None and 0 <= v <= max(AGENT_CAP, 1 / n) + 1e-9 for v in weights[0])
        else:
            assert all(v is not None and v > 0 for v in weights[0])
        assert abs(sum(v or 0.0 for v in weights[0]) - 1) < 1e-9
