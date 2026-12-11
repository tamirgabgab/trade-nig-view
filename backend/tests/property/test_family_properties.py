"""QB3 (ADR 0147): properties of the family tests (hypothesis)."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.backtest import evaluation as ev

pvalues = st.lists(st.floats(0, 1), min_size=1, max_size=30).map(np.asarray)
seeds = st.integers(0, 2**31 - 1)


@given(pvalues, seeds)
def test_bh_does_not_depend_on_the_order(p: np.ndarray, seed: int) -> None:
    order = np.random.default_rng(seed).permutation(len(p))
    np.testing.assert_allclose(ev.fdr(p)[order], ev.fdr(p[order]), rtol=0, atol=0)


@given(pvalues, st.floats(0.001, 0.5))
def test_bh_rejects_what_bonferroni_rejects_and_by_rejects_less(p: np.ndarray, q: float) -> None:
    bonferroni = p * len(p) <= q
    bh, by = ev.fdr(p) <= q, ev.fdr(p, "by") <= q
    assert (bh | ~bonferroni).all()
    assert (bh | ~by).all()
    assert (ev.fdr(p) >= p - 1e-15).all()


def family(seed: int, k: int, n: int = 120) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(0, 0.01, (n, k)) + rng.normal(0, 0.002, k)


@settings(max_examples=40, deadline=None)
@given(seeds, st.integers(1, 6), st.floats(1e-6, 0.01))  # below 0 surely: not float noise
def test_adding_a_poor_strategy_never_lowers_spa(seed: int, k: int, worse: float) -> None:
    """On the same draws (the indices do not depend on the strategies), a strategy whose mean
    excess is at most 0 cannot raise T and can only raise each draw's maximum."""
    d = family(seed, k)
    poor = np.random.default_rng(seed + 1).normal(0, 0.01, len(d))
    poor += -poor.mean() - worse
    both = np.column_stack([d, poor])
    means = ev.family_means(both, 6, 200, seed)
    alone = ev.family_test(d, means[:, :k], 0.05, 0.1)
    more = ev.family_test(both, means, 0.05, 0.1)
    assert more.spa_consistent >= alone.spa_consistent
    assert more.spa_lower >= alone.spa_lower
    assert more.spa_upper >= alone.spa_upper


@settings(max_examples=40, deadline=None)
@given(seeds, st.integers(1, 8), st.floats(0.01, 0.2), st.floats(0.01, 0.2))
def test_stepm_is_monotone_in_alpha(seed: int, k: int, a: float, b: float) -> None:
    d = family(seed, k) + 0.002
    means = ev.family_means(d, 6, 200, seed)
    low, high = sorted((a, b))
    strict = ev.family_test(d, means, low, 0.1).stepm_kept
    loose = ev.family_test(d, means, high, 0.1).stepm_kept
    assert (loose | ~strict).all()


@settings(max_examples=40, deadline=None)
@given(seeds, st.integers(1, 8))
def test_stepm_keeps_only_strategies_ahead_of_the_benchmark(seed: int, k: int) -> None:
    d = family(seed, k)
    f = ev.run_family(d, 6, 0.05, 0.1, "bh", 200, seed)
    assert (f.t[f.stepm_kept] > 0).all()
    assert ((f.p >= 0) & (f.p <= 1) & (f.q >= f.p - 1e-15)).all()
