"""QB3 (ADR 0147): the family tests against their plain-loop golden models
(``tests/golden/family_models.py``) on the same bootstrap indices, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.backtest import evaluation as ev
from tests.golden import family_models as g

RTOL, ATOL = 1e-9, 1e-12
CASES = [(1, 30, 4, 5), (2, 60, 6, 1), (3, 45, 5, 12)]


def excess(seed: int, n: int, k: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    d = rng.standard_t(4, (n, k)) * 0.01 + rng.normal(0, 0.0015, k)
    d[:, 0] = 0.0  # the benchmark itself
    d[:, -1] -= 0.01  # very poor
    return d


@pytest.mark.parametrize(("seed", "n", "k", "block"), CASES)
def test_the_resampled_means_match_the_loop(seed: int, n: int, k: int, block: int) -> None:
    d = excess(seed, n, k)
    got = ev.family_means(d, block, 230, seed)
    want = g.means(d, g.indices(n, block, 230, seed))
    np.testing.assert_allclose(got, want, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize(("seed", "n", "k", "block"), CASES)
@pytest.mark.parametrize("method", ["bh", "by"])
@pytest.mark.parametrize("alpha", [0.05, 0.2])
def test_the_family_tests_match_the_loop(
    seed: int, n: int, k: int, block: int, method: ev.FdrMethod, alpha: float
) -> None:
    d = excess(seed, n, k)
    star = g.means(d, g.indices(n, block, 230, seed))
    got = ev.family_test(d, np.asarray(star), alpha, 0.1, method)
    want = g.family(d, star, alpha, 0.1, method == "by")
    for name, value in want.items():
        np.testing.assert_allclose(
            np.asarray(getattr(got, name), dtype=np.float64),
            np.asarray(value, dtype=np.float64),
            rtol=RTOL,
            atol=ATOL,
            err_msg=name,
        )


def test_bh_matches_the_loop_with_ties() -> None:
    p = [0.01, 0.04, 0.04, 0.03, 1.0, 0.2, 0.0]
    for by in (False, True):
        np.testing.assert_allclose(
            ev.fdr(np.asarray(p), "by" if by else "bh"), g.bh(p, by), rtol=RTOL, atol=ATOL
        )
