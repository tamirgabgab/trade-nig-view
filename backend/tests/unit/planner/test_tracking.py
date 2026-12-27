"""The plan against reality (TY10, ``app.planner.tracking``): the fan's percentile, the actual
months read back from the balances, and the plan again from today."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.market import PlanError
from app.planner.tracking import LEVELS, actual, fan, from_today, now, percentile, splice
from app.planner.withdraw import Grid, Many, Plan, Rule, resume_many, run_many
from tests.unit.planner.test_ty10_unchanged import worlds
from tests.unit.planner.test_withdraw_needs import needs

MONTHS = 40


def lognormal(seed: int, *, real: bool = False, n: int = 4) -> Grid:
    """One asset with no dividends (what a typed balance can tell), its unit not 1 on day 0."""
    rng = np.random.default_rng(seed)
    unit = 37.0 * np.exp(np.cumsum(rng.normal(0.004, 0.045, (n, MONTHS + 1)), axis=1))
    unit[:, 0] = 37.0
    cpi = 100.0 * np.exp(np.cumsum(rng.normal(0.002, 0.003, (n, MONTHS + 1)), axis=1))
    cpi[:, 0] = 100.0
    level = cpi[:, :, None] if real else np.ones((n, MONTHS + 1, 1))
    return Grid(unit[:, :, None], np.zeros((n, MONTHS + 1, 1)), level, cpi)


BASE = Plan(
    1_000_000, (1,), 0.4, Rule.FIXED, 5_500, sell=0.002, management=0.004, monthly_fee=10,
    carried=15_000,
)  # fmt: skip
PLANS = {
    "fixed": BASE,
    "fixed_nominal": replace(BASE, indexed=False),
    "percent": replace(BASE, rule=Rule.PERCENT, percent=0.05),
    "guardrails": replace(BASE, rule=Rule.GUARDRAILS, rate=0.065, rail=0.05, step=0.1),
    "vpw": replace(BASE, rule=Rule.VPW, bequest=100_000),
    "dynamic": replace(BASE, rule=Rule.DYNAMIC, percent=0.06, rise=0.02, fall=0.02),
    "target": replace(BASE, rule=Rule.TARGET, target=950_000, low=-2_000, high=8_000, cap=1_500),
    "needs": replace(
        BASE, needs=needs(MONTHS, spend={9: 30_000}, inflow={15: 50_000}, pension={20: 900})
    ),
}


def row(grid: Grid, i: int) -> Grid:
    return Grid(grid.unit[i : i + 1], grid.reinvested[i : i + 1], grid.level[i : i + 1],
                grid.cpi[i : i + 1],
                None if grid.plain is None else grid.plain[i : i + 1])  # fmt: skip


def typed(many: Many, months: range) -> dict[int, float]:
    """World 0's balances on ``months``, as the user would type them."""
    return {m: float(many.balance[0, m]) for m in months}


# ---------------------------------------------------------------- the percentile


def test_a_balance_reads_between_the_percentiles_it_falls_in() -> None:
    q = np.linspace(0.0, 1_000.0, 101)
    assert percentile(250.0, q) == pytest.approx(25.0)
    assert percentile(255.0, q) == pytest.approx(25.5)
    assert percentile(-1.0, q) == 0.0
    assert percentile(2_000.0, q) == 100.0


def test_a_run_of_equal_percentiles_reads_as_its_middle() -> None:
    # A fifth of the worlds empty: 0 is the middle of the percentiles 0..20.
    q = np.concatenate([np.zeros(21), np.linspace(10.0, 800.0, 80)])
    assert percentile(0.0, q) == 10.0
    assert percentile(5.0, q) == pytest.approx(20.5)


@settings(max_examples=60, deadline=None)
@given(st.lists(st.floats(0, 1e7), min_size=2, max_size=300), st.floats(0, 1e7), st.floats(0, 1e7))
def test_the_percentile_rises_with_the_value(worlds_: list[float], a: float, b: float) -> None:
    q = fan(np.array(worlds_)[:, None])[0]
    low, high = sorted((a, b))
    assert 0.0 <= percentile(low, q) <= percentile(high, q) <= 100.0


def test_each_percentile_of_the_fan_reads_as_itself() -> None:
    balance = np.random.default_rng(3).lognormal(13, 0.4, (500, 3))
    q = fan(balance)
    assert q.shape == (3, 101)
    assert q[:, 50] == pytest.approx(np.median(balance, axis=0))
    assert [percentile(v, q[1]) for v in q[1]] == pytest.approx(list(LEVELS))


# ---------------------------------------------------------------- the actual months


@pytest.mark.parametrize("base", ["nominal", "real", "law"])
@pytest.mark.parametrize("name", sorted(PLANS))
def test_the_plans_own_balances_give_back_its_months(name: str, base: str) -> None:
    # TY_PLAN's test: on the plan's own path, every month typed to month k, the plan again from
    # today in that world is the plan's month k onward; the months to k are its own too.
    real, law = base != "nominal", base == "law"
    grid, plan = lognormal(7, real=real), PLANS[name]
    if law:  # with the law's caps (CR4), and an index that rose before the first day
        grid, plan = replace(grid, plain=grid.reinvested), replace(plan, risen=(1.3,))
    full = run_many(plan, grid)
    k = 25
    read = actual(plan, grid.cpi[0], np.array([real]), typed(full, range(1, k + 1)), law=law)
    assert read.month == k
    assert read.many is not None
    for field in ("balance", "net", "due", "tax", "fee", "injected", "spent"):
        np.testing.assert_allclose(
            getattr(read.many, field)[0, : k + 1],
            getattr(full, field)[0, : k + 1],
            rtol=1e-9,
            atol=1e-5,
            err_msg=field,
        )
    again = from_today(plan, read, grid)
    for field in ("balance", "net", "due", "tax", "fee", "injected", "spent"):
        np.testing.assert_allclose(
            getattr(again, field)[0, k + 1 :],
            getattr(full, field)[0, k + 1 :],
            rtol=1e-9,
            atol=1e-5,
            err_msg=field,
        )
    assert again.liquidation[0] == pytest.approx(full.liquidation[0], rel=1e-9)


def test_months_left_empty_grow_evenly_between_the_entries() -> None:
    # A market that grows 0.5 % every month: months 6 and 14 alone give back every unit.
    path = np.power(1.005, np.arange(MONTHS + 1.0))[None, :, None]
    grid = Grid(path, np.zeros_like(path), np.ones_like(path), np.full((1, MONTHS + 1), 100.0))
    full = run_many(BASE, grid)
    read = actual(BASE, grid.cpi[0], np.array([False]), typed(full, range(6, 15, 8)))
    np.testing.assert_allclose(read.grid.unit[0, :15, 0], path[0, :15, 0], rtol=1e-12)
    assert read.state is not None
    assert read.state.balance[0] == pytest.approx(full.balance[0, 14], rel=1e-12)


def test_nothing_typed_is_the_plan_from_its_first_day() -> None:
    grid = lognormal(2)
    read = actual(BASE, grid.cpi[0], np.array([False]), {})
    assert (read.month, read.many, read.state, now(BASE, read)) == (0, None, None, None)
    np.testing.assert_allclose(
        from_today(BASE, read, grid).balance, run_many(BASE, grid).balance, rtol=1e-12
    )


def test_a_balance_the_market_cannot_make_is_refused() -> None:
    grid = lognormal(2)
    with pytest.raises(PlanError, match="month 3 cannot come from the market"):
        actual(BASE, grid.cpi[0], np.array([False]), {3: 1e9})
    with pytest.raises(PlanError, match="on a month from 1 to 40"):
        actual(BASE, grid.cpi[0], np.array([False]), {41: 1_000.0})
    with pytest.raises(PlanError, match="0 or more"):
        actual(BASE, grid.cpi[0], np.array([False]), {2: -5.0})


def test_a_target_decided_every_month_is_refused() -> None:
    # Above its aim the balance after the sale is the aim, whatever the market did.
    plan = replace(BASE, rule=Rule.TARGET, high=8_000, monthly=True)
    with pytest.raises(PlanError, match="every month"):
        actual(plan, np.full(MONTHS + 1, 100.0), np.array([False]), {1: 990_000.0})


def test_an_empty_account_stays_empty() -> None:
    grid = lognormal(4)
    plan = replace(BASE, amount=60_000)
    full = run_many(plan, grid)
    gone = int(full.depleted[0])
    assert 0 < gone < 30
    read = actual(plan, grid.cpi[0], np.array([False]), typed(full, range(1, 30)))
    assert read.state is not None
    assert read.state.balance[0] == 0.0
    # A fixed amount from an empty account fails in every world from the month after today.
    assert (from_today(plan, read, grid).depleted == 30).all()


# ---------------------------------------------------------------- the splice


@pytest.mark.parametrize("law", [False, True])
@pytest.mark.parametrize("month", [0, 7, 13, 40])
def test_a_head_scaled_by_any_factor_runs_as_the_world_itself(month: int, law: bool) -> None:
    # The world's own head with its unit times c, its cost level times d and its CPI times e
    # (a dividend's cost a unit times c / d): the spliced world is the world, whatever c, d, e.
    grid = replace(worlds(), plain=worlds().reinvested * worlds().level) if law else worlds()
    c, d, e = np.array([3.0, 0.25]), np.array([2.0, 7.0]), 0.6
    head = Grid(grid.unit[:1] * c, grid.reinvested[:1] * c / d, grid.level[:1] * d,
                grid.cpi[:1] * e, None if grid.plain is None else grid.plain[:1] * c)  # fmt: skip
    joined = splice(head, grid, month)
    plan = Plan(1_200_000, (6, 4), 0.4, Rule.GUARDRAILS, sell=0.003, management=0.005)
    want, got = run_many(plan, row(grid, 0)), run_many(plan, row(joined, 0))
    for field in ("balance", "net", "tax", "fee", "liquidation"):
        np.testing.assert_allclose(getattr(got, field), getattr(want, field), rtol=1e-12)
    # The other worlds go on from world 0's head, by their own moves after it.
    np.testing.assert_allclose(joined.unit[1:, : month + 1], np.broadcast_to(
        head.unit[:, : month + 1], joined.unit[1:, : month + 1].shape))  # fmt: skip
    np.testing.assert_allclose(
        joined.unit[1:, month:] / joined.unit[1:, month : month + 1],
        grid.unit[1:, month:] / grid.unit[1:, month : month + 1],
    )


# ---------------------------------------------------------------- the rule now


def test_the_rule_now_reads_the_actual_state() -> None:
    grid, plan = lognormal(7), PLANS["guardrails"]
    full = run_many(plan, grid)
    read = actual(plan, grid.cpi[0], np.array([False]), typed(full, range(1, 18)))
    said = now(plan, read)
    assert said is not None
    _, state = resume_many(plan, row(grid, 0), None, 17)
    index = grid.cpi[0, 17] / grid.cpi[0, 0]
    assert said.rate == pytest.approx(12 * state.real[0] * index / full.balance[0, 17], rel=1e-9)
    assert said.rails == pytest.approx((0.065 * 0.95, 0.065 * 1.05))
    assert (said.month, said.decides) == (17, 25)
    assert said.net == pytest.approx(full.net[0, 17], rel=1e-9)
    assert said.due == pytest.approx(full.due[0, 17], rel=1e-9)


@pytest.mark.parametrize(
    ("name", "month", "decides"),
    [("vpw", 12, 13), ("target", 13, 25), ("percent", 5, None), ("vpw", 37, None)],
)
def test_the_next_decision(name: str, month: int, decides: int | None) -> None:
    grid, plan = lognormal(7), PLANS[name]
    full = run_many(plan, grid)
    said = now(
        plan, actual(plan, grid.cpi[0], np.array([False]), typed(full, range(month, month + 1)))
    )
    assert said is not None
    assert said.decides == decides
