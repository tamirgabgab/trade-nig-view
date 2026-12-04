"""Retirement in two phases (M6, ADR 0099): the switch hands over every alternative's money as
the Market tab and M5 value it, no gain is taxed twice, and the plan reduces to Withdraw's run
and to the Market tab's at its edges."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.bars import IntArray
from app.planner.deposits import Deposit, Recurring, add_months, day_number, expand
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, Lot, Taxes, TaxTiming, run_market
from app.planner.retire import (
    Realization,
    Retired,
    Terms,
    at_switch,
    capital_days,
    handed,
    phase_one,
    schedules,
)
from app.planner.vehicles import CEILING_DAY, Kind, Vehicle, run_vehicles, vehicle_parts
from app.planner.withdraw import Plan, Rule, run_many, sample
from app.planner.withdraw_study import stack
from tests.unit.planner.test_market import business_days

FIRST = date(2010, 1, 4)
#: A Thursday: every asset has a bar on it.
SWITCH = date(2018, 2, 1)
#: The CPI rises 0.2 % a month from 2005.
CPI = CpiPath(
    np.array([day_number(add_months(date(2005, 1, 1), k)) for k in range(400)], dtype=np.int64),
    100.0 * 1.002 ** np.arange(400.0),
)
FEES = Fees(deposit=0.001, buy=0.002, sell=0.003, management=0.004, monthly=5.0)
TAXES = Taxes(gains=0.25, dividend=0.25)
STUDY = Vehicle(Kind.STUDY_FUND, ceiling=12_000.0, management=0.0055, deposit_fee=0.001)
PROVIDENT = Vehicle(Kind.PROVIDENT_FUND, ceiling=20_000.0, management=0.0064)


def long_asset(
    symbol: str = "AAA",
    weight: float = 1.0,
    *,
    seed: int = 1,
    dividends: bool = False,
    drift: float = 0.0003,
) -> AssetData:
    """A random walk on business days from 2005 to 2035, with optional quarterly dividends of
    1 %."""
    days = business_days(date(2005, 1, 3), date(2035, 1, 1))
    n = len(days)
    close = 50 * np.exp(np.cumsum(np.random.default_rng(seed).normal(drift, 0.01, n)))
    factor = np.ones(n)
    if dividends:
        steps = np.ones(n)
        steps[np.arange(63, n, 63)] = 1 / 0.99
        factor = np.cumprod(steps)
        factor /= factor[-1]
    return AssetData(symbol, weight, days, close, close, close, close, factor, np.ones(n))


def deposits(first: date = FIRST, switch: date = SWITCH, amount: float = 2_000.0) -> list[Deposit]:
    every = expand(
        [Deposit(first, 30_000.0)],
        [Recurring(first, amount, count=12 * 30, indexed=True)],
        CPI,
    )
    return [d for d in every if d.day < switch]


def path(
    assets: list[AssetData],
    rows: list[Deposit],
    first: date = FIRST,
    switch: date = SWITCH,
) -> Realization:
    return Realization(assets, rows, first, switch, CPI, CPI, CEILING_DAY)


def two_assets(dividends: bool = True) -> list[AssetData]:
    return [
        long_asset("AAA", 0.6, seed=3, dividends=dividends),
        long_asset("BBB", 0.4, seed=4, drift=0.0001),
    ]


def plan(amount: float = 3_000.0, rule: Rule = Rule.FIXED, percent: float = 0.04) -> Plan:
    return Plan(0.0, (0.6, 0.4), rule=rule, amount=amount, percent=percent)


def run(
    terms: Terms,
    paths: list[Realization],
    months: int = 60,
    the_plan: Plan | None = None,
) -> Retired:
    switched = [phase_one(terms, path, months) for path in paths]
    entered = (paths[0].first, paths[0].switch)
    return handed(terms, the_plan or plan(), months, switched, entered=entered)


# ---------------------------------------------------------------- at the edges


@pytest.mark.parametrize("rule", [Rule.FIXED, Rule.PERCENT])
def test_no_years_of_deposits_is_withdraws_run(rule: Rule) -> None:
    # A capital on the switch day and nothing deposited: the plain account is Withdraw's plan.
    assets = two_assets()
    terms = Terms(FEES, TAXES, (0.6, 0.4), capital=500_000.0, cost_share=0.7)
    got = run(terms, [path(assets, [], SWITCH, SWITCH)], 120, plan(2_500.0, rule)).runs[0]
    alone = Plan(
        500_000.0, (0.6, 0.4), 0.7, rule, 2_500.0, percent=0.04, sell=FEES.sell,
        management=FEES.management, monthly_fee=FEES.monthly, gains_tax=TAXES.gains,
    )  # fmt: skip
    withdraw = run_many(alone, stack([sample(assets, SWITCH, 120, TAXES, CPI)]))
    for key in ("balance", "sold", "tax", "fee", "net", "liquidation", "depleted"):
        assert getattr(got, key) == pytest.approx(getattr(withdraw, key), rel=1e-10), key


@pytest.mark.parametrize(
    ("timing", "rebalance"),
    [(TaxTiming.END, False), (TaxTiming.YEARLY, False), (TaxTiming.YEARLY, True)],
)
def test_on_the_switch_the_account_is_the_market_tabs(timing: TaxTiming, rebalance: bool) -> None:
    assets = two_assets()
    taxes = replace(TAXES, timing=timing, rebalance=rebalance)
    rows = deposits()
    market = run_market(assets, rows, SWITCH, fees=FEES, taxes=taxes, cpi=CPI)
    got = run(Terms(FEES, taxes, (0.6, 0.4)), [path(assets, rows)])
    handed = market.value if market.handover is None else market.handover.value
    assert got.value[0, 0] == pytest.approx(handed, rel=1e-12)
    assert got.net[0, 0] == pytest.approx(market.net_value, rel=1e-12)
    assert got.runs[0].balance[0, 0] == pytest.approx(handed, rel=1e-12)


@pytest.mark.parametrize("timing", [TaxTiming.END, TaxTiming.YEARLY])
def test_nothing_withdrawn_is_the_market_plan_to_the_end(timing: TaxTiming) -> None:
    # No gain is taxed twice, and none is forgotten: kept to the end, the two phases sell what
    # the Market tab's account sells on that day (its fees by units, so none here).
    assets = two_assets()
    fees = replace(FEES, management=0.0, monthly=0.0)
    taxes = replace(TAXES, timing=timing)
    rows = deposits()
    got = run(
        Terms(fees, taxes, (0.6, 0.4)),
        [path(assets, rows)],
        36,
        replace(plan(rule=Rule.PERCENT, percent=0.0), sell=fees.sell),
    )
    whole = run_market(assets, rows, add_months(SWITCH, 36), fees=fees, taxes=taxes, cpi=CPI)
    assert got.runs[0].liquidation[0] == pytest.approx(whole.net_value, rel=1e-12)


def test_liquidating_each_vehicle_on_the_switch_is_m5() -> None:
    # After the study fund's lock and before 60: every vehicle's value and what selling it all
    # leaves are M5's, dividends and their tax included.
    assets = two_assets()
    rows = deposits()
    terms = Terms(FEES, TAXES, (0.6, 0.4), (STUDY, PROVIDENT), birth=date(1970, 5, 5))
    got = run(terms, [path(assets, rows)])
    market = run_market(assets, rows, SWITCH, fees=FEES, taxes=TAXES, cpi=CPI)
    m5 = run_vehicles(
        assets, rows, SWITCH, market, vehicles=[STUDY, PROVIDENT], fees=FEES, taxes=TAXES,
        cpi=CPI, ceiling_cpi=CPI,
    )  # fmt: skip
    assert m5[0].locked_until is None
    assert m5[0].above > 0
    assert m5[1].above > 0
    for row, vehicle in enumerate(m5, start=1):
        assert got.value[row, 0] == pytest.approx(vehicle.value, rel=1e-12), vehicle.kind
        assert got.net[row, 0] == pytest.approx(vehicle.net_value, rel=1e-12), vehicle.kind


@pytest.mark.parametrize("rebalance", [False, True])
def test_without_tax_and_fees_every_alternative_is_the_same_money(rebalance: bool) -> None:
    assets = [replace(a, withheld=0.25, foreign=True) for a in two_assets()]
    taxes = Taxes(gains=0.0, dividend=0.0, timing=TaxTiming.YEARLY, rebalance=rebalance)
    free = [replace(STUDY, management=0.0, deposit_fee=0.0, gains_tax=0.0),
            replace(PROVIDENT, management=0.0, gains_tax=0.0)]  # fmt: skip
    terms = Terms(Fees(), taxes, (0.6, 0.4), free, capital=40_000.0, early=0.0)
    got = run(terms, [path(assets, deposits())], 120)
    for row in (1, 2):
        for key in ("balance", "sold", "net", "liquidation", "depleted"):
            want = getattr(got.runs[0], key)
            assert getattr(got.runs[row], key) == pytest.approx(want, rel=1e-12), (row, key)
        assert got.net[row] == pytest.approx(got.net[0], rel=1e-12)


# ---------------------------------------------------------------- the tax by month


def test_the_lock_and_the_age_count_from_the_entered_plan() -> None:
    # First deposit 2020-01-15, the switch 2024-01-15: locked until 2026-01-15 (month 24); 60 on
    # 2026-03-10, so taxed on the month dates before it (to month 25, 2026-02-15).
    # Retired at 67 only in 2033, so the 6-year lock stands.
    terms = Terms(FEES, TAXES, (1.0,), birth=date(1966, 3, 10), annuity=True)
    locked, taxed = schedules(terms, date(2020, 1, 15), date(2024, 1, 15), 40)
    assert locked.tolist() == [k < 24 for k in range(41)]
    assert taxed.tolist() == [k <= 25 for k in range(41)]
    never = schedules(replace(terms, birth=None), date(2020, 1, 15), date(2024, 1, 15), 40)[1]
    assert never.all()
    # A lump sum is taxed at any age.
    lump = schedules(replace(terms, annuity=False), date(2020, 1, 15), date(2024, 1, 15), 40)[1]
    assert lump.all()


def test_a_study_fund_of_a_retired_member_unlocks_after_3_years() -> None:
    # Born 1955: 67 in 2022, before the first deposit, so the lock is 3 years (2023-01-15, the
    # switch's month 12) and not 6.
    terms = Terms(FEES, TAXES, (1.0,), birth=date(1955, 6, 1))
    locked = schedules(terms, date(2020, 1, 15), date(2022, 1, 15), 30)[0]
    assert locked.tolist() == [k < 12 for k in range(31)]
    # Retired at 67 in 2024-06: the lock ends then, between the 3 and the 6 years.
    later = replace(terms, birth=date(1957, 6, 1))
    locked = schedules(later, date(2020, 1, 15), date(2022, 1, 15), 60)[0]
    assert locked.tolist() == [add_months(date(2022, 1, 15), k) < date(2024, 6, 1)
                               for k in range(61)]  # fmt: skip
    # A higher retirement age keeps the 6 years.
    late = replace(later, retirement_age=72)
    assert schedules(late, date(2020, 1, 15), date(2022, 1, 15), 60)[0].tolist() == [
        k < 48 for k in range(61)
    ]


def test_a_locked_study_fund_pays_the_early_rate_on_all_it_gives() -> None:
    # Two years of deposits, a fixed amount withdrawn: the study fund is the only money, and
    # every shekel it gives before its lock is taxed at 47 %.
    assets = [long_asset()]
    switch = date(2012, 1, 3)
    rows = deposits(switch=switch)
    terms = Terms(FEES, TAXES, (1.0,), (STUDY,), early=0.47)
    got = run(
        terms, [path(assets, rows, switch=switch)], 12, Plan(0.0, rule=Rule.FIXED, amount=1_000)
    )
    fund = got.runs[1]
    assert fund.tax[0, 1:] == pytest.approx(0.47 * (fund.sold[0, 1:]), rel=1e-12)
    assert fund.net[0, 1:] == pytest.approx(1_000 * CPI.at(np.array(
        [day_number(add_months(switch, k)) for k in range(1, 13)])) / CPI.at(np.array(
        [day_number(switch)])), rel=1e-9)  # fmt: skip


def test_a_provident_fund_as_an_annuity_is_untaxed_from_60() -> None:
    assets = [long_asset(drift=0.0006)]
    rows = deposits()
    # 60 on 2019-02-01: taxed for the switch's first 12 months, untaxed from month 12.
    terms = Terms(FEES, TAXES, (1.0,), (PROVIDENT,), birth=date(1959, 2, 1), annuity=True)
    got = run(terms, [path(assets, rows)], 24, Plan(0.0, rule=Rule.FIXED, amount=3_000))
    fund = got.parts[1][1]
    assert fund.gains_tax.tolist() == [0.25] * 12 + [0.0] * 13
    taxed_before = got.runs[1].tax[0, 1:12]
    assert np.all(taxed_before > 0)


# ---------------------------------------------------------------- an independent scalar model


def golden(terms: Terms, path_: Realization, row: int) -> tuple[float, float]:
    """One alternative's value on the switch, and what selling it all there leaves, by plain
    loops over the Market tab's and M5's lots (no capital)."""
    market = run_market(
        path_.assets, path_.deposits, path_.switch, fees=terms.fees, taxes=terms.taxes,
        cpi=path_.cpi,
    )  # fmt: skip
    m5 = run_vehicles(
        path_.assets, path_.deposits, path_.switch, market, vehicles=terms.vehicles,
        fees=terms.fees, taxes=terms.taxes, cpi=path_.cpi, ceiling_cpi=path_.ceiling_cpi,
    )  # fmt: skip
    parts = vehicle_parts(
        path_.assets, path_.deposits, path_.switch, market, vehicles=terms.vehicles,
        fees=terms.fees, taxes=terms.taxes, cpi=path_.cpi, ceiling_cpi=path_.ceiling_cpi,
    )  # fmt: skip

    def account(lots: list[Lot], value: float, carried: float) -> float:
        gain = sum(lot.gain for lot in lots)
        return value * (1 - terms.fees.sell) - terms.taxes.gains * max(gain - carried, 0.0)

    if row == 0:
        given = market.handover
        lots = market.lots if given is None else given.lots
        value = market.value if given is None else given.value
        return value, account(lots, value, 0.0 if given is None else given.carried)
    vehicle = m5[row - 1]
    spilled = parts[row - 1].above
    if vehicle.kind is Kind.PROVIDENT_FUND and spilled is not None and spilled.handover:
        # Taxed as it goes, the money above the ceiling is handed on after its year's tax.
        return vehicle.value - spilled.value + spilled.handover.value, vehicle.net_value
    return vehicle.value, vehicle.net_value


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("timing", [TaxTiming.END, TaxTiming.YEARLY])
def test_the_switch_is_the_scalar_model(seed: int, timing: TaxTiming) -> None:
    assets = [
        long_asset("AAA", 0.5, seed=seed, dividends=True),
        long_asset("BBB", 0.5, seed=seed + 10, drift=-0.0001),
    ]
    taxes = replace(TAXES, timing=timing)
    terms = Terms(FEES, taxes, (0.5, 0.5), (STUDY, PROVIDENT), birth=date(1975, 1, 1))
    one = path(assets, deposits())
    got = run(terms, [one])
    for row in range(3):
        value, net = golden(terms, one, row)
        assert got.value[row, 0] == pytest.approx(value, rel=1e-12), row
        assert got.net[row, 0] == pytest.approx(net, rel=1e-12), row


# ---------------------------------------------------------------- the capital


def test_the_capital_is_held_from_the_first_day_on_month_dates_counted_back() -> None:
    days = capital_days(date(2010, 1, 15), date(2010, 4, 1))
    want = (date(2010, 1, 15), date(2010, 2, 1), date(2010, 3, 1), date(2010, 4, 1))
    assert days == [day_number(d) for d in want]
    assert capital_days(SWITCH, SWITCH) == [day_number(SWITCH)]


def test_a_capital_held_to_the_switch_is_withdraws_plan_kept_there() -> None:
    # The capital alone: on the switch, it is a withdrawal plan from its first day that took
    # nothing, read on the same bar.
    assets = two_assets()
    first = date(2010, 2, 1)
    terms = Terms(replace(FEES, monthly=0.0), TAXES, (0.6, 0.4), capital=300_000.0, cost_share=0.6)
    got = run(terms, [path(assets, [], first)], 12)
    months = 8 * 12
    kept = Plan(300_000.0, (0.6, 0.4), 0.6, Rule.PERCENT, sell=FEES.sell,
                management=FEES.management, gains_tax=TAXES.gains)  # fmt: skip
    held = run_many(kept, stack([sample(assets, first, months, TAXES, CPI)]))
    assert got.runs[0].balance[0, 0] == pytest.approx(held.balance[0, -1], rel=1e-12)
    assert got.net[0, 0] == pytest.approx(held.liquidation[0], rel=1e-12)


# ---------------------------------------------------------------- properties


def paid(got: Retired, months: int) -> IntArray:
    """``(alternatives, realizations)``: the months each kept its rule (all of them: one more)."""
    depleted = np.stack([many.depleted for many in got.runs])
    return np.where(depleted == 0, months + 1, depleted)


def windows(scale: float = 1.0) -> list[Realization]:
    assets = two_assets()
    out: list[Realization] = []
    for shift in range(0, 48, 6):
        first, switch = add_months(FIRST, shift), add_months(SWITCH, shift)
        rows = [replace(d, amount=d.amount * scale) for d in deposits(first, switch)]
        out.append(path(assets, rows, first, switch))
    return out


@settings(max_examples=6, deadline=None)
@given(
    scale=st.floats(0.6, 1.6),
    more=st.floats(0.0, 0.8),
    amount=st.floats(2_500.0, 7_000.0),
    higher=st.floats(0.0, 2_000.0),
)
def test_more_deposits_never_lower_the_chance_and_more_withdrawn_never_raises_it(
    scale: float, more: float, amount: float, higher: float
) -> None:
    terms = Terms(FEES, TAXES, (0.6, 0.4), (STUDY, PROVIDENT), birth=date(1960, 1, 1))
    base, deposited, withdrawn = (
        paid(run(terms, windows(s), 120, plan(a)), 120)
        for s, a in ((scale, amount), (scale + more, amount), (scale, amount + higher))
    )
    assert np.all(deposited >= base)
    assert np.all(withdrawn <= base)


def test_no_lookahead() -> None:
    # Bars after a day change nothing before it: not the switch, not the months before it.
    terms = Terms(FEES, TAXES, (0.6, 0.4), (STUDY, PROVIDENT), capital=50_000.0)
    rows = deposits()
    base = run(terms, [path(two_assets(), rows)], 36)
    cut = day_number(add_months(SWITCH, 12)) + 3
    moved = [replace(a, close=np.where(a.days > cut, a.close * 1.7, a.close)) for a in two_assets()]
    moved = [replace(a, open=a.close, high=a.close, low=a.close) for a in moved]
    after = run(terms, [path(moved, rows)], 36)
    assert after.net == pytest.approx(base.net, rel=1e-15)
    for one, two in zip(base.runs, after.runs, strict=True):
        assert two.net[:, :13] == pytest.approx(one.net[:, :13], rel=1e-15)
        assert two.balance[:, :13] == pytest.approx(one.balance[:, :13], rel=1e-15)
    assert after.runs[0].balance[0, -1] != pytest.approx(base.runs[0].balance[0, -1])


def test_at_switch_reads_month_zero() -> None:
    got = run(Terms(FEES, TAXES, (0.6, 0.4)), [path(two_assets(), deposits())])
    value, net = at_switch(got.parts[0])
    assert value == pytest.approx(got.value[0])
    assert net == pytest.approx(got.net[0])
