"""QB5 (ADR 0149): hand vectors of ``app.analysis.relations``, ``breaks`` and ``factors``, in
exact fractions where they have them, and the timing of the core."""

from __future__ import annotations

import math
import time
from fractions import Fraction

import numpy as np
import pytest

from app.analysis import breaks, factors, relations
from tests.conftest import Budget


def test_a_two_stock_panel_is_pearson() -> None:
    a = np.array([1.0, 2.0, 3.0, 4.0])
    b = np.array([2.0, 1.0, 4.0, 3.0])  # rho = 0.6 exactly
    c = relations.correlation(relations.standardise(np.column_stack([a, b])))
    assert c[0, 1] == pytest.approx(0.6, abs=1e-15)
    assert c[0, 0] == c[1, 1] == 1.0


def test_a_missing_day_counts_as_zero_and_the_diagonal_stays_one() -> None:
    a = np.array([1.0, 2.0, 3.0, np.nan])
    b = np.array([1.0, 2.0, 3.0, 4.0])
    # a: mean 2, sd sqrt(2/3); z = (-1, 0, 1, 0) / sqrt(2/3). b: z = (-1.5, -.5, .5, 1.5)/sqrt(1.25)
    # E_ab = (1.5 + 0.5) / 4 / sqrt(2/3 * 1.25), E_aa = 3/4, E_bb = 1
    want = (2 / 4 / math.sqrt(2 / 3 * 1.25)) / math.sqrt(3 / 4)
    c = relations.correlation(relations.standardise(np.column_stack([a, b])))
    assert c[0, 1] == pytest.approx(want, rel=1e-14)
    assert c[0, 0] == 1.0


def test_a_flat_column_is_all_zero() -> None:
    z = relations.standardise(np.column_stack([np.full(5, 0.01), np.arange(5.0)]))
    assert (z[:, 0] == 0).all()


def test_denoising_by_hand() -> None:
    """C = V diag(2, 0.6, 0.4) V' (V Helmert's), T = 12: sigma^2 = 1 - 2/3 = 1/3, lambda_+ =
    (1/3)(1 + 1/2)^2 = 3/4, so 0.6 and 0.4 are noise and become 0.5 each: C~ = I/2 + J/2,
    already a unit diagonal, off-diagonal exactly 1/2."""
    v = np.array(
        [
            [1 / math.sqrt(3), 1 / math.sqrt(2), 1 / math.sqrt(6)],
            [1 / math.sqrt(3), -1 / math.sqrt(2), 1 / math.sqrt(6)],
            [1 / math.sqrt(3), 0.0, -2 / math.sqrt(6)],
        ]
    )
    c = v @ np.diag([2.0, 0.6, 0.4]) @ v.T
    out = relations.denoise(c, 12)
    assert out.sigma2 == pytest.approx(float(Fraction(1, 3)), rel=1e-14)
    assert out.edge == pytest.approx(0.75, rel=1e-14)
    assert out.signals == 1
    off = out.matrix[~np.eye(3, dtype=bool)]
    np.testing.assert_allclose(off, 0.5, rtol=1e-13)
    np.testing.assert_array_equal(np.diag(out.matrix), 1.0)


def test_the_distance_by_hand() -> None:
    d = relations.distance(np.array([[1.0, 0.5, -1.0], [0.5, 1.0, 1.0], [-1.0, 1.0, 1.0]]))
    assert d[0, 1] == pytest.approx(1.0)
    assert d[0, 2] == pytest.approx(2.0)
    assert d[1, 2] == 0.0
    assert (np.diag(d) == 0).all()


def _line(points: list[float]) -> np.ndarray:
    p = np.array(points)
    return np.abs(p[:, None] - p[None, :])


def test_the_tree_by_hand() -> None:
    """Points 0, 1, 3, 7 on a line: Prim from 0 takes 1, then 3 (from 1), then 7 (from 3)."""
    edges = relations.tree(_line([0, 1, 3, 7]))
    assert edges.tolist() == [[0, 1], [1, 2], [2, 3]]


def test_two_clusters_by_hand() -> None:
    labels = relations.clusters(_line([10, 11, 0, 1, 2]), 2)
    assert labels.tolist() == [1, 1, 0, 0, 0]  # the larger cluster first


def test_a_group_above_the_cap_keeps_the_hub() -> None:
    """A star: 0 joins everyone at 1, the leaves are 2 apart. Capped at 3, the hub is kept, and
    the two leaves nearest the group (ties: the index) join it."""
    d = np.full((5, 5), 2.0)
    d[0, :] = d[:, 0] = 1.0
    np.fill_diagonal(d, 0.0)
    kept, edges = relations.group_tree(d, np.arange(5), 3)
    assert kept.tolist() == [0, 1, 2]
    assert sorted(map(sorted, edges.tolist())) == [[0, 1], [0, 2]]


def test_fisher_by_hand() -> None:
    assert breaks.fisher(np.array([0.5]))[0] == pytest.approx(0.5 * math.log(3), rel=1e-15)


def test_the_range_and_p_value_by_hand() -> None:
    """window 2, cap 5, coverage 0.8, min_n 3. Day 6 calibrates on z[0..4] (i <= 6 - 2):
    sorted 0.1 .. 0.5, n 5, k = ceil(6 * 0.8) = 5, L = z_(1) = 0.1; z_6 = 0.05 is below it with
    p = (1 + 0) / 6. Day 4 calibrates on z[0..2]: n 3, k = ceil(3.2) = 4 > 3: no range."""
    z = np.array([0.3, 0.1, 0.5, 0.2, 0.4, 0.9, 0.05])
    w = breaks.walk(z, 2, 0.8, 5, min_n=3)
    assert w.lower[6] == pytest.approx(0.1)
    assert w.p[6] == pytest.approx(1 / 6)
    assert w.n[6] == 5
    assert math.isnan(w.lower[4])
    assert breaks.outside(float(z[6]), float(w.lower[6]))


def test_the_newey_west_lag() -> None:
    assert factors.lags_for(100) == 4
    assert factors.lags_for(500) == 5  # 4 * 5^(2/9) = 5.72


def test_hac_by_hand() -> None:
    """x = [1, 1, 1] (the intercept only), e = (1, -1, 2), L = 1, w_1 = 1/2:
    S = (1 + 1 + 4) + 1/2 * 2 * (e2 e1 + e3 e2) = 6 + (-1 - 2) = 3."""
    s = factors.hac(np.ones((3, 1)), np.array([1.0, -1.0, 2.0]), 1)
    assert s[0, 0] == pytest.approx(3.0)


def test_an_exact_fit_has_the_planted_betas() -> None:
    rng = np.random.default_rng(1)
    f = rng.normal(0, 0.01, (80, 2))
    y = 0.001 + f @ np.array([1.5, -0.5]) + rng.normal(0, 1e-6, 80)
    fit = factors.regress(y, f)
    assert fit is not None
    np.testing.assert_allclose(fit.coef, [0.001, 1.5, -0.5], atol=1e-4)  # noise 1e-6 on 0.01
    assert fit.r2 > 0.999
    parts = factors.contributions(fit, y, f)
    assert parts.sum() == pytest.approx(fit.mean * 252, rel=1e-9)


def test_too_few_days_is_no_regression() -> None:
    assert factors.regress(np.zeros(10), np.zeros((10, 2))) is None


@pytest.mark.parametrize(
    ("coef", "t", "parts", "mean", "want"),
    [
        ([0.0, 1.0, 0.5], [0.1, 9.0, 3.0], [0.0, 0.04, 0.08], 0.12, "mostly momentum: 66.67%"),
        ([0.001, 1.0, 0.5], [3.0, 9.0, 1.0], [0.25, 0.04, 0.01], 0.30, "earns beyond"),
        ([0.0, 1.0, 0.5], [1.0, 2.5, 3.0], [0.06, 0.02, 0.02], 0.10, "leans to the market"),
        ([0.0, 1.0, 0.5], [1.0, 1.0, 1.0], [0.1, 0.0, 0.0], 0.10, "No factor is significant"),
        ([0.0, 1.0, 0.5], [9.0, 9.0, 9.0], [-0.1, 0.0, 0.0], -0.1, "made no money"),
    ],
)
def test_the_sentence_follows_its_rules(
    coef: list[float], t: list[float], parts: list[float], mean: float, want: str
) -> None:
    fit = factors.Fit(np.array(coef), np.array(t), 0.5, 4, 500, mean / 252)
    text = factors.sentence(fit, np.array(parts), ["market", "momentum"], "this strategy")
    assert want in text


def test_the_days_and_the_t_come_from_settings() -> None:
    """DEF13: a regression's fewest days and the |t| of a significant factor."""
    assert factors.regress(np.zeros(10), np.zeros((10, 2)), min_days=10) is None  # no spread
    rng = np.random.default_rng(0)
    f = rng.normal(0, 0.01, (40, 1))
    y = 1.2 * f[:, 0] + rng.normal(0, 1e-4, 40)
    assert factors.regress(y, f) is None  # under 60
    assert factors.regress(y, f, min_days=30) is not None
    fit = factors.Fit(np.array([0.0, 1.0, 0.5]), np.array([1.0, 2.5, 3.0]), 0.5, 4, 500, 0.1 / 252)
    parts = np.array([0.06, 0.02, 0.02])
    names: list[factors.Factor] = ["market", "momentum"]
    assert "leans to" in factors.sentence(fit, parts, names, "x")
    strict = factors.sentence(fit, parts, names, "x", significant=3.5)
    assert "under 3.50" in strict
    assert "at least 90" in factors.sentence(None, None, names, "x", rows=80, min_days=90)


def test_no_fit_says_why() -> None:
    assert "Too few days" in factors.sentence(None, None, ["market"], "x", rows=59)
    assert "did not move" in factors.sentence(None, None, ["market"], "x", rows=500)


def test_the_core_is_fast(budget: Budget) -> None:
    """500 stocks over 504 days: the matrix, its denoising, the clusters and the tree; and the
    breaks' walk of 500 stocks over 2,520 days. Bounds generous for CI's runner (measured about
    0.6 s and 1 s on a laptop)."""
    rng = np.random.default_rng(0)
    t, n = 504, 500
    panel = 0.5 * rng.normal(size=(t, 1)) + rng.normal(size=(t, n))
    start = time.perf_counter()
    c = relations.denoise(relations.correlation(relations.standardise(panel)), t)
    d = relations.distance(c.matrix)
    relations.clusters(d, max(c.signals, 2))
    relations.tree(d)
    budget(time.perf_counter() - start, 8.0)
    a, b = rng.normal(size=2520), rng.normal(size=2520)
    z = breaks.rolling_z(a, 0.5 * a + b, 63)
    start = time.perf_counter()
    for _ in range(500):
        breaks.walk(z, 63, 0.95, 756, rows=breaks.MEASURED)
    budget(time.perf_counter() - start, 8.0)
