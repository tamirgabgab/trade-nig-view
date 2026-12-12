"""QB5 (ADR 0149): ``app.analysis.relations``, ``breaks`` and ``factors`` against the scalar-loop
golden models (``tests/golden/relations_models.py``) on every value, ``rtol=1e-9, atol=1e-12``
(the denoised matrix: ``rtol=1e-9, atol=1e-10``, two eigen-solvers' rounding over a sum of
``N`` eigenpairs)."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import breaks, factors, relations
from tests.golden import relations_models as golden

RTOL, ATOL = 1e-9, 1e-12


def _panel(seed: int, t: int = 120, n: int = 12, missing: float = 0.03) -> np.ndarray:
    """Returns with a market mode and two sectors, a few days missing."""
    rng = np.random.default_rng(seed)
    market = rng.normal(0, 0.01, t)
    sector = rng.normal(0, 0.01, (t, 2))
    which = np.arange(n) % 2
    panel = 0.8 * market[:, None] + 0.6 * sector[:, which] + rng.normal(0, 0.01, (t, n))
    panel[rng.random((t, n)) < missing] = np.nan
    return panel


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_the_correlation_matches_the_scalar_loop(seed: int) -> None:
    panel = _panel(seed)
    got = relations.correlation(relations.standardise(panel))
    np.testing.assert_allclose(got, golden.correlation(panel), rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("t", [30, 120])
def test_the_denoised_matrix_matches_the_scalar_loop(seed: int, t: int) -> None:
    c = relations.correlation(relations.standardise(_panel(seed, t=t)))
    got = relations.denoise(c, t).matrix
    np.testing.assert_allclose(got, golden.denoise(c, t), rtol=1e-9, atol=1e-10)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_the_tree_weighs_what_kruskal_s_does(seed: int) -> None:
    c = relations.denoise(relations.correlation(relations.standardise(_panel(seed))), 120)
    d = relations.distance(c.matrix)
    edges = relations.tree(d)
    total, want = golden.kruskal(d)
    assert {frozenset(map(int, e)) for e in edges} == want
    assert float(d[edges[:, 0], edges[:, 1]].sum()) == pytest.approx(total, rel=RTOL)


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("k", [1, 2, 4, 12])
def test_average_linkage_matches_the_members_mean(seed: int, k: int) -> None:
    d = relations.distance(relations.correlation(relations.standardise(_panel(seed))))
    np.testing.assert_array_equal(relations.clusters(d, k), golden.average_linkage(d, k))


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize(("window", "cap", "coverage"), [(5, 40, 0.95), (21, 120, 0.9)])
def test_the_break_range_matches_the_scalar_loop(
    seed: int, window: int, cap: int, coverage: float
) -> None:
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 0.01, 400)
    b = 0.7 * a + rng.normal(0, 0.01, 400)
    a[rng.random(400) < 0.02] = np.nan
    z = breaks.rolling_z(a, b, window)
    got = breaks.walk(z, window, coverage, cap, min_n=20)
    lower, p = golden.walk(z, window, coverage, cap, 20)
    np.testing.assert_allclose(got.lower, lower, rtol=RTOL, atol=ATOL, equal_nan=True)
    np.testing.assert_allclose(got.p, p, rtol=RTOL, atol=ATOL, equal_nan=True)
    assert np.isfinite(got.lower).sum() > 100


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("lags", [0, 3, 7])
def test_the_regression_and_hac_match_the_scalar_loop(seed: int, lags: int) -> None:
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.01, (150, 3))
    e = rng.normal(0, 0.01, 150)
    y = 0.0003 + f @ np.array([1.1, 0.4, -0.2]) + e + 0.5 * np.roll(e, 1)  # autocorrelated
    fit = factors.regress(y, f, lags)
    assert fit is not None
    coef, t = golden.regress(y, f, lags)
    np.testing.assert_allclose(fit.coef, coef, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(fit.t, t, rtol=RTOL, atol=ATOL)
