"""The savings vehicles (M5, ADR 0096): without tax and fees the three are the same money; the
ceilings split the deposits and move with the CPI; each vehicle's tax on hand cases."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.planner.deposits import Deposit, Recurring, day_number, expand
from app.planner.fills import FillMode
from app.planner.inflation import CpiPath, assumed_cpi
from app.planner.market import AssetData, Fees, FillSpec, MarketResult, Taxes, TaxTiming, run_market
from app.planner.vehicles import (
    CEILING_DAY,
    FACTS,
    PRESETS,
    Kind,
    Vehicle,
    VehicleResult,
    ceilings,
    run_vehicles,
    split,
)
from tests.unit.planner.test_equity_rules import OFFICIAL_HOSTS
from tests.unit.planner.test_market import END, FLAT_CPI, START, asset

DEPOSITS = expand(
    # 2020's ceiling of 15,000 is crossed by the March deposit (1,500 a month from January).
    [Deposit(START, 10_000.0), Deposit(date(2021, 7, 30), 5_000.0)],
    [Recurring(date(2020, 1, 31), 1_500.0, count=34)],
)
#: A ceiling of 15,000 in 2020 (the CPI is flat): the vehicles have parts within and above it.
SMALL = 15_000.0


def _run(
    assets: list[AssetData],
    deposits: list[Deposit],
    *,
    fees: Fees,
    taxes: Taxes,
    vehicles: list[Vehicle],
    fill: FillSpec | None = None,
    cpi: CpiPath = FLAT_CPI,
    ceiling_cpi: CpiPath = FLAT_CPI,
) -> tuple[MarketResult, list[VehicleResult]]:
    account = run_market(
        assets, deposits, END, fees=fees, taxes=taxes, fill=fill or FillSpec(), cpi=cpi
    )
    got = run_vehicles(
        assets, deposits, END, account, vehicles=vehicles, fees=fees, taxes=taxes, cpi=cpi,
        ceiling_cpi=ceiling_cpi,
    )  # fmt: skip
    return account, got


@pytest.mark.parametrize(
    ("timing", "rebalance"),
    [(TaxTiming.END, False), (TaxTiming.YEARLY, False), (TaxTiming.YEARLY, True)],
)
def test_without_tax_and_fees_the_three_are_the_same_money(
    timing: TaxTiming, rebalance: bool
) -> None:
    assets = [
        replace(asset("AAA", 60, seed=3, dividends=True), withheld=0.25, foreign=True),
        asset("BBB", 40, seed=4, dividend_yield=0.02),
    ]
    taxes = Taxes(gains=0.0, dividend=0.0, timing=timing, rebalance=rebalance)
    # Prices drawn at random inside each bar: the vehicles buy at the account's.
    fill = FillSpec(FillMode.PIECEWISE_RANDOM, rng=np.random.default_rng(7))
    free = [
        Vehicle(Kind.STUDY_FUND, ceiling=SMALL, management=0.0, gains_tax=0.0),
        Vehicle(Kind.PROVIDENT_FUND, ceiling=SMALL, management=0.0, gains_tax=0.0),
    ]
    account, (study, provident) = _run(
        assets, DEPOSITS, fees=Fees(), taxes=taxes, vehicles=free, fill=fill
    )
    assert study.above > 0
    assert provident.above > 0
    for got in (study, provident):
        assert got.net_value == pytest.approx(account.net_value, rel=1e-12)
        assert got.xirr_net == pytest.approx(account.xirr_net, rel=1e-9)
    assert provident.annuity_value == pytest.approx(account.net_value, rel=1e-12)
    assert study.deposited == pytest.approx(account.deposited, rel=1e-12)


def test_the_deposits_fill_each_years_ceiling_first_come_first_in() -> None:
    deposits = [
        Deposit(date(2021, 2, 1), 3_000.0),
        Deposit(date(2020, 3, 1), 6_000.0),
        Deposit(date(2020, 1, 1), 6_000.0),
    ]
    within, above = split(deposits, {2020: 10_000.0, 2021: 10_000.0})
    assert [(j, d.amount) for j, d in within] == [(2, 6_000.0), (1, 4_000.0), (0, 3_000.0)]
    # The March deposit crosses the ceiling: split on its own day.
    assert [(j, d.day, d.amount) for j, d in above] == [(1, date(2020, 3, 1), 2_000.0)]


def test_a_ceiling_moves_on_1_january_except_the_frozen_years() -> None:
    # 2 % a year from mid-2015: the index reaches 1 January 2015 (drawn before the plan).
    cpi = assumed_cpi(day_number(date(2015, 1, 1)), day_number(date(2031, 1, 1)), mu=0.02)
    study = ceilings(PRESETS[Kind.STUDY_FUND], cpi, [2015, 2023, 2024, 2025, 2027, 2028, 2030])
    # The law skipped the updates of 2025, 2026 and 2027: 2024's amount holds until 2027, and
    # 2028 moves on from it without catching up.
    assert [study[y] for y in (2024, 2025, 2027)] == pytest.approx([18_854.0] * 3)
    assert study[2023] == pytest.approx(18_854.0 / 1.02, rel=1e-9)
    assert study[2015] == pytest.approx(18_854.0 / 1.02**9, rel=1e-9)
    assert study[2028] == pytest.approx(18_854.0 * 1.02, rel=1e-9)
    assert study[2030] == pytest.approx(18_854.0 * 1.02**3, rel=1e-9)
    # No freeze is known for the provident fund: it moves every year.
    provident = ceilings(PRESETS[Kind.PROVIDENT_FUND], cpi, [2015, 2026, 2028])
    assert provident[2026] == pytest.approx(81_711.0)
    assert provident[2015] == pytest.approx(81_711.0 / 1.02**11, rel=1e-9)
    assert provident[2028] == pytest.approx(81_711.0 * 1.02**2, rel=1e-9)
    # A plan moved 10 years back in history moves the frozen years with it.
    back = ceilings(PRESETS[Kind.STUDY_FUND], cpi, [2015, 2017, 2018], date(2016, 1, 1), -10)
    assert [back[2015], back[2017]] == pytest.approx([18_854.0] * 2)
    assert back[2018] == pytest.approx(18_854.0 * 1.02, rel=1e-9)
    assert date(2026, 1, 1) == CEILING_DAY


def _rising(doubled: date) -> AssetData:
    """10 until ``doubled``, 20 from then on: every deposit before it doubles."""
    a = asset("STP", price=10.0)
    close = np.where(a.days >= day_number(doubled), 20.0, 10.0)
    return replace(a, open=close, high=close, low=close, close=close)


def test_a_fallen_index_does_not_enlarge_a_study_funds_gain() -> None:
    # 10,000 above the ceiling, a flat price and a CPI down 10 %: no gain, and no tax either way.
    cpi = CpiPath(np.array([day_number(START), day_number(END)]), np.array([100.0, 90.0]))
    for nominal in (False, True):
        study = Vehicle(Kind.STUDY_FUND, ceiling=0.0, management=0.0, nominal=nominal)
        _, (got,) = _run(
            [asset("STP", price=10.0)],
            [Deposit(START, 10_000.0)],
            fees=Fees(),
            taxes=Taxes(),
            vehicles=[study],
            cpi=cpi,
        )
        assert got.above == 10_000.0
        assert got.tax == 0.0


@pytest.mark.parametrize(("nominal", "tax"), [(False, 900.0), (True, 1_000.0)])
def test_each_vehicle_taxes_its_own_gain(nominal: bool, tax: float) -> None:
    # 10,000 put in on 2020-01-01; the price doubles; the CPI rises 10 % by the end (the
    # ceilings do not move: a flat index for them).
    cpi = CpiPath(np.array([day_number(START), day_number(END)]), np.array([100.0, 110.0]))
    vehicles = [
        Vehicle(Kind.STUDY_FUND, ceiling=6_000.0, management=0.0, nominal=nominal),
        Vehicle(Kind.PROVIDENT_FUND, ceiling=100_000.0, management=0.0),
    ]
    account, (study, provident) = _run(
        [_rising(date(2021, 1, 4))],
        [Deposit(START, 10_000.0)],
        fees=Fees(),
        taxes=Taxes(),
        vehicles=vehicles,
        cpi=cpi,
    )
    assert account.value == pytest.approx(20_000.0)
    # The study fund: 6,000 within (12,000, exempt), 4,000 above (8,000: 25 % of its real gain,
    # 8,000 - 4,400, or by the strict choice of its 4,000).
    assert (study.deposited, study.above) == (10_000.0, 4_000.0)
    assert study.tax == pytest.approx(tax)
    assert study.net_value == pytest.approx(20_000.0 - tax)
    # Less than 6 years: its exempt money is locked.
    assert study.locked_until == date(2026, 1, 1)
    # The provident fund: 25 % of the real gain, 20,000 - 11,000; as an annuity, no tax.
    assert provident.tax == pytest.approx(2_250.0)
    assert provident.net_value == pytest.approx(17_750.0)
    assert provident.annuity_value == pytest.approx(20_000.0)


def test_a_funds_fee_lowers_its_tax_and_the_money_above_a_provident_fund_waits_in_the_account() -> (
    None
):
    vehicles = [
        Vehicle(Kind.STUDY_FUND, ceiling=0.0, management=0.01),
        Vehicle(Kind.PROVIDENT_FUND, ceiling=0.0, management=0.01),
    ]
    fees, taxes = Fees(management=0.002, sell=0.001), Taxes()
    account, (study, provident) = _run(
        [_rising(date(2021, 1, 4))],
        [Deposit(START, 10_000.0)],
        fees=fees,
        taxes=taxes,
        vehicles=vehicles,
    )
    # Everything is above the ceiling. The study fund is taxed on what it gives back less what
    # was put in, after its fee.
    assert study.tax == pytest.approx(0.25 * (study.value - 10_000.0), rel=1e-12)
    assert study.fees > 0
    # The provident fund holds nothing: the money is the market account's.
    assert provident.net_value == pytest.approx(account.net_value, rel=1e-12)
    assert provident.annuity_value == pytest.approx(account.net_value, rel=1e-12)


def test_every_fact_names_its_source_and_date() -> None:
    assert all(f.source and f.url.startswith(OFFICIAL_HOSTS) and f.read for f in FACTS)
    assert {f.id for f in FACTS if not f.verified} == {
        "study_early",
        "provident_partial",
        "provident_recognized",
    }
