"""A plan's money in a study fund first (MX9, ADR 0288): what is within a year's ceiling grows with
no tax, the rest is the account's, and the two together are the plan's own deposits."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.fund import Funded, funded, together
from app.hindsight.replay import SAME, replay
from app.hindsight.route import find
from app.hindsight.spec import Limits, Plan, Rhythm
from app.hindsight.split import even_split
from app.hindsight.summary import summarise
from app.planner.deposits import Deposit, day_number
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
    assert done.deposits == pytest.approx(own.deposits)
    assert done.net == pytest.approx(got.fund.net + np.append(
        np.zeros(len(own.days) - len(got.rest.days)), got.rest.net))  # fmt: skip
    for x in (got.fund, got.rest, done):
        adds_up(x)
    assert done.final == pytest.approx(done.net[-1])
    told = summarise(done, cpi)
    assert told.deposited == pytest.approx(sum(d.amount for d in plan.deposits))
    # Nothing in the fund is taxed but what is withheld abroad (none here): exact.
    for step in ("gains_tax", "set_off", "dividend_tax", "surtax"):
        assert got.fund.steps[step].sum() == 0.0
    assert got.route.bound == pytest.approx(got.fund.final, rel=SAME)


@pytest.mark.parametrize("seed", range(4))
def test_with_no_fee_of_its_own_it_never_leaves_less(seed: int) -> None:
    """The fund may carry out the account's own route, and pays no tax on it."""
    plan, cpi = plan_of(seed, Limits())
    plan = replace(plan, fees=replace(plan.fees, management=0.0))
    assert run(plan, cpi, 1e9).both.final >= find(plan, cpi).final * (1 - 1e-12)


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


def test_what_is_above_the_ceiling_waits_for_the_plan_s_own_days() -> None:
    """The first deposit above it comes in October; the plan buys in January alone, so that deposit
    is no purchase day of its own."""
    plan, cpi = plan_of(0, Limits())
    plan = replace(plan, buy=Rhythm(12, 1), switch=Rhythm(12, 1))
    got = run(plan, cpi, 2500.0)
    assert got.rest is not None
    bought = {x.day for x in got.rest.actions if x.kind == "buy"}
    own = {x.day for x in replay(plan, find(plan, cpi).orders, cpi).actions if x.kind == "buy"}
    first = min(own)
    assert int(got.rest.days[0]) > first
    assert bought
    assert all(date.fromordinal(day + date(1970, 1, 1).toordinal()).month == 1 for day in bought)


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
    assert np.array_equal(together(got.rest, got.fund).net, got.both.net)
