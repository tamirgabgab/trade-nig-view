"""QB8 (ADR 0155): hand vectors of the ranking math, and the simulation: a planted IC is found,
pure-noise features pass Benjamini-Hochberg at about the stated rate."""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.analysis import ranking as rk
from app.backtest.evaluation import fdr

E = math.e


def test_average_ranks_share_ties_and_skip_nan() -> None:
    out = rk.ranks(np.array([[3.0, 1.0, np.nan, 1.0, 2.0]]))
    np.testing.assert_array_equal(out, [[4.0, 1.5, np.nan, 1.5, 3.0]])


def test_forward_return_enters_at_the_next_close() -> None:
    close = np.array([[1.0], [E], [E**2], [E**3]])
    y = rk.forward_returns(close, 1)
    np.testing.assert_allclose(y[:, 0], [1.0, 1.0, np.nan, np.nan], equal_nan=True)


def test_daily_ic_is_spearman_over_the_stocks_with_both() -> None:
    f = np.array(
        [[1.0, 2.0, 3.0, 4.0, np.nan], [1.0, 2.0, 3.0, 4.0, 5.0], [1.0, 2.0, 3.0, 4.0, 5.0]]
    )
    y = np.array(
        [[10.0, 20.0, 30.0, 40.0, 1.0], [5.0, 4.0, 3.0, 2.0, 1.0], [1.0, 1.0, 1.0, 1.0, 1.0]]
    )
    d = rk.daily_ic(f, y, min_n=4)
    np.testing.assert_allclose(d.ic, [1.0, -1.0, np.nan], equal_nan=True)  # no spread: NaN
    np.testing.assert_array_equal(d.n, [4, 5, 5])
    assert np.isnan(rk.daily_ic(f, y, min_n=5).ic[0])  # 4 stocks under the minimum


def test_newey_west_by_hand() -> None:
    # T = 4, L = 1: gamma0 = 1.25, gamma1 = 0.3125, S = 1.5625, se = 0.625, t = 4.
    out = rk.newey_west(np.array([1.0, 2.0, np.nan, 3.0, 4.0]), h=1)
    assert out.mean == 2.5
    assert out.lags == 1
    assert out.t == pytest.approx(4.0, rel=1e-12)
    assert out.p == pytest.approx(math.erfc(4 / math.sqrt(2)), rel=1e-12)
    assert out.days == 4


def test_newey_west_lags_cover_the_overlap() -> None:
    assert rk.nw_lags(1000, 21) == 20
    assert rk.nw_lags(1000, 1) == math.floor(4 * 10 ** (2 / 9))


def test_quantiles_by_hand() -> None:
    f = np.array([[1.0, 2.0, 3.0, 4.0]])
    y = np.array([[0.1, 0.2, 0.3, 0.4]])
    out = rk.quantiles(f, y, np.full(4, 0.01), q=2, min_n=4)
    np.testing.assert_allclose(out.gross, [0.15, 0.35])
    np.testing.assert_allclose(out.net, [0.14, 0.34])
    assert out.days == 1
    assert rk.quantiles(f, y, np.zeros(4), q=2, min_n=5).days == 0


def test_quantiles_skip_a_group_ties_empty() -> None:
    f = np.array([[1.0, 5.0, 5.0, 5.0], [1.0, 2.0, 3.0, 4.0]])
    y = np.array([[0.1, 0.2, 0.3, 0.4], [0.1, 0.2, 0.3, 0.4]])
    out = rk.quantiles(f, y, np.zeros(4), q=4, min_n=4)
    # Ranks on day 0: 1, 3, 3, 3 -> groups 0, 2, 2, 2: groups 1 and 3 are empty that day.
    np.testing.assert_allclose(out.gross, [0.1, 0.2, 0.3, 0.4])
    assert out.days == 2


def test_top_group_follows_the_sign() -> None:
    f = np.array([[1.0, 2.0, 3.0, 4.0]])
    np.testing.assert_array_equal(rk.top(f, 1.0, 2, 4), [[False, False, True, True]])
    np.testing.assert_array_equal(rk.top(f, -1.0, 2, 4), [[True, True, False, False]])


def test_tranches_by_hand() -> None:
    # One stock doubling a day, held 1 day from the close after the signal; cost 0.1 a trip.
    close = np.array([[1.0], [2.0], [4.0], [8.0]])
    top = np.array([[True], [False], [False], [False]])
    out = rk.tranches(top, close, np.array([0.1]), h=1)
    np.testing.assert_allclose(out, [np.nan, np.nan, 1.0 - 0.1, np.nan], equal_nan=True)
    assert rk.sharpe(np.array([0.01, 0.03])) == pytest.approx(math.sqrt(252) * 0.02 / 0.01)
    assert math.isnan(rk.sharpe(np.array([0.01, np.nan])))  # no spread: no trial


def test_composite_counts_a_missing_feature_as_zero() -> None:
    a = np.array([[1.0, 2.0, 3.0]])
    b = np.array([[np.nan, 3.0, 1.0]])
    za = (np.array([1.0, 2.0, 3.0]) - 2) / math.sqrt(2 / 3)
    out = rk.composite([a, b], [1.0, -1.0])
    # b's z: [nan, 1, -1]; signed -1: [nan, -1, 1].
    np.testing.assert_allclose(out[0], [za[0] / 2, (za[1] - 1) / 2, (za[2] + 1) / 2])
    assert np.isnan(rk.composite([b], [1.0])[0, 0])


def test_pick_limits_correlated_candidates_by_hand() -> None:
    rho = np.array([[1.0, 0.8, 0.2], [0.8, 1.0, 0.1], [0.2, 0.1, 1.0]])
    assert rk.pick([0, 1, 2], rho, 0.7, 10) == [0, 2]
    assert rk.pick([1, 0, 2], rho, 0.7, 10) == [1, 2]
    assert rk.pick([0, 1, 2], rho, 0.9, 2) == [0, 1]
    rho[0, 2] = rho[2, 0] = np.nan
    assert rk.pick([0, 1, 2], rho, 0.7, 10) == [0]  # a NaN counts as above


def test_trend_is_the_log_ratios_change() -> None:
    a, b = np.array([1.0, E, E**3]), np.array([1.0, 1.0, E])
    np.testing.assert_allclose(rk.trend(a, None, 1), [np.nan, 1.0, 2.0], equal_nan=True)
    np.testing.assert_allclose(rk.trend(a, b, 2), [np.nan, np.nan, 2.0], equal_nan=True)


def test_a_planted_ic_is_found() -> None:
    """f with Pearson rho = 0.1 to the next return: Spearman's expected (6/pi) asin(rho/2)."""
    rng = np.random.default_rng(7)
    t, n, rho = 400, 150, 0.1
    f = rng.normal(size=(t, n))
    y = rho * f + math.sqrt(1 - rho**2) * rng.normal(size=(t, n))
    out = rk.newey_west(rk.daily_ic(f, y, 30).ic, h=1)
    assert out.mean == pytest.approx(6 / math.pi * math.asin(rho / 2), abs=0.01)
    assert out.p < 1e-10


def test_pure_noise_features_pass_bh_at_about_q() -> None:
    """16 noise features (4 x the horizons 1, 5, 10, 21 on overlapping returns of random walks):
    the share of families with any discovery stays near q (BH under the global null), within
    three Monte Carlo deviations of 0.10 over 40 families."""
    rng = np.random.default_rng(11)
    q, families, hits = 0.10, 40, 0
    for _ in range(families):
        close = np.exp(np.cumsum(rng.normal(0, 0.01, size=(260, 40)), axis=0))
        p: list[float] = []
        for h in (1, 5, 10, 21):
            y = rk.forward_returns(close, h)
            for _ in range(4):
                f = rng.normal(size=close.shape)
                p.append(rk.newey_west(rk.daily_ic(f, y, 30).ic, h).p)
        hits += bool((fdr(np.array(p)) <= q).any())
    assert hits / families <= q + 3 * math.sqrt(q * (1 - q) / families)


def test_one_sided_by_hand() -> None:
    assert rk.one_sided(0.0) == pytest.approx(0.5)
    assert rk.one_sided(1.959963984540054) == pytest.approx(0.025, rel=1e-9)
    assert rk.one_sided(-1.959963984540054) == pytest.approx(0.975, rel=1e-9)
    assert math.isnan(rk.one_sided(math.nan))
