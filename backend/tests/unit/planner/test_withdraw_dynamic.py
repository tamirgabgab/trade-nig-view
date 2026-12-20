"""The rules that move with the market (TY2): Guyton-Klinger guardrails, variable percentage
withdrawal (VPW) and a percent with a floor and a ceiling. By hand, against an independent scalar
model, and as properties (each rule is an older one where its limits never bind)."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.planner.market import PlanError
from app.planner.withdraw import OWING, Grid, Home, Needs, Plan, Rule, Sale, run, run_many
from app.planner.withdraw_study import capital_for, capital_matters, horizon, stack
from tests.unit.planner.test_withdraw import grid, growing, world
from tests.unit.planner.test_withdraw_home import flows
from tests.unit.planner.test_withdraw_target import one_lot

PAID = 0.005


def plain(rule: Rule, capital: float = 1_200_000.0, **terms: object) -> Plan:
    """A rule with no tax, fee or commission: every sale is what reaches the hand."""
    return replace(Plan(capital, cost_share=1.0, rule=rule, gains_tax=0.0), **terms)


def path(units: list[float], cpi: list[float] | None = None) -> Grid:
    return grid(units, cpi=cpi, real=cpi is not None)


# ---------------------------------------------------------------- hand answers


def test_guardrails_start_at_the_rate_of_the_first_value() -> None:
    result = run(plain(Rule.GUARDRAILS), path([1.0] * 13))
    assert result.net[1:] == pytest.approx([5_000.0] * 12)


def test_a_fall_through_the_upper_rail_cuts_the_amount() -> None:
    # 1,140,000 left after a year, halved: 60,000 / 570,000 = 10.5 % > 6 %, cut by 10 %.
    result = run(plain(Rule.GUARDRAILS, protect=0.0), path([1.0] * 13 + [0.5] * 2))
    assert result.net[13] == pytest.approx(4_500.0)
    assert result.net[14] == pytest.approx(4_500.0)


def test_no_cut_in_the_protected_last_years() -> None:
    result = run(plain(Rule.GUARDRAILS, protect=1.0), path([1.0] * 13 + [0.5] * 2))
    assert result.net[13] == pytest.approx(5_000.0)


def test_a_rise_through_the_lower_rail_raises_the_amount() -> None:
    # 60,000 / 2,280,000 = 2.6 % < 4 %: raised by 10 %.
    result = run(plain(Rule.GUARDRAILS), path([1.0] * 13 + [2.0]))
    assert result.net[13] == pytest.approx(5_500.0)


def test_the_skip_rule_takes_back_the_years_inflation_after_a_loss() -> None:
    # Prices rise 10 % over the year, the account falls: the next year starts at the nominal
    # amount of the last decision instead of rising with the CPI.
    cpi = [1.0 + 0.1 * min(k, 12) / 12 for k in range(14)]
    units = [1.0] * 13 + [0.9]
    plan = plain(Rule.GUARDRAILS, rail=math.inf)
    assert run(plan, path(units, cpi)).net[13] == pytest.approx(5_000.0 * cpi[1])
    assert run(replace(plan, skip=False), path(units, cpi)).net[13] == pytest.approx(5_500.0)


def test_vpw_on_a_world_at_its_return_ends_at_the_bequest() -> None:
    plan = plain(Rule.VPW, 1_000_000.0, real_return=0.03, bequest=100_000.0)
    result = run(plan, growing(120, 0.03))
    assert result.balance[-1] == pytest.approx(100_000.0, rel=1e-9)
    # The same real amount every year: the world never surprises the rule.
    assert result.net[1:] == pytest.approx([result.net[1]] * 120, rel=1e-9)


def test_vpw_at_no_return_shares_out_what_is_left() -> None:
    result = run(plain(Rule.VPW, 1_200.0, real_return=0.0), path([1.0] * 25))
    assert result.net[1:] == pytest.approx([50.0] * 24)
    assert result.balance[-1] == pytest.approx(0.0, abs=1e-9)


def test_a_floor_holds_the_real_amount_after_a_fall() -> None:
    # 1 % of 1,000,000 a month, then the account halves: at most 5 % a year less.
    result = run(plain(Rule.DYNAMIC, 1_000_000.0, percent=0.12), path([1.0, 1.0, 0.5]))
    assert result.net[1] == pytest.approx(10_000.0)
    assert result.net[2] == pytest.approx(10_000.0 * 0.95 ** (1 / 12))


def test_a_ceiling_holds_the_real_amount_after_a_rise() -> None:
    result = run(plain(Rule.DYNAMIC, 1_000_000.0, percent=0.12), path([1.0, 1.0, 2.0]))
    assert result.net[2] == pytest.approx(10_000.0 * 1.05 ** (1 / 12))


def test_a_floor_never_sells_more_than_the_account() -> None:
    # The floor asks for 10,000 of an account worth 0.99: it sells the 0.99.
    plan = plain(Rule.DYNAMIC, 1_000_000.0, percent=0.12, fall=0.0)
    result = run(plan, path([1.0, 1.0, 1e-6]))
    assert result.balance[-1] == 0.0
    assert result.sold[2] == pytest.approx(0.99)


@pytest.mark.parametrize(
    ("terms", "message"),
    [
        ({"rule": Rule.GUARDRAILS, "rate": 0.0}, "Guardrails"),
        ({"rule": Rule.GUARDRAILS, "step": 1.0}, "Guardrails"),
        ({"rule": Rule.GUARDRAILS, "rail": -0.1}, "Guardrails"),
        ({"rule": Rule.VPW, "real_return": -1.0}, "VPW"),
        ({"rule": Rule.VPW, "bequest": -1.0}, "VPW"),
        ({"rule": Rule.DYNAMIC, "fall": 1.5}, "floor"),
        ({"rule": Rule.DYNAMIC, "rise": -0.1}, "floor"),
    ],
)
def test_plans_that_cannot_run(terms: dict[str, object], message: str) -> None:
    with pytest.raises(PlanError, match=message):
        run(replace(Plan(1_000.0), **terms), path([1.0] * 3))


# ---------------------------------------------------------------- the scalar model


def golden(  # noqa: PLR0912, PLR0915 - one plain loop, as the engine's docstring reads
    plan: Plan, units: list[float], cpi: list[float]
) -> dict[str, list[float]]:
    """The three rules and the needs on one untaxed asset with no costs, in plain floats."""
    months = len(units) - 1
    held = plan.capital / units[0]
    needs = plan.needs
    real, grew, pays, last = plan.rate * plan.capital / 12.0, 1.0, 0.0, 0.0
    out: dict[str, list[float]] = {k: [0.0] for k in ("balance", "net", "due", "spent")}
    out["balance"] = [plan.capital]
    for k in range(1, months + 1):
        value = held * units[k]
        index = cpi[k] / cpi[0] if plan.indexed else 1.0
        price = cpi[k] / cpi[0]
        before = out["balance"][-1]
        grew *= value / before if before > 0 else 1.0
        personal = 1.0 if needs is None else (1.0 + needs.extra) ** (k / 12.0)
        spend = 0.0 if needs is None else float(needs.spend[k]) * price * personal
        pension = 0.0 if needs is None else float(needs.pension[k]) * price
        if needs is not None and needs.inflow[k] > 0:
            held += float(needs.inflow[k]) * price / units[k]
            value = held * units[k]
        due = 0.0
        if plan.rule is Rule.FIXED:
            due = plan.amount * index * personal
        if plan.rule is Rule.GUARDRAILS:
            if k % 12 == 1 and k > 1:
                rate = 12 * real * index * personal / value if value > 0 else math.inf
                if plan.skip and grew < 1 and rate > plan.rate:
                    real /= index / (cpi[k - 12] / cpi[0] if plan.indexed else 1.0)
                    rate = 12 * real * index * personal / value if value > 0 else math.inf
                if months - k + 1 > 12 * plan.protect and rate > plan.rate * (1 + plan.rail):
                    real *= 1 - plan.step
                elif rate < plan.rate * (1 - plan.rail):
                    real *= 1 + plan.step
            due = real * index * personal
        if k % 12 == 1:
            grew = 1.0
        if plan.rule in OWING:
            sell = min(max(due + spend - pension, 0.0), value)
        else:
            percent = min(plan.percent / 12, 1.0)
            if plan.rule is Rule.VPW:
                if k % 12 == 1:
                    left = months - k + 1
                    m = (1 + plan.real_return) ** (1 / 12) - 1
                    annuity = sum((1 + m) ** -j for j in range(left))
                    pays = max((value / price - plan.bequest * (1 + m) ** -(left - 1)) / annuity, 0)
                share = min(pays * price / value, 1.0) if value > 0 else 0.0
            elif plan.rule is Rule.DYNAMIC and last > 0 and value > 0:
                low = last * (1 - plan.fall) ** (1 / 12) * price / value
                high = last * (1 + plan.rise) ** (1 / 12) * price / value
                share = min(max(percent, low), high, 1.0)
            else:
                share = percent
            sell = share * value if value > 0 else 0.0
            if plan.rule is Rule.DYNAMIC:
                last = sell / price
            if spend > 0:
                sell = min(sell + spend, value)
        if value - sell < PAID:
            sell = value
        held -= sell / units[k] if units[k] > 0 else 0.0
        rest = sell + pension
        spent = min(rest, spend)
        rest -= spent
        if plan.rule in OWING:
            net = min(rest, due)
            if rest - due > PAID:
                held += (rest - due) / units[k]
        else:
            net = rest
        out["balance"].append(held * units[k])
        out["net"].append(net)
        out["due"].append(due)
        out["spent"].append(spent)
    return out


def check(result: object, model: dict[str, list[float]]) -> None:
    for key, values in model.items():
        assert getattr(result, key) == pytest.approx(values, rel=1e-9, abs=1e-6), key


def walk(seed: int, months: int) -> tuple[list[float], list[float]]:
    rng = np.random.default_rng(seed)
    units = np.concatenate([[1.0], np.exp(np.cumsum(rng.normal(0.004, 0.06, months)))])
    cpi = np.concatenate([[1.0], np.exp(np.cumsum(rng.normal(0.002, 0.003, months)))])
    return units.tolist(), cpi.tolist()


RULES = [
    plain(Rule.GUARDRAILS, protect=1.0),
    plain(Rule.GUARDRAILS, rate=0.07, rail=0.1, step=0.15, skip=False, protect=0.0),
    plain(Rule.VPW),
    plain(Rule.VPW, real_return=0.05, bequest=300_000.0, indexed=False),
    plain(Rule.DYNAMIC, percent=0.06),
    plain(Rule.DYNAMIC, percent=0.05, rise=0.0, fall=0.1),
    plain(Rule.DYNAMIC, percent=0.05, indexed=False),
]


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("plan", RULES)
def test_the_engine_is_the_scalar_model(plan: Plan, seed: int) -> None:
    units, cpi = walk(seed, 60)
    check(run(plan, path(units, cpi)), golden(plan, units, cpi))


def test_a_batch_is_its_realizations_one_by_one() -> None:
    paths = [path(*walk(seed, 30)) for seed in (1, 2, 3)]
    for plan in RULES:
        many = run_many(plan, stack(paths))
        for i, one in enumerate(paths):
            alone = run(plan, one)
            for key in ("balance", "net", "tax", "due"):
                assert getattr(many, key)[i] == pytest.approx(getattr(alone, key), rel=1e-12)


# ---------------------------------------------------------------- properties


@settings(max_examples=30, deadline=None)
@given(seed=st.integers(1, 50), percent=st.floats(0, 0.2), rent=st.booleans(), lots=st.booleans())
def test_a_floor_and_a_ceiling_that_never_bind_are_the_percent_rule(
    seed: int, percent: float, rent: bool, lots: bool
) -> None:
    one = world(seed, months=36)
    base = Plan(500_000, (3, 2, 1), 0.4, Rule.PERCENT, percent=percent, sell=0.003, buy=0.002)
    apartment = Home(*flows(seed, months=36), Sale.WHEN_EMPTY) if rent else None
    held = one_lot(base, one) if lots else None
    want = run(base, one, apartment, lots=held)
    got = run(replace(base, rule=Rule.DYNAMIC, rise=math.inf, fall=1.0), one, apartment, lots=held)
    for key in ("balance", "net", "tax", "fee", "sold", "invested", "home"):
        assert np.array_equal(getattr(got, key), getattr(want, key)), key
    assert got.depleted == want.depleted


@settings(max_examples=30, deadline=None)
@given(seed=st.integers(1, 50), rate=st.floats(0.01, 0.1), indexed=st.booleans())
def test_guardrails_that_never_move_are_the_fixed_rule(
    seed: int, rate: float, indexed: bool
) -> None:
    one = world(seed, months=36)
    base = Plan(500_000, (3, 2, 1), 0.4, Rule.FIXED, rate * 500_000 / 12, indexed, sell=0.003)
    want = run(base, one)
    got = run(replace(base, rule=Rule.GUARDRAILS, rate=rate, rail=math.inf, skip=False), one)
    for key in ("balance", "net", "tax", "sold", "due"):
        assert getattr(got, key) == pytest.approx(getattr(want, key), rel=1e-9, abs=1e-6), key
    assert got.depleted == want.depleted


@settings(max_examples=30, deadline=None)
@given(
    seed=st.integers(1, 50),
    rule=st.sampled_from([Rule.GUARDRAILS, Rule.VPW, Rule.DYNAMIC]),
    spend=st.floats(0, 50_000),
)
def test_nothing_is_sold_beyond_the_account(seed: int, rule: Rule, spend: float) -> None:
    one = world(seed, months=36)
    events = np.zeros(37)
    events[7] = spend
    needs = Needs(events, np.zeros(37), np.zeros(37))
    result = run(Plan(300_000, (3, 2, 1), 0.4, rule, percent=0.08, needs=needs), one)
    assert np.all(result.balance >= -1e-9)
    assert np.all(result.net >= -1e-9)
    assert np.all(result.spent <= events * one.cpi / one.cpi[0] + 1e-6)


@pytest.mark.parametrize("rule", [Rule.VPW, Rule.DYNAMIC])
def test_vpw_and_a_floor_and_a_ceiling_are_real_whatever_indexed_says(rule: Rule) -> None:
    one = path(*walk(3, 40))
    a, b = run(plain(rule, indexed=True), one), run(plain(rule, indexed=False), one)
    assert np.array_equal(a.net, b.net)


def test_the_horizon_is_the_lasting_months_order_statistic() -> None:
    depleted = np.array([0, 50, 80, 0])
    assert horizon(depleted, 120, 0.5) == 120
    assert horizon(depleted, 120, 0.75) == 79
    assert horizon(depleted, 120, 1.0) == 49


def test_the_capital_is_looked_for_only_where_it_matters() -> None:
    spend = np.zeros(13)
    spend[5] = 1.0
    needs = Needs(spend, np.zeros(13), np.zeros(13))
    assert capital_matters(plain(Rule.FIXED, amount=1.0))
    assert capital_matters(plain(Rule.TARGET, target=1.0))
    assert capital_matters(plain(Rule.VPW, needs=needs))
    assert not capital_matters(plain(Rule.TARGET))
    assert not capital_matters(plain(Rule.GUARDRAILS))
    assert not capital_matters(plain(Rule.PERCENT, needs=replace(needs, spend=np.zeros(13))))


def test_the_capital_found_lasts_and_a_little_less_does_not() -> None:
    paths = stack([path(*walk(seed, 120)) for seed in range(1, 9)])
    plan = plain(Rule.FIXED, capital=100_000.0, amount=4_000.0)
    found = capital_for(plan, lambda tried: run_many(tried, paths), 0.75)
    assert found is not None

    def share(capital: float) -> float:
        depleted = run_many(replace(plan, capital=capital), paths).depleted
        return np.count_nonzero(depleted == 0) / len(depleted)

    assert share(found) >= 0.75
    assert share(found * 0.999) < 0.75
