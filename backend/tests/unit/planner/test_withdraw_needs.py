"""Dated needs, money that comes in, a pension and a personal inflation (TY3). By hand, against
the scalar model of the rules that move (``test_withdraw_dynamic.golden``), and as properties (no
need is no change)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.market import PlanError
from app.planner.withdraw import Home, Needs, Part, Plan, Rule, Sale, run, run_parts
from tests.unit.planner.test_withdraw import world
from tests.unit.planner.test_withdraw_dynamic import check, golden, path, plain, walk
from tests.unit.planner.test_withdraw_home import PLANS, flows
from tests.unit.planner.test_withdraw_parts import batch, one_lot, rates


def needs(
    months: int,
    *,
    spend: dict[int, float] | None = None,
    inflow: dict[int, float] | None = None,
    pension: dict[int, float] | None = None,
    extra: float = 0.0,
) -> Needs:
    """Zeros on the months 0..T but where a dict puts an amount."""

    def dated(amounts: dict[int, float] | None) -> np.ndarray:
        values = np.zeros(months + 1)
        for k, amount in (amounts or {}).items():
            values[k] = amount
        return values

    return Needs(dated(spend), dated(inflow), dated(pension), extra)


def every(months: int, amount: float) -> dict[int, float]:
    return dict.fromkeys(range(1, months + 1), amount)


# ---------------------------------------------------------------- hand answers


def test_a_pension_that_pays_the_amount_sells_nothing() -> None:
    plan = plain(Rule.FIXED, amount=5_000.0, needs=needs(12, pension=every(12, 5_000.0)))
    result = run(plan, path([1.0] * 13))
    assert result.net[1:] == pytest.approx([5_000.0] * 12)
    assert not result.sold.any()
    assert result.balance[-1] == pytest.approx(1_200_000.0)


def test_a_pension_above_the_amount_is_invested() -> None:
    plan = plain(Rule.FIXED, amount=5_000.0, needs=needs(2, pension=every(2, 6_000.0)))
    result = run(plan, path([1.0] * 3))
    assert result.invested[1:] == pytest.approx([1_000.0, 1_000.0])
    assert result.balance[-1] == pytest.approx(1_202_000.0)


def test_a_pension_adds_to_a_shares_income() -> None:
    plan = plain(Rule.PERCENT, percent=0.12, needs=needs(1, pension={1: 3_000.0}))
    assert run(plan, path([1.0, 1.0])).net[1] == pytest.approx(12_000.0 + 3_000.0)


def test_a_need_is_paid_before_the_income() -> None:
    # 1,000 a month and a need of 1,000,000 in month 2: the need takes all that is left.
    plan = plain(Rule.FIXED, 1_002_000.0, amount=1_000.0, needs=needs(3, spend={2: 1e6}))
    result = run(plan, path([1.0] * 4))
    assert result.spent[2] == pytest.approx(1e6)
    assert result.net[1:3] == pytest.approx([1_000.0, 1_000.0])
    assert result.depleted == 3


def test_a_need_the_account_cannot_pay_fails_the_month() -> None:
    plan = plain(Rule.PERCENT, 100_000.0, percent=0.12, needs=needs(3, spend={2: 1e6}))
    result = run(plan, path([1.0] * 4))
    assert result.spent[2] == pytest.approx(99_000.0)
    assert result.net[2] == 0.0
    assert result.depleted == 2


def test_a_need_on_a_share_is_sold_on_top_of_it() -> None:
    plan = plain(Rule.PERCENT, 1_000_000.0, percent=0.12, needs=needs(1, spend={1: 50_000.0}))
    result = run(plan, path([1.0, 1.0]))
    assert (result.net[1], result.spent[1]) == pytest.approx((10_000.0, 50_000.0))


def test_money_in_is_bought_at_the_start_of_the_month() -> None:
    # 100,000 in on month 1, then the market doubles: the inflow doubles with the capital.
    plan = plain(Rule.PERCENT, 100_000.0, percent=0.0, needs=needs(2, inflow={1: 100_000.0}))
    result = run(plan, path([1.0, 1.0, 2.0]))
    assert result.invested[1] == pytest.approx(100_000.0)
    assert result.balance[-1] == pytest.approx(400_000.0)


def test_dated_money_rises_with_the_cpi() -> None:
    plan = plain(Rule.PERCENT, percent=0.0, needs=needs(1, spend={1: 1_000.0}))
    result = run(plan, path([1.0, 1.0], cpi=[1.0, 1.1]))
    assert result.spent[1] == pytest.approx(1_100.0)


def test_a_personal_inflation_raises_the_amount_and_the_needs() -> None:
    plan = plain(Rule.FIXED, amount=1_000.0, needs=needs(12, spend={12: 1_000.0}, extra=0.03))
    result = run(plan, path([1.0] * 13))
    assert result.net[12] == pytest.approx(1_030.0)
    assert result.spent[12] == pytest.approx(1_030.0)


def test_a_need_sells_an_apartment_kept_until_empty() -> None:
    apartment = Home(np.zeros(4), np.full(4, 500_000.0), Sale.WHEN_EMPTY)
    plan = plain(Rule.FIXED, 10_000.0, amount=1_000.0, needs=needs(3, spend={2: 100_000.0}))
    result = run(plan, path([1.0] * 4), apartment)
    assert result.home_sold == 2
    assert result.spent[2] == pytest.approx(100_000.0)
    assert result.depleted is None


def test_needs_that_cannot_run() -> None:
    bad = needs(2, spend={1: -1.0})
    with pytest.raises(PlanError, match="needs"):
        run(plain(Rule.FIXED, needs=bad), path([1.0] * 3))
    with pytest.raises(PlanError, match="needs"):
        run(plain(Rule.FIXED, needs=needs(5)), path([1.0] * 3))
    with pytest.raises(PlanError, match="needs"):
        run(plain(Rule.FIXED, needs=needs(2, extra=-1.0)), path([1.0] * 3))


# ---------------------------------------------------------------- the scalar model


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize(
    "plan",
    [
        plain(Rule.FIXED, amount=4_000.0),
        plain(Rule.PERCENT, percent=0.05),
        plain(Rule.GUARDRAILS, protect=1.0),
        plain(Rule.VPW, real_return=0.02),
        plain(Rule.DYNAMIC, percent=0.05),
    ],
)
def test_the_engine_is_the_scalar_model(plan: Plan, seed: int) -> None:
    units, cpi = walk(seed, 48)
    dated = needs(
        48,
        spend={5: 80_000.0, 30: 150_000.0},
        inflow={12: 200_000.0},
        pension=dict.fromkeys(range(20, 49), 2_500.0),
        extra=0.01,
    )
    plan = replace(plan, needs=dated)
    check(run(plan, path(units, cpi)), golden(plan, units, cpi))


# ---------------------------------------------------------------- properties


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(1, 50), which=st.integers(0, len(PLANS) - 1), rent=st.booleans())
def test_no_need_is_no_change(seed: int, which: int, rent: bool) -> None:
    one = world(seed, months=36)
    apartment = Home(*flows(seed, months=36), Sale.WHEN_EMPTY) if rent else None
    want = run(PLANS[which], one, apartment)
    got = run(replace(PLANS[which], needs=needs(36)), one, apartment)
    for key in ("balance", "net", "tax", "fee", "sold", "invested", "due", "home", "spent"):
        assert np.array_equal(getattr(got, key), getattr(want, key)), key
    assert got.depleted == want.depleted


def test_no_need_on_parts_is_no_change() -> None:
    grid = batch(path([1.0, 1.1, 0.9, 1.2]))
    part = Part(grid, one_lot(1_000, 600), rates(3, 0.25), rates(3, 0.0), sell=0.01)
    plan = Plan(0.0, amount=100.0, indexed=False)
    want = run_parts(plan, [part])
    got = run_parts(replace(plan, needs=needs(3)), [part])
    for key in ("balance", "net", "tax", "sold"):
        assert getattr(got, key) == pytest.approx(getattr(want, key), rel=1e-12), key


def test_money_in_joins_the_first_part() -> None:
    grid = batch(path([1.0, 1.0, 1.0]))
    part = Part(grid, one_lot(1_000, 1_000), rates(2, 0.25), rates(2, 0.0))
    many = run_parts(Plan(0.0, rule=Rule.PERCENT, needs=needs(2, inflow={1: 500.0})), [part])
    assert many.balance[0, -1] == pytest.approx(1_500.0)
