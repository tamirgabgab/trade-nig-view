"""A plan's money in a study fund first (MX9, ADR 0288): what is within a year's ceiling grows with
no tax, the rest is the account's, and the two together are the plan's own deposits."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from app.hindsight.fund import Funded, funded
from app.hindsight.replay import SAME, Replay, replay
from app.hindsight.route import find
from app.hindsight.spec import Cash, Limits, Plan, Rhythm
from app.hindsight.split import even_split
from app.hindsight.summary import summarise
from app.planner.deposits import EPOCH, Deposit, day_number
from app.planner.inflation import CpiPath
from app.planner.market import PlanError, Taxes, run_market
from app.planner.vehicles import PRESETS, Kind, run_vehicles
from tests.unit.hindsight.test_replay import FLAT, PLAIN, START, adds_up, path
from tests.unit.hindsight.test_search import plan_of


def quiet(_: float) -> None: ...


def year_by_year(value: float) -> dict[int, float]:
    return dict.fromkeys(range(2010, 2030), value)


def run(plan: Plan, cpi: CpiPath, ceiling: float, management: float = 0.0) -> Funded:
    fund = replace(PRESETS[Kind.STUDY_FUND], management=management)
    return funded(plan, cpi, fund, year_by_year(ceiling), quiet)


def test_two_switches_by_hand() -> None:
    """1,000 that doubles in one stock and then in another: 4,000 in the fund, and 25% of each gain
    less in the account. With a ceiling of 400 the other 600 are the account's."""
    a = path((START, 100.0), (date(2016, 1, 1), 200.0))
    b = path((START, 100.0), (date(2017, 1, 1), 200.0))
    plan = replace(
        PLAIN, assets=[a, b], deposits=[Deposit(START, 1000.0)], end=date(2017, 6, 1),
        buy=Rhythm(12, 1), switch=Rhythm(12, 1),
    )  # fmt: skip
    taxed = 1000.0 * 1.75 * 1.75
    assert find(plan, FLAT).final == pytest.approx(taxed)
    whole = run(plan, FLAT, 5000.0)
    assert whole.rest is None
    assert whole.both.final == pytest.approx(4000.0)
    some = run(plan, FLAT, 400.0)
    assert some.rest is not None
    assert (some.fund.final, some.rest.final) == pytest.approx((1600.0, 0.6 * taxed))
    assert some.both.final == pytest.approx(1600.0 + 0.6 * taxed)


@pytest.mark.parametrize("seed", range(6))
def test_the_two_are_the_plan_s_own_deposits(seed: int) -> None:
    plan, cpi = plan_of(seed, Limits())
    got = run(plan, cpi, 3500.0, 0.005)
    assert got.rest is not None
    done, own = got.both, replay(plan, find(plan, cpi).orders, cpi)
    assert np.array_equal(done.days, own.days)
    assert done.deposits == pytest.approx(own.deposits, abs=1e-5)
    assert np.array_equal(done.net, got.fund.net + got.rest.net)
    for x in (got.fund, got.rest, done):
        adds_up(x)
    assert done.final == pytest.approx(done.net[-1])
    told = summarise(done, cpi)
    assert told.deposited == pytest.approx(sum(d.amount for d in plan.deposits))
    # Nothing in the fund is taxed but what is withheld abroad (none here): exact.
    for step in ("gains_tax", "set_off", "dividend_tax", "surtax"):
        assert got.fund.steps[step].sum() == 0.0
    assert got.route.bound == pytest.approx(got.fund.final, rel=SAME)


@pytest.mark.parametrize("ceiling", [1e9, 3500.0])
@pytest.mark.parametrize("rhythm", [None, Rhythm(0, None, deposits=True)])
@pytest.mark.parametrize("seed", range(4))
def test_with_no_fee_of_its_own_it_never_leaves_less(
    seed: int, rhythm: Rhythm | None, ceiling: float
) -> None:
    """The fund may carry out the account's own route, and pays no tax on it: on every day the plan
    decides on, whichever of the two a deposit goes to."""
    plan, cpi = plan_of(seed, Limits())
    plan = replace(plan, fees=replace(plan.fees, management=0.0))
    if rhythm is not None:
        plan = replace(plan, buy=rhythm, switch=rhythm)
    assert run(plan, cpi, ceiling).both.final >= find(plan, cpi).final * (1 - 1e-12)


def test_the_fund_is_the_market_plan_s() -> None:
    """One stock bought with every deposit, beside ``vehicles.run_vehicles`` on the same ones."""
    plan, cpi = plan_of(1, Limits(), switch=Rhythm(0))
    asset = replace(plan.assets[0], foreign=False)
    deposits = [d for d in plan.deposits if day_number(d.day) in set(asset.days.tolist())]
    plan = replace(
        plan, assets=[asset], deposits=deposits, buy=Rhythm(0, deposits=True), conversion=0.0,
        fees=replace(plan.fees, buy=0.0, sell=0.0, management=0.0), taxes=Taxes(),
    )  # fmt: skip
    fund = replace(PRESETS[Kind.STUDY_FUND], ceiling=1e9, management=0.006)
    fees = replace(plan.fees, management=0.0)
    account = run_market([asset], deposits, plan.end, fees=fees, taxes=plan.taxes, cpi=cpi)
    [there] = run_vehicles(
        [asset], deposits, plan.end, account, vehicles=[fund], fees=fees, taxes=plan.taxes,
        cpi=cpi, ceiling_cpi=cpi,
    )  # fmt: skip
    assert len(deposits) > 10
    inside = run(plan, cpi, 1e9, 0.006).plan
    held = replay(inside, even_split(inside), cpi)
    assert held.final == pytest.approx(there.net_value, rel=1e-9)


def bought(done: Replay) -> set[date]:
    """The days of its purchases of more than a shekel."""
    return {EPOCH + timedelta(days=x.day) for x in done.actions if x.kind == "buy" and x.amount > 1}


def test_what_is_above_the_ceiling_waits_for_the_plan_s_own_days() -> None:
    """The first deposit above it comes in October; the plan buys in January alone, so that deposit
    is no purchase day of its own."""
    plan, cpi = plan_of(0, Limits())
    plan = replace(plan, buy=Rhythm(12, 1), switch=Rhythm(12, 1))
    got = run(plan, cpi, 2500.0)
    assert got.rest is not None
    assert bought(got.rest)
    assert {d.month for d in bought(got.rest)} == {1}


@pytest.mark.parametrize("every", [0, 12])
def test_a_standing_order_buys_what_is_above_it_on_its_day(every: int) -> None:
    """What the first day chose is bought with every deposit after it, in both accounts."""
    plan, cpi = plan_of(0, Limits(standing=True))
    plan = replace(plan, buy=Rhythm(every, 1), switch=Rhythm(every, 1), deposits=plan.deposits[:11])
    got = run(plan, cpi, 2500.0)
    assert got.rest is not None
    alone = replay(plan, find(replace(plan, limits=Limits()), cpi).orders, cpi)
    assert bought(got.rest) >= {d.day for d in plan.deposits[5:] if d.day.weekday() < 5}
    assert got.both.final > 0.9 * alone.final


@pytest.mark.parametrize(
    "limits",
    [Limits(switches=1), Limits(stocks=1), Limits("range", (0.0,) * 4, (0.5,) * 4, "always"),
     Limits(apart=6)],
    ids=["switches", "stocks", "kept", "apart"],
)  # fmt: skip
def test_nothing_above_it_can_be_bought_with(limits: Limits) -> None:
    """The plan buys on its first day alone, and what is above the ceiling comes later: cash."""
    plan, cpi = plan_of(0, limits)
    count = len(plan.assets)
    if limits.split == "range":
        limits = replace(limits, least=(0.0,) * count, most=(0.5,) * count)
    late = plan.deposits[-1]
    plan = replace(
        plan, limits=limits, buy=Rhythm(0), switch=Rhythm(0),
        deposits=[plan.deposits[0], replace(late, amount=5000.0)],
    )  # fmt: skip
    got = run(plan, cpi, 1500.0)
    assert got.rest is not None
    assert got.rest.final == pytest.approx(3500.0, rel=0.35)
    adds_up(got.both)


def test_cash_in_the_fund_pays_its_fee() -> None:
    """The stock falls, so the money waits; in the account it steps out of a fee it cannot earn."""
    a = path((START, 100.0), (date(2015, 2, 1), 50.0), (date(2016, 2, 1), 25.0))
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 1000.0)], end=date(2017, 1, 1),
        cash=Cash(0.0, managed=False),
    )  # fmt: skip
    got = run(plan, FLAT, 5000.0, 0.01)
    years = 731 / 365.25
    assert got.both.final == pytest.approx(1000.0 * 0.99**years)
    assert got.route.final == pytest.approx(got.both.final)
    assert got.fund.steps["management"].sum() == pytest.approx(got.both.final - 1000.0)
    # Cash that earns more than the fee grows by what is left.
    earns = run(replace(plan, cash=Cash(0.03, managed=False)), FLAT, 5000.0, 0.01)
    assert earns.both.final == pytest.approx(1000.0 * (1.03 * 0.99) ** years)
    assert find(plan, FLAT).final == 1000.0


def test_a_deposit_fee_and_a_ceiling_of_nothing() -> None:
    plan, cpi = plan_of(0, Limits())
    fund = replace(PRESETS[Kind.STUDY_FUND], deposit_fee=0.01, management=0.0)
    free, dear = (
        funded(plan, cpi, x, year_by_year(1e9), quiet).both.final
        for x in (replace(fund, deposit_fee=0.0), fund)
    )
    assert dear == pytest.approx(0.99 * free)
    with pytest.raises(PlanError, match="no room for a deposit"):
        run(plan, cpi, 0.0)


def test_a_deposit_too_late_to_buy_is_cash() -> None:
    """Only the last deposit is above the ceiling, and no purchase day comes after it."""
    a = path((START, 100.0), (date(2015, 6, 1), 200.0))
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 100.0), Deposit(date(2015, 8, 3), 50.0)],
        end=date(2015, 12, 1), buy=Rhythm(12, 1), switch=Rhythm(12, 1),
    )  # fmt: skip
    got = run(plan, FLAT, 100.0)
    assert got.rest is not None
    assert (got.fund.final, got.rest.final) == pytest.approx((200.0, 50.0))
