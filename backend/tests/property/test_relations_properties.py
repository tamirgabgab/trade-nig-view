"""QB5 (ADR 0149): properties of the denoised matrix (symmetric, positive semi-definite, the trace
kept, a unit diagonal, the stocks' order), of the distance (a metric), of the tree, of the
break's range (no lookahead) and of the regression (scale and shift)."""

from __future__ import annotations

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.analysis import breaks, factors, relations

_seeds = st.integers(0, 10_000)


def _panel(seed: int, t: int, n: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    loading = rng.uniform(0, 1.5, n)
    panel = rng.normal(size=(t, 1)) * loading + rng.normal(size=(t, n))
    panel[rng.random((t, n)) < 0.05] = np.nan
    return panel


@settings(max_examples=40, deadline=None)
@given(_seeds, st.integers(20, 200), st.integers(2, 40))
def test_the_denoised_matrix_is_a_correlation_matrix(seed: int, t: int, n: int) -> None:
    c = relations.correlation(relations.standardise(_panel(seed, t, n)))
    assert np.linalg.eigvalsh(c).min() > -1e-10  # PSD with missing days too
    out = relations.denoise(c, t).matrix
    np.testing.assert_array_equal(out, out.T)
    np.testing.assert_array_equal(np.diag(out), 1.0)
    assert np.trace(out) == n
    assert np.linalg.eigvalsh(out).min() > -1e-10
    assert (np.abs(out) <= 1 + 1e-12).all()


@settings(max_examples=30, deadline=None)
@given(_seeds, st.integers(30, 150), st.integers(3, 25))
def test_denoising_does_not_care_about_the_order(seed: int, t: int, n: int) -> None:
    c = relations.correlation(relations.standardise(_panel(seed, t, n)))
    order = np.random.default_rng(seed).permutation(n)
    a = relations.denoise(c, t).matrix[np.ix_(order, order)]
    b = relations.denoise(c[np.ix_(order, order)], t).matrix
    np.testing.assert_allclose(a, b, rtol=1e-9, atol=1e-10)


@settings(max_examples=40, deadline=None)
@given(_seeds, st.integers(20, 150), st.integers(3, 30))
def test_the_distance_is_a_metric(seed: int, t: int, n: int) -> None:
    c = relations.denoise(relations.correlation(relations.standardise(_panel(seed, t, n))), t)
    d = relations.distance(c.matrix)
    np.testing.assert_array_equal(d, d.T)
    assert (d >= 0).all()
    assert (np.diag(d) == 0).all()
    # d_ij <= d_ik + d_kj for every triple
    assert (d[:, None, :] <= d[:, :, None] + d[None, :, :] + 1e-9).all()


@settings(max_examples=40, deadline=None)
@given(_seeds, st.integers(2, 40))
def test_the_tree_spans_every_stock(seed: int, n: int) -> None:
    c = relations.correlation(relations.standardise(_panel(seed, 60, n)))
    edges = relations.tree(relations.distance(c))
    assert len(edges) == n - 1
    root = list(range(n))

    def find(i: int) -> int:
        while root[i] != i:
            i = root[i]
        return i

    for a, b in edges.tolist():
        root[find(a)] = find(b)
    assert len({find(i) for i in range(n)}) == 1


@settings(max_examples=30, deadline=None)
@given(_seeds, st.integers(2, 30), st.integers(1, 30))
def test_clusters_number_from_the_largest(seed: int, n: int, k: int) -> None:
    c = relations.correlation(relations.standardise(_panel(seed, 60, n)))
    labels = relations.clusters(relations.distance(c), k)
    sizes = np.bincount(labels)
    assert len(sizes) == min(k, n)
    assert (np.diff(sizes) <= 0).all()


@settings(max_examples=25, deadline=None)
@given(_seeds, st.integers(2, 30), st.lists(st.integers(0, 399), min_size=1, max_size=8))
def test_a_break_never_changes_when_later_days_arrive(
    seed: int, window: int, cursors: list[int]
) -> None:
    """``check_no_lookahead``: the correlation, the range and the p-value of day k are the same
    on the returns up to k."""
    rng = np.random.default_rng(seed)
    a = rng.normal(size=400)
    b = 0.6 * a + rng.normal(size=400)
    full_z = breaks.rolling_z(a, b, window)
    full = breaks.walk(full_z, window, 0.95, 150, min_n=20)
    for k in cursors:
        z = breaks.rolling_z(a[: k + 1], b[: k + 1], window)
        part = breaks.walk(z, window, 0.95, 150, min_n=20)
        np.testing.assert_allclose(z[k], full_z[k], rtol=1e-12, atol=1e-12, equal_nan=True)
        np.testing.assert_allclose(part.lower[k], full.lower[k], rtol=0, atol=0, equal_nan=True)
        np.testing.assert_allclose(part.p[k], full.p[k], rtol=0, atol=0, equal_nan=True)


@settings(max_examples=25, deadline=None)
@given(_seeds, st.floats(0.1, 10.0), st.floats(-0.01, 0.01))
def test_the_regression_scales_and_shifts(seed: int, scale: float, shift: float) -> None:
    """y times c scales every coefficient by c and leaves the t-statistics; y plus a constant
    moves alpha alone."""
    rng = np.random.default_rng(seed)
    f = rng.normal(0, 0.01, (200, 3))
    y = f @ np.array([1.0, 0.3, -0.4]) + rng.normal(0, 0.01, 200)
    base = factors.regress(y, f)
    scaled = factors.regress(scale * y, f)
    moved = factors.regress(y + shift, f)
    assert base is not None
    assert scaled is not None
    assert moved is not None
    np.testing.assert_allclose(scaled.coef, scale * base.coef, rtol=1e-9, atol=1e-14)
    np.testing.assert_allclose(scaled.t, base.t, rtol=1e-8)
    np.testing.assert_allclose(moved.coef[1:], base.coef[1:], rtol=1e-8, atol=1e-12)
    assert abs(moved.coef[0] - base.coef[0] - shift) < 1e-12
