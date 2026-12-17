"""QB2a (ADR 0143): hand vectors with known solutions (N = 2 and N = 3), anchors independent of
the formulas the code and its golden model share, a seeded simulation of Kan and Zhou's bias,
and the timing of 60 symbols."""

from __future__ import annotations

import math
import time
from fractions import Fraction

import numpy as np
import pytest

from app.analysis import covariance, frontier, optimal, portfolio_risk
from app.backtest.portfolio import by_covariance, erc_weights, hrp_weights, risk_contributions
from tests.conftest import Budget
from tests.golden.optimal_models import returns

# ---------------------------------------------------------------- hand vectors


def test_two_assets_minimum_variance_is_the_textbook_split() -> None:
    """w_1 = (s2^2 - s12) / (s1^2 + s2^2 - 2 s12): with s1 = 0.2, s2 = 0.1, rho = 0.5,
    s12 = 0.01 and w_1 = (0.01 - 0.01) / (0.04 + 0.01 - 0.02) = 0."""
    cov = np.array([[0.04, 0.01], [0.01, 0.01]])
    s = frontier.scalars(cov, np.array([0.1, 0.05]))
    np.testing.assert_allclose(frontier.min_variance(s), [0.0, 1.0], atol=1e-15)
    assert 1 / s.a == pytest.approx(0.01, rel=1e-14)  # sigma_mv^2 = 1/A


def test_two_assets_frontier_scalars_in_exact_fractions() -> None:
    """A = 100, B = 5, C = 1/3 for Sigma = [[4, 1], [1, 1]] / 100, mu = (0.1, 0.05):
    Sigma^-1 = 100/3 [[1, -1], [-1, 4]], Sigma^-1 mu = (5/3, 10/3), tangency (1/3, 2/3)."""
    cov = np.array([[0.04, 0.01], [0.01, 0.01]])
    mu = np.array([0.1, 0.05])
    s = frontier.scalars(cov, mu)
    inv = [[Fraction(100, 3), Fraction(-100, 3)], [Fraction(-100, 3), Fraction(400, 3)]]
    m = [Fraction(1, 10), Fraction(1, 20)]
    a = sum(inv[i][j] for i in range(2) for j in range(2))
    b = sum(inv[i][j] * m[j] for i in range(2) for j in range(2))
    c = sum(m[i] * inv[i][j] * m[j] for i in range(2) for j in range(2))
    assert (s.a, s.b, s.c) == pytest.approx((float(a), float(b), float(c)), rel=1e-13)
    assert (a, b, c) == (100, 5, Fraction(1, 3))
    tangency = frontier.tangency(s)
    assert tangency is not None
    np.testing.assert_allclose(tangency, [1 / 3, 2 / 3], rtol=1e-13)
    # The frontier at the minimum variance's mean is its variance; at tangency's, tangency's.
    means, sd = frontier.frontier(s, 0.1, 3)
    assert sd[0] ** 2 == pytest.approx(1 / s.a, rel=1e-12)
    w = frontier.tangency(s)
    assert w is not None
    m_tan = float(mu @ w)
    var_tan = (s.a * m_tan**2 - 2 * s.b * m_tan + s.c) / s.d
    assert var_tan == pytest.approx(float(w @ cov @ w), rel=1e-12)
    assert means[-1] == pytest.approx(0.1)


def test_three_assets_optimum_moves_from_minimum_variance_by_one_over_lambda() -> None:
    cov = np.array([[0.04, 0.006, 0.002], [0.006, 0.09, 0.009], [0.002, 0.009, 0.0225]])
    mu = np.array([0.08, 0.12, 0.05])
    s = frontier.scalars(cov, mu)
    mv = frontier.min_variance(s)
    one, two = frontier.optimum(s, 1.0), frontier.optimum(s, 2.0)
    np.testing.assert_allclose(two - mv, (one - mv) / 2, rtol=1e-12)
    for w in (mv, one, two):
        assert w.sum() == pytest.approx(1.0, abs=1e-14)
    # The optimum's first-order condition: mu - lambda Sigma w = gamma 1 (all equal).
    g = mu - 2.0 * cov @ two
    assert np.ptp(g) < 1e-14


def test_tangency_is_not_defined_below_the_origin() -> None:
    cov = np.array([[0.04, 0.0], [0.0, 0.01]])
    s = frontier.scalars(cov, np.array([-0.1, -0.05]))
    assert s.b < 0
    assert frontier.tangency(s) is None


def test_ledoit_wolf_on_two_assets_is_the_sample() -> None:
    """With two symbols the constant correlation is the sample's own: F = S, nothing to shrink."""
    r = returns(5, 100, 2)
    cov, delta = covariance.ledoit_wolf(r)
    np.testing.assert_allclose(cov, covariance.sample(r), rtol=1e-14)
    assert delta == 0.0


def test_ledoit_wolf_shrinks_three_assets_towards_one_correlation() -> None:
    r = returns(6, 40, 3)
    cov, delta = covariance.ledoit_wolf(r)
    s = covariance.sample(r)
    assert 0 < delta <= 1
    np.testing.assert_allclose(np.diag(cov), np.diag(s), rtol=1e-14)  # variances kept
    rho, rho_s = covariance.correlation_of(cov), covariance.correlation_of(s)
    off = ~np.eye(3, dtype=bool)
    rbar = rho_s[off].mean()
    np.testing.assert_allclose(rho[off], delta * rbar + (1 - delta) * rho_s[off], rtol=1e-12)


def test_ewma_weights_the_last_return_most() -> None:
    r = np.zeros((3, 1))
    r[-1, 0] = 1.0
    lam = 0.5
    assert covariance.ewma(r, lam)[0, 0] == pytest.approx(1 / (1 + lam + lam**2))


def test_the_hybrid_keeps_ledoit_wolf_s_correlation_and_takes_its_volatilities() -> None:
    r = returns(7, 120, 3)
    sigma = np.array([0.01, 0.02, np.nan])  # the third not known: its own close-to-close
    est = covariance.estimate(r, "hybrid", sigma=sigma)
    lw = covariance.ledoit_wolf(r)[0]
    np.testing.assert_allclose(covariance.correlation_of(est.cov), covariance.correlation_of(lw))
    np.testing.assert_allclose(np.sqrt(np.diag(est.cov)), [0.01, 0.02, np.sqrt(lw[2, 2])])


def test_the_grid_keeps_only_common_days_and_weeks() -> None:
    a = np.array([10, 11, 12, 14]), np.array([1.0, 2.0, 3.0, 4.0])
    b = np.array([10, 12, 13, 14]), np.array([5.0, 6.0, 7.0, 8.0])
    days, prices = covariance.grid([a[0], b[0]], [a[1], b[1]], "daily")
    assert days.tolist() == [10, 12, 14]
    assert prices.tolist() == [[1, 5], [3, 6], [4, 8]]
    # Days 4 (Mon) .. 10 (Sun) are week 1; the last close of each week each.
    weeks, closes = covariance.grid(
        [np.array([4, 8, 11]), np.array([5, 9, 12])],
        [np.array([1.0, 2.0, 3.0]), np.array([4.0, 5.0, 6.0])],
        "weekly",
    )
    assert weeks.tolist() == [1, 2]
    assert closes.tolist() == [[2, 5], [3, 6]]
    assert covariance.simple_returns(np.array([[1.0], [1.5], [0.0]]))[:, 0].tolist()[0] == 0.5


def test_the_condition_number_flags_a_near_singular_matrix() -> None:
    est = covariance.estimate(np.array([[1.0, 1.0], [2.0, 2.0 + 1e-9], [3.0, 3.0]]), "sample")
    assert est.ill_conditioned
    assert not covariance.estimate(returns(8, 252, 4), "ledoit_wolf").ill_conditioned


# ---------------------------------------------------------------- anchors (no shared formula)


def test_erc_of_two_assets_is_inverse_volatility() -> None:
    cov = np.array([[0.04, 0.012], [0.012, 0.01]])  # sigma 0.2 and 0.1, any correlation
    np.testing.assert_allclose(erc_weights(cov), [1 / 3, 2 / 3], rtol=1e-12)


def test_erc_with_equal_correlations_is_inverse_volatility() -> None:
    sd = np.array([0.1, 0.2, 0.4])
    cov = (np.full((3, 3), 0.3) + 0.7 * np.eye(3)) * np.outer(sd, sd)
    inv = (1 / sd) / (1 / sd).sum()
    np.testing.assert_allclose(erc_weights(cov), inv, rtol=1e-12)
    np.testing.assert_allclose(risk_contributions(cov, erc_weights(cov)), [1 / 3] * 3)


def test_a_diagonal_covariance_gives_inverse_variance_and_inverse_volatility() -> None:
    var = np.array([0.01, 0.04, 0.09, 0.0225])
    cov = np.diag(var)
    ivp = (1 / var) / (1 / var).sum()
    s = frontier.scalars(cov, np.zeros(4))
    np.testing.assert_allclose(frontier.min_variance(s), ivp, rtol=1e-12)
    np.testing.assert_allclose(hrp_weights(cov, list("abcd")), ivp, rtol=1e-12)
    ivol = (1 / np.sqrt(var)) / (1 / np.sqrt(var)).sum()
    np.testing.assert_allclose(erc_weights(cov), ivol, rtol=1e-12)


def test_hrp_splits_two_blocks_by_their_variance() -> None:
    """Two uncorrelated blocks of two perfectly alike symbols each: the blocks split by their
    inverse-variance variances, each block equally."""
    block = np.array([[1.0, 0.9], [0.9, 1.0]])
    cov = np.zeros((4, 4))
    cov[:2, :2] = 0.01 * block
    cov[2:, 2:] = 0.04 * block
    w = hrp_weights(cov, ["a", "b", "c", "d"])
    v1, v2 = 0.01 * 0.95, 0.04 * 0.95
    first = 1 - v1 / (v1 + v2)
    np.testing.assert_allclose(w, [first / 2, first / 2, (1 - first) / 2, (1 - first) / 2])


def test_the_normal_var_of_one_asset_is_mean_and_sigma() -> None:
    risk = portfolio_risk.normal(np.array([1.0]), np.array([0.001]), np.array([[0.0004]]), 0.95)
    assert risk.var == pytest.approx(-0.001 + 1.6448536269514722 * 0.02, rel=1e-12)
    assert risk.es == pytest.approx(-0.001 + 0.02 * 2.0627128075074257, rel=1e-9)


def test_historical_components_add_up_and_follow_the_interpolation() -> None:
    sc = np.array([[0.01, -0.02], [-0.03, 0.01], [-0.01, -0.01], [0.02, 0.0], [-0.02, -0.03]])
    w = np.array([0.5, 0.5])
    risk = portfolio_risk.historical(w, sc, 0.75)
    loss = -(sc @ w)
    assert risk.var == pytest.approx(float(np.quantile(loss, 0.75)))
    assert risk.component.sum() == pytest.approx(risk.var)
    assert risk.es == pytest.approx(float(loss[loss >= risk.var].mean()))


def test_bayes_stein_of_equal_means_is_the_mean() -> None:
    r = returns(9, 100, 3)
    r = r - r.mean(axis=0) + 0.001  # every mean 0.001: mu_0 = 0.001, q = 0, phi = 1
    mu, phi = frontier.bayes_stein(r)
    assert phi == pytest.approx(1.0)
    np.testing.assert_allclose(mu, [0.001] * 3, rtol=1e-10)


def test_kan_zhou_s_bias_in_a_seeded_simulation() -> None:
    """E[theta_hat^2] = (T theta^2 + N)/(T - N - 2), and the unbiased estimate averages theta^2,
    with the sample mean and the covariance divided by T of normal returns."""
    rng = np.random.default_rng(42)
    n, t, draws = 3, 40, 4000
    mu = np.array([0.05, 0.03, 0.04])
    cov = np.array([[1.0, 0.3, 0.2], [0.3, 1.0, 0.4], [0.2, 0.4, 1.0]])
    theta2 = float(mu @ np.linalg.solve(cov, mu))
    chol = np.linalg.cholesky(cov)
    seen: list[float] = []
    fixed: list[float] = []
    for _ in range(draws):
        r = rng.normal(size=(t, n)) @ chol.T + mu
        m = r.mean(axis=0)
        est = float(m @ np.linalg.solve(covariance.sample(r), m))
        seen.append(est)
        fixed.append(frontier.unbiased(est, n, t))
    se = np.std(seen) / math.sqrt(draws)
    assert np.mean(seen) == pytest.approx((t * theta2 + n) / (t - n - 2), abs=4 * se)
    assert np.mean(fixed) == pytest.approx(theta2, abs=4 * np.std(fixed) / math.sqrt(draws))
    assert math.isnan(frontier.unbiased(0.1, 5, 7))


# ---------------------------------------------------------------- timing


def test_sixty_symbols_take_milliseconds(budget: Budget) -> None:
    """The six portfolios of 60 symbols on a year (Performance rule 4: a generous bound)."""
    r = returns(10, 252, 60)
    x = optimal.Inputs(
        [f"S{i:02d}" for i in range(60)],
        "ledoit_wolf",
        0.94,
        3.0,
        "bayes_stein",
        np.full((252, 60), np.nan),
    )
    optimal.fit(r, 251, x)  # warm
    start = time.perf_counter()
    for _ in range(5):
        optimal.fit(r, 251, x)
    budget((time.perf_counter() - start) / 5, 0.05)  # measured ~5 ms


def test_the_normal_marginal_var_is_its_derivative() -> None:
    """dVaR/dw_i by central differences (without the budget: VaR is defined for any w)."""
    cov = np.array([[0.04, 0.006, 0.002], [0.006, 0.09, 0.009], [0.002, 0.009, 0.0225]])
    mu = np.array([0.08, 0.12, 0.05])
    w = np.array([0.5, 0.2, 0.3])
    risk = portfolio_risk.normal(w, mu, cov, 0.95)
    h = 1e-6
    for i in range(3):
        e = np.eye(3)[i] * h
        up, down = (portfolio_risk.normal(w + s * e, mu, cov, 0.95).var for s in (1, -1))
        assert risk.marginal[i] == pytest.approx((up - down) / (2 * h), rel=1e-7)


def test_a_symbol_that_did_not_move_gets_no_allocation() -> None:
    """A flat close makes the covariance singular: ERC and HRP size nothing rather than fail."""
    days = np.arange(20_000, 20_100)
    rising = 100 * np.cumprod(1 + returns(5, 100, 1)[:, 0])
    flat = np.full(100, 50.0)
    for spread in ("erc", "hrp", "capped"):
        w = by_covariance(spread, ["A", "B"], [(days, rising), (days, flat)], [days, days])
        assert w(0, 99) is None


def test_weekly_weights_read_only_the_weeks_before_the_entry() -> None:
    days = np.arange(20_000, 21_000)
    r = returns(6, 1000, 3)
    closes = 100 * np.cumprod(1 + r, axis=0)
    names = ["A", "B", "C"]
    entry = 901  # day 20,901, a Tuesday: its week (covariance.week_of) starts on day 20,899
    changed = closes.copy()
    changed[entry - 2 :] *= 1.5  # the entry's week, from before the entry's day: not read
    weights: list[list[float | None]] = []
    for c in (closes, changed):
        w = by_covariance(
            "erc", names, [(days, c[:, i]) for i in range(3)], [days] * 3, weekly=True
        )
        weights.append([w(i, entry) for i in range(3)])
    assert weights[0] == weights[1]
    assert abs(sum(v or 0.0 for v in weights[0]) - 1) < 1e-12


def test_the_agents_capped_weighting_is_long_only_minimum_variance_under_the_cap() -> None:
    """QB2b (ADR 0145): ``capped`` is ``constrained.capped`` on the year's Ledoit-Wolf covariance
    with the fixed ``AGENT_CAP``."""
    from app.analysis import constrained, covariance  # noqa: PLC0415
    from app.backtest.portfolio import AGENT_CAP  # noqa: PLC0415

    days = np.arange(20_000, 20_400)
    r = returns(8, 400, 6) * np.linspace(0.5, 3.0, 6)
    closes = 100 * np.cumprod(1 + r, axis=0)
    names = [f"S{i}" for i in range(6)]
    w = by_covariance("capped", names, [(days, closes[:, i]) for i in range(6)], [days] * 6)
    got = np.array([w(i, 399) for i in range(6)], dtype=float)
    past = covariance.simple_returns(closes)[398 - covariance.WINDOW : 398]
    want = constrained.capped(covariance.ledoit_wolf(past)[0], cap=AGENT_CAP).w
    np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-15)
    assert got.max() == pytest.approx(AGENT_CAP)  # the cap binds on these volatilities
