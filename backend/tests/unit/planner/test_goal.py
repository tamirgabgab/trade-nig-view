"""What reaches a goal (CR3): the multiple of the deposits against the closed form, the first day
against every day of the plan."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from app.planner import study
from app.planner.deposit_rules import DepositRule, Rates, ruled
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.goal import first_reached, multiples
from app.planner.inflation import assumed_cpi
from app.planner.market import PlanError

START = date(2020, 1, 31)
NO_RATES = Rates(np.array([0]), np.array([0.0]))


@given(
    stay=st.floats(0, 1e6),
    stay_gain=st.floats(-1e6, 1),
    sells=st.floats(100, 1e6),
    gain=st.floats(-2, 1),
    tax=st.floats(0, 0.5),
    goal=st.floats(1, 1e7),
)
def test_the_multiple_solves_the_docstrings_net(
    stay: float, stay_gain: float, sells: float, gain: float, tax: float, goal: float
) -> None:
    fixed_gain = stay * stay_gain if stay_gain > 0 else stay_gain  # at most what it sells for

    def net(s: float) -> float:
        return stay + s * sells - tax * max(fixed_gain + s * gain * sells, 0.0)

    found = multiples(net, goal, 1e-9)
    if net(0.0) >= goal:
        assert [r.leader for r in found] == [1]
        return
    # Nearer than that, the points read beside the root are all "equal" (``study.EQUAL``), and the
    # answer is a stretch, not a point: two of them differ by a tenth of the way at least.
    assume(goal - net(0.0) > 20 * study.EQUAL)
    (s,) = study.crossings(found)
    assert [r.leader for r in found] == [-1, 1]
    # On one side of the bend or the other the net is a line: the root of that line.
    lines = ((stay, sells), (stay - tax * fixed_gain, sells * (1.0 - tax * gain)))
    roots = [(goal - a) / b for a, b in lines]
    assert min(abs(s - root) for root in roots) <= 2e-9 + 1e-9 * s
    assert net(s) == pytest.approx(goal, abs=1e-6 * goal + 1e-3)


def test_a_goal_no_multiple_reaches_and_a_multiple_the_plan_cannot_run_at() -> None:
    assert [r.leader for r in multiples(lambda _: 5.0, 10.0, 1e-9)] == [-1]

    def never_at_none(s: float) -> float:
        if s == 0.0:
            raise PlanError("no deposit")
        return 4.0 * s

    # Told, not skipped: a gap at 0 would read as "none needed".
    with pytest.raises(PlanError, match="no deposit"):
        multiples(never_at_none, 10.0, 1e-9)


@given(st.lists(st.booleans(), min_size=1, max_size=400), st.integers(0, 40))
def test_the_first_day_is_the_first_of_all_days_unless_between_two_months(
    met: list[bool], months: int
) -> None:
    end = START + timedelta(days=len(met))
    dates = [add_months(START, k) for k in range(months)]
    found = first_reached(lambda d: met[(d - START).days - 1], START, dates, end)
    every = [START + timedelta(days=k + 1) for k, ok in enumerate(met) if ok]
    checked = [d for d in (*dates, end) if START < d <= end]
    later = [d for d in checked if d in every]
    if not later:
        assert found is None  # the screen says only month dates are looked at
        return
    before = max(d for d in (START, *checked) if d < later[0])
    assert found == next(d for d in every if d > before)


def test_a_plan_sold_early_keeps_its_glide_path() -> None:
    cpi = assumed_cpi(day_number(START), day_number(date(2030, 1, 31)), mu=0.0)
    rule = DepositRule(glide=(1.0, 0.0))
    deposits, end = [Deposit(START, 100.0)], date(2030, 1, 31)
    whole, early = (
        ruled(rule, deposits, [], cpi, day, [], lambda: NO_RATES, glide_to=end).glide
        for day in (end, date(2024, 1, 31))
    )
    assert whole is not None
    assert early is not None
    assert (early.start, early.end) == (whole.start, whole.end) == (18292, 21945)
