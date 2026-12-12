"""QB8 (ADR 0154): the vectorised ranking math against its scalar-loop golden model
(``ranking_models``) on random panels with ties and gaps, ``rtol=1e-9, atol=1e-12``."""

from __future__ import annotations

import numpy as np
import pytest

from app.analysis import ranking as rk
from tests.golden import ranking_models as gm
from tests.golden.harness import compare

SEEDS = (1, 2, 3)


def _panel(seed: int, t: int = 70, n: int = 12) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    close = np.exp(np.cumsum(rng.normal(0, 0.02, size=(t, n)), axis=0))
    close[rng.random((t, n)) < 0.05] = np.nan
    f = np.round(rng.normal(size=(t, n)), 1)  # ties
    f[rng.random((t, n)) < 0.1] = np.nan
    return close, f, rng.uniform(0, 0.003, n)


@pytest.mark.parametrize("seed", SEEDS)
def test_ranks_and_forward_returns(seed: int) -> None:
    close, f, _ = _panel(seed)
    want = np.array([gm.rank_row(list(row)) for row in f])
    compare(rk.ranks(f).ravel(), want.ravel())
    for h in (1, 5):
        compare(rk.forward_returns(close, h).ravel(), gm.forward(close, h).ravel())


@pytest.mark.parametrize("seed", SEEDS)
@pytest.mark.parametrize("h", [1, 5, 10])
def test_daily_ic_and_newey_west(seed: int, h: int) -> None:
    close, f, _ = _panel(seed)
    y = rk.forward_returns(close, h)
    ic = rk.daily_ic(f, y, 6).ic
    want = gm.daily_ic(f, y, 6)
    compare(ic, want)
    got = rk.newey_west(ic, h)
    mean, t, p = gm.newey_west(want, h)
    compare(np.array([got.mean, got.t, got.p]), [mean, t, p])


@pytest.mark.parametrize("seed", SEEDS)
def test_quantiles_tranches_and_composite(seed: int) -> None:
    close, f, cost = _panel(seed)
    y = rk.forward_returns(close, 5)
    got = rk.quantiles(f, y, cost, 3, 6)
    gross, net = gm.quantiles(f, y, cost, 3, 6)
    compare(got.gross, gross)
    compare(got.net, net)
    top = rk.top(f, -1.0, 3, 6)
    compare(rk.tranches(top, close, cost, 5), gm.tranches(top, close, cost, 5))
    g = np.round(np.random.default_rng(seed + 9).normal(size=f.shape), 1)
    compare(rk.composite([f, g], [1.0, -1.0]).ravel(), gm.composite([f, g], [1.0, -1.0]).ravel())
