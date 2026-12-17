"""QB3 (ADR 0147): hand vectors, the tests' size by Monte Carlo and their timing budget."""

from __future__ import annotations

import time
from fractions import Fraction

import numpy as np
import pytest

from app.backtest import evaluation as ev
from tests.conftest import Budget

P = np.array([0.01, 0.04, 0.03, 0.04, 1.0, 0.005])


def test_bh_by_hand_with_ties_and_a_p_of_one() -> None:
    # Sorted 0.005, 0.01, 0.03, 0.04, 0.04, 1: 6p/rank = 3/100, 3/100, 3/50, 3/50, 6/125, 1;
    # the minimum from the right: 3/100, 3/100, 6/125, 6/125, 6/125, 1.
    want = [
        Fraction(3, 100),
        Fraction(6, 125),
        Fraction(6, 125),
        Fraction(6, 125),
        Fraction(1),
        Fraction(3, 100),
    ]
    np.testing.assert_allclose(ev.fdr(P), [float(x) for x in want], rtol=1e-12)
    assert int(np.sum(ev.fdr(P) <= 0.05)) == 5
    assert int(np.sum(ev.fdr(P) <= 0.04)) == 2


def test_by_scales_bh_by_the_harmonic_sum() -> None:
    c = Fraction(49, 20)  # 1 + 1/2 + ... + 1/6
    want = [
        min(Fraction(1), c * x)
        for x in (
            Fraction(3, 100),
            Fraction(6, 125),
            Fraction(6, 125),
            Fraction(6, 125),
            Fraction(1),
            Fraction(3, 100),
        )
    ]
    np.testing.assert_allclose(ev.fdr(P, "by"), [float(x) for x in want], rtol=1e-12)


def test_an_empty_family() -> None:
    assert len(ev.fdr(np.empty(0))) == 0


def three(n: int = 500) -> np.ndarray:
    """The benchmark itself, a clear winner and a very poor strategy."""
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 0.01, (n, 3))
    return np.column_stack([np.zeros(n), noise[:, 1] + 0.004, noise[:, 2] - 0.004])


def test_the_benchmark_a_winner_and_a_loser() -> None:
    f = ev.run_family(three(), 21, 0.05, 0.10, "bh", 1000, 0)
    least = 1 / 1001  # (1 + 0) / (B + 1): no draw reached it
    assert np.isnan(f.t[0])
    assert f.p[0] == 1.0
    assert not f.stepm_kept[0]
    assert not f.fdr_kept[0]
    assert f.t[1] > ev.HLZ_T
    assert f.p[1] == least
    assert f.stepm_kept[1]
    assert f.fdr_kept[1]
    assert f.t[2] < 0
    assert f.p[2] == 1.0
    assert not f.stepm_kept[2]
    assert not f.fdr_kept[2]
    assert f.spa_lower == f.spa_consistent == f.spa_upper == least


def test_a_family_of_the_benchmark_alone_tests_nothing() -> None:
    f = ev.run_family(np.zeros((100, 2)), 5, 0.05, 0.10, "bh", 200, 0)
    assert (f.p == 1).all()
    assert not f.stepm_kept.any()
    assert f.spa_lower == f.spa_consistent == f.spa_upper == 1.0


def test_a_constant_gap_has_no_variation() -> None:
    f = ev.run_family(np.full((100, 1), 0.001), 5, 0.05, 0.10, "bh", 200, 0)
    assert np.isnan(f.t[0])
    assert f.p[0] == 1.0


def test_the_spa_p_values_are_ordered() -> None:
    rng = np.random.default_rng(3)
    d = rng.normal(0.0002, 0.01, (400, 8))
    d[:, :3] -= 0.003  # poor ones: the lower and consistent recentring leave them out
    f = ev.run_family(d, 10, 0.05, 0.10, "bh", 500, 1)
    assert f.spa_lower <= f.spa_consistent <= f.spa_upper


def test_the_seed_fixes_the_result() -> None:
    d = np.random.default_rng(1).normal(0, 0.01, (300, 5))
    a, b = (ev.run_family(d, 10, 0.05, 0.1, "bh", 300, 4) for _ in range(2))
    np.testing.assert_array_equal(a.p, b.p)
    assert a.spa_consistent == b.spa_consistent


# --- The size under the null (Monte Carlo) ------------------------------------------------------
#: 300 families of independent bars (so a block of 1, the right one); the stated tolerance is
#: three binomial standard deviations above the level. The studentization by the bootstrap's own
#: variance adds about half a point in samples this short (3,000 families: SPA 6.1%, StepM 5.9%
#: and BH 10.8% against the exact t-test's 5.5%; ADR 0147).
REPS = 300


def tolerance(level: float) -> float:
    return level + 3 * np.sqrt(level * (1 - level) / REPS)


def test_spa_and_stepm_keep_their_size_under_the_null() -> None:
    alpha, spa, fwer = 0.05, 0, 0
    for r in range(REPS):
        d = np.random.default_rng(50_000 + r).normal(0, 0.01, (250, 10))  # all as good as it
        f = ev.run_family(d, 1, alpha, 0.1, "bh", 300, r)
        spa += f.spa_consistent <= alpha
        fwer += bool(f.stepm_kept.any())
    assert spa / REPS <= tolerance(alpha)
    assert fwer / REPS <= tolerance(alpha)


@pytest.mark.parametrize("method", ["bh", "by"])
def test_bh_keeps_the_false_discovery_rate(method: ev.FdrMethod) -> None:
    """Independent p-values, 20 true nulls (uniform) and 10 real effects."""
    q, rng = 0.10, np.random.default_rng(5)
    rates: list[float] = []
    for _ in range(2000):
        p = np.concatenate([rng.uniform(size=20), rng.beta(0.1, 5, size=10)])
        kept = ev.fdr(p, method) <= q
        rates.append(float(kept[:20].sum()) / max(int(kept.sum()), 1))
    # 20/30 of q is the exact bound; the mean of 2,000 rates has a standard error near 0.004.
    assert float(np.mean(rates)) <= q * 20 / 30 + 0.012


def test_the_bootstrap_p_values_fed_to_bh_keep_the_rate_under_the_null() -> None:
    q, hits = 0.10, 0
    for r in range(REPS):
        d = np.random.default_rng(50_000 + r).normal(0, 0.01, (250, 10))
        f = ev.run_family(d, 1, 0.05, q, "bh", 300, r)
        hits += bool(f.fdr_kept.any())  # under the complete null the FDR is P(any)
    assert hits / REPS <= tolerance(q)


# --- Timing (Performance rule 4) ----------------------------------------------------------------


def test_fifty_strategies_over_ten_years_and_a_thousand_draws_in_a_second(budget: Budget) -> None:
    d = np.random.default_rng(0).normal(0, 0.01, (2520, 50))
    start = time.perf_counter()
    ev.run_family(d, 21, 0.05, 0.10, "bh", 1000, 0)
    budget(time.perf_counter() - start, 1.0)


def test_a_full_sweep_s_family_in_two_seconds(budget: Budget) -> None:
    d = np.random.default_rng(0).normal(0, 0.01, (2520, 400))
    start = time.perf_counter()
    ev.run_family(d, 21, 0.05, 0.10, "bh", 1000, 0)
    budget(time.perf_counter() - start, 2.0)
