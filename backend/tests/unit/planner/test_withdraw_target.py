"""The target-balance rule (TY1): what is above a target is withdrawn, clamped to a least and a
most; below it a negative amount is an injection from outside, up to a cap. By hand, against an
independent scalar model, and as properties (the fixed rule when the bounds meet)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from types import SimpleNamespace
from typing import cast

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.market import PlanError
from app.planner.withdraw import (
    Grid,
    Home,
    Lots,
    Many,
    Part,
    Plan,
    Rule,
    Sale,
    run,
    run_many,
    run_parts,
)
from app.planner.withdraw_study import stack, targets
from tests.unit.planner.test_learn_examples import shows
from tests.unit.planner.test_withdraw import grid, world
from tests.unit.planner.test_withdraw_home import flows, home
from tests.unit.planner.test_withdraw_lots import some_lots

TAX = 0.25


def target(capital: float, aim: float | None, **terms: float | bool) -> Plan:
    """A target rule on a cost share of 1 (nothing is gain on the first day), not indexed."""
    return replace(
        Plan(capital, cost_share=1.0, rule=Rule.TARGET, indexed=False, gains_tax=TAX),
        target=aim,
        **terms,
    )


def flat(months: int) -> Grid:
    return grid(np.ones(months + 1))


# ---------------------------------------------------------------- hand answers


def test_what_is_above_the_target_is_paid_in_twelve_instalments() -> None:
    # 1,200 against a target of 600: 50 a month for a year, then nothing above the target.
    result = run(target(1_200, 600), flat(24))
    assert result.net[1:13] == pytest.approx([50.0] * 12)
    assert result.net[13:] == pytest.approx([0.0] * 12)
    assert result.balance[12] == pytest.approx(600)
    assert result.balance[-1] == pytest.approx(600)
    assert result.depleted is None
    assert not result.injected.any()


def test_a_monthly_decision_takes_the_whole_excess_at_once() -> None:
    result = run(target(1_200, 600, monthly=True), flat(3))
    assert result.net[1:] == pytest.approx([600.0, 0.0, 0.0])


def test_the_target_is_the_starting_value_by_default() -> None:
    # The account grows 10 % in the first month: 100 above the start, a twelfth of it a month.
    result = run(target(1_000, None), grid([1.0, 1.1, 1.1]))
    assert result.net[1] == pytest.approx(100 / 12)


def test_the_bounds_clamp_the_amount() -> None:
    assert run(target(1_200, 600, high=20.0), flat(2)).net[1:] == pytest.approx([20.0, 20.0])
    # A least above what the excess gives is income even below the target.
    assert run(target(1_200, 1_500, low=30.0), flat(2)).net[1:] == pytest.approx([30.0, 30.0])


def test_a_real_target_rises_with_the_cpi() -> None:
    # The CPI is 10 % up in month 1: the target of 600 is 660, so 1,200 gives 45, held in real
    # terms: 45 / 1.1 of the first day's shekels, 49.5 in month 2's when the CPI is 21 % up.
    path = grid(np.ones(3), cpi=[100.0, 110.0, 121.0])
    result = run(replace(target(1_200, 600), indexed=True), path)
    assert result.net[1:] == pytest.approx([45.0, 49.5])


def test_below_the_target_money_is_injected_up_to_the_cap() -> None:
    # 1,000 against 2,200: a twelfth of the gap is 100 a month, asked as an injection.
    full = run(target(1_000, 2_200, low=-1_000.0, cap=100.0), flat(3))
    assert full.injected[1:] == pytest.approx([100.0] * 3)
    assert full.invested[1:] == pytest.approx([100.0] * 3)
    assert full.balance[1:] == pytest.approx([1_100.0, 1_200.0, 1_300.0])
    assert full.net[1:] == pytest.approx([0.0] * 3)
    assert full.tax[1:] == pytest.approx([0.0] * 3)
    assert full.depleted is None
    # A cap of 50 brings 50 and fails the month: the rule asked for more.
    capped = run(target(1_000, 2_200, low=-1_000.0, cap=50.0), flat(3))
    assert capped.injected[1:] == pytest.approx([50.0] * 3)
    assert (capped.depleted, capped.short, capped.first_short) == (1, 3, 1)


def test_a_least_of_zero_never_injects() -> None:
    result = run(target(1_000, 2_200, cap=500.0), flat(3))
    assert not result.injected.any()
    assert result.balance[-1] == pytest.approx(1_000)


def test_the_apartments_cash_pays_an_injection_first() -> None:
    # A rent of 30 a month: of the 100 asked, 70 come from outside and all 100 are invested.
    result = run(target(1_000, 2_200, low=-1_000.0, cap=100.0), flat(2), home(2, cash=30.0))
    assert result.injected[1:] == pytest.approx([70.0, 70.0])
    assert result.invested[1:] == pytest.approx([100.0, 100.0])
    # A rent above what is asked leaves nothing to inject; its surplus is invested as before.
    rich = run(target(1_000, 2_200, low=-1_000.0, cap=100.0), flat(2), home(2, cash=150.0))
    assert not rich.injected.any()
    assert rich.invested[1:] == pytest.approx([150.0, 150.0])


def test_an_injection_pays_the_fee_and_is_bought_at_the_buy_commission() -> None:
    # A monthly fee of 10 and a buy commission of 1 %: 100 comes in, 10 pays the fee, 90 buys.
    plan = target(1_000, 2_200, low=-1_000.0, cap=100.0, monthly_fee=10.0, buy=0.01)
    result = run(plan, flat(1))
    assert (result.injected[1], result.fee[1], result.sold[1]) == pytest.approx((100, 10, 0))
    assert result.invested[1] == pytest.approx(90)
    assert result.commission[1] == pytest.approx(90 * 0.01 / 1.01)
    assert result.balance[1] == pytest.approx(1_000 + 90 / 1.01)


def test_an_injection_is_a_lot_sold_last() -> None:
    # 1,000 units that cost 400; month 1 injects 100, month 2 the price doubles and the excess
    # (2,200 less the target of 1,100) is sold: from the old lot only, a quarter of its gain is
    # tax, so a net 1,100 sells 687.5 units (1,375) and pays 275. The injection's units stay.
    plan = replace(target(1_000, 1_100, low=-100.0, cap=100.0, monthly=True), cost_share=0.4)
    path = grid([1.0, 1.0, 2.0])
    many = run_many(
        plan, Grid(path.unit[None], path.reinvested[None], path.level[None], path.cpi[None])
    )
    assert many.injected[0, 1] == pytest.approx(100)
    assert (many.net[0, 2], many.sold[0, 2], many.tax[0, 2]) == pytest.approx((1_100, 1_375, 275))
    assert many.held.units[0, 0, 0] == pytest.approx(1_000 - 687.5)
    assert many.held.units[0, 1, 0] == pytest.approx(100)
    assert many.held.basis[0, 1, 0] == pytest.approx(100)


def test_a_balance_below_the_floor_fails_the_month() -> None:
    # 50 a month from 1,000 against a floor of 950: month 1 leaves 950, month 2 900.
    result = run(target(1_000, 0, low=50.0, high=50.0, floor=950.0), flat(3))
    assert result.balance[1:] == pytest.approx([950.0, 900.0, 850.0])
    assert (result.depleted, result.short) == (2, 2)


def test_a_failure_may_be_followed_by_paid_months_and_still_ends_the_plan() -> None:
    # The cap fails the first year; the account then grows above the target and pays.
    plan = target(1_000, 1_100, low=-1_000.0, cap=1.0)
    path = grid(np.r_[np.ones(13), np.full(12, 3.0)])
    result = run(plan, path)
    assert result.depleted == 1
    assert result.short == 12
    assert result.net[13] > 0


@pytest.mark.parametrize(
    ("terms", "message"),
    [
        ({"target": -1.0}, "zero or more"),
        ({"low": 10.0, "high": 5.0}, "zero or more"),
        ({"cap": -1.0}, "zero or more"),
        ({"floor": -1.0}, "zero or more"),
        ({"cap": math.inf}, "zero or more"),
    ],
)
def test_target_plans_that_cannot_run(terms: dict[str, float], message: str) -> None:
    with pytest.raises(PlanError, match=message):
        run(replace(Plan(1_000, rule=Rule.TARGET), **terms), flat(1))


# ---------------------------------------------------------------- an independent scalar model


def golden(  # noqa: PLR0912, PLR0915 - one plain loop, as the engine's docstring reads
    plan: Plan, path: Grid, held: Lots | None, apartment: Home | None
) -> dict[str, list[float]]:
    """The target rule with plain floats and a list of lots; every fraction found by bisection."""
    months, assets = path.unit.shape
    total = sum(plan.weights)
    shares = [w / total for w in plan.weights]
    if held is None:
        book = [
            [
                [plan.capital * s / path.unit[0, a] for a, s in enumerate(shares)],
                [
                    plan.cost_share * plan.capital * s / path.level[0, a]
                    for a, s in enumerate(shares)
                ],
            ]
        ]
    else:
        book = [[list(held.units[j]), list(held.basis[j])] for j in range(len(held.units))]
    carried, debt, owes = 0.0, 0.0, 0.0
    rate = 1 - (1 - plan.management) ** (1 / 12)
    owned = apartment is not None
    keys = ("sold", "tax", "fee", "net", "invested", "injected", "due", "commission")
    out: dict[str, list[float]] = {k: [0.0] for k in keys}
    failed: list[bool] = [False]

    def value_at(k: int) -> float:
        return sum(lot[0][a] * path.unit[k, a] for lot in book for a in range(assets))

    out["balance"] = [value_at(0)]
    aim = value_at(0) if plan.target is None else plan.target

    def sale(f: float, k: int) -> tuple[float, list[list[float]]]:
        """The cost (indexed to k) of selling ``f`` of every asset oldest first, and each lot's
        share sold."""
        cost, taken = 0.0, [[0.0] * assets for _ in book]
        for a in range(assets):
            left = f * sum(lot[0][a] for lot in book)
            for j, lot in enumerate(book):
                units = min(lot[0][a], left)
                left -= units
                if lot[0][a] > 0:
                    taken[j][a] = units / lot[0][a]
                    cost += lot[1][a] * taken[j][a] * path.level[k, a]
        return cost, taken

    for k in range(1, months):
        for lot in book:
            for a in range(assets):
                lot[1][a] += lot[0][a] * path.reinvested[k, a]
        value = value_at(k)
        proceeds = value * (1 - plan.sell)
        fee_due = min(value, value * rate + plan.monthly_fee)
        x = path.cpi[k] / path.cpi[0] if plan.indexed else 1.0
        if plan.monthly or k % 12 == 1:
            per = 1.0 if plan.monthly else 12.0
            owes = min(max((value / x - aim) / per, plan.low), plan.high)
        due = max(owes, 0.0) * x
        cash = float(apartment.cash[k]) if apartment is not None and owned else 0.0
        invested, commission, owed = 0.0, 0.0, debt

        def leaves(f: float) -> float:
            cost, _ = sale(f, k)  # noqa: B023 - used inside the month
            return f * proceeds - plan.gains_tax * max(f * proceeds - cost - carried, 0.0)  # noqa: B023

        def fraction_for(need: float) -> float:
            if need <= 0 or value <= 0:  # noqa: B023
                return 0.0
            if leaves(1.0) <= need:
                return 1.0
            low, high = 0.0, 1.0
            for _ in range(200):
                middle = (low + high) / 2
                low, high = (middle, high) if leaves(middle) < need else (low, middle)
            return high

        def buy(money: float) -> None:
            book.append(
                [
                    [money * s / ((1 + plan.buy) * path.unit[k, a]) for a, s in enumerate(shares)],  # noqa: B023
                    [money * s / path.level[k, a] for a, s in enumerate(shares)],  # noqa: B023
                ]
            )

        if apartment is not None and owned:
            duty = fee_due - cash
            everything = leaves(1.0)
            planned = apartment.role is Sale.ON_DATE and k == apartment.sell_on
            forced = duty > 0 and everything < duty - 0.005
            empty = apartment.role is Sale.WHEN_EMPTY and everything < due + duty - 0.005
            if planned or forced or empty:
                owned = False
                worth = float(apartment.worth[k])
                if worth > 0:
                    buy(worth)
                    invested += worth
                    commission += worth * plan.buy / (1 + plan.buy)
                    value = value_at(k)
                    proceeds = value * (1 - plan.sell)
                    fee_due = min(value, value * rate + plan.monthly_fee)
                else:
                    owed += -worth
        wanted = max(-owes, 0.0) * x - max(cash - fee_due - owed, 0.0)
        injected = min(max(wanted, 0.0), plan.cap * x)
        inflow = cash + injected
        fraction = fraction_for(due + fee_due - inflow + owed)
        if (1 - fraction) * value < 0.005:
            fraction = 1.0 if value > 0 else 0.0
        cost, taken = sale(fraction, k)
        gain = fraction * proceeds - cost
        tax = plan.gains_tax * max(gain - carried, 0.0)
        carried = max(carried - gain, 0.0)
        for j, lot in enumerate(book):
            for a in range(assets):
                lot[0][a] *= 1 - taken[j][a]
                lot[1][a] *= 1 - taken[j][a]
        available = fraction * proceeds - tax + inflow - owed
        debt = -available if available < -0.005 else 0.0
        fee = min(fee_due, max(available, 0.0))
        rest = available - fee
        net = min(max(rest, 0.0), due)
        if rest - due > 0.005:
            buy(rest - due)
            invested += rest - due
            commission += (rest - due) * plan.buy / (1 + plan.buy)
        balance = value_at(k)
        failed.append(
            due - net > 0.005
            or (value <= 0 and not owned)
            or wanted - injected > 0.005
            or balance < plan.floor * x
        )
        out["sold"].append(fraction * value)
        out["tax"].append(tax)
        out["fee"].append(fee)
        out["net"].append(net)
        out["invested"].append(invested)
        out["injected"].append(injected)
        out["due"].append(due)
        out["commission"].append(commission + fraction * value * plan.sell)
        out["balance"].append(balance)
    first = failed.index(True) if any(failed) else 0
    out["depleted"] = [float(first)]
    return out


PLANS = [
    # Above the target from the start, yearly, indexed, with fees and a buy commission.
    Plan(
        600_000,
        (5, 3, 2),
        0.3,
        Rule.TARGET,
        sell=0.004,
        buy=0.002,
        management=0.006,
        monthly_fee=12,
        target=450_000,
        low=-2_000,
        high=9_000,
        cap=1_500,
    ),
    # Below the target, monthly, nominal: injections every month, some above the cap.
    Plan(
        300_000,
        (1, 1, 1),
        1.0,
        Rule.TARGET,
        indexed=False,
        sell=0.01,
        buy=0.001,
        target=340_000,
        low=-5_000,
        cap=3_000,
        monthly=True,
    ),
    # A least above zero: income even below the target, with a floor.
    Plan(
        200_000,
        (2, 1, 0),
        0.7,
        Rule.TARGET,
        management=0.01,
        monthly_fee=20,
        low=1_500,
        floor=120_000,
    ),
]


def check(result: object, model: dict[str, list[float]]) -> None:
    for key, values in model.items():
        got = getattr(result, key)
        got = [float(got or 0)] if key == "depleted" else got
        assert got == pytest.approx(values, rel=1e-9, abs=1e-5), key


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("plan", PLANS)
@pytest.mark.parametrize("role", [None, Sale.KEPT, Sale.ON_DATE, Sale.WHEN_EMPTY])
def test_the_engine_is_the_scalar_model(plan: Plan, role: Sale | None, seed: int) -> None:
    path = world(seed, months=30)
    apartment = None if role is None else Home(*flows(seed, months=30), role, 14)
    result = run(plan, path, apartment)
    check(result, golden(plan, path, None, apartment))
    assert np.all(result.balance >= -1e-9)
    assert np.all(result.net >= -1e-9)


@pytest.mark.parametrize("seed", [1, 2])
@pytest.mark.parametrize("plan", PLANS)
def test_the_engine_on_known_lots_is_the_scalar_model(plan: Plan, seed: int) -> None:
    path = world(seed, months=30)
    held = some_lots(seed, path)
    check(run(plan, path, lots=held), golden(plan, path, held, None))


def test_a_batch_is_its_realizations_one_by_one() -> None:
    seeds = [1, 2, 3]
    paths = [world(seed, months=30) for seed in seeds]
    many = run_many(PLANS[1], stack(paths))
    for i, path in enumerate(paths):
        one = run(PLANS[1], path)
        for key in ("balance", "net", "tax", "injected", "invested"):
            assert getattr(many, key)[i] == pytest.approx(getattr(one, key), rel=1e-12), key
        assert many.depleted[i] == (one.depleted or 0)


# ---------------------------------------------------------------- properties


def one_lot(plan: Plan, path: Grid) -> Lots:
    """The plan's capital as the one known lot a pooled account starts with."""
    w = np.asarray(plan.weights, dtype=np.float64) / sum(plan.weights)
    return Lots(
        (plan.capital * w / path.unit[0])[None],
        (plan.cost_share * plan.capital * w / path.level[0])[None],
    )


@settings(max_examples=40, deadline=None)
@given(
    seed=st.integers(1, 50),
    amount=st.floats(0, 30_000),
    aim=st.floats(0, 5e6),
    monthly=st.booleans(),
    indexed=st.booleans(),
    rent=st.booleans(),
)
def test_bounds_that_meet_are_the_fixed_rule(
    seed: int, amount: float, aim: float, monthly: bool, indexed: bool, rent: bool
) -> None:
    # Whatever the target, w = clip(..., A, A) = A: the fixed rule's amount, on the same lot.
    path = world(seed, months=36)
    fixed = Plan(
        500_000,
        (3, 2, 1),
        0.4,
        Rule.FIXED,
        amount,
        indexed,
        sell=0.003,
        buy=0.002,
        management=0.005,
    )
    rule = replace(fixed, rule=Rule.TARGET, target=aim, low=amount, high=amount, monthly=monthly)
    apartment = Home(*flows(seed, months=36), Sale.WHEN_EMPTY) if rent else None
    want = run(fixed, path, apartment, lots=one_lot(fixed, path))
    got = run(rule, path, apartment)
    for key in ("balance", "net", "tax", "fee", "sold", "invested", "due", "home"):
        assert getattr(got, key) == pytest.approx(getattr(want, key), rel=1e-9, abs=1e-6), key
    assert not got.injected.any()
    if apartment is None:  # an empty account stays empty: the fixed rule's end is its first
        assert got.depleted == want.depleted


@settings(max_examples=40, deadline=None)
@given(
    steps=st.lists(st.floats(0.8, 1.25), min_size=2, max_size=30),
    share=st.floats(0, 1),
    gap=st.floats(1_000, 1e6),
)
def test_injections_are_never_taxed(steps: list[float], share: float, gap: float) -> None:
    # Always below an unreachable target with a least below zero: nothing is ever sold, so no
    # tax; the account is the capital's units and the injections' at their prices.
    path = grid(np.cumprod([1.0, *steps]))
    plan = replace(target(100_000, 1e12, low=-gap, cap=gap, monthly=True), cost_share=share)
    result = run(plan, path)
    assert not result.tax.any()
    assert not result.sold.any()
    assert result.injected[1:] == pytest.approx([gap] * len(steps))
    bought = 100_000 / path.unit[0, 0] + np.cumsum(result.injected / path.unit[:, 0])
    assert result.balance == pytest.approx(bought * path.unit[:, 0])


@settings(max_examples=30, deadline=None)
@given(seed=st.integers(1, 50), low=st.floats(500, 5_000), more=st.floats(0, 5_000))
def test_a_higher_cap_never_fails_sooner(seed: int, low: float, more: float) -> None:
    path = world(seed, months=36)
    plan = Plan(400_000, (1, 1, 1), 0.5, Rule.TARGET, target=480_000, low=-low, monthly=True)
    small = run(replace(plan, cap=low / 2), path)
    large = run(replace(plan, cap=low / 2 + more), path)
    assert (large.depleted or 99) >= (small.depleted or 99)


# ---------------------------------------------------------------- parts (both phases)


def test_parts_whose_bounds_meet_are_the_fixed_rule_on_parts() -> None:
    path = stack([world(1, months=24)])
    held = some_lots(1, world(1, months=24))
    batch = Lots(held.units[None], held.basis[None])
    rates = np.full(25, TAX)
    parts = [
        Part(path, batch, rates, np.zeros(25), 0.004, 3.0, 0.002),
        Part(path, batch, np.zeros(25), np.full(25, 0.1), 0.01, fund=True),
    ]
    fixed = Plan(0.0, (1, 1, 1), amount=3_000)
    rule = replace(fixed, rule=Rule.TARGET, target=1e6, low=3_000, high=3_000)
    want, got = run_parts(fixed, parts), run_parts(rule, parts)
    for key in ("balance", "net", "tax", "fee", "sold"):
        assert getattr(got, key) == pytest.approx(getattr(want, key), rel=1e-12), key


def test_an_injection_into_a_shrunk_fund_part_keeps_its_value() -> None:
    # A fund whose 12 % fee shrinks its units: 100 injected is worth 100 the month it comes in.
    path = Grid(np.ones((1, 3, 1)), np.zeros((1, 3, 1)), np.ones((1, 3, 1)), np.full((1, 3), 100.0))
    fund = Part(
        path, Lots(np.array([[[1_000.0]]]), np.array([[[1_000.0]]])), np.zeros(3), np.zeros(3), 0.12
    )
    fund = replace(fund, fund=True)
    plan = Plan(
        0.0, rule=Rule.TARGET, indexed=False, target=10_000, low=-100, cap=100, monthly=True
    )
    many = run_parts(plan, [fund])
    paid = 1_000 * (1 - 0.88 ** (1 / 12))
    assert many.injected[0, 1:] == pytest.approx([100, 100])
    assert many.balance[0, 1] == pytest.approx(1_000 - paid + 100)


@pytest.mark.parametrize(("cap", "fails"), [(1_500, None), (1_000, 13)])
def test_the_learn_pages_worked_example(cap: float, fails: int | None) -> None:
    # docs/indicators/withdrawals.md: 1,000,000 at half cost, a target of 900,000, least -2,000.
    plan = replace(target(1_000_000, 900_000, low=-2_000, cap=cap), cost_share=0.5)
    result = run(plan, flat(36))
    assert result.net[1] == pytest.approx(100_000 / 12)
    assert result.sold[1] == pytest.approx(100_000 / 12 / 0.875)
    assert result.balance[12] == pytest.approx(885_714.2857142857)
    assert result.depleted == fails
    tax = float(result.tax[1:13].sum())
    shows(
        "withdrawals",
        f"**{result.net[1]:,.2f}**",
        f"= {result.sold[1]:,.2f}$".replace(",", "{,}"),
        f"**{tax:,.2f}**",
        f"**{result.balance[12]:,.2f}**",
        f"$w = -{(900_000 - result.balance[12]) / 12:,.2f}$".replace(",", "{,}"),
    )
    if fails is None:
        assert result.injected[13:25] == pytest.approx([14_285.714285714286 / 12] * 12)
        assert result.balance[24] == pytest.approx(900_000)
        assert result.net[25:] == pytest.approx([0.0] * 12, abs=1e-6)
    else:
        shows("withdrawals", f"of {cap:,.0f} month {fails} asks for more than the cap")


def window_run(start: float, low: float, high: float | None) -> Callable[[Plan], Many]:
    """A batch whose plan lasts exactly when its target is in [low, high] (any higher: None)."""

    def go(plan: Plan) -> Many:
        aim = start if plan.target is None else plan.target
        ok = aim >= low and (high is None or aim <= high)
        return cast(
            Many,
            SimpleNamespace(depleted=np.array([0 if ok else 1]), balance=np.array([[start]])),
        )

    return go


@pytest.mark.parametrize(
    ("low", "high"),
    [(1_050_000, 1_300_000), (1_200_000, 1_350_000), (700_000, 840_000), (3_000_000, 3_500_000)],
)
def test_a_window_narrower_than_a_doubling_is_found(
    # Each a little wider than a step of 2^(1/4) (the search's limit), around 1,100,000.
    low: float,
    high: float,
) -> None:
    plan = target(1_100_000, None, low=-5_000, cap=2_000)
    smallest, largest = targets(plan, window_run(1_100_000, low, high), 1.0)
    assert smallest == pytest.approx(low, rel=1e-3)
    assert largest == pytest.approx(high, rel=1e-3)
    assert smallest is not None
    assert largest is not None
    assert low <= smallest <= largest <= high


def test_a_cap_that_never_binds_gives_the_smallest_alone() -> None:
    plan = target(1_100_000, None, low=-1_000, cap=2_000)
    smallest, largest = targets(plan, window_run(1_100_000, 640_000, None), 1.0)
    assert smallest == pytest.approx(640_000, rel=1e-3)
    assert largest is None


def test_no_target_lasts() -> None:
    plan = target(1_100_000, None, low=-5_000, cap=2_000)
    assert targets(plan, window_run(1_100_000, 2.0, 1.0), 1.0) == (None, None)
    assert targets(replace(plan, low=0.0), window_run(1_100_000, math.inf, None), 1.0) == (
        None,
        None,
    )
