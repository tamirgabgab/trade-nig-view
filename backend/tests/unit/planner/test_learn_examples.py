"""The worked examples of the planner's learn pages (ADR 0025), pinned twice.

Each test writes the page's formula as plain arithmetic (the golden model), checks that the
engine gives the same, and checks that the number the page prints is that number. So neither
the printed number nor the formula above it can drift from the code.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from functools import partial

import numpy as np
import pytest

from app.api.withdraw_risk import DEPENDS, spread_of
from app.config import REPO_ROOT
from app.macro.derived import real_rate
from app.macro.series import MacroSeries
from app.models.bars import FloatArray
from app.planner import fan, tracking
from app.planner.breakeven_map import APPRECIATIONS, MARKET_RETURNS
from app.planner.breakeven_map import cell as map_cell
from app.planner.capital_gains import taxable
from app.planner.constant import Case, Terms
from app.planner.constant import returns as constant_returns
from app.planner.constant import run as constant_run
from app.planner.constant_data import POINTS
from app.planner.deposit_rules import Rates, averaging, dip, glide
from app.planner.deposits import Deposit, Recurring, add_months, day_number, expand
from app.planner.explain import forced_sale, lead, shapley, yearly_correlation
from app.planner.goal import first_reached
from app.planner.home import Betterment, HomePlan, HomeSeries, RentMode, rate_stress, run_home
from app.planner.inflation import CpiPath, assumed_cpi
from app.planner.market import Fees, Taxes, TaxTiming, run_market
from app.planner.mortgage import RateKind, Repayment, Track, amortize
from app.planner.objective import Kind, Objective, score
from app.planner.paths import block_index, estimate, lognormal
from app.planner.prepay import After, FeeWay, breakeven, early_fee, repay
from app.planner.prepay import Lots as Held
from app.planner.prepay_data import Path
from app.planner.refinance import Switch, back, pays_below
from app.planner.risk import (
    certainty_equivalent,
    cvar,
    dietz_returns,
    max_drawdown,
    percentiles,
    sharpe,
    shortfall_probability,
    sortino,
)
from app.planner.scenario import Account, Side, run_pair
from app.planner.scenario_data import Change, build, difference, growing_asset
from app.planner.study import YEAR_DAYS, crossings, effective_samples, win_probability
from app.planner.study import breakeven as study_breakeven
from app.planner.tax_presets import PURCHASE
from app.planner.waterfall import option_steps
from app.planner.withdraw import Home as WHome
from app.planner.withdraw import Lots, Needs, Part, Rule, Sale, run_parts
from app.planner.withdraw import Plan as WPlan
from app.planner.withdraw import run as wrun
from app.planner.withdraw_study import horizon, needed_return, reverse, stack, sustainable
from app.planner.xirr import xirr
from tests.unit.planner.test_deposit_rules import stepped
from tests.unit.planner.test_scenario import FLAT_CPI, NO_TAX, account, grower, home
from tests.unit.planner.test_scenario_data import MACRO, bought_outright, scenario
from tests.unit.planner.test_study import FIRST as STUDY_FIRST
from tests.unit.planner.test_study import grower as study_grower
from tests.unit.planner.test_withdraw import grid as wgrid
from tests.unit.planner.test_withdraw import growing
from tests.unit.planner.test_withdraw_parts import flat, one_lot, rates

START = date(2026, 1, 15)

LEARN = REPO_ROOT / "docs" / "indicators"
#: The pages write negative amounts in prose with a real minus sign.
MINUS = "\u2212"


def shows(slug: str, *texts: str) -> None:
    """The page prints every one of ``texts``."""
    page = (LEARN / f"{slug}.md").read_text(encoding="utf-8")
    for text in texts:
        assert text in page, f"{slug}.md does not print {text!r}"


def pct(value: float, digits: int = 2) -> str:
    return f"{value * 100:.{digits}f} %"


def money(value: float) -> str:
    """Whole shekels as the pages write them in prose: ``3,295``, and a negative one with a
    real minus sign (U+2212)."""
    return f"{value:,.0f}".replace("-", MINUS)


def tex(text: str) -> str:
    """A number inside math: a plain minus, the separators braced, the percent sign escaped."""
    return text.replace(MINUS, "-").replace(",", "{,}").replace(" %", "\\,\\%")


def root(function: Callable[[float], float], low: float, high: float) -> float:
    """Bisection, as the pages describe it: ``function`` changes sign between the bounds."""
    for _ in range(200):
        middle = (low + high) / 2
        if function(low) * function(middle) <= 0:
            high = middle
        else:
            low = middle
    return (low + high) / 2


# ---------------------------------------------------------------- xirr.md


def test_xirr_page() -> None:
    days = [day_number(date(2020 + j, 1, 1)) for j in range(3)]
    flows = [-100_000.0, -50_000.0, 180_000.0]
    tau = [(day - days[0]) / 365.25 for day in days]

    def present_value(rate: float, amounts: list[float]) -> float:
        return sum(c * (1 + rate) ** -t for c, t in zip(amounts, tau, strict=True))

    golden = root(lambda rate: present_value(rate, flows), 0.0, 1.0)
    assert xirr(days, flows) == pytest.approx(golden, abs=1e-10)
    shows("xirr", "366 / 365.25 = 1.0021", "731 / 365.25 = 2.0014")
    assert (tau[1], tau[2]) == pytest.approx((1.0021, 2.0014), abs=5e-5)
    shows(
        "xirr",
        f"= +{tex(money(present_value(0.10, flows)))}$",
        f"${tex(money(present_value(0.12, flows)))}$",
        f"**r = {pct(golden)}**",
        f"= {tex(pct((180_000 / 150_000) ** 0.5 - 1))}$",
    )
    # The real return: the same equation on flows in shekels of the first day.
    cpi = assumed_cpi(days[0], days[-1], mu=0.025, sigma=0.0, phi=0.0, rng=None)
    rise = cpi.at(np.array(days)) / cpi.at(np.array(days))[0]
    real = [c / k for c, k in zip(flows, rise, strict=True)]
    golden_real = root(lambda rate: present_value(rate, real), 0.0, 1.0)
    assert xirr(days, real) == pytest.approx(golden_real, abs=1e-10)
    shows(
        "xirr",
        f"by {rise[1]:.3f} and {rise[2]:.4f}",
        f"{money(real[1])} and +{money(real[2])}",
        f"**real return is {pct(golden_real)}**",
        f"${1 + golden:.4f} / 1.025 = {(1 + golden) / 1.025:.4f}$",
        f"(that would be {pct(golden - 0.025)})",
    )
    # The three kinds of yearly rate.
    shows("xirr", f"₪{100 * (1 + 0.04 / 12) ** 12:.2f}: {pct((1 + 0.04 / 12) ** 12 - 1)} effective")
    # One deposit: the XIRR is the compound growth rate.
    assert xirr([0, 730.5], [-100.0, 121.0]) == pytest.approx(0.10, abs=1e-9)
    # A gain of 2 % in a month.
    shows("xirr", f"an XIRR of about {1.02 ** (365.25 / 30.4375) - 1:.0%}".replace("%", " %"))


# ---------------------------------------------------------------- mortgage-tracks.md


def table(
    loan: float,
    months: int,
    rates: list[float],
    index: list[float] | None = None,
    *,
    equal_principal: bool = False,
) -> list[tuple[float, float, float, float]]:
    """The page's "one month of a track", as a loop: (payment, interest, linkage, balance)."""
    rows: list[tuple[float, float, float, float]] = []
    balance = loan
    for k in range(1, months + 1):
        start = balance * (index[k] / index[k - 1]) if index else balance
        i = rates[k - 1] / 12
        left = months - k + 1
        interest = start * i
        if equal_principal:
            payment = start / left + interest
        else:
            payment = start * i / (1 - (1 + i) ** -left)
        rows.append((payment, interest, start - balance, start + interest - payment))
        balance = rows[-1][3]
    return rows


def shekels(value: float, digits: int = 0) -> str:
    return f"₪{value:,.{digits}f}"


def test_mortgage_tracks_page() -> None:
    n, flat, four = 240, np.ones(241), np.full(241, 0.04)
    # A fixed track, by the loop and by the closed forms of the derivation.
    fixed = amortize(Track(600_000, n, rate=0.04), four, flat)
    golden = table(600_000, n, [0.04] * n)
    assert fixed.payment == pytest.approx([row[0] for row in golden])
    assert fixed.balance[:-1] == pytest.approx([row[3] for row in golden][:-1])
    i = 0.04 / 12
    payment = 600_000 * i / (1 - (1 + i) ** -n)
    after_24 = 600_000 * (1 + i) ** 24 - payment * ((1 + i) ** 24 - 1) / i
    assert (fixed.payment[0], fixed.balance[23]) == pytest.approx((payment, after_24))
    shows(
        "mortgage-tracks",
        f"**{shekels(payment, 2)}**",
        f"{shekels(golden[0][1], 2)}, so principal {shekels(payment - golden[0][1], 2)}",
        f"falls to\n  {shekels(golden[0][3], 2)}",
        f"the balance is {shekels(after_24)}: two years of payments ({shekels(24 * payment)}) "
        f"repaid only {shekels(600_000 - after_24)}",
        f"the interest is {shekels(float(fixed.interest.sum()))}.",
        f"=$ {shekels(after_24)}.",
    )
    # Equal principal.
    equal = amortize(Track(600_000, n, rate=0.04, repayment=Repayment.EQUAL_PRINCIPAL), four, flat)
    golden_equal = table(600_000, n, [0.04] * n, equal_principal=True)
    assert equal.payment == pytest.approx([row[0] for row in golden_equal])
    shows(
        "mortgage-tracks",
        f"=$ {shekels(golden_equal[0][0], 2)} and the last\nis {shekels(golden_equal[-1][0], 2)}",
        f"over the term is {shekels(float(equal.interest.sum()))}",
    )
    # Prime, and the stress test on it.
    prime_track = Track(600_000, n, kind=RateKind.PRIME, rate=-0.005)
    prime = amortize(prime_track, four, flat)
    assert prime.rate[0] == pytest.approx(0.04 + 0.015 - 0.005)
    golden_prime = table(600_000, n, [0.05] * n)
    assert prime.payment[0] == pytest.approx(golden_prime[0][0])
    plan = HomePlan(START, 24, 1_000_000, 400_000, [prime_track], betterment=Betterment(rate=0.0))
    (_, two, _) = rate_stress(plan, HomeSeries(flat, flat, four, flat))
    golden_stress = table(600_000, n, [0.05] + [0.07] * (n - 1))
    assert two.highest_payment == pytest.approx(max(row[0] for row in golden_stress))
    shows(
        "mortgage-tracks",
        f"over 20 years is {shekels(golden_prime[0][0], 2)}.",
        f"on the {shekels(golden_stress[0][3])} still owed",
        f"**{shekels(golden_stress[1][0], 2)}** a month, "
        f"{shekels(golden_stress[1][0] - golden_stress[0][0], 2)} more",
    )
    # A variable track whose anchor is 2 points higher at its first reset.
    anchor = four.copy()
    anchor[60:] = 0.06
    variable = amortize(
        Track(600_000, n, kind=RateKind.VARIABLE, rate=0.04, reset_months=60), anchor, flat
    )
    golden_variable = table(600_000, n, [0.04] * 60 + [0.06] * 180)
    assert variable.payment == pytest.approx([row[0] for row in golden_variable])
    shows(
        "mortgage-tracks",
        f"jumps from {shekels(golden_variable[59][0], 2)} to {shekels(golden_variable[60][0], 2)}",
    )
    # A linked track against the same one without linkage.
    cpi = [1.025 ** (k / 12) for k in range(n + 1)]
    linked = amortize(Track(600_000, n, rate=0.03, linked=True), four, np.array(cpi))
    golden_linked = table(600_000, n, [0.03] * n, cpi)
    plain = table(600_000, n, [0.03] * n)
    assert linked.payment == pytest.approx([row[0] for row in golden_linked])
    assert linked.linkage == pytest.approx([row[2] for row in golden_linked])
    shows(
        "mortgage-tracks",
        f"adds {shekels(golden_linked[0][2], 2)} to the\ndebt",
        f"first payment is {shekels(golden_linked[0][0], 2)}, only a little above the "
        f"{shekels(plain[0][0], 2)}",
        f"the last one is {shekels(golden_linked[-1][0], 2)}",
        f"the debt is\n{shekels(golden_linked[11][3])}, against {shekels(plain[11][3])}",
        f"is {pct((1 + 0.04 / 12) ** 12 - 1)} effective",
    )


# ---------------------------------------------------------------- rent-or-buy.md


def ledger() -> tuple[HomePlan, HomeSeries]:
    """The apartment of the ledger page's worked example, on its assumed series."""
    months, term = 120, 300
    grid = np.arange(term + 1)
    value, cpi = 1.03 ** (grid / 12), 1.025 ** (grid / 12)
    single = PURCHASE[0].brackets
    plan = HomePlan(
        start=START,
        months=months,
        price=2_000_000,
        equity=600_000,
        tracks=[Track(1_400_000, term, rate=0.04)],
        purchase_tax=single,
        lawyer=0.006,
        broker=0.024,
        maintenance=0.005,
        insurance=1_500,
        rent_mode=RentMode.LIVE,
        rent=5_500,
        selling=0.024,
        betterment=Betterment(single_home=True),
    )
    return plan, HomeSeries(value, cpi, np.full(term + 1, 0.04), cpi)


def test_rent_or_buy_page() -> None:
    months, term = 120, 300
    grid = np.arange(term + 1)
    value, cpi = 1.03 ** (grid / 12), 1.025 ** (grid / 12)
    plan, series = ledger()
    result = run_home(plan, series)

    # The page's ledger as a loop.
    single = PURCHASE[0].brackets
    assert plan.purchase_tax == single
    tax = 0.035 * (2_000_000 - 1_978_745)
    costs = tax + (0.006 + 0.024) * 2_000_000
    loan = table(1_400_000, term, [0.04] * term)
    flows = [-(600_000 + costs)]
    for k in range(1, months + 1):
        own = 0.005 * 2_000_000 * value[k] / 12 + 1_500 / 12 * cpi[k]
        rent = 5_500 * cpi[k - 1]
        flows.append(rent - loan[k - 1][0] - own)
    worth = 2_000_000 * value[months]
    gain = worth * (1 - 0.024) - (2_000_000 + costs) * cpi[months]
    net = worth * (1 - 0.024) - loan[months - 1][3]  # the gain is negative: no tax
    out_1 = -flows[1]
    flows[-1] += net
    years = [(day_number(add_months(START, k)) - day_number(START)) / 365.25 for k in range(121)]
    golden = root(lambda r: sum(c * (1 + r) ** -t for c, t in zip(flows, years, strict=True)), 0, 1)

    assert (result.purchase_tax, result.purchase_costs) == pytest.approx((tax, costs))
    assert result.net_worth[-1] == pytest.approx(net)
    assert result.betterment[-1] == 0.0
    assert gain < 0
    assert result.xirr == pytest.approx(golden, abs=1e-10)
    own_1 = 0.005 * 2_000_000 * value[1] / 12 + 1_500 / 12 * cpi[1]
    shows(
        "rent-or-buy",
        f"=$ {shekels(tax)}.",
        f"$C_0 =$ **{shekels(costs)}**",
        f"starts {shekels(600_000 + costs)} out of pocket",
        f"The payment is {shekels(loan[0][0], 2)}",
        f"{tex(money(2_000_000 * value[1]))} / 12 + 1{{,}}500 / 12 \\cdot {cpi[1]:.5f} =$ "
        f"{shekels(own_1, 2)}",
        f"=$ {shekels(out_1, 2)}.",
        f"=$ {shekels(worth)}.",
        f"still owed: {shekels(loan[months - 1][3])}.",
        f"= {tex(money(gain))}$",
        f"=$ **{shekels(net)}**",
        f"**{pct(golden)} a year**, and {pct(result.xirr_real or 0)} above inflation",
    )
    # An additional home that gained in real terms pays the tax.
    growing = 1.05 ** (grid / 12)
    additional = replace(
        plan, purchase_tax=PURCHASE[1].brackets, betterment=Betterment(single_home=False)
    )
    taxed = run_home(additional, HomeSeries(growing, cpi, np.full(term + 1, 0.04), cpi))
    costs_2 = 0.08 * 2_000_000 + 0.03 * 2_000_000
    worth_2 = 2_000_000 * 1.05**10
    gain_2 = worth_2 * (1 - 0.024) - (2_000_000 + costs_2) * cpi[months]
    assert taxed.purchase_tax == pytest.approx(160_000)
    assert taxed.betterment[-1] == pytest.approx(0.25 * gain_2)
    shows(
        "rent-or-buy",
        f"ends at {shekels(worth_2)}. The real gain is {shekels(gain_2)} and the tax is a quarter "
        f"of it: {shekels(0.25 * gain_2)}.",
    )
    # How long the owner is below the money put in.
    back = next(k for k in range(1, months + 1) if result.net_worth[k] >= 600_000 + costs)
    shows("rent-or-buy", f"for the first {back - 1} months")


# ---------------------------------------------------------------- same-money.md


def test_same_money_page() -> None:
    first, second, end = date(2020, 1, 15), date(2021, 1, 15), date(2022, 1, 15)
    a = Side(
        account=Account([grower(0.05)], taxes=NO_TAX),
        deposits=[Deposit(first, 100_000), Deposit(second, 50_000)],
    )
    result = run_pair(a, Side(account=Account([grower(0.08)], taxes=NO_TAX)), end, FLAT_CPI)

    # The page's rule as a loop over the days.
    own_a, own_b = [100_000.0, 50_000.0], [0.0, 0.0]
    shared = [max(x, y, 0.0) for x, y in zip(own_a, own_b, strict=True)]
    top_a = [f - x for f, x in zip(shared, own_a, strict=True)]
    top_b = [f - y for f, y in zip(shared, own_b, strict=True)]
    years = [(day_number(end) - day_number(day)) / 365.25 for day in (first, second)]
    end_a = sum(x * 1.05**t for x, t in zip(own_a, years, strict=True))
    end_b = sum(u * 1.08**t for u, t in zip(top_b, years, strict=True))

    assert result.budget == pytest.approx(shared)
    assert (list(result.x.top_up), list(result.y.top_up)) == (top_a, top_b)
    assert (result.x.wealth, result.y.wealth) == pytest.approx((end_a, end_b))
    assert (result.x.xirr, result.y.xirr) == pytest.approx((0.05, 0.08), abs=1e-9)
    shows(
        "same-money",
        f"1.05^{{{years[0]:.4f}}} + 50{{,}}000 \\cdot 1.05^{{{years[1]:.4f}}} =$ {shekels(end_a)}",
        f"\n{shekels(end_b)}. So $\\Delta = {tex(money(end_a - end_b))}$",
        "exactly 5.00 % and 8.00 %",
    )
    # A month of surplus is invested by the option that has it.
    owner = home(rent_mode=RentMode.RENT_OUT, rent=4_000.0)
    surplus = run_pair(owner, Side(account=account()), add_months(first, 24), FLAT_CPI)
    assert list(surplus.x.own[:2]) == [400_000, -1_500]
    assert list(surplus.budget[:2]) == [max(400_000, 0, 0), max(-1_500, 0, 0)]
    assert list(surplus.x.top_up[:2]) == [0, 1_500]
    assert list(surplus.y.top_up[:2]) == [400_000, 0]
    # Spending on different days does not cancel.
    flat = Account([grower(0.0)], taxes=NO_TAX)
    early = Side(account=flat, deposits=[Deposit(first, 10_000)])
    late = Side(account=flat, deposits=[Deposit(first + timedelta(days=30), 10_000)])
    apart = run_pair(early, late, end, FLAT_CPI)
    assert list(apart.budget) == [10_000, 10_000]
    assert float(apart.budget.sum()) == 20_000
    shows("same-money", "each option puts in ₪20,000")


# ---------------------------------------------------------------- overlapping-windows.md


def test_overlapping_windows_page() -> None:
    span, term = 240, 120
    assert span // 1 + 1 == 241
    golden = (span + term) / term
    assert effective_samples(span, term) == golden
    shows("overlapping-windows", f"= {golden:.1f}", "$N = 241$ windows")
    differences = np.array([5.0, 3.0, -2.0, 0.0, 4.0])
    scores = [1.0 if d > 0 else 0.5 if d == 0 else 0.0 for d in differences]
    assert win_probability(differences, np.zeros(5)) == sum(scores) / len(scores)
    shows("overlapping-windows", f"**{sum(scores) / len(scores):.0%}**".replace("%", " %"))
    # The correlation of two windows j months apart, on simulated independent months.
    rng = np.random.default_rng(1)
    months = rng.standard_normal((20_000, term + 24))
    sums = np.cumsum(months, axis=1)

    def window(j: int) -> FloatArray:
        return sums[:, j + term - 1] - (sums[:, j - 1] if j else 0.0)

    for apart in (1, 24):
        measured = float(np.corrcoef(window(0), window(apart))[0, 1])
        assert measured == pytest.approx((term - apart) / term, abs=0.01)
    shows(
        "overlapping-windows",
        f"correlate at {(term - 1) / term:.3f}, and windows two years apart at "
        f"{(term - 24) / term:.2f}",
        f"that is {(0.7 * 0.3 / golden) ** 0.5:.2f}:",
    )
    # The rate of a window, through the engine: bought at a Bank of Israel rate of 10 %, against
    # 0.25 % at the last one published; the fixed track was typed in at 5 %.
    spec = scenario(value_mode="historical", rates_mode="historical")
    early = build(spec, MACRO, Change(shift=-96, historical=True))[0][0]
    assert early.home is not None
    golden_rate = 0.05 + 0.10 - 0.0025
    assert early.home.tracks[0].rate == pytest.approx(golden_rate)
    shows("overlapping-windows", f"$5 + 10 - 0.25 =$ {pct(golden_rate)}")
    # With an assumed rate there is no history to follow, as the page says.
    assumed = build(scenario(value_mode="historical"), MACRO, Change(shift=-96, historical=True))
    assert assumed[0][0].home is not None
    assert assumed[0][0].home.tracks[0].rate == 0.05


# ---------------------------------------------------------------- simulated-worlds.md


def test_simulated_worlds_page() -> None:
    mu, sigma = 0.07, 0.16
    drift, correction, noise = math.log(1 + mu) / 12, sigma**2 / 24, sigma / math.sqrt(12)
    shows("simulated-worlds", f"= {drift:.6f}$", f"= {correction:.6f}$", f"= {noise:.6f}$")
    for z, sign in ((-1.0, MINUS), (0.0, "+"), (1.0, "+")):
        step = drift - correction + noise * z  # the page's formula, one month
        level = float(lognormal(mu, sigma, np.array([z]))[-1])
        assert level == pytest.approx(math.exp(step))
        shows("simulated-worlds", f"| {sign}{abs(step):.5f} | {sign}{pct(abs(level - 1))} |")
    # Twelve ordinary months are the median year; the mean of many worlds is the stated growth.
    median = float(lognormal(mu, sigma, np.zeros(12))[-1]) - 1
    assert median == pytest.approx((1 + mu) * math.exp(-(sigma**2) / 2) - 1)
    shocks = np.random.default_rng(1).standard_normal((40_000, 12))
    mean = float(lognormal(mu, sigma, shocks)[:, -1].mean()) - 1
    assert mean == pytest.approx(mu, abs=0.003)
    shows(
        "simulated-worlds",
        f"compound to +{pct(median)}, not +7 %",
        f"e^{{-{sigma**2 / 2:.4f}}} - 1 = {tex(pct(median))}$",
        f"it came out at {pct(mean)}",
    )
    # The estimate inverts the model.
    logs = [0.03, -0.02, 0.05, 0.01, -0.04, 0.02]
    x_bar = sum(logs) / len(logs)
    s2 = sum((x - x_bar) ** 2 for x in logs) / (len(logs) - 1)
    golden = (math.exp(12 * (x_bar + s2 / 2)) - 1, math.sqrt(12 * s2))
    assert estimate(np.exp(np.array(logs))) == pytest.approx(golden)
    shows(
        "simulated-worlds",
        f"$\\bar x = {tex(pct(x_bar, 3))}$",
        f"$\\operatorname{{sd}}(x) = {tex(pct(math.sqrt(s2), 3))}$",
        f"= {tex(pct(golden[1]))}$",
        f"e^{{12({x_bar:.6f} + {s2 / 2:.6f})}} - 1 = {tex(pct(golden[0]))}$",
    )
    tied = 0.5 * 1 + math.sqrt(1 - 0.5**2) * -0.4
    shows("simulated-worlds", f"{math.sqrt(0.75):.3f} \\cdot (-0.4) = +{tied:.3f}$")
    # A block is a run of consecutive months of history.
    index = block_index(np.random.default_rng(3), 60, 12)
    assert np.all(np.diff(index.reshape(-1, 12), axis=1) == 1)
    # Model risk (TY11): the spread is the largest P(success) less the smallest of those that ran.
    lasts = [0.90, 0.75, 0.60, None]
    golden_spread = max(v for v in lasts if v is not None) - min(v for v in lasts if v is not None)
    assert spread_of(lasts) == pytest.approx(golden_spread)
    assert golden_spread > DEPENDS
    shows(
        "simulated-worlds",
        f"$90\\,\\% - 60\\,\\% = {golden_spread * 100:.0f}$ points, above {DEPENDS * 100:.0f}",
    )


# ---------------------------------------------------------------- risk-metrics.md

# fmt: off
WORLDS = [
    820, 910, 950, 1010, 1040, 1080, 1120, 1150, 1190, 1230,
    1260, 1300, 1340, 1380, 1430, 1480, 1540, 1620, 1730, 1900,
]
# fmt: on


def test_risk_metrics_page() -> None:
    worlds = np.array(WORLDS, dtype=np.float64)
    count = len(WORLDS)
    shows("risk-metrics", ", ".join(f"{w:,}" for w in WORLDS[:17]))
    p5, _, median, _, _ = percentiles(worlds)
    assert median == (WORLDS[9] + WORLDS[10]) / 2
    at = 0.05 * (count - 1)  # linear between the order statistics
    assert p5 == pytest.approx(WORLDS[0] + at * (WORLDS[1] - WORLDS[0]))
    worst = math.ceil(0.05 * count)
    assert cvar(worlds) == sum(WORLDS[:worst]) / worst
    below = sum(w < 1000 for w in WORLDS) / count
    assert shortfall_probability(worlds, np.full(count, 1000.0)) == below
    harmonic = count / sum(1 / w for w in WORLDS)
    assert certainty_equivalent(worlds) == pytest.approx(harmonic)
    mean = sum(WORLDS) / count
    inside = sum(1000 <= w <= 1500 for w in WORLDS)
    shows(
        "risk-metrics",
        f"=$ {median:,.0f}.",
        f"**5 % percentile:** {p5:,.1f},",
        f"single worst world: {cvar(worlds):.0f}.",
        f"end below 1,000: {below:.0%}".replace("%", " %"),
        f"harmonic mean is {harmonic:,.0f}, against an ordinary mean of {mean:,.0f}",
        f"costs this investor {mean - harmonic:.0f}",
        f"{inside} of {count} worlds, $\\hat p = {tex(pct(inside / count, 0))}$",
    )
    # One world's path.
    path = [100.0, 120.0, 90.0, 110.0, 130.0, 104.0]
    peak, deepest = 0.0, 0.0
    for worth in path:
        peak = max(peak, worth)
        deepest = max(deepest, (peak - worth) / peak)
    assert max_drawdown(np.array(path)) == deepest
    shows("risk-metrics", f"= {tex(pct(deepest, 0))}$", f"is {pct((130 - 104) / 130, 0)}")
    worth, put_in = [500.0, 560.0, 640.0, 610.0, 720.0], 40.0
    yearly = [(worth[t] - worth[t - 1] - put_in) / (worth[t - 1] + put_in / 2) for t in range(1, 5)]
    assert dietz_returns(np.array(worth), np.full(4, put_in)) == pytest.approx(yearly)
    y_bar = sum(yearly) / 4
    spread = math.sqrt(sum((y - y_bar) ** 2 for y in yearly) / 3)
    downside = math.sqrt(sum(min(y, 0) ** 2 for y in yearly) / 4)
    assert sharpe(np.array(yearly)) == pytest.approx(y_bar / spread)
    assert sortino(np.array(yearly)) == pytest.approx(y_bar / downside)
    shows(
        "risk-metrics",
        f"= {tex(pct(yearly[0]))}$",
        "give "
        + ", ".join(pct(y).replace("-", MINUS) for y in yearly[:3])
        + f" and {pct(yearly[3])}",
        f"of {pct(y_bar)} and a standard deviation of {pct(spread)}, "
        f"so Sharpe is {y_bar / spread:.2f}",
        f"= {y_bar / downside:.2f}$",
    )


# ---------------------------------------------------------------- what-counts-as-better.md


def test_what_counts_as_better_page() -> None:
    times = np.array([0.0, 1.0, 2.0, 3.0])
    a, b = np.array([100.0, 140.0, 110.0, 150.0]), np.array([100.0, 115.0, 125.0, 140.0])

    def both(kind: Kind) -> tuple[float, float]:
        chosen = Objective(kind=kind, years=2.0, goal=145.0)
        return float(score(chosen, times, a)), float(score(chosen, times, b))

    assert both(Kind.END_VALUE) == (150, 140)
    assert both(Kind.AVERAGE) == (375 / 3, 360 / 3)
    drawdown = both(Kind.DRAWDOWN)
    assert drawdown == pytest.approx((150 * (1 - 30 / 140), 140))
    assert both(Kind.SLOPE) == ((150 - 140) / 2, (140 - 115) / 2)
    assert both(Kind.GOAL) == (1, 0)
    shows(
        "what-counts-as-better",
        "$120 + 125 + 130 = 375$ over three years, **125**",
        "$107.5 + 120 + 132.5$,\n  **120**",
        f"$150\\,(1 - 30/140) =$ **{drawdown[0]:.2f}**",
        "$(150 - 140)/2 =$ **5**",
        "$(140 - 115)/2 =$ **12.5**",
    )
    months = np.arange(25) / 12
    income = np.array([10_000.0] * 12 + [6_000.0] * 12)
    worth = np.linspace(300_000.0, 100_000.0, 25)

    def withdraw(kind: Kind, gamma: float = 2.0) -> float:
        return float(score(Objective(kind=kind, gamma=gamma), months, worth, income))

    assert withdraw(Kind.WITHDRAWALS) == 192_000
    assert withdraw(Kind.CONSUMPTION, 0.0) == 8_000
    assert withdraw(Kind.CONSUMPTION, 2.0) == pytest.approx(7_500)
    assert withdraw(Kind.WORST_YEAR) == 6_000
    paid = sum(10_000 * 1.02 ** (-k / 12) for k in range(1, 13))
    paid += sum(6_000 * 1.02 ** (-k / 12) for k in range(13, 25))
    left = 0.5 * 100_000 * 1.02**-2
    assert withdraw(Kind.PRESENT_VALUE) == pytest.approx(paid + left)
    shows(
        "what-counts-as-better",
        "**192,000**",
        "is **8,000** a month",
        f"**{money(withdraw(Kind.CONSUMPTION, 1.0))}**",
        "=$ **7,500**",
        "**6,000** a month",
        f"worth **{money(paid)}** today and half of what is left\n  **{money(left)}**, together "
        f"**{money(paid + left)}**",
    )


# ---------------------------------------------------------------- what-the-answer-depends-on.md


def test_what_the_answer_depends_on_page() -> None:
    worth = {
        frozenset[str](): 0.0,
        frozenset({"appreciation"}): 0.03,
        frozenset({"leverage"}): -0.01,
        frozenset({"appreciation", "leverage"}): 0.05,
    }
    # Every order of switching the two on, by hand.
    first = (worth[frozenset({"appreciation"})] - 0.0, 0.05 - worth[frozenset({"appreciation"})])
    second = (worth[frozenset({"leverage"})] - 0.0, 0.05 - worth[frozenset({"leverage"})])
    golden = {"appreciation": (first[0] + second[1]) / 2, "leverage": (first[1] + second[0]) / 2}
    shares = shapley(worth.__getitem__, ["appreciation", "leverage"])
    assert shares == pytest.approx(golden)
    assert sum(shares.values()) == pytest.approx(0.05)
    shows(
        "what-the-answer-depends-on",
        f"**{golden['appreciation'] * 100:.1f} points**",
        f"**{golden['leverage'] * 100:.1f} points**",
    )
    # The forced sale of the ledger page's apartment (no tax: its real gain is negative).
    plan, series = ledger()
    sold = run_home(plan, series)
    value, owed = 2_000_000 * 1.03**10, float(sold.balance[-1])
    normal = value * 0.976 - owed
    forced = value * 0.9 * 0.976 - owed  # the page's formula, with no betterment tax
    assert float(sold.net_worth[-1]) == pytest.approx(normal)
    assert forced_sale(plan, series, sold, 0.10) == pytest.approx(forced)
    shows(
        "what-the-answer-depends-on",
        f"with {shekels(owed)} still owed",
        f"=$ {shekels(forced)}, against {shekels(normal)} in a\nnormal sale: "
        f"{shekels(normal - forced)} less",
        f"took {(normal - forced) / normal:.0%}".replace("%", " %"),
        f"1.1046: an apartment worth {shekels(value)} at the sale is worth "
        f"{shekels(value * 1.01**10)}",
    )
    # The tilt of the sensitivity, through the engine's own move of the value.
    spec = scenario()
    entered = build(spec, MACRO, Change())[0][0].series
    moved = build(spec, MACRO, Change(value_drift=0.01))[0][0].series
    assert entered is not None
    assert moved is not None
    assert moved.value[120] / entered.value[120] == pytest.approx(1.01**10)
    assert pytest.approx(1.1046, abs=5e-5) == 1.01**10
    # Who leads.
    found = lead([12, 24, 36, 48, 60], np.array([1.0, 2, 5, 6, 9]), np.array([2.0, 3, 4, 7, 8]))
    assert (found.leader, found.since, found.x_share) == ("x", 60, 0.4)
    # Fisher's interval: the engine's, on twenty simulated years, is the page's formula.
    rng = np.random.default_rng(7)
    shared = rng.normal(0.0, 0.01, 240)
    a, b = np.exp(shared + rng.normal(0.0, 0.02, 240)), np.exp(shared + rng.normal(0.0, 0.02, 240))
    found_rho = yearly_correlation(a, b)
    assert found_rho is not None
    assert found_rho.years == 20

    def fisher(rho: float, years: int) -> tuple[float, float]:
        z, half = math.atanh(rho), 1.96 / math.sqrt(years - 3)
        return math.tanh(z - half), math.tanh(z + half)

    assert (found_rho.low, found_rho.high) == pytest.approx(fisher(found_rho.value, 20), abs=1e-4)
    z, half = math.atanh(0.30), 1.96 / math.sqrt(20 - 3)
    low, high = fisher(0.30, 20)
    shows(
        "what-the-answer-depends-on",
        f"= {z:.4f}$",
        f"= {half:.4f}$",
        f"$\\tanh({z - half:.4f})$ to $\\tanh({z + half:.4f})$",
        f"**{low:.2f} to {high:.2f}**".replace("-", MINUS),
    )


# ---------------------------------------------------------------- Phase J (ADR 0030)


def test_withdrawals_example() -> None:
    """A million that does not grow, half of it cost, 10,000 a month net: each month sells
    10,000 / (1 - 25 % x 50 %), and the money is short from month 88."""
    gross = 10_000 / (1 - 0.25 * 0.5)
    paid = math.floor(1_000_000 / gross)
    rest = 1_000_000 - paid * gross
    plan = WPlan(1_000_000, cost_share=0.5, amount=10_000, indexed=False)
    result = wrun(plan, growing(120, 0.0))
    assert result.sold[1] == pytest.approx(gross)
    assert result.tax[1] == pytest.approx(gross - 10_000)
    assert paid == 87
    assert result.depleted == paid + 1
    assert result.net[paid + 1] == pytest.approx(rest * (1 - 0.25 * 0.5))
    assert result.net.sum() == pytest.approx(875_000)
    assert result.tax.sum() == pytest.approx(125_000)
    start = date(2030, 1, 15)
    shows(
        "withdrawals",
        money(gross),
        money(gross - 10_000),
        money(rest),
        money(rest * (1 - 0.25 * 0.5)),
        "875,000",
        "125,000",
        str(add_months(start, paid + 1)),
    )
    # The apartment: all of it cost, the money ends in month 101; an apartment worth 2,000,000
    # sold then pays the last twenty months, and 1,800,000 is left.
    alone = wrun(WPlan(1_000_000, cost_share=1.0, amount=10_000, indexed=False), growing(120, 0.0))
    assert alone.depleted == 101
    apartment = WHome(np.zeros(121), np.full(121, 2_000_000.0), Sale.WHEN_EMPTY)
    both = wrun(
        WPlan(1_000_000, cost_share=1.0, amount=10_000, indexed=False), growing(120, 0.0), apartment
    )
    assert (both.home_sold, both.depleted) == (101, None)
    assert both.balance[-1] == pytest.approx(1_800_000)
    shows("withdrawals", str(add_months(start, 101)), "1,800,000")


def test_cost_basis_example() -> None:
    """A flat asset at 1: a thousand units that cost 400, a thousand that cost 1,000, and 425 to
    take net. First in, first out, and the same capital as one lot at its overall cost share."""
    held = Lots(np.array([[1_000.0], [1_000.0]]), np.array([[400.0], [1_000.0]]))
    fifo = wrun(WPlan(0.0, amount=425, indexed=False), growing(1, 0.0), lots=held)
    assert (fifo.sold[1], fifo.tax[1], fifo.net[1]) == pytest.approx((500, 75, 425))
    shares = {"floor": 0.0, "pooled": 0.7, "ceiling": 1.0}
    sold = {name: 425 / (1 - 0.25 * (1 - eta)) for name, eta in shares.items()}
    for name, eta in shares.items():
        pooled = wrun(WPlan(2_000, cost_share=eta, amount=425, indexed=False), growing(1, 0.0))
        assert pooled.sold[1] == pytest.approx(sold[name])
        assert pooled.tax[1] == pytest.approx(sold[name] - 425)
    shows(
        "cost-basis",
        "70 %",
        money(sold["pooled"]),
        money(sold["pooled"] - 425),
        money(sold["floor"]),
        money(sold["floor"] - 425),
    )


def test_the_laws_caps_table() -> None:
    page = (LEARN / "cost-basis.md").read_text(encoding="utf-8")
    rows = [(130, 100, 120), (110, 100, 120), (130, 100, 90), (95, 100, 90)]
    for price, paid, linked in rows:
        by_law = float(taxable(*(np.array([float(x)]) for x in (price, paid, linked)))[0])
        assert by_law == price - np.median([price, paid, linked])
        without = f"{price - linked}".replace("-", MINUS)
        assert f"| {price} | {paid} | {linked} | **{by_law:.0f}** | {without} |" in page


def test_the_return_a_plan_needs() -> None:
    months = np.arange(1, 241) / 12

    def annuity(rate: float) -> float:
        return float((5_000 * (1 + rate) ** -months).sum()) - 1_000_000

    plain, taxed = (
        crossings(needed_return(
            WPlan(1_000_000, cost_share=0.5, amount=5_000, indexed=False, gains_tax=tax),
            growing(240, 0.0), None, None,
        ))[0]
        for tax in (0.0, 0.25)
    )  # fmt: skip
    assert plain == pytest.approx(root(annuity, 0.0, 0.1), abs=2e-5)
    shows("sustainable-withdrawals", f"**{pct(plain)}** a\nyear", f"**{pct(taxed)}** when half")


def test_sustainable_withdrawals_example() -> None:
    """Two worlds of ten years from 1,200,000, all of it cost: one never moves, one halves in its
    first month. 5,000 a month lasts in both, 10,000 in one."""
    plan = WPlan(1_200_000, cost_share=1.0, amount=1.0, indexed=False)
    worlds = stack([growing(120, 0.0), wgrid([1.0, *([0.5] * 120)])])
    assert sustainable(plan, worlds, None, 1.0) == pytest.approx(5_000, abs=1)
    assert sustainable(plan, worlds, None, 0.5) == pytest.approx(10_000, abs=1)
    shows("sustainable-withdrawals", "5,000", "10,000", "1,200,000")
    # The order of the months: +50 % then -50 %, taxes aside.
    path = wgrid([1.0, 1.5, 0.75])
    fixed = WPlan(100_000, cost_share=1.0, amount=10_000, indexed=False, gains_tax=0.0)
    as_was, back = wrun(fixed, path), wrun(fixed, reverse(path))
    assert (as_was.balance[-1], back.balance[-1]) == pytest.approx((60_000, 50_000))
    percent = WPlan(100_000, cost_share=1.0, rule=Rule.PERCENT, percent=1.2, gains_tax=0.0)
    end = 100_000 * 1.5 * 0.9 * 0.5 * 0.9
    assert wrun(percent, path).balance[-1] == pytest.approx(end)
    assert wrun(percent, reverse(path)).balance[-1] == pytest.approx(end)
    shows("sustainable-withdrawals", "60,000", "50,000", money(end))


def test_sustainable_withdrawals_moving_rules_example() -> None:
    """Guardrails, VPW and a floor on 1,200,000 (1,000,000) all of it cost, no tax; the horizon
    of three starts, one ending in month 80."""
    plain = WPlan(1_200_000, cost_share=1.0, gains_tax=0.0, indexed=False)
    guard = replace(plain, rule=Rule.GUARDRAILS, protect=0.0)
    assert wrun(guard, wgrid([1.0] * 13)).net[1] == pytest.approx(5_000)
    assert wrun(guard, wgrid([1.0] * 13 + [0.5])).net[13] == pytest.approx(4_500)
    vpw = replace(plain, capital=1_000_000, rule=Rule.VPW, real_return=0.0, bequest=400_000)
    ran = wrun(vpw, wgrid([1.0] * 25))
    assert (ran.net[1], ran.balance[-1]) == pytest.approx((25_000, 400_000))
    floor = replace(plain, capital=1_000_000, rule=Rule.DYNAMIC, percent=0.12)
    held = wrun(floor, wgrid([1.0, 1.0, 0.5])).net[2]
    assert held == pytest.approx(10_000 * 0.95 ** (1 / 12))
    assert horizon(np.array([80, 0, 0]), 120, 0.95) == 79
    shows(
        "sustainable-withdrawals",
        "**5,000**",
        "**4,500**",
        "**25,000**",
        "**400,000**",
        f"**{money(held)}**",
        "4,950",
        "**79**",
        "10.5 %",
    )


def test_sustainable_withdrawals_evidence() -> None:
    """Windows count their span and term; a bootstrap the history it is cut from."""
    windows = effective_samples(178, 120)
    bootstrap = 298 / 120
    assert f"{windows:.1f}" == f"{bootstrap:.1f}" == "2.5"
    shows(
        "sustainable-withdrawals",
        "**2.5**",
        "178 months",
        "298 months",
        "\\frac{\\text{history}}{T}",
    )


def test_retirement_example() -> None:
    """A fund of 20,000 that cost 11,000 gives 1,000 net in a flat month: 25 % on its share of
    gain before 60, nothing from 60, and 47 % on all of it before a study fund's lock."""
    rows = {"before 60": (0.25, 0.0), "from 60": (0.0, 0.0), "locked": (0.0, 0.47)}
    shown: list[str] = []
    for gains, whole in rows.values():
        fund = Part(flat(1), one_lot(20_000, 11_000), rates(1, gains), rates(1, whole), fund=True)
        ran = run_parts(WPlan(0.0, amount=1_000, indexed=False), [fund])
        sold = 1_000 / (1 - gains * (1 - 11_000 / 20_000) - whole)
        assert (ran.sold[0, 1], ran.tax[0, 1], ran.net[0, 1]) == pytest.approx(
            (sold, sold - 1_000, 1_000)
        )
        assert ran.balance[0, 1] == pytest.approx(20_000 - sold)
        shown.append(f"| {money(sold)} | {money(sold - 1_000)} | {money(20_000 - sold)} |")
    shows("retirement", *shown, "0.55", "1 - 0.25 \\times 0.45", "1 - 0.47")


def test_withdrawals_needs_example() -> None:
    """A pension that pays a fixed amount sells nothing; a need takes all that is left."""
    months = 12
    pension = np.r_[0.0, np.full(months, 5_000.0)]
    zeros = np.zeros(months + 1)
    plan = WPlan(1_200_000, cost_share=1.0, gains_tax=0.0, amount=5_000, indexed=False)
    paid = wrun(replace(plan, needs=Needs(zeros, zeros, pension)), wgrid([1.0] * (months + 1)))
    assert not paid.sold.any()
    assert paid.balance[-1] == pytest.approx(1_200_000)
    spend = np.array([0.0, 0.0, 1e6, 0.0])
    need = replace(plan, capital=1_002_000, amount=1_000, needs=Needs(spend, zeros[:4], zeros[:4]))
    ran = wrun(need, wgrid([1.0] * 4))
    assert ran.net[1:3] == pytest.approx([1_000, 1_000])
    assert ran.depleted == 3
    shows("withdrawals", "**5,000**", "1,200,000", "**1,000,000**", "1,002,000", "month 3")


# ---------------------------------------------------------------- real-rate.md


def test_real_rate_example() -> None:
    """At 4.50 %, December's 3.00 % inflation is read until January's 3.28 % is known on the
    16th of February: 1.46, then 1.18 (the Fisher ratio)."""
    day = day_number
    rate = MacroSeries.from_pairs({day(date(2022, 12, 1)): 4.5, day(date(2024, 3, 1)): 4.5})
    cpi = MacroSeries.from_pairs(
        {
            day(date(2022, 12, 1)): 100.0,
            day(date(2023, 1, 1)): 100.5,
            day(date(2023, 12, 1)): 103.0,
            day(date(2024, 1, 1)): 103.8,
        }
    )
    real = real_rate(rate, cpi)
    january = 100 * (103.8 / 100.5 - 1)
    assert list(real.days) == [day(date(2024, 1, 16)), day(date(2024, 2, 16))]
    december_real = 100 * (1.045 / 1.03 - 1)
    january_real = 100 * (1.045 / (1 + january / 100) - 1)
    assert list(real.values) == pytest.approx([december_real, january_real], rel=1e-12)
    shows(
        "real-rate",
        f"| {january:.2f} % | {january_real:.2f} |",
        f"3.00 % | {december_real:.2f} |",
        f"1.045 / 1.03 - 1) = {december_real:.2f}",
    )
    shows("real-rate", "2024-01-16 to 2024-02-15", "from 2024-02-16", f"{january:.2f}$ %")


def test_deposit_rules_example() -> None:
    """Value averaging on a price that doubles, beside equal deposits and selling above the
    path; buy the dip on a 15 % fall and its cash's interest; a glide path's weights."""
    doubling = stepped([(date(2021, 1, 1), 10.0), (date(2022, 2, 15), 20.0)])
    end = date(2022, 12, 30)
    typed = expand([], [Recurring(date(2022, 1, 3), 1_000.0, count=4)])
    rule = averaging(typed, [True] * 4, 0.0, None, 0.0, sell=False)
    ran = run_market([doubling], typed, end, cpi=FLAT_CPI, averaging=rule)
    assert [row.amount for row in ran.deposits] == pytest.approx([1_000.0, 1_000.0, 0, 0])
    equal = expand([], [Recurring(date(2022, 1, 3), 500.0, count=4)])
    plain = run_market([doubling], equal, end, cpi=FLAT_CPI)
    selling = replace(rule, least=np.full(4, -np.inf))
    yearly = Taxes(gains=0.0, dividend=0.0, timing=TaxTiming.YEARLY)
    sold = run_market([doubling], typed, end, taxes=yearly, cpi=FLAT_CPI, averaging=selling)
    assert (ran.deposited, ran.value, plain.value) == pytest.approx((2_000, 4_000, 3_000))
    assert [row.amount for row in sold.deposits] == pytest.approx([1_000, 1_000, 0, 1_000])
    assert sold.sales[0][1] == pytest.approx(1_000)
    assert sold.value == pytest.approx(4_000)

    falling = stepped(
        [(date(2021, 1, 1), 10.0), (date(2021, 3, 15), 8.5), (date(2021, 4, 15), 10.0)]
    )
    saving = expand([], [Recurring(date(2021, 2, 1), 1_000.0, count=6)])
    none = Rates(np.array([0], dtype=np.int64), np.array([0.0]))
    got = dip([falling], saving, [], end, rates=none, spread=0.0, tax=0.15, fall=0.1, share=1.0)
    assert got.falls[3 - 1] == pytest.approx(0.15)
    assert got.deposits == [Deposit(date(2021, 4, 1), 3_000.0)]
    assert got.cash == pytest.approx(3_000.0)
    interest = 1_000 * (1.035 ** (33 / 365.25) - 1)

    path = glide([0.0, 3.0], date(2020, 1, 1), date(2024, 1, 1), steps=False)
    first = np.array([1.0, 0.0])
    halfway = path.at(first, np.array([day_number(date(2022, 1, 1))]))[0, 1]
    assert halfway == pytest.approx(731 / 1461)
    stepped_path = replace(path, steps=True)
    days = np.array([day_number(date(2021, 1, 2)), day_number(date(2023, 6, 1))])
    assert stepped_path.at(first, days)[:, 1] == pytest.approx([0.25, 0.75])
    shows(
        "deposit-rules",
        "**2,000**",
        "**4,000**",
        "**3,000**",
        "**1,000**",
        "**15 %**",
        f"= {interest:.2f}$",
        f"{0.15 * interest:.2f}, is tax",
        f"**{halfway * 100:.2f} %**",
        "$731/1461$",
    )


# ------------------------------------------- net-worth-fan.md and outcome-scatter.md (TY8)


def test_net_worth_fan_and_outcome_scatter_pages() -> None:
    a = [1.0e6, 1.2e6, 1.4e6, 1.6e6, 2.0e6]
    b = [0.9e6, 1.3e6, 1.4e6, 1.5e6, 2.4e6]
    c = [1.1e6, 1.1e6, 1.5e6, 1.5e6, 2.4e6]
    worth = np.array([[[x], [y], [z]] for x, y, z in zip(a, b, c, strict=True)])
    found = fan.fan(worth, worth, (0, 1))
    # The page's rule: linear between the two nearest of the sorted values.
    position = 0.1 * (len(a) - 1)
    low = a[0] + (position - math.floor(position)) * (a[1] - a[0])
    assert found.bands[0, 0, 0] == pytest.approx(low)
    assert list(found.bands[:, 0, 0]) == pytest.approx([1.08e6, 1.2e6, 1.4e6, 1.6e6, 1.84e6])
    assert (found.bands[1, 1, 0], found.bands[3, 1, 0]) == pytest.approx((1.3e6, 1.5e6))
    # Two wins, one tie, two losses; the scatter's points below, on and above the diagonal.
    below = sum(x > y for x, y in zip(a, b, strict=True))
    on = sum(x == y for x, y in zip(a, b, strict=True))
    assert (below, on) == (2, 1)
    assert found.lead[0] == pytest.approx((below + on / 2) / len(a)) == pytest.approx(0.5)
    assert list(found.best[:, 0]) == pytest.approx([0.2, 0.3, 0.5])
    shows(
        "net-worth-fan",
        "$0.1 \\times 4 = 0.4$): **₪1,080,000**",
        "the median is **₪1,400,000** and the 90th percentile **₪1,840,000**",
        "**₪1,300,000** to **₪1,500,000**",
        f"$P(A > B) = (2 + 0.5)/5 =$ **{pct(found.lead[0])}**",
        f"**{pct(found.best[0, 0])}** for A, **{pct(found.best[1, 0])}** for B and "
        f"**{pct(found.best[2, 0])}** for C",
    )
    shows("outcome-scatter", f"$P(A > B) = (2 + 0.5)/5 =$ **{pct(found.lead[0])}**")
    # A mix restored every month grows a little less than its weights' average rate.
    first, end = day_number(date(2001, 3, 7)), day_number(date(2011, 8, 20))
    mix = [growing_asset(0.07, first, end), replace(growing_asset(0.03, first, end), weight=3.0)]
    restored = fan.mix_return(mix, first, end)
    assert restored is not None
    assert restored < 0.25 * 0.07 + 0.75 * 0.03
    shows("outcome-scatter", "7 March 2001 to 20 August\n2011", f"**{pct(restored)}** a year")


# ---------------------------------------------------------------- waterfall.md (TY9)


def test_waterfall_page() -> None:
    fees = Fees(deposit=0.001, buy=0.002, sell=0.003)
    rising = np.arange(0, 40_000, 30, dtype=np.int64)
    cpi = CpiPath(rising, 100 * 1.02 ** (rising / YEAR_DAYS))
    account = replace(study_grower(0.05), fees=fees, taxes=Taxes(gains=0.25, dividend=0.0))
    end = add_months(STUDY_FIRST, 120)
    x = Side(account=account, deposits=[Deposit(STUDY_FIRST, 100_000.0)])
    result = run_pair(x, Side(account=account), end, cpi)
    steps = option_steps(result, x, result.x)
    # The page's sums: nominal to the end value, real to the real end value.
    assert sum(n for n, _ in steps.values()) == pytest.approx(result.x.wealth, rel=1e-12)
    assert sum(r for _, r in steps.values()) == pytest.approx(result.x.wealth_real, rel=1e-12)
    at_end = float(cpi.at(day_number(STUDY_FIRST)) / cpi.at(day_number(end)))
    assert steps["inflation"][1] == pytest.approx(100_000 * (at_end - 1), rel=1e-12)
    for key in ("deposit_fees", "commissions", "gains_tax", "growth"):
        assert steps[key][1] == pytest.approx(steps[key][0] * at_end, rel=1e-12)
    assert {key for key, (n, r) in steps.items() if n == r == 0} == {
        "top_up",
        "account_fees",
        "dividend_tax",
    }

    def cell(value: float) -> str:
        return (MINUS + "₪" if value < 0 else "₪") + money(abs(value))

    rows = [
        ("Own money", "own"),
        ("Deposit fees", "deposit_fees"),
        ("Commissions", "commissions"),
        ("Gains tax", "gains_tax"),
        ("Growth with dividends", "growth"),
    ]
    shows(
        "waterfall",
        "10 January 2000",
        *(f"| {name} | {cell(steps[k][0])} | {cell(steps[k][1])} |" for name, k in rows),
        f"| Inflation | | {cell(steps['inflation'][1])} |",
        f"| **End value** | **{cell(result.x.wealth)}** | **{cell(result.x.wealth_real)}** |",
        f"{tex(money(result.x.wealth))}$",
    )
    nominal = [round(steps[k][0]) for _, k in rows]
    assert sum(nominal) == round(result.x.wealth)  # the prose's sum adds up as rounded


# ---------------------------------------------------------------- breakeven-map.md (TY9)


def test_breakeven_map_page() -> None:
    outright = bought_outright()
    home_spec = outright.x.home
    assert home_spec is not None
    plan = replace(home_spec.plan, selling=0.02)
    spec = replace(outright, x=replace(outright.x, home=replace(home_spec, plan=plan)))
    days = day_number(add_months(plan.start, 120)) - day_number(plan.start)
    assert days == 3_653
    # The page's closed forms: the apartment by months, the market by calendar days.
    closed = 1_000_000 * (1.04**10 * 0.98 - 1.05 ** (days / YEAR_DAYS))
    found = map_cell(spec, MACRO, Change(appreciation=0.04, market_return=0.05), None)
    assert found is not None
    assert found.nominal == pytest.approx(closed, abs=1.0)
    star = (1.05 ** (days / YEAR_DAYS) / 0.98) ** 0.1 - 1

    def gap(g: float) -> float:
        return difference(spec, MACRO, Change(appreciation=g, market_return=0.05), None)

    searched = study_breakeven(gap, -0.2, 0.5, tolerance=1e-7)
    assert searched == pytest.approx(star, abs=1e-5)
    assert len(APPRECIATIONS) * len(MARKET_RETURNS) == 221
    shows(
        "breakeven-map",
        "221 cells",
        f"**{MINUS}₪{money(-closed)}**: B ahead",
        f"/ 0.98)^{{1/10}} - 1 =$ **{pct(star)}**",
        f"{(star - 0.05) * 100:.2f} points a year faster",
        "3,653 calendar days",
    )


# ---------------------------------------------------------------- constant-rates.md (CR2)


def test_constant_rates_page() -> None:
    price, down, months = 1_000_000.0, 400_000.0, 120

    def case(market: float, equity: float = down) -> Case:
        track = Track(price - equity, 240, rate=0.05)
        tracks = [track] if equity < price else []
        exempt = Betterment(rate=0.0)
        plan = HomePlan(date(2020, 1, 15), months, price, equity, tracks, betterment=exempt)
        untaxed = Terms(Fees(), NO_TAX)
        return Case(plan, 0.04, 0.0, 0.0, market, beside=untaxed, against=untaxed)

    def gap(market: float, equity: float = down) -> float:
        return constant_run(case(market, equity)).difference

    # The page's closed form, by hand.
    r = 0.05 / 12
    payment = 600_000 * r / (1 - (1 + r) ** -240)
    owed = 600_000 * (1 + r) ** months - payment * ((1 + r) ** months - 1) / r
    stream = payment * sum(1.06 ** ((months - k) / 12) for k in range(1, months + 1))
    closed = price * 1.04**10 - owed - down * 1.06**10 - stream
    assert gap(0.06) == pytest.approx(closed, abs=1e-6)
    star = root(gap, 0.0, 0.2)
    own = constant_returns(case(star), constant_run(case(star)))[0]
    assert own == pytest.approx(star, abs=1e-4)  # days against equal months
    cash = gap(0.06, price)
    same = (1 + r) ** 12 - 1
    assert gap(same) == pytest.approx(gap(same, price), abs=1e-6)
    shows(
        "constant-rates",
        f"The payment is ₪{money(payment)} a month and ₪{money(owed)} is still",
        f"₪{money(price * 1.04**10)}",
        f"₪{money(down * 1.06**10)}",
        f"₪{money(stream)}",
        f"which is **{MINUS}₪{money(-closed)}**: the market ahead",
        f"**{pct(star)}**",
        f"**{MINUS}₪{money(-cash)}**",
        f"the loan helped by ₪{money(closed - cash)}",
        f"At a market return of {pct(same)}",
        f"{MINUS}₪{money(-gap(same))}",
        f"computed at {POINTS} points",
    )


# ---------------------------------------------------------------- reaching-a-goal.md (CR3)


def level(debt: float, monthly: float, n: int) -> float:
    return debt * monthly / (1 - (1 + monthly) ** -n)


def worth(payments: list[float], monthly: float) -> float:
    return sum(p / (1 + monthly) ** k for k, p in enumerate(payments, 1))


def ahead(
    monthly: float, put_in: float, saved: list[float], tax: float = 0.0, prices: float = 0.0
) -> float:
    """The page's D(g), an account of one deposit against one of a deposit a month, by a loop.
    ``prices`` is their rise in a month."""
    n = len(saved)

    def kept(deposit: float, months: int) -> tuple[float, float]:
        end = deposit * (1 + monthly) ** months
        return end, max(end - deposit * (1 + prices) ** months, 0.0)

    one = kept(put_in, n)
    many = [kept(s, n - k) for k, s in enumerate(saved, 1)]
    return one[0] - tax * one[1] - sum(end for end, _ in many) + tax * sum(g for _, g in many)


def published(monthly: float) -> float:
    return (1 + monthly) ** 12 - 1


def loan_left(debt: float, rate: float, months: int, paid: int) -> tuple[Track, Path]:
    """A fixed track that owes ``debt`` after ``paid`` of its ``months`` payments, and a path of
    level prices."""
    path = Path(np.zeros(months + 1), np.ones(months + 1))
    unit = amortize(Track(1.0, months, rate=rate), *path)
    return Track(debt / float(unit.balance[paid - 1]), months, rate=rate), path


#: The pages' example: five years into a loan at 1% a month, three payments and 300,000 are left.
THREE, THREE_PATH = loan_left(300_000, 0.12, 63, 60)
THREE_TABLE = amortize(THREE, *THREE_PATH)


def small_fee(part: float, average: float, let_off: float, months: int = 60) -> float:
    """The fee by the page's formula, and the engine's the same."""
    left = level(300_000, 0.01, 3) * part / 300_000
    lost = worth([left] * 3, average) - part
    track, path = loan_left(300_000, 0.12, months + 3, months)
    amount = min(part, float(amortize(track, *path).balance[months - 1]))
    fee = early_fee(track, *path, months, amount, After.LOWER, average=published(average))
    assert fee.by().total == pytest.approx(60 + lost * (1 - let_off))
    return fee.by().total


def test_repay_or_invest_page() -> None:
    payment = level(300_000, 0.01, 3)
    assert THREE_TABLE.payment[60:] == pytest.approx([payment] * 3)
    less = repay(THREE, THREE_TABLE, 60, 100_000, After.LOWER, THREE_PATH.cpi)
    saved = [payment / 3] * 3
    assert less.saved == pytest.approx(saved)
    assert worth(saved, 0.01) == pytest.approx(100_000)
    rows: list[str] = []
    for g in (0.005, 0.01, 0.015):
        invested = 100_000 * (1 + g) ** 3
        kept = sum(s * (1 + g) ** (3 - k) for k, s in enumerate(saved, 1))
        gap = round(invested - kept, 2)
        sign = {1: "+", -1: MINUS}.get(int(np.sign(gap)), "")
        rows.append(
            f"| {pct(g, 1)} | {shekels(invested, 2)} | {shekels(kept, 2)} | "
            f"{sign}{shekels(abs(gap), 2)} |"
        )
    fee = small_fee(100_000, 0.005, 0.3)
    lost = worth(saved, 0.005) - 100_000

    def bar(put_in: float, tax: float) -> float:
        """The month's return by the loop, and the engine's the same."""
        month = root(lambda g: ahead(g, put_in, saved, tax), 0.0, 0.1)
        year = breakeven([Held.new(put_in)], [], less.saved, np.ones(4), tax)
        assert float(year) == pytest.approx(published(month), abs=1e-9)
        return month

    with_fee, taxed, both = bar(100_000 + fee, 0), bar(100_000, 0.25), bar(100_000 + fee, 0.25)
    assert bar(100_000, 0) == pytest.approx(0.01)
    shows(
        "repay-or-invest",
        f"{shekels(payment, 2)}. Repay ₪100,000",
        f"each falls to {shekels(payment * 2 / 3, 2)}, so {shekels(saved[0], 2)} are saved",
        f"\\times {(1 - 1.01**-3) / 0.01:.6f} =$ ₪100,000.",
        *rows,
        f"1 % a month, {pct(published(0.01))} a year.",
        f"(published as {pct(published(0.005))} a year)",
        f"\\times {(1 - 1.005**-3) / 0.005:.6f} =$\n{shekels(100_000 + lost, 2)}.",
        f"$F =$ {shekels(lost, 2)}. Five years have passed, so 30 % of it "
        f"({shekels(0.3 * lost, 2)})",
        f"$c = 60 + {lost:.2f} - {0.3 * lost:.2f} =$ **{shekels(fee, 2)}**",
        f"**{pct(with_fee, 3)}** a month: {pct(published(with_fee))} a year. Repaying costs "
        f"{shekels(100_000 + fee, 2)}",
        f"**{pct(taxed, 3)}** a month: {pct(published(taxed))} a year.",
        f"**{pct(both, 3)}** a month, {pct(published(both))} a year",
    )
    # The answers.
    at_08 = worth(saved, 0.008) - 100_000
    invested = (100_000 + small_fee(100_000, 0.005, 0.3)) * 1.005**3
    kept = sum(s * 1.005 ** (3 - k) for k, s in enumerate(saved, 1))
    long = level(100_000, 0.01, 120)
    assert root(lambda g: ahead(g, 100_000, [long] * 120), 0.001, 0.1) == pytest.approx(0.01)
    shows(
        "repay-or-invest",
        f"\\times {(1 - 1.008**-3) / 0.008:.6f} =$ {shekels(100_000 + at_08, 2)}, "
        f"so $F =$ {shekels(at_08, 2)}.",
        f"20 % of it ({shekels(0.2 * at_08, 2)})",
        f"=$ **{shekels(small_fee(100_000, 0.008, 0.2, 48), 2)}**",
        f"=$ {shekels(invested, 2)}. Repaying: {shekels(kept, 2)}",
        f"**Repaying leaves {shekels(kept - invested, 2)} more**",
    )


def test_repay_or_invest_page_at_a_real_size() -> None:
    month, months = 48, 288
    track, path = loan_left(500_000, 0.048, months, month)
    schedule = amortize(track, *path)
    average = published(0.04 / 12)
    prices = 1.02 ** (1 / 12) - 1
    index = 1.02 ** (np.arange(months - month + 1) / 12)
    columns: list[list[str]] = []
    for after in (After.LOWER, After.SHORTER):
        bill = level(500_000, 0.004, 240)
        gone = [bill / 5] * 240
        if after is After.SHORTER:
            debt = 400_000.0
            gone.clear()
            for _ in range(240):
                paid = min(bill, debt * 1.004)
                debt = debt * 1.004 - paid
                gone.append(bill - paid)
        part = repay(track, schedule, month, 100_000, after, path.cpi)
        assert part.saved == pytest.approx(gone, abs=1e-6)
        discounting = worth(gone, 0.04 / 12) - 100_000
        fee = 60 + 0.8 * discounting
        fees = early_fee(track, *path, month, 100_000, after, average=average)
        assert fees.by(FeeWay.DEARER).total == pytest.approx(fee)
        cells = [shekels(fee)]
        for cost, tax in ((0.0, 0.0), (fee, 0.0), (0.0, 0.25), (fee, 0.25)):
            by_loop = published(
                root(
                    partial(ahead, put_in=100_000 + cost, saved=gone, tax=tax, prices=prices),
                    0,
                    0.01,
                )
            )
            year = float(breakeven([Held.new(100_000 + cost)], [], part.saved, index, tax))
            assert year == pytest.approx(by_loop, abs=1e-9)
            cells.append(pct(year))
        columns.append(cells)
    names = (
        "The bank's fee",
        "Return needed: no fee, no tax",
        "With the fee",
        "With 25 % tax on the real gain",
    )
    lower, shorter = columns
    shows(
        "repay-or-invest",
        *(f"| {n} | {a} | {b} |" for n, a, b in zip(names, lower, shorter, strict=False)),
        f"| **With both** | **{lower[4]}** | **{shorter[4]}** |",
        f"4.00 % (published as {pct(average)})",
    )


def switched(track: Track, path: Path, month: int, average: float, offer: float) -> Switch:
    """The whole of ``track`` replaced, ``average`` and ``offer`` a month's rates."""
    left = float(amortize(track, *path).balance[month - 1])
    fee = early_fee(track, *path, month, left, After.LOWER, average=published(average)).by()
    new = Track(1.0, track.months - month, rate=12 * offer)
    return Switch(track, new, path, month, published(average), fee.total)


def test_refinancing_page() -> None:
    old = level(300_000, 0.01, 3)
    fee = small_fee(300_000, 0.005, 0.3)
    lost = worth([old] * 3, 0.005) - 300_000

    def gained(offer: float, average: float, fee: float) -> tuple[float, float, float]:
        """The new payment, what the offer adds and the gain, by the page's formula; the
        engine's the same."""
        new = level(300_000, offer, 3)
        added = 300_000 - worth([new] * 3, average)
        gain = worth([old - new] * 3, average) - fee
        run = switched(THREE, THREE_PATH, 60, average, offer)
        assert (run.fee, run.below(), run.gain()) == pytest.approx((fee, added, gain), abs=1e-6)
        return new, added, gain

    rows: list[str] = []
    for name, offer in (("0.6 %", 0.006), ("0.5 %, the average", 0.005), ("0.4 %", 0.004)):
        new, added, gain = gained(offer, 0.005, fee)
        minus = MINUS if round(added, 2) < 0 else ""
        rows.append(
            f"| {name} | {shekels(new, 2)} | {shekels(lost, 2)} | "
            f"{minus}{shekels(abs(round(added, 2)), 2)} | "
            f"{MINUS}{shekels(fee, 2)} | **{shekels(gain, 2)}** |"
        )
    new, added, gain = gained(0.003, 0.005, fee)
    rows.append(f"| 0.3 % | {shekels(new, 2)} |")
    rows.append(f"| {shekels(added, 2)} | {MINUS}{shekels(fee, 2)} | **{shekels(gain, 2)}** |")
    at_average = level(300_000, 0.005, 3)
    pays = root(lambda q: worth([old - level(300_000, q, 3)] * 3, 0.005) - fee, 0.001, 0.02)
    engine = pays_below(switched(THREE, THREE_PATH, 60, 0.005, 0.005))
    assert engine == pytest.approx(12 * pays, abs=1e-6)
    shows(
        "refinancing",
        f"\\times {(1 - 1.005**-3) / 0.005:.6f} =$ {shekels(300_000 + lost, 2)}. "
        f"That is {shekels(lost, 2)} above the debt",
        f"=$ **{shekels(fee, 2)}**",
        *rows,
        f"${0.3 * lost:.2f} - 60 =$ {shekels(0.3 * lost - 60, 2)}",
        f"The payment fell by {shekels(old - at_average, 2)} a month, "
        f"{shekels(3 * (old - at_average), 2)}\nin all",
        f"below **{pct(pays, 3)}** a month",
    )
    # The loan of a real size.
    track, path = loan_left(333_000, 0.048, 288, 48)
    bill, average = level(333_000, 0.004, 240), 0.04 / 12
    lost = worth([bill] * 240, average) - 333_000
    fee = 60 + 0.8 * lost
    for rate in (0.0425, 0.04, 0.038, 0.035):
        less = bill - level(333_000, rate / 12, 240)
        so_far, month = 0.0, 0
        while so_far < fee and month < 240:
            month += 1
            so_far += less / (1 + average) ** month
        returned = month if so_far >= fee else None
        run = switched(track, path, 48, average, rate / 12)
        gain = worth([less] * 240, average) - fee
        assert (run.fee, run.gain()) == pytest.approx((fee, gain), abs=1e-5)
        assert back(run.saved(), run.cash) == returned
        minus = MINUS if gain < 0 else ""
        when = "never" if returned is None else f"{returned} months"
        shows(
            "refinancing",
            f"| {pct(rate)} | {shekels(less, 2)} | **{minus}{shekels(abs(gain))}** | {when} |",
        )
    limit = pays_below(switched(track, path, 48, average, average))
    assert limit is not None
    less = bill - level(333_000, 0.035 / 12, 240)
    shows(
        "refinancing",
        f"The fee is {shekels(fee)}",
        f"It pays below {pct(limit)}.",
        f"{shekels(fee)} by {shekels(less, 2)}, would say {math.ceil(fee / less)}\nmonths",
    )
    # The answer.
    fee = small_fee(300_000, 0.006, 0.3)
    lost = worth([old] * 3, 0.006) - 300_000
    new, added, gain = gained(0.005, 0.006, fee)
    shows(
        "refinancing",
        f"\\times {(1 - 1.006**-3) / 0.006:.6f} =$ {shekels(300_000 + lost, 2)} today, "
        f"so $F =$ {shekels(lost, 2)}",
        f"=$ **{shekels(fee, 2)}**. The new payment is {shekels(new, 2)}, "
        f"worth {shekels(300_000 - added, 2)}.",
        f"=$ **{shekels(gain, 2)}**",
        f"=$ {shekels(0.3 * lost - 60, 2)}, so **{shekels(added, 2)}** come from the offer",
    )


def test_reaching_a_goal_page() -> None:
    start, end, goal = date(2020, 1, 1), date(2030, 1, 1), 400_000
    first, last = day_number(start), day_number(end)

    def net(once: float, monthly: float, sold: date = end, rate: float = 0.06) -> float:
        deposits = [Deposit(start, 100_000 * once)]
        deposits += [Deposit(add_months(start, k), 1_000 * monthly) for k in range(120)]
        deposits = [d for d in deposits if d.amount > 0 and d.day < sold]
        market = [growing_asset(rate, first, last)]
        flat = assumed_cpi(first, last, mu=0.0)
        return run_market(market, deposits, sold, fees=Fees(), taxes=Taxes(), cpi=flat).net_value

    once, monthly, both = net(1, 0), net(0, 1), net(1, 1)
    assert once == pytest.approx(100_000 + 0.75 * (100_000 * 1.06 ** (3653 / 365.25) - 100_000))
    more, lump = (goal - once) / monthly, (goal - monthly) / once
    assert net(1, more) == pytest.approx(goal)
    assert net(lump, 1) == pytest.approx(goal)
    rate = root(lambda r: net(1, 1, rate=r) - goal, 0.0, 0.2)
    dates = [add_months(start, k) for k in range(121)]
    reached = first_reached(lambda day: net(1, 1, day) >= 250_000, start, dates, end)
    assert reached is not None
    assert net(1, 1, reached) >= 250_000 > net(1, 1, reached - timedelta(days=1))
    assert max(net(1, 1, day) for day in dates[1:]) < goal
    shows(
        "reaching-a-goal",
        f"₪{money(once)} |",
        f"₪{money(monthly)} |",
        f"₪{money(both)} |",
        f"= {more:.3f}$, so **₪{money(1_000 * more)}**",
        f"= {lump:.3f}$, so **₪{money(100_000 * lump)}**",
        f"**{pct(rate)}**",
        f"**{reached.day} {reached:%B %Y}**",
    )


# ---------------------------------------------------------------- plan-against-reality.md (TY10)


def test_plan_against_reality_page() -> None:
    plan = WPlan(1_000_000, (1.0,), 1.0, Rule.FIXED, 4_000, indexed=False, gains_tax=0.0)
    flat_cpi = np.full(13, 100.0)
    read = tracking.actual(plan, flat_cpi, np.array([False]), {12: 1_000_000.0})
    g = 1 + 4_000 / 1_000_000  # the page's closed form
    assert read.grid.unit[0, 12, 0] / read.grid.unit[0, 0, 0] == pytest.approx(g**12, rel=1e-9)
    quantiles = np.concatenate([np.linspace(0, 980_000, 47), [990_000, 1_020_000],
                                np.linspace(1_030_000, 2_000_000, 52)])  # fmt: skip
    assert len(quantiles) == 101
    p = tracking.percentile(1_000_000.0, quantiles)
    assert p == pytest.approx(47 + 10_000 / 30_000)
    rate = 12 * 5_000 * 1.02 / 900_000
    assert rate > 0.05 * 1.2
    shows(
        "plan-against-reality",
        f"**{pct(g - 1)}** a month, **{pct(g**12 - 1)}** a year",
        f"$p = 47 + 10{{,}}000 / 30{{,}}000 =$ **{p:.2f}**, shown as {p:.0f}",
        f"900{{,}}000 =$ **{pct(rate)}**, above the upper rail",
        f"of {pct(0.05 * 1.2)}. The next decision cuts",
    )
