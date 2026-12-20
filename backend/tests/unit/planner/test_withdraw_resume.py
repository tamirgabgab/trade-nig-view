"""The engine stopped after a month and resumed from its state (TY10, **Stop and resume** in
``app.planner.withdraw``) runs the same months as one run from the first day."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.market import PlanError
from app.planner.withdraw import Grid, Many, Plan, Rule, resume_many, run_many
from tests.unit.planner.test_ty10_unchanged import BASE, MONTHS, NEEDS, worlds

PLANS = {
    "fixed": BASE,
    "percent": replace(BASE, rule=Rule.PERCENT, percent=0.05),
    "guardrails": replace(BASE, rule=Rule.GUARDRAILS, rate=0.06, rail=0.1),
    "vpw": replace(BASE, rule=Rule.VPW, bequest=200_000),
    "dynamic": replace(BASE, rule=Rule.DYNAMIC, percent=0.05),
    "target": replace(BASE, rule=Rule.TARGET, target=1_100_000, low=-3_000, high=9_000, cap=2_000),
    "target_monthly": replace(BASE, rule=Rule.TARGET, high=8_000, monthly=True, floor=500_000),
    "needs": replace(BASE, needs=NEEDS),
}
SERIES = (
    *("balance", "sold", "commission", "tax", "fee", "net", "due", "invested", "injected"),
    "spent",
)


def same_after(full: Many, resumed: Many, month: int, rows: slice = slice(None)) -> None:
    """The months after ``month``, the end and what is held then (``rows`` of ``full``, which
    every resumed realization repeats when it is one)."""

    def check(got: np.ndarray, want: np.ndarray, name: str) -> None:
        want = np.broadcast_to(want, got.shape)
        np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-6, err_msg=name)

    for name in SERIES:
        check(getattr(resumed, name)[:, month + 1 :], getattr(full, name)[rows, month + 1 :], name)
    check(resumed.liquidation, full.liquidation[rows], "liquidation")
    check(resumed.carried, full.carried[rows], "carried")
    check(resumed.held.units, full.held.units[rows], "held")


@settings(max_examples=40, deadline=None)
@given(st.sampled_from(sorted(PLANS)), st.integers(0, MONTHS))
def test_a_stop_and_a_resume_are_one_run(name: str, month: int) -> None:
    grid, plan = worlds(), PLANS[name]
    full = run_many(plan, grid)
    stopped, state = resume_many(plan, grid, None, month)
    assert state.month == month
    np.testing.assert_array_equal(stopped.balance[:, : month + 1], full.balance[:, : month + 1])
    same_after(full, resume_many(plan, grid, state)[0], month)


@pytest.mark.parametrize("month", [0, 12, 13, 24, 25])
@pytest.mark.parametrize("name", sorted(PLANS))
def test_a_decision_month_resumes_too(name: str, month: int) -> None:
    grid, plan = worlds(), PLANS[name]
    _, state = resume_many(plan, grid, None, month)
    same_after(run_many(plan, grid), resume_many(plan, grid, state)[0], month)


def test_one_realizations_state_spreads_over_many() -> None:
    # The state of world 0 at month 13, spread over three copies of world 0: three full runs.
    grid, plan = worlds(), PLANS["guardrails"]
    one = Grid(grid.unit[:1], grid.reinvested[:1], grid.level[:1], grid.cpi[:1])
    _, state = resume_many(plan, one, None, 13)
    three = Grid(*(np.repeat(a, 3, axis=0) for a in (one.unit, one.reinvested, one.level, one.cpi)))
    resumed = resume_many(plan, three, state)[0]
    same_after(run_many(plan, grid), resumed, 13, rows=slice(0, 1))
    # A run goes on in its own copy: the state is as it was.
    again = resume_many(plan, three, state)[0]
    np.testing.assert_array_equal(again.balance, resumed.balance)


def test_the_months_before_a_resume_are_not_short() -> None:
    # Short months up to the state do not count against the months after it.
    grid = worlds()
    plan = replace(BASE, amount=60_000)
    full = run_many(plan, grid)
    assert (full.depleted > 0).all()
    _, state = resume_many(replace(plan, amount=1.0), grid, None, 3)
    after = resume_many(replace(plan, amount=1.0), grid, state)[0]
    assert (after.depleted == 0).all()
    assert (after.short == 0).all()


def test_a_state_spreads_from_one_realization_or_keeps_its_own() -> None:
    grid = worlds()
    _, state = resume_many(Plan(1_000_000, (1, 1)), grid, None, 2)
    two = Grid(grid.unit[:2], grid.reinvested[:2], grid.level[:2], grid.cpi[:2])
    with pytest.raises(PlanError, match="spreads"):
        resume_many(Plan(1_000_000, (1, 1)), two, state)
