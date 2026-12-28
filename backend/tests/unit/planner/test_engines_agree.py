"""One account on one path through the planner's three engines: Market taxed at the end, Market
taxed as it goes (``tax_years``) and Withdraw with nothing withdrawn, and the constant-rate model
beside them (CR1, ADR 0277). Where they do the same thing they give the same number; where they
differ, by what and why is stated here."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.planner.constant import Case, Terms, grow
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.home import HomePlan
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, TaxBase, Taxes, TaxTiming, run_market
from app.planner.withdraw import Plan, run, sample

START = date(2016, 3, 15)
CAPITAL = 1_000_000.0


def daily(market: float, dividend: float, months: int) -> tuple[AssetData, CpiPath, float]:
    """A bar on every day at constant rates, and the CPI at 2.5% a year."""
    first, last = day_number(START), day_number(add_months(START, months))
    days = np.arange(first, last + 1, dtype=np.int64)
    years = (days - first) / 365.25
    close = 100.0 * np.power((1.0 + market) / (1.0 + dividend), years)
    ones = np.ones(len(days))
    factor = np.power(1.0 + dividend, years)
    asset = AssetData("MKT", 1.0, days, close, close, close, close, factor, ones)
    return asset, CpiPath(days, 100.0 * np.power(1.025, years)), float(years[-1])


def ends(
    months: int, market: float, dividend: float, fees: Fees, taxes: Taxes
) -> tuple[float, float, float]:
    """What one deposit nets at the end: taxed at the end, as it goes, and in Withdraw."""
    asset, cpi, _ = daily(market, dividend, months)
    end = add_months(START, months)

    def account(timing: TaxTiming) -> float:
        return run_market(
            [asset],
            [Deposit(START, CAPITAL)],
            end,
            fees=fees,
            taxes=replace(taxes, timing=timing),
            cpi=cpi,
        ).net_value

    plan = Plan(
        CAPITAL,
        cost_share=1.0,
        amount=0.0,
        sell=fees.sell,
        management=fees.management,
        monthly_fee=fees.monthly,
        gains_tax=taxes.gains,
    )
    drawn = run(plan, sample([asset], START, months, taxes, cpi)).liquidation
    return account(TaxTiming.END), account(TaxTiming.YEARLY), drawn


@settings(max_examples=60, deadline=None)
@given(
    months=st.integers(1, 360),
    price=st.floats(0.03, 0.10),  # above the CPI: a gain in both bases
    dividend=st.floats(0.0, 0.04),
    base=st.sampled_from([TaxBase.NOMINAL, TaxBase.REAL]),
)
def test_with_no_fees_and_a_gain_all_three_are_one_number(
    months: int, price: float, dividend: float, base: TaxBase
) -> None:
    """Nothing is sold on the way, so there is one tax, on one gain, at the end."""
    market = (1.0 + price) * (1.0 + dividend) - 1.0
    at_end, yearly, drawn = ends(months, market, dividend, Fees(), Taxes(base=base))
    assert yearly == pytest.approx(at_end, rel=1e-9)
    assert drawn == pytest.approx(at_end, rel=1e-9)


def test_a_loss_is_worth_the_dividends_tax_only_when_taxed_as_it_goes() -> None:
    """Taxed as it goes, a loss is set against the same year's dividends (section 92(a)(4)) and
    their tax comes back; at the end, and in Withdraw, it is worth nothing."""
    at_end, yearly, drawn = ends(120, 0.0, 0.03, Fees(), Taxes())
    assert drawn == pytest.approx(at_end, rel=1e-9)
    assert 0 < yearly - at_end < 0.25 * 0.03 * at_end  # at most the last year's dividend tax


@settings(max_examples=40, deadline=None)
@given(
    months=st.integers(1, 360),
    price=st.floats(0.0, 0.10),  # no loss to set against the dividends
    dividend=st.floats(0.0, 0.04),
    management=st.floats(0.0, 0.02),
    monthly=st.floats(0.0, 100.0),
)
def test_with_fees_and_no_tax_only_the_day_of_the_fee_differs(
    months: int, price: float, dividend: float, management: float, monthly: float
) -> None:
    """Market charges at each month's end, Withdraw on the month date after it: as many fees, up to
    a month apart. A share of the account does not depend on the day it is taken; a fixed amount
    is worth its growth over the days between."""
    market = (1.0 + price) * (1.0 + dividend) - 1.0
    fees, taxes = Fees(management=management, monthly=monthly), Taxes(gains=0.0, dividend=0.25)
    at_end, yearly, drawn = ends(months, market, dividend, fees, taxes)
    assert yearly == pytest.approx(at_end, rel=1e-9)
    month = abs((1.0 + market) ** (1.0 / 12.0) - 1.0)
    most = monthly * months * max(1.0 + market, 1.0) ** (months / 12) * month
    assert abs(drawn - at_end) <= most + 1e-9 * CAPITAL
    share, _, drawn = ends(months, market, dividend, replace(fees, monthly=0.0), taxes)
    assert drawn == pytest.approx(share, rel=1e-9)


@pytest.mark.parametrize(("months", "most"), [(120, 0.001), (360, 0.015)])
def test_a_tax_on_the_way_costs_more_than_one_at_the_end(months: int, most: float) -> None:
    """The fees sell a little every month. Taxed as it goes, the gain in those sales pays its tax
    that year instead of at the end, so the account ends lower: by under 0.1% in ten years at a
    0.5% fee, by about 1% in thirty. That, not an error, is the gap between the engines."""
    at_end, yearly, drawn = ends(months, 0.07, 0.0, Fees(management=0.005), Taxes())
    assert 0 < 1 - yearly / at_end < most
    assert 0 < 1 - drawn / at_end < most


@settings(max_examples=40, deadline=None)
@example(months=11, market=0.0, dividend=0.0, management=0.0, base=TaxBase.NOMINAL)
@example(months=16, market=0.0625, dividend=0.03125, management=0.0, base=TaxBase.NOMINAL)
@given(
    months=st.integers(1, 360),
    market=st.floats(-0.05, 0.12),
    dividend=st.floats(0.0, 0.04),
    management=st.floats(0.0, 0.02),
    base=st.sampled_from([TaxBase.NOMINAL, TaxBase.REAL, TaxBase.LAW]),
)
def test_the_constant_model_is_the_account_with_equal_months(
    months: int, market: float, dividend: float, management: float, base: TaxBase
) -> None:
    """The same account at the same constant rates: the model counts twelfths of a year, the engine
    days, up to three days of growth over the whole plan (11 months from 15 March are 337); the
    fee's day inside its month; and a dividend taxed once a month instead of every day."""
    fees, taxes = Fees(0.003, 0.001, 0.001, management), Taxes(base=base)
    asset, cpi, years = daily(market, dividend, months)
    engine = run_market(
        [asset],
        [Deposit(START, CAPITAL)],
        add_months(START, months),
        fees=fees,
        taxes=taxes,
        cpi=cpi,
    )
    home = HomePlan(START, months, 1.0, 1.0, ())
    case = Case(home, 0.0, 0.025, 0.0, market, dividend)
    ours = grow(np.concatenate(([CAPITAL], np.zeros(months - 1))), case, Terms(fees, taxes))
    drift = abs(years - months / 12.0)
    assert drift * 365.25 < 3.0
    rates = np.log1p(abs(market)) + np.log1p(0.025)
    # The gain a fee's sale is taxed on moves with its day: a month's growth of the fees.
    inside = management * months / 12.0 * rates / 12.0
    # A month's units grow by 1 + (1 - t)(e^d - 1), not e^((1 - t) d): t (1 - t) d^2 / 2 more.
    paid = np.log1p(dividend) / 12.0
    compounding = months * taxes.dividend * (1.0 - taxes.dividend) * paid * paid / 2.0
    # What it buys costs the month's last price, not each day's: half a month's growth of the
    # account more in its cost, and the tax on that less.
    grown = np.log1p(market) / 12.0 - (1.0 - taxes.dividend) * paid
    cost = months * taxes.gains * (1.0 - taxes.dividend) * paid * abs(grown) / 2.0
    assert ours.proceeds - ours.tax == pytest.approx(
        engine.net_value, rel=1.5 * (drift * rates + compounding + cost) + inside + 1e-9
    )
