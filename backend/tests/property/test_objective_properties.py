"""Properties of TY0's objectives (``app.planner.objective``): the present value with no
discount and no bequest is the total withdrawn; the certainty equivalent lies between the worst
and the best year and is the mean at gamma 0; a constant added to the path moves the end value
and the average by it and leaves the slope; a positive scale moves every money objective by it
and leaves the goal's answer when the goal scales too."""

from __future__ import annotations

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from app.planner.objective import Kind, Objective, score, yearly

money = st.floats(1.0, 1e7, allow_nan=False, allow_infinity=False)


@st.composite
def paths(draw: st.DrawFn) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    months = draw(st.integers(1, 60))
    rng = np.random.default_rng(draw(st.integers(0, 2**31 - 1)))
    worth = rng.uniform(0, 2e6, months + 1)
    income = rng.uniform(1, 1e4, months)
    return np.arange(months + 1) / 12, worth, income


@given(paths())
def test_present_value_without_discount_or_bequest_is_the_total(
    p: tuple[np.ndarray, np.ndarray, np.ndarray],
) -> None:
    times, worth, income = p
    pv = score(Objective(kind=Kind.PRESENT_VALUE, discount=0.0, bequest=0.0), times, worth, income)
    total = score(Objective(kind=Kind.WITHDRAWALS), times, worth, income)
    np.testing.assert_allclose(pv, total, rtol=1e-12)


@given(paths(), st.floats(0.0, 10.0))
def test_certainty_equivalent_between_the_worst_and_the_best_year(
    p: tuple[np.ndarray, np.ndarray, np.ndarray], gamma: float
) -> None:
    times, worth, income = p
    years = yearly(income)
    ce = float(score(Objective(kind=Kind.CONSUMPTION, gamma=gamma), times, worth, income))
    assert years.min() * (1 - 1e-9) <= ce <= years.max() * (1 + 1e-9)


@given(paths())
def test_certainty_equivalent_at_gamma_zero_is_the_mean(
    p: tuple[np.ndarray, np.ndarray, np.ndarray],
) -> None:
    times, worth, income = p
    ce = score(Objective(kind=Kind.CONSUMPTION, gamma=0.0), times, worth, income)
    np.testing.assert_allclose(ce, yearly(income).mean(), rtol=1e-9)


@given(paths(), st.floats(-1e6, 1e6))
def test_a_constant_moves_the_end_and_the_average_and_not_the_slope(
    p: tuple[np.ndarray, np.ndarray, np.ndarray], c: float
) -> None:
    times, worth, _ = p
    for kind in (Kind.END_VALUE, Kind.AVERAGE):
        before = float(score(Objective(kind=kind), times, worth))
        after = float(score(Objective(kind=kind), times, worth + c))
        np.testing.assert_allclose(after, before + c, rtol=1e-9, atol=1e-6)
    np.testing.assert_allclose(
        score(Objective(kind=Kind.SLOPE), times, worth + c),
        score(Objective(kind=Kind.SLOPE), times, worth),
        rtol=1e-9,
        atol=1e-6,
    )


@given(paths(), st.floats(0.01, 100.0))
def test_a_scale_scales_the_money_objectives(
    p: tuple[np.ndarray, np.ndarray, np.ndarray], a: float
) -> None:
    times, worth, income = p
    for kind in Kind:
        if kind is Kind.GOAL:
            continue
        before = float(score(Objective(kind=kind), times, worth, income))
        after = float(score(Objective(kind=kind), times, worth * a, income * a))
        np.testing.assert_allclose(after, before * a, rtol=1e-9, atol=1e-9)
    goal = float(worth[-1])
    reached = score(Objective(kind=Kind.GOAL), times, worth * a, goal=goal * a)
    assert float(reached) == 1.0


@given(paths())
def test_end_value_is_the_last_point_of_every_path(
    p: tuple[np.ndarray, np.ndarray, np.ndarray],
) -> None:
    times, worth, _ = p
    batch = np.stack([worth, worth * 2])
    np.testing.assert_array_equal(
        score(Objective(), times, batch), [worth[-1], 2 * worth[-1]]
    )
