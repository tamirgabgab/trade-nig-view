"""The return a plan's withdrawals need (CR3): against the annuity's own rate, and each stretch
against a run at every rate."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner import study
from app.planner.withdraw import Lots, Needs, Plan, Rule, assumed_grid, run
from app.planner.withdraw_study import RETURN_TOLERANCE, at_returns, needed_return, return_matters


def lasts(plan: Plan, months: int, rate: float, rise: float = 0.0, *, law: bool = False) -> bool:
    cpi = (1.0 + rise) ** (np.arange(months + 1) / 12.0)
    return run(plan, assumed_grid(months, rate, cpi, real=not law, law=law)).depleted is None


@settings(max_examples=40)
@given(
    months=st.integers(2, 480),
    share=st.floats(0.002, 0.2),
    capital=st.floats(1e4, 1e8),
)
def test_with_no_tax_it_is_the_annuitys_rate(months: int, share: float, capital: float) -> None:
    amount = capital * share
    plan = Plan(capital, amount=amount, indexed=False, gains_tax=0.0)
    found = needed_return(plan, assumed_grid(months, 0.05, np.ones(months + 1)), None, None)
    paid = np.arange(1, months + 1) / 12.0

    def worth(rate: float) -> float:  # the withdrawals' value on the first day
        return float((amount * (1.0 + rate) ** -paid).sum())

    if worth(1.0) > capital:
        assert [r.leader for r in found] == [-1]
    elif worth(-0.5) <= capital:
        assert [r.leader for r in found] == [1]
    else:
        assert [r.leader for r in found] == [-1, 1]
        (rate,) = study.crossings(found)
        assert worth(rate + 2 * RETURN_TOLERANCE) <= capital <= worth(rate - 2 * RETURN_TOLERANCE)


@pytest.mark.parametrize("law", [False, True])
@pytest.mark.parametrize(
    "plan",
    [
        Plan(1e6, cost_share=0.3, amount=6_000, sell=0.002, management=0.007, monthly_fee=20),
        Plan(1e6, cost_share=1.0, rule=Rule.TARGET, target=1.1e6, low=4_000, high=9_000, cap=0),
        Plan(1e6, cost_share=0.6, rule=Rule.GUARDRAILS, rate=0.08),
        Plan(
            1e6,
            rule=Rule.PERCENT,
            percent=0.04,
            needs=Needs(np.eye(1, 241, 200)[0] * 7e5, np.zeros(241), np.zeros(241)),
        ),
    ],
    ids=["fixed", "target", "guardrails", "a need"],
)
def test_every_stretch_is_what_a_run_at_its_returns_says(plan: Plan, law: bool) -> None:
    cpi = 1.03 ** (np.arange(241) / 12.0)
    found = needed_return(plan, assumed_grid(240, 0.05, cpi, real=not law, law=law), None, None)
    assert return_matters(plan)
    assert len(found) > 1
    for stretch in found:
        width = stretch.high - stretch.low
        for at in (0.0, 0.1, 0.5, 0.9, 1.0):
            rate = stretch.low + width * at + RETURN_TOLERANCE * (1 - 2 * at)
            assert lasts(plan, 240, rate, 0.03, law=law) == (stretch.leader == 1)


def test_only_the_growth_is_replaced() -> None:
    # Two assets of any prices, the plan's own index and lots: at a flat return each keeps its
    # first price, and a lot's cost stays its cost.
    cpi = np.linspace(1.0, 1.2, 25)
    grid = assumed_grid(24, 0.3, cpi, law=True)
    unit = np.hstack([grid.unit * 7.0, grid.unit * 0.5])
    level = np.hstack([grid.level, np.linspace(1.0, 0.8, 25)[:, None]])
    grid = replace(grid, unit=unit, level=level, reinvested=unit * 0.01, plain=unit * 0.01)
    flat = at_returns(grid, [0.0, 0.21])
    assert flat.unit[0].tolist() == [[7.0, 0.5]] * 25
    assert flat.unit[1, 24] == pytest.approx([7.0 * 1.21**2, 0.5 * 1.21**2])
    assert not flat.reinvested.any()
    assert flat.plain is not None
    assert not flat.plain.any()
    assert np.array_equal(flat.level[1], level)
    # 1,000 of each, bought at half: 24 months of 100 net need the tax's 25% of the gain too.
    half = np.array([[500.0, 500.0]])
    lots = Lots(np.array([[1000 / 7, 2000.0]]), half, half)
    plan = Plan(0.0, (0.5, 0.5), amount=90, indexed=False)
    (rate,) = study.crossings(needed_return(plan, grid, None, lots))
    for step, paid in ((1e-4, True), (-1e-4, False)):
        one = at_returns(grid, [rate + step])
        many = run(plan, replace(grid, unit=one.unit[0], reinvested=one.reinvested[0],
                                 plain=one.reinvested[0]), None, lots)  # fmt: skip
        assert (many.depleted is None) == paid


def test_a_rule_of_a_share_needs_no_return() -> None:
    assert not return_matters(Plan(1e6, rule=Rule.PERCENT, percent=0.04))
    assert not return_matters(Plan(1e6, rule=Rule.VPW))
