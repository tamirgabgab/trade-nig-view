"""QB2b (ADR 0145): the walk forward net of costs and the style analysis against the plain-loop
golden models (``tests/golden/etf_lab_models.py``), ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import etf_lab, optimal
from tests.golden import etf_lab_models as g
from tests.golden.optimal_models import returns

RTOL, ATOL = 1e-9, 1e-12
WINDOW, HOLD, PER_YEAR, COST = 60, 21, 252, 0.0005


def data(seed: int, n: int, t: int = 200) -> tuple[np.ndarray, np.ndarray, optimal.Inputs]:
    base = returns(seed, t, n)
    r = (base + 0.8 * base[:, :1]) * np.linspace(0.6, 2.0, n)
    bench = (
        r @ np.random.default_rng(seed).dirichlet(np.ones(n))
        + 0.002 * returns(seed + 9, t, 1)[:, 0]
    )
    x = optimal.Inputs(
        [f"S{i}" for i in range(n)], "ledoit_wolf", 0.94, 3.0, "bayes_stein", np.full((t, n), 0.01)
    )
    return r, bench, x


@pytest.mark.parametrize(("seed", "n"), [(1, 2), (2, 3), (3, 5)])
@pytest.mark.parametrize("method", etf_lab.AGAINST)
def test_the_walk_matches_the_loop(seed: int, n: int, method: etf_lab.Method) -> None:
    r, bench, x = data(seed, n)
    limits = etf_lab.Limits(cap=0.45)
    got = etf_lab.walk(r, [method], WINDOW, HOLD, WINDOW, PER_YEAR, x, limits, COST, bench)[method]
    want = g.walk(r, method, WINDOW, HOLD, WINDOW, PER_YEAR, x, limits, COST, bench)
    for name, value in want.items():
        np.testing.assert_allclose(getattr(got, name), value, rtol=RTOL, atol=ATOL, err_msg=name)


@pytest.mark.parametrize(("seed", "n"), [(1, 2), (2, 3), (3, 5), (4, 8)])
def test_the_style_weights_match_the_enumeration(seed: int, n: int) -> None:
    r, bench, _ = data(seed, n)
    w, r2 = etf_lab.style_weights(r, bench)
    want_w, want_r2 = g.style(r, bench)
    np.testing.assert_allclose(w, want_w, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(r2, want_r2, rtol=RTOL, atol=ATOL)
