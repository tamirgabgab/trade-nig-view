"""One purchase and one sale (MX1) against the Market plan's own engine, and what cash earns."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.dates import nodes
from app.hindsight.legs import cash_legs, legs
from app.hindsight.route import find
from app.hindsight.spec import DEPOSIT_TAX, FUND_RULE, Cash, Plan, Rhythm
from app.planner.capital_gains import RULES
from app.planner.deposit_rules import Rates
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, PlanError, TaxBase, Taxes, run_market
from tests.golden.hindsight_model import day_of, world

FIRST = date(2012, 2, 1)
FEES = Fees(buy=0.0008, sell=0.0006, management=0.007)


@pytest.mark.parametrize("base", list(TaxBase))
@pytest.mark.parametrize("currency", [True, False])
@pytest.mark.parametrize("fees", [Fees(), FEES])
def test_a_leg_is_the_market_plan_of_one_deposit(base: TaxBase, currency: bool, fees: Fees) -> None:
    assets, cpi = world(5, 2, FIRST, 8)
    taxes = Taxes(base=base)
    rng = np.random.default_rng(int(currency))
    for asset in assets:
        a = asset if currency else replace(asset, fx=np.ones(len(asset.days)))
        inside = a.days[a.days >= day_number(FIRST)]
        for _ in range(12):
            i, j = np.sort(rng.choice(inside, 2, replace=False))
            got = legs(
                a, np.array([i, j]), np.array([0]), np.array([1]), fees=fees, taxes=taxes, cpi=cpi
            )
            plan = run_market(
                [a], [Deposit(day_of(i), 1000.0)], day_of(j), fees=fees, taxes=taxes, cpi=cpi
            )
            assert 1000 * got.net[0, 0] == pytest.approx(plan.net_value, rel=1e-9)
            assert 1000 * got.loss[0, 0] == pytest.approx(max(-plan.taxable_gain, 0), abs=1e-6)


def test_without_tax_and_costs_a_leg_is_the_ratio_of_adjusted_closes() -> None:
    """Yahoo's Adj Close takes every dividend as reinvested whole; the tax on it is what makes a
    leg less than that ratio."""
    assets, cpi = world(8, 1, FIRST, 4)
    a = replace(assets[0], fx=np.ones(len(assets[0].days)))
    adjusted = a.close * a.factor
    days = np.array([a.days[40], a.days[700]])

    def leg(taxes: Taxes) -> float:
        got = legs(a, days, np.array([0]), np.array([1]), fees=Fees(), taxes=taxes, cpi=cpi)
        return float(got.net[0, 0])

    assert leg(Taxes(gains=0.0, dividend=0.0)) == pytest.approx(adjusted[700] / adjusted[40])
    assert leg(Taxes(gains=0.0)) < leg(Taxes(gains=0.0, dividend=0.0))


def test_a_plan_that_never_sells_is_the_market_plan() -> None:
    """Every deposit on its day into one rising stock, sold at the end: the same account."""
    days = np.arange(day_number(FIRST), day_number(date(2016, 6, 30)) + 1, dtype=np.int64)
    price = 50 * np.exp((days - days[0]) * 0.0004)
    factor = np.exp((days - days[-1]) * 0.00005)
    asset = AssetData("A", 1.0, days, price, price, price, price, factor, np.ones(len(days)))
    deposits = [Deposit(add_months(FIRST, k), 1000.0 + 10 * k) for k in range(48)]
    cpi = CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))
    end = date(2016, 6, 30)
    fees = replace(FEES, deposit=0.01)
    plan = Plan([asset], deposits, end, Rhythm(0, deposits=True), Rhythm(0), fees)
    market = run_market([asset], deposits, end, fees=fees, cpi=cpi)
    assert find(plan, cpi).final == pytest.approx(market.net_value, rel=1e-9)


# ---------------------------------------------------------------- cash


def kept(cash: Cash, taxes: Taxes | None = None, fee: float = 0.0, rise: float = 0.03) -> float:
    """What a shekel in cash leaves after four years (1,461 days), the CPI rising by ``rise``."""
    first, end = day_number(date(2021, 1, 1)), day_number(date(2021, 1, 1)) + 1461
    days = np.arange(first, end + 1, dtype=np.int64)
    price = np.ones(len(days))
    asset = AssetData("A", 1.0, days, price, price, price, price, price, price)
    cpi = CpiPath(days, 100 * (1 + rise) ** ((days - first) / 365.25))
    plan = Plan(
        [asset], [Deposit(date(2021, 1, 1), 1.0)], day_of(end), Rhythm(0), Rhythm(0),
        Fees(management=fee), taxes=taxes or Taxes(), cash=cash,
    )  # fmt: skip
    return float(cash_legs(plan, nodes(plan), cpi)[0][0, -1])


def test_the_fund_and_the_deposit() -> None:
    grown = 1.02**4
    assert kept(Cash(0.02)) == pytest.approx(1 + 0.75 * (grown - 1))
    assert kept(Cash(0.02, deposit=True)) == pytest.approx(1 + (1 - DEPOSIT_TAX) * (grown - 1))
    # By the law the fund is taxed above the CPI: nothing when prices rose more than it.
    law = Taxes(base=TaxBase.LAW)
    assert kept(Cash(0.02), law) == pytest.approx(grown)
    assert kept(Cash(0.05), law) == pytest.approx(1.05**4 - 0.25 * (1.05**4 - 1.03**4))
    # A deposit's interest is taxed as paid on every base.
    assert kept(Cash(0.02, deposit=True), law) == pytest.approx(kept(Cash(0.02, deposit=True)))


def test_the_account_s_fee_on_cash() -> None:
    left = (1.02 * 0.995) ** 4
    assert kept(Cash(0.02), fee=0.005) == pytest.approx(1 + 0.75 * (left - 1))
    assert kept(Cash(0.02, managed=False), fee=0.005) == pytest.approx(kept(Cash(0.02)))
    # A fund that yields less than the fee is left alone.
    assert (kept(Cash(0.004), fee=0.005), kept(Cash(0.0))) == (1.0, 1.0)


def test_the_rate_as_it_was() -> None:
    """0.1% for two years, then 4.5%; below zero counts as nothing."""
    start = day_number(date(2021, 1, 1))
    was = Rates(np.array([0, start + 730]), np.array([0.001, 0.045]))
    grown = 1.001 ** (730 / 365.25) * 1.045 ** (731 / 365.25)
    assert kept(Cash(was)) == pytest.approx(1 + 0.75 * (grown - 1))
    assert kept(Cash(Rates(np.array([0]), np.array([-0.01])))) == 1.0


def test_why_the_fund_is_taxed_as_a_security() -> None:
    assert FUND_RULE.verified
    assert "91(b)(1)" in FUND_RULE.source
    (interest,) = [r for r in RULES if r.id == "interest"]
    assert interest.verified
    assert f"{DEPOSIT_TAX:.0%}" in interest.rule


# ---------------------------------------------------------------- what is refused


def test_a_day_without_a_rate_is_named() -> None:
    assets, cpi = world(5, 1, FIRST, 2)
    fx = assets[0].fx.copy()
    fx[40] = np.nan
    plan = Plan([replace(assets[0], fx=fx)], [Deposit(FIRST, 1.0)], date(2013, 6, 3))
    with pytest.raises(PlanError, match=f"No exchange rate for S0 on {day_of(assets[0].days[40])}"):
        find(plan, cpi)
