"""The constant-rate comparison (``app.planner.constant``) against the engine that runs Compare,
against the closed form of its simplest case, and against its own identities."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from app.planner.constant import (
    HOME_SURTAX_FROM,
    Case,
    Refinance,
    Terms,
    apartment,
    monthly,
    parts,
    powers,
    returns,
    run,
    series,
)
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.home import Betterment, Bracket, HomePlan, RentMode
from app.planner.income_tax import assumed, tax_year, year_tax
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, TaxBase, Taxes
from app.planner.mortgage import Repayment, Track
from app.planner.scenario import Account, PairResult, Side, run_options

START = date(2016, 3, 15)
NO_TAX = Taxes(gains=0.0, dividend=0.0)
FREE = Terms(Fees(), NO_TAX)


def engine(case: Case) -> PairResult:
    """The same case on Compare's engine: an asset with a bar on each month date alone, so its
    calendar is the model's (a fee of a month's end is charged at that month's bar)."""
    months = case.home.months
    lead = max([0, *(-k for k in (*case.beside_deposits, *case.against_deposits))])
    dates = [add_months(case.home.start, k) for k in range(-lead, months + 1)]
    days = np.array([day_number(d) for d in dates], dtype=np.int64)
    k = np.arange(len(days))
    price = (1.0 + case.market) / (1.0 + case.dividend) - 1.0
    close = 100.0 * powers(price, k)
    ones = np.ones(len(days))
    asset = AssetData("MKT", 1.0, days, close, close, close, close, powers(case.dividend, k), ones)
    longest = max([months, *(t.months for t in case.home.tracks)])
    cpi_dates = [add_months(case.home.start, j) for j in range(-lead, longest + 1)]
    cpi = CpiPath(
        np.array([day_number(d) for d in cpi_dates], dtype=np.int64),
        100.0 * powers(case.inflation, np.arange(len(cpi_dates))),
    )

    def own(deposits: dict[int, float]) -> list[Deposit]:
        return [Deposit(add_months(case.home.start, m), a) for m, a in deposits.items()]

    x = Side(
        home=case.home,
        series=series(case),
        account=Account([asset], case.beside.fees, case.beside.taxes),
        deposits=own(dict(case.beside_deposits)),
    )
    y = Side(
        account=Account([asset], case.against.fees, case.against.taxes),
        deposits=own(dict(case.against_deposits)),
    )
    return run_options([x, y], dates[-1], cpi)


def check(case: Case) -> None:
    """The scoreboard: end values, taxes and returns of both options, to rounding."""
    ours, theirs = run(case), engine(case)
    scale = max(float(ours.against_money.sum()), 1.0)
    assert ours.apartment == pytest.approx(theirs.x.wealth, rel=1e-9, abs=1e-9 * scale)
    assert ours.market == pytest.approx(theirs.y.wealth, rel=1e-9, abs=1e-9 * scale)
    for mine, side in ((ours.beside, theirs.x), (ours.against, theirs.y)):
        if side.market is not None:
            assert mine.gain == pytest.approx(side.market.taxable_gain, rel=1e-9, abs=1e-9 * scale)
            assert mine.tax == pytest.approx(side.market.tax, rel=1e-9, abs=1e-9 * scale)
    a, b = returns(case, ours)
    assert a == pytest.approx(theirs.x.xirr, abs=1e-8)
    assert b == pytest.approx(theirs.y.xirr, abs=1e-8)
    assert sum(parts(case, ours).values()) == pytest.approx(ours.difference, abs=1e-9 * scale)


HOME = HomePlan(
    start=START,
    months=120,
    price=2_000_000.0,
    equity=700_000.0,
    tracks=(
        Track(600_000.0, 240, rate=0.045),
        Track(400_000.0, 300, rate=0.03, linked=True),
        Track(300_000.0, 180, rate=0.05, repayment=Repayment.EQUAL_PRINCIPAL),
    ),
    purchase_tax=(Bracket(1_900_000.0, 0.0), Bracket(None, 0.035)),
    lawyer=0.005,
    broker=0.02,
    renovation=40_000.0,
    maintenance=0.006,
    insurance=1_800.0,
    rent_mode=RentMode.LIVE,
    rent=5_500.0,
    selling=0.02,
    early_repayment=0.005,
)
FEES = Fees(deposit=0.004, buy=0.001, sell=0.0015, management=0.007, monthly=12.0)
CASE = Case(
    home=HOME,
    appreciation=0.035,
    inflation=0.025,
    rent_growth=0.025,
    market=0.075,
    dividend=0.015,
    beside=Terms(FEES, Taxes()),
    against=Terms(FEES, Taxes()),
)


@pytest.mark.parametrize("base", [TaxBase.NOMINAL, TaxBase.REAL, TaxBase.LAW])
@pytest.mark.parametrize("market", [0.075, 0.0, -0.04])
def test_it_is_the_engine_on_monthly_bars(base: TaxBase, market: float) -> None:
    taxes = Taxes(base=base)
    check(replace(CASE, market=market, beside=Terms(FEES, taxes), against=Terms(FEES, taxes)))


def test_the_two_accounts_keep_their_own_fees_and_taxes() -> None:
    """A month of surplus goes to the apartment's own account, on its own terms."""
    rich = replace(HOME, rent=14_000.0, rent_mode=RentMode.RENT_OUT, vacancy=0.05, rent_tax=0.1)
    law, shield = Taxes(base=TaxBase.LAW), Taxes(base=TaxBase.REAL, shield=True)
    case = replace(CASE, home=rich, beside=Terms(FEES, law), against=Terms(Fees(sell=0.01), shield))
    assert run(case).beside_money.max() > 0  # there is a surplus
    check(case)
    check(replace(case, market=-0.05))


def test_own_deposits_join_the_same_money() -> None:
    case = replace(
        CASE,
        beside_deposits={-6: 50_000.0, 0: 10_000.0, 7: 20_000.0},
        against_deposits={-3: 30_000.0, 12: 400_000.0, 119: 5_000.0},
    )
    check(case)
    # One on or after the sale is left out, as the comparison leaves it.
    late = replace(case, against_deposits={**case.against_deposits, 120: 1e6, 200: 1e6})
    assert run(late).difference == run(case).difference


def test_a_monthly_fee_above_the_account_takes_it_all_and_no_more() -> None:
    loan = (Track(200_000.0, 240, rate=0.04),)
    small = HomePlan(START, 24, 200_000.0, 0.0, loan)
    terms = Terms(Fees(monthly=5_000.0), Taxes())
    case = Case(small, 0.03, 0.02, 0.02, 0.06, beside=terms, against=terms)
    check(case)
    assert run(case).market == pytest.approx(0.0, abs=0.01)


def test_an_apartment_bought_before_2014_and_taxed_by_the_linear_rule() -> None:
    old = replace(HOME, start=date(2010, 5, 20), betterment=Betterment(), months=180)
    check(replace(CASE, home=old, appreciation=0.06))
    single = Betterment(single_home=True, ceiling=2_500_000.0)
    check(replace(CASE, home=replace(HOME, betterment=single), appreciation=0.06))


rates = st.floats(-0.03, 0.12)


@settings(max_examples=120, deadline=None)
@example(  # the rent leaves the account empty for years: the fee takes all of it, month after month
    months=37, equity=0.375, market=0.0, appreciation=0.0, inflation=0.0, dividend=0.0,
    loan=0.015625, rent=8945.0, management=0.0, monthly_fee=15.0, base=TaxBase.NOMINAL,
    shield=False, linked=False,
)  # fmt: skip
@given(
    months=st.integers(1, 200),
    equity=st.floats(0.0, 1.0),
    market=rates,
    appreciation=rates,
    inflation=st.floats(-0.01, 0.08),
    dividend=st.floats(0.0, 0.05),
    loan=st.floats(0.0, 0.09),
    rent=st.floats(0.0, 20_000.0),
    management=st.floats(0.0, 0.02),
    monthly_fee=st.sampled_from([0.0, 15.0, 400.0]),
    base=st.sampled_from([TaxBase.NOMINAL, TaxBase.REAL, TaxBase.LAW]),
    shield=st.booleans(),
    linked=st.booleans(),
)
def test_every_case_is_the_engine(
    months: int,
    equity: float,
    market: float,
    appreciation: float,
    inflation: float,
    dividend: float,
    loan: float,
    rent: float,
    management: float,
    monthly_fee: float,
    base: TaxBase,
    shield: bool,
    linked: bool,
) -> None:
    owned = HOME.price * equity
    home = replace(
        HOME,
        months=months,
        equity=owned,
        tracks=(Track(HOME.price - owned, 180, rate=loan, linked=linked),),
        rent=rent,
    )
    terms = Terms(
        Fees(0.003, 0.001, 0.002, management, monthly_fee), Taxes(base=base, shield=shield)
    )
    check(Case(home, appreciation, inflation, inflation, market, dividend, terms, terms))


# ---------------------------------------------------------------- the closed form


def kernel(a: float, b: float, t: int) -> float:
    """The sum over k = 1..t of a^k b^(t-k)."""
    return t * a**t if abs(a - b) < 1e-14 else a * (a**t - b**t) / (a - b)


@pytest.mark.parametrize("market", [0.07, 0.02, 0.0])  # 2%: the rent's own growth (a = b)
def test_one_fixed_loan_is_a_sum_of_geometric_series(market: float) -> None:
    """No fees, no taxes, one unlinked Spitzer track: the formula of the docstring, by hand."""
    home = replace(HOME, tracks=(Track(1_300_000.0, 240, rate=0.048),))
    case = Case(home, 0.035, 0.02, 0.02, market, beside=FREE, against=FREE)
    big_m, big_g, big_i, r = monthly(market), monthly(0.035), monthly(0.02), 0.048 / 12
    pay = 1_300_000.0 * r / (1 - (1 + r) ** -240)
    owed = 1_300_000.0 * (1 + r) ** 120 - pay * ((1 + r) ** 120 - 1) / r
    entry = 700_000.0 + 0.035 * 100_000.0 + 0.025 * 2_000_000.0 + 40_000.0
    value = 2_000_000.0 * 1.035**10
    costs = 0.006 * 2_000_000.0 / 12 * kernel(big_g, big_m, 120)
    costs += 150.0 * kernel(big_i, big_m, 120)
    rent = 5_500.0 * kernel(big_i, big_m, 120) / big_i
    grown = entry * big_m**120 + pay * kernel(1.0, big_m, 120) + costs - rent
    gain = value * 0.98 - (2_000_000.0 + entry - 700_000.0) * 1.02**10
    net = value * 0.98 - owed * 1.005 - 0.25 * max(gain, 0.0)
    assert run(case).difference == pytest.approx(net - grown, rel=1e-10)


def test_a_loan_at_the_markets_own_rate_adds_nothing() -> None:
    """With no fees or taxes, borrowing at the rate the market pays is worth zero, so the answer
    does not depend on the equity; and it is a straight line in it at any rate."""

    def at(equity: float, loan: float) -> float:
        tracks = (Track(HOME.price - equity, 240, rate=loan),)
        home = replace(HOME, equity=equity, tracks=tracks, early_repayment=0.0)
        return run(Case(home, 0.03, 0.02, 0.02, 0.06, beside=FREE, against=FREE)).difference

    same = 12 * (monthly(0.06) - 1)
    assert at(500_000.0, same) == pytest.approx(at(1_900_000.0, same), abs=1e-5)
    low, middle, high = at(400_000.0, 0.04), at(1_000_000.0, 0.04), at(1_600_000.0, 0.04)
    assert low > high  # a loan cheaper than the market helps the apartment
    assert middle == pytest.approx((low + high) / 2, rel=1e-9)


# ---------------------------------------------------------------- refinancing and the surtax


def test_refinancing_at_the_same_rate_and_no_cost_changes_nothing() -> None:
    plain = run(CASE).difference
    assert run(replace(CASE, refinance=Refinance(36, 0.0))).difference == pytest.approx(plain)
    # Free, a lower rate helps the apartment and a higher one hurts it.
    assert run(replace(CASE, refinance=Refinance(36, -0.01))).difference > plain
    assert run(replace(CASE, refinance=Refinance(36, 0.01))).difference < plain
    # On or after the sale it never happens.
    assert run(replace(CASE, refinance=Refinance(120, -0.02, 0.05))).difference == plain


def test_refinancing_borrows_the_balance_again_for_the_months_left() -> None:
    home = replace(HOME, tracks=(Track(1_300_000.0, 240, rate=0.05),))
    case = replace(CASE, home=home, refinance=Refinance(48, -0.015, 0.004))
    before, spent = apartment(replace(case, refinance=None))
    after, moved = apartment(case)
    r, owed = 0.035 / 12, float(before.balance[48])
    assert after.payment[48] == pytest.approx(before.payment[48])
    assert after.payment[49] == pytest.approx(owed * r / (1 - (1 + r) ** -192))
    assert moved[48] - spent[48] == pytest.approx(0.004 * owed)


def test_the_surtax_is_the_income_taxs_on_what_the_sale_adds() -> None:
    rich = replace(CASE, against_deposits={0: 5_000_000.0}, income=300_000.0)
    out = run(rich)
    year = tax_year(2026, assumed(2.5))
    whole = year_tax(300_000.0, year, capital=out.against.gain).surtax
    assert out.against_surtax == pytest.approx(whole - year_tax(300_000.0, year).surtax)
    assert out.against_surtax > 0
    # Without the switch there is none, and neither option has one below the threshold.
    assert run(replace(rich, income=None)).against_surtax == 0.0
    assert run(replace(CASE, income=0.0)).beside_surtax == 0.0


def test_the_apartments_gain_joins_the_surtax_only_above_its_price() -> None:
    def surtax(price: float, better: Betterment) -> float:
        home = replace(HOME, price=price, equity=price, tracks=(), betterment=better)
        case = replace(CASE, home=home, appreciation=0.06, income=0.0)
        return run(case).beside_surtax

    # Sold for about 1.79 times its price: just under the threshold, and over it.
    edge = HOME_SURTAX_FROM / 1.06**10
    assert surtax(edge * 0.999, Betterment()) == 0.0
    assert surtax(edge * 1.001, Betterment()) > 0.0
    # An exempt sale does not join it (a single home under its ceiling).
    assert surtax(edge * 1.001, Betterment(single_home=True, ceiling=1e9)) == 0.0


def test_the_parts_name_each_side_and_leave_out_what_is_zero() -> None:
    out = run(CASE)
    found = parts(CASE, out)
    assert set(found) == {
        "sale", "loan", "betterment_tax", "purchase", "payments", "owner_costs", "rent",
        "fees", "dividend_tax", "gains_tax",
    }  # fmt: skip
    # The market's fees and taxes are on the apartment's side of the difference.
    assert min(found["fees"], found["dividend_tax"], found["gains_tax"]) > 0
    free = replace(CASE, beside=FREE, against=FREE)
    assert {"fees", "dividend_tax", "gains_tax"} & set(parts(free, run(free))) == set()
