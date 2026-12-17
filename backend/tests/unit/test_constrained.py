"""QB2b (ADR 0145): the constrained solvers and the ETF lab's pieces on hand vectors (N=2 and
N=3, worked by hand in the comments), their KKT residuals, and the screen's budget."""

from __future__ import annotations

import time

import numpy as np
import pytest

from app.analysis import constrained, etf_lab, optimal
from tests.conftest import Budget
from tests.golden.optimal_models import returns

TOL = 1e-12
COV2 = np.array([[1.0, 1.8], [1.8, 4.0]])  # minimum variance (11/7, -4/7): shorts the second


def close(got: object, want: object) -> None:
    np.testing.assert_allclose(np.asarray(got), np.asarray(want), rtol=1e-12, atol=TOL)


def test_the_l1_limit_by_hand() -> None:
    # w = (x, 1 - x): |w|_1 = 2x - 1 for x > 1, so delta 1.6 stops x at 1.3; the variance falls
    # all the way to 11/7, so the limit binds. delta 1 is long-only: x = 1.
    close(constrained.l1_limited(COV2, None, 3.0).w, [11 / 7, -4 / 7])
    close(constrained.l1_limited(COV2, None, 1.6).w, [1.3, -0.3])
    close(constrained.l1_limited(COV2, None, 1.0).w, [1.0, 0.0])


def test_the_cap_by_hand() -> None:
    # diag(1, 4): minimum variance (0.8, 0.2); a cap of 0.7 holds the first there.
    cov = np.diag([1.0, 4.0])
    close(constrained.capped(cov).w, [0.8, 0.2])
    close(constrained.capped(cov, cap=0.7).w, [0.7, 0.3])
    # diag(1, 2, 4): (4, 2, 1)/7; a cap of 0.5 holds the first, the rest share 0.5 as 2:1, and
    # their gradients (2/3, 2/3) stay above the capped one's (0.5): the KKT conditions.
    w = constrained.capped(np.diag([1.0, 2.0, 4.0]), cap=0.5).w
    close(w, [0.5, 1 / 3, 1 / 6])
    # A cap under 1/N is raised to it.
    close(constrained.capped(np.diag([1.0, 2.0, 4.0]), cap=0.1).w, [1 / 3, 1 / 3, 1 / 3])


def test_the_turnover_cost_by_hand() -> None:
    # 1/2 (x^2 + 4 (1-x)^2) + 2k|x - 0.5|: for x > 0.5 the slope 5x - 4 + 2k is 0 at
    # x = (4 - 2k)/5: 0.7 for k = 0.25; for k >= 0.75 the kink at 0.5 holds.
    cov, p = np.diag([1.0, 4.0]), np.array([0.5, 0.5])
    close(constrained.capped(cov, cap=1.0, p=p, k=0.25).w, [0.7, 0.3])
    close(constrained.capped(cov, cap=1.0, p=p, k=0.75).w, [0.5, 0.5])
    close(constrained.capped(cov, cap=1.0, p=p, k=2.0).w, [0.5, 0.5])


def test_the_l2_ridge_runs_from_minimum_variance_to_equal() -> None:
    close(constrained.ridge(COV2, np.zeros(2), 0.0), [11 / 7, -4 / 7])
    close(constrained.ridge(COV2, np.zeros(2), 1e12), [0.5, 0.5])
    # (Sigma + I)^-1 1 is proportional to (5 - 1.8, 2 - 1.8) = (3.2, 0.2): (16/17, 1/17).
    close(constrained.ridge(COV2, np.zeros(2), 1.0), [16 / 17, 1 / 17])


def test_mad_by_hand() -> None:
    # The second moves twice as far the other way: x - 2(1 - x) = 0 at x = 2/3 has no deviation.
    r = np.array([[0.01, -0.02], [-0.01, 0.02]] * 5)
    w = constrained.mad(r).w
    close(w, [2 / 3, 1 / 3])
    assert constrained.mad_of(r, w) < 1e-15
    # A cap of 0.6 stops it there.
    close(constrained.mad(r, cap=0.6).w, [0.6, 0.4])


def test_the_implied_returns_give_the_weights_back() -> None:
    w = np.array([0.2, 0.3, 0.5])
    cov = np.array([[1.0, 0.2, 0.1], [0.2, 2.0, 0.3], [0.1, 0.3, 3.0]])
    pi = constrained.implied_returns(cov, w, 3.0)
    close(pi, 3.0 * cov @ w)
    close(np.linalg.solve(cov, pi / 3.0), w)


def test_the_style_weights_find_an_exact_mix() -> None:
    r = returns(5, 120, 3)
    w, r2 = etf_lab.style_weights(r, r @ np.array([0.6, 0.0, 0.4]))
    close(w, [0.6, 0.0, 0.4])
    assert r2 == pytest.approx(1, abs=1e-12)


def test_the_effective_count() -> None:
    assert constrained.effective_count(np.full(4, 0.25)) == pytest.approx(4)
    assert constrained.effective_count(np.array([1.0, 0.0])) == pytest.approx(1)


def test_the_kkt_residuals_are_small_where_the_limits_bind() -> None:
    base = returns(7, 252, 6)
    r = (base + 1.5 * base[:, :1]) * np.linspace(0.5, 3.0, 6)
    cov = np.cov(r, rowvar=False, bias=True)
    got = constrained.capped(cov, cap=0.3)
    assert got.exact
    assert constrained.kkt_box(cov, np.zeros(6), got.w, 0.3, None, 0.0) < 1e-10
    got = constrained.l1_limited(cov, None, 1.3)
    assert got.exact
    assert constrained.kkt_l1(cov, np.zeros(6), got.w, 1.3) < 1e-10


def inputs(n: int, t: int) -> optimal.Inputs:
    return optimal.Inputs(
        [f"S{i}" for i in range(n)], "ledoit_wolf", 0.94, 3.0, "bayes_stein", np.full((t, n), 0.01)
    )


def test_sixty_symbols_solve_in_milliseconds(budget: Budget) -> None:
    """The plan's budget: each solver on 60 symbols in a few milliseconds (CI's slowest runner
    has room: the bound is ten times the time measured here)."""
    base = returns(11, 252, 60)
    r = (base + base[:, :1]) * np.linspace(0.5, 3.0, 60)
    fitted = etf_lab.moments(r, 251, inputs(60, 252))
    limits = etf_lab.DEFAULTS
    for method in ("capped", "l1", "l2", "turnover"):
        etf_lab.weights(method, r, fitted, limits, 3.0, None)  # numpy's first call
        start = time.perf_counter()
        etf_lab.weights(method, r, fitted, limits, 3.0, None)
        budget(time.perf_counter() - start, 0.05)
