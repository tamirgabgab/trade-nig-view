"""A synthetic twin (``app.data.synthetic_fit``, TY5) as a DUT.

* the pieces against scalar loops: the memory's OLS, GARCH's variances and its log-likelihood;
* the round trip: the twin's K2 targets give back the source's daily mean and variance;
* recovery: on K2's own draws the fit finds the family and the parameters within stated
  tolerances (each with its reason: the sampling error of the days drawn);
* honesty: no clustering on returns without it, the uniform refused where it cannot hold a day,
  a volatility beyond K2's bounds held at its bound and said, jumps said to be left out.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from app.data.synthetic_fit import fit, garch, nll_grid, stats, variances
from app.data.synthetic_returns import parametric_returns, targets
from app.models.bars import FloatArray
from app.models.synthetic import YEAR_BARS, ReturnShape
from tests.unit.planner.test_learn_examples import shows


def draws(n: int = 20_000, seed: int = 1, **shape: Any) -> FloatArray:
    return parametric_returns(ReturnShape.model_validate(shape), n, seed).returns


def test_the_memory_is_the_lag_one_least_squares() -> None:
    r = draws(5_000, memory=0.2)
    x = [v - sum(r) / len(r) for v in r]
    want = sum(x[t] * x[t - 1] for t in range(1, len(x))) / sum(v * v for v in x[:-1])
    assert fit(r).shape.memory == pytest.approx(want, rel=1e-9)
    assert stats(r).autocorrelation == pytest.approx(want, rel=1e-9)


def test_garch_variances_and_likelihood_match_scalar_loops() -> None:
    e = draws(800, seed=4) - 0.0003
    q = float(np.mean(e**2))
    a, b = 0.07, 0.88
    h = [q]
    for t in range(1, len(e)):
        h.append(q * (1 - a - b) + a * float(e[t - 1]) ** 2 + b * h[-1])
    np.testing.assert_allclose(variances(e, q, a, b), h, rtol=1e-12)
    want = 0.5 * sum(math.log(v) + float(x) ** 2 / v for v, x in zip(h, e, strict=True))
    got = nll_grid(e, q, np.array([a, 0.0]), np.array([b, 0.0]))
    assert got[0] == pytest.approx(want, rel=1e-12)
    assert got[1] == pytest.approx(0.5 * len(e) * (math.log(q) + 1), rel=1e-12)


@pytest.mark.parametrize(
    "shape",
    [
        {"distribution": "normal", "mean_pct": 6.0, "vol_pct": 15.0},
        {
            "distribution": "student_t",
            "df": 5.0,
            "memory": 0.1,
            "garch_alpha": 0.08,
            "garch_beta": 0.9,
        },
        {"distribution": "laplace", "mean_pct": -5.0, "vol_pct": 40.0, "memory": -0.05},
    ],
)
def test_the_twins_targets_give_back_the_daily_mean_and_variance(shape: dict[str, Any]) -> None:
    r = draws(8_000, **shape)
    got = fit(r)
    t = targets(got.shape)
    assert t.m == pytest.approx(float(r.mean()), rel=1e-9, abs=1e-14)
    assert t.gamma0 == pytest.approx(float(r.var()), rel=1e-9)
    # So the dialog's two columns agree on the mean and sigma, in the same formulas.
    assert got.twin.mean_pct == pytest.approx(got.source.mean_pct, rel=1e-7)
    assert got.twin.vol_pct == pytest.approx(got.source.vol_pct, rel=1e-9)


def test_k2s_own_draws_are_recovered() -> None:
    truth = {
        "distribution": "student_t",
        "df": 5.0,
        "memory": 0.1,
        "garch_alpha": 0.08,
        "garch_beta": 0.9,
        "mean_pct": 8.0,
        "vol_pct": 20.0,
    }
    found = fit(draws(20_000, seed=2, **truth))
    s = found.shape
    assert s.distribution == "student_t"
    # Tolerances from the sampling error over 20,000 days (about 77 years of K2's calendar):
    # the yearly mean's standard error is about 20% / sqrt(77) = 2.3 points (3 allowed, the
    # clustering widens it); the volatility's is wide with GARCH at a + b = 0.98 and t(5) shocks,
    # whose sample variance is skewed low (seeds 1 to 4 gave 17.8 to 19.0 from paths whose own
    # variance it inverts exactly, the round-trip test), so 12%; phi's 1/sqrt(n) = 0.007; QMLE's
    # a and b and the t's nu a few hundredths and ~0.3 at this length (each allowed about 3
    # standard errors).
    assert s.mean_pct == pytest.approx(8.0, abs=3.0)
    assert s.vol_pct == pytest.approx(20.0, rel=0.12)
    assert s.memory == pytest.approx(0.1, abs=0.025)
    assert s.garch_alpha == pytest.approx(0.08, abs=0.025)
    assert s.garch_beta == pytest.approx(0.9, abs=0.04)
    assert s.df == pytest.approx(5.0, abs=1.0)
    assert s.jumps_per_year == 0
    assert any("Jumps are not fitted" in n for n in found.notes)


@pytest.mark.parametrize(
    ("shape", "family"),
    [
        ({"distribution": "normal"}, "normal"),
        ({"distribution": "laplace"}, "laplace"),
        ({"distribution": "skew_normal", "skew": -4.0}, "skew_normal"),
        ({"distribution": "uniform"}, "uniform"),
    ],
)
def test_the_lowest_aic_names_the_family_drawn(shape: dict[str, Any], family: str) -> None:
    found = fit(draws(10_000, seed=3, **shape))
    assert found.shape.distribution == family
    assert len(found.families) == 5


def test_no_clustering_is_found_where_there_is_none() -> None:
    found = fit(draws(10_000, seed=5))
    assert (found.shape.garch_alpha, found.shape.garch_beta) == (0.0, 0.0)
    assert any("No volatility clustering" in n for n in found.notes)
    assert garch(draws(3_000, seed=6) - 0.0003)[:2] == (0.0, 0.0)


def test_the_uniform_cannot_hold_fat_tailed_days() -> None:
    found = fit(draws(10_000, seed=7, distribution="student_t", df=4.0))
    uniform = next(f for f in found.families if f.distribution == "uniform")
    assert (uniform.log_likelihood, uniform.aic) == (None, None)


def test_a_volatility_past_k2s_bound_is_held_and_said() -> None:
    r = draws(5_000, seed=8, vol_pct=100.0) * 1.6  # ~160% a year, a crypto's
    found = fit(r)
    assert found.shape.vol_pct == 100.0
    assert any(n.startswith("Volatility held at its bound 100") for n in found.notes)
    assert ReturnShape.model_validate(found.shape.model_dump()) == found.shape


def test_the_statistics_use_the_previews_year() -> None:
    r = np.array([0.01, -0.02, 0.015, 0.0, -0.005])
    got = stats(r)
    mean, sd = r.mean(), r.std()
    assert got.mean_pct == pytest.approx(((1 + mean) ** YEAR_BARS - 1) * 100)
    assert got.vol_pct == pytest.approx(sd * math.sqrt(YEAR_BARS) * 100)
    assert got.skewness == pytest.approx(float(np.mean(((r - mean) / sd) ** 3)))
    assert got.days == 5


@pytest.mark.parametrize(("memory", "vol", "mean"), [(0.0, 19.39, 13.93), (0.1, 21.42, 14.40)])
def test_the_learn_pages_twin_example(memory: float, vol: float, mean: float) -> None:
    # docs/indicators/synthetic-symbols.md: a daily mean of 0.05% and sd of 1.2%, normal. The
    # page's sigma and mu (to two decimals) are those whose K2 targets give them back.
    t = targets(ReturnShape(mean_pct=mean, vol_pct=vol, memory=memory))
    # Tolerances: the page's two decimals (0.005 of a percent) move sigma by 2.6e-4 relative and
    # the daily mean by under 2e-7.
    assert t.m == pytest.approx(0.0005, abs=2e-7)
    assert math.sqrt(t.gamma0) == pytest.approx(0.012, rel=3e-4)
    shows("synthetic-symbols", f"= {vol:.2f}\\,\\%$", f"{mean:.2f}\\,\\%$")


def test_a_range_that_does_not_move_is_refused() -> None:
    with pytest.raises(ValueError, match="do not move"):
        fit(np.zeros(500))


def test_the_twins_column_carries_its_layers_tails() -> None:
    # A normal family adds no kurtosis; GARCH's clusters do, and one twin path shows them.
    got = fit(draws(8_000, seed=4, garch_alpha=0.12, garch_beta=0.85))
    assert got.shape.distribution == "normal"
    assert got.shape.garch_alpha > 0
    assert got.twin.excess_kurtosis is not None
    assert got.twin.excess_kurtosis > 0.5
