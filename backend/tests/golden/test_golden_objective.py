"""TY0's objectives against the scalar model (``objective_model``) at rtol=1e-9, atol=1e-12:
every objective on a batch of random withdrawal-like paths (a shared monthly grid, some running
out, a net end value apart from the path), and on single paths of an irregular grid as Compare's
are."""

from __future__ import annotations

import numpy as np
import pytest

from app.planner.objective import Kind, Objective, score
from tests.golden.objective_model import g_score

RTOL, ATOL = 1e-9, 1e-12
PARAMS = {"discount": 0.02, "bequest": 0.5, "gamma": 2.0, "penalty": 1.0, "years": 5.0}


def _batch(seed: int, months: int, count: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    times = np.arange(months + 1) / 12
    steps = np.exp(rng.normal(0.004, 0.045, (count, months)))
    worth = 1_000_000 * np.concatenate([np.ones((count, 1)), np.cumprod(steps, axis=1)], axis=1)
    income = rng.uniform(2_000, 6_000, (count, months))
    # A third of them run out half way: nothing paid and nothing left from then on.
    out = np.arange(count) % 3 == 0
    income[out, months // 2 :] = 0.0
    worth[out, months // 2 + 1 :] = 0.0
    return times, worth, income


@pytest.mark.parametrize("kind", list(Kind))
@pytest.mark.parametrize("gamma", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("months", [7, 12, 30, 361])
def test_batch_against_the_model(kind: Kind, gamma: float, months: int) -> None:
    times, worth, income = _batch(months, months, 40)
    params = {**PARAMS, "gamma": gamma, "penalty": 2.5}
    # The exit's costs and tax: the net end value below the path's last point, some in debt.
    end = worth[:, -1] * 0.8 - np.where(np.arange(len(worth)) % 5 == 1, 300_000.0, 0.0)
    got = score(Objective(kind=kind, **params), times, worth, income, goal=1_200_000, end=end)
    expected = [
        g_score(
            kind.value,
            times.tolist(),
            worth[i].tolist(),
            income[i].tolist(),
            goal=1_200_000,
            end=float(end[i]),
            **params,
        )
        for i in range(len(worth))
    ]
    np.testing.assert_allclose(got, expected, rtol=RTOL, atol=ATOL)


@pytest.mark.parametrize("kind", [k for k in Kind if k not in {Kind.WITHDRAWALS}])
def test_irregular_grid_against_the_model(kind: Kind) -> None:
    """Compare's paths: month dates and a sale's days after them, one path at a time."""
    rng = np.random.default_rng(7)
    days = np.cumsum(rng.integers(25, 35, 140))
    times = np.concatenate([[0.0], days / 365.25])
    worth = np.concatenate([[500_000.0], 500_000 * np.cumprod(np.exp(rng.normal(0, 0.05, 140)))])
    income = rng.uniform(0, 4_000, 140)
    got = score(Objective(kind=kind, goal=600_000.0), times, worth, income)
    expected = g_score(
        kind.value, times.tolist(), worth.tolist(), income.tolist(), goal=600_000.0, **PARAMS
    )
    np.testing.assert_allclose(got, expected, rtol=RTOL, atol=ATOL)
