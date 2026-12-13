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


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("gross", [1.0, 6.0])  # 6: shorts deep enough to be ruined sometimes
def test_a_holds_returns_with_borrow_and_ruin_match_the_loop(seed: int, gross: float) -> None:
    """QB-D18 and QB-D21: the new step (not the walk's golden model, which stays) against its
    own loop, ``rtol=1e-9, atol=1e-12``."""
    rng = np.random.default_rng(seed)
    ahead = rng.normal(0.0, 0.04 * gross / 2, (21, 4))  # gross 6: 4 of the 6 seeds ruined
    w = rng.normal(0.0, gross / 2, 4)
    w += (1 - w.sum()) / 4  # a budget of 1
    got, held, gone = etf_lab.held_returns(ahead, w, 0.001, 0.01 / 252)
    want, want_held, want_gone = g.held_returns(ahead, w, 0.001, 0.01 / 252)
    assert gone == want_gone
    np.testing.assert_allclose(got, want, rtol=RTOL, atol=ATOL)
    np.testing.assert_allclose(held, want_held, rtol=RTOL, atol=ATOL)


def test_a_ruined_book_ends_at_minus_100_and_stays_flat() -> None:
    """Long 5, short 4 of a stock up 20% a day: 0.2 left after day 1, below zero on day 2."""
    ahead = np.array([[0.0, 0.2], [0.0, 0.2], [0.0, 0.2], [0.05, 0.0], [0.05, 0.0]])
    daily, _, gone = etf_lab.held_returns(ahead, np.array([5.0, -4.0]), 0.0, 0.0)
    assert gone
    assert daily[1] == -1.0
    assert (daily[2:] == 0).all()
    assert np.prod(1 + daily) == 0.0
    r = np.vstack([np.full((60, 2), 0.001), np.tile(ahead, (20, 1))])
    x = optimal.Inputs(["A", "B"], "sample", 0.94, 3.0, "sample", np.full((len(r), 2), 0.01))
    out = etf_lab.walk(r, ["equal"], 60, 21, 60, 252, x, etf_lab.DEFAULTS, 0.0)["equal"]
    assert not out.ruined  # 1/N is long only
