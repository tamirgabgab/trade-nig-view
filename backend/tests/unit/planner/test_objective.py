"""TY0's objectives by hand (``app.planner.objective``): vectors worked on paper."""

from __future__ import annotations

import numpy as np
import pytest

from app.planner.objective import Kind, Objective, score

TIMES = np.array([0.0, 1.0, 2.0, 3.0])
WORTH = np.array([100.0, 110.0, 90.0, 120.0])
#: A year at 1,000 a month, then a year at 4,000.
INCOME = np.array([1_000.0] * 12 + [4_000.0] * 12)
MONTHS = np.arange(25) / 12


def _one(kind: Kind, **kw: float) -> float:
    return float(score(Objective(kind=kind, **kw), TIMES, WORTH, goal=120.0))


def _income(kind: Kind, **kw: float) -> float:
    worth = np.full(25, 0.0)
    return float(score(Objective(kind=kind, **kw), MONTHS, worth, INCOME))


def test_end_value_is_the_last_point() -> None:
    assert _one(Kind.END_VALUE) == 120.0


def test_average_is_the_trapezoid_area_over_the_years() -> None:
    # (105 + 100 + 105) shekel-years over 3 years.
    assert _one(Kind.AVERAGE) == pytest.approx(310 / 3, rel=1e-12)


def test_average_of_one_point_is_that_point() -> None:
    got = score(Objective(kind=Kind.AVERAGE), np.array([0.0]), np.array([42.0]))
    assert float(got) == 42.0


def test_drawdown_penalty() -> None:
    # The fall from 110 to 90 is 2/11 of the peak.
    assert _one(Kind.DRAWDOWN) == pytest.approx(120 * (1 - 2 / 11), rel=1e-12)
    assert _one(Kind.DRAWDOWN, penalty=0.0) == 120.0


def test_slope_over_all_points_when_the_horizon_is_short() -> None:
    # Sum of (t - 1.5)(w - 105) = 20 over the sum of (t - 1.5)^2 = 5.
    assert _one(Kind.SLOPE) == pytest.approx(4.0, rel=1e-12)


def test_slope_over_the_last_years_only() -> None:
    # The last 1.5 years hold t = 2 and 3: (120 - 90) / 1.
    assert _one(Kind.SLOPE, years=1.5) == pytest.approx(30.0, rel=1e-12)


def test_goal_counts_reaching_it() -> None:
    assert _one(Kind.GOAL) == 1.0
    assert _one(Kind.GOAL, goal=121.0) == 0.0


def test_withdrawals_and_the_worst_year() -> None:
    assert _income(Kind.WITHDRAWALS) == 60_000.0
    assert _income(Kind.WORST_YEAR) == 1_000.0


@pytest.mark.parametrize(
    ("gamma", "expected"),
    [(0.0, 2_500.0), (1.0, 2_000.0), (2.0, 1_600.0)],  # arithmetic, geometric, harmonic
)
def test_certainty_equivalent_of_consumption(gamma: float, expected: float) -> None:
    assert _income(Kind.CONSUMPTION, gamma=gamma) == pytest.approx(expected, rel=1e-12)


def test_a_year_with_nothing_has_no_certainty_equivalent_above_zero() -> None:
    income = np.array([1_000.0] * 12 + [0.0] * 12)
    worth = np.zeros(25)
    assert float(score(Objective(kind=Kind.CONSUMPTION), MONTHS, worth, income)) == 0.0
    half = float(score(Objective(kind=Kind.CONSUMPTION, gamma=0.5), MONTHS, worth, income))
    assert half == pytest.approx(((1_000**0.5) / 2) ** 2, rel=1e-12)


def test_present_value_discounts_the_income_and_weighs_the_bequest() -> None:
    got = score(
        Objective(kind=Kind.PRESENT_VALUE, discount=0.1, bequest=0.5),
        np.array([0.0, 1.0]),
        np.array([0.0, 200.0]),
        np.array([100.0]),
    )
    assert float(got) == pytest.approx(100 / 1.1 + 0.5 * 200 / 1.1, rel=1e-12)


def test_under_a_year_the_months_are_one_year() -> None:
    income = np.array([1_000.0, 3_000.0])
    got = score(Objective(kind=Kind.WORST_YEAR), np.arange(3) / 12, np.zeros(3), income)
    assert float(got) == 2_000.0


def test_an_income_objective_needs_the_income() -> None:
    with pytest.raises(ValueError, match="income"):
        score(Objective(kind=Kind.WITHDRAWALS), TIMES, WORTH)


def test_the_exit_is_not_a_fall() -> None:
    """A rising path, sold at the end for less after the tax: no drawdown, the slope of the path."""
    times, worth, net = np.array([0.0, 1.0, 2.0]), np.array([100.0, 200.0, 400.0]), np.array(325.0)
    drawdown = score(Objective(kind=Kind.DRAWDOWN), times, worth, end=net)
    assert float(drawdown) == 325.0
    assert float(score(Objective(kind=Kind.SLOPE), times, worth, end=net)) == 150.0
    # The average and the end value end at what one is left with: (150 + 262.5) / 2.
    assert float(score(Objective(kind=Kind.AVERAGE), times, worth, end=net)) == 206.25
    assert float(score(Objective(kind=Kind.END_VALUE), times, worth, end=net)) == 325.0


def test_a_deeper_fall_never_raises_a_score() -> None:
    times = np.array([0.0, 1.0, 2.0])
    worth = np.array([[100.0, 50.0, -10.0], [100.0, 90.0, 80.0], [100.0, 20.0, 60.0]])
    got = score(Objective(kind=Kind.DRAWDOWN, penalty=2.0), times, worth)
    # In debt: the end value as it is; λD = 0.4: 80 * 0.6; λD = 1.6 > 1: nothing.
    np.testing.assert_allclose(got, [-10.0, 48.0, 0.0])


def test_a_goal_per_realization() -> None:
    times, worth = np.array([0.0, 1.0]), np.array([[100.0, 150.0], [300.0, 250.0]])
    got = score(Objective(kind=Kind.GOAL), times, worth, goal=worth[:, 0])
    np.testing.assert_array_equal(got, [1.0, 0.0])
