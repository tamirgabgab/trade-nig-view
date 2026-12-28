"""The surtax in the replay (MX9, ADR 0288): the law's sum, a year at a time, on what the account
made from capital; and what it leaves is never above the search's bound."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.hindsight.compare import costs
from app.hindsight.known import plain
from app.hindsight.replay import Replay, agrees, replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Cash, Limits, Order, Rhythm, Surtax
from app.hindsight.summary import summarise
from app.planner.capital_gains import LossRules
from app.planner.deposits import EPOCH, Deposit
from app.planner.income_tax import tax_year, year_tax
from app.planner.market import AssetData, TaxBase, Taxes
from tests.unit.hindsight.test_replay import FLAT, PLAIN, START, adds_up, order, path, pays, total
from tests.unit.hindsight.test_search import plan_of

THRESHOLD = 1000.0
YEARS = range(2014, 2031)


def surtax(income: float = 0.0, threshold: float = THRESHOLD) -> Surtax:
    return Surtax(dict.fromkeys(YEARS, income), dict.fromkeys(YEARS, threshold))


def asked(done: Replay) -> float:
    return -total(done, "surtax")


@given(income=st.floats(0.0, 2e6), capital=st.floats(0.0, 5e6), year=st.sampled_from([2025, 2026]))
def test_it_is_the_law_s_sum(income: float, capital: float, year: int) -> None:
    """The year's tax with the capital less without it (``income_tax.year_tax``)."""
    table = tax_year(year)
    mine = Surtax({year: income}, {year: table.surtax_threshold}).of(year, capital)
    law = year_tax(income, table, capital=capital).surtax - year_tax(income, table).surtax
    assert mine == pytest.approx(law, rel=1e-9, abs=1e-6)


@pytest.mark.parametrize(
    ("income", "due"),
    [
        # 10,000 doubled: a gain of 10,000. Above 1,000 are 9,000, at 3% and 2%.
        (0.0, 450.0),
        # Income of 400: 9,400 of the gain are above it at 3%, and 9,000 at 2%.
        (400.0, 462.0),
        # All of the room was used: the whole gain at 3%.
        (5000.0, 480.0),
    ],
)
def test_one_sale_by_hand(income: float, due: float) -> None:
    end = date(2016, 1, 1)
    a = path((START, 100.0), (date(2015, 6, 1), 200.0))
    plan = replace(PLAIN, assets=[a], deposits=[Deposit(START, 10_000.0)], end=end)
    orders = [order(START, 0, end)]
    before = replay(plan, orders, FLAT)
    done = replay(replace(plan, surtax=surtax(income)), orders, FLAT)
    assert before.final == pytest.approx(17_500.0)
    assert asked(before) == 0.0
    assert asked(done) == pytest.approx(due)
    assert done.final == pytest.approx(17_500.0 - due)
    adds_up(done)
    told = summarise(done, FLAT)
    assert told.before_tax == pytest.approx(20_000.0)


def test_two_years_have_a_threshold_each() -> None:
    """The same gain in one year and over two: the second pays on less of it."""
    a = path((START, 100.0), (date(2015, 6, 1), 200.0), (date(2016, 6, 1), 300.0))
    end = date(2017, 1, 1)
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 1000.0)], end=end, surtax=surtax()
    )  # fmt: skip
    once = replay(plan, [order(START, 0, end)], FLAT)
    assert asked(once) == pytest.approx(0.05 * (2000.0 - THRESHOLD))
    middle = date(2015, 7, 1)
    twice = replay(plan, [order(START, 0, middle), order(middle, 0, end)], FLAT)
    assert asked(twice) == 0.0  # 1,000 in the first, and 875 on what was left in the second


def test_a_dividend_and_a_deposit_s_interest_count_and_a_loss_takes_off() -> None:
    end = date(2016, 1, 1)
    a = pays(path((START, 100.0)), date(2015, 3, 1), 0.5)
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 10_000.0)], end=end, surtax=surtax()
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    paid = total(done, "dividends")
    assert paid > THRESHOLD
    # No sale but the last day's, on a loss of the reinvested dividend's commission: none.
    assert asked(done) == pytest.approx(0.05 * (paid - THRESHOLD))
    # A loss of 2,000 later in the year is set against the dividend, which is less income.
    b = path((START, 100.0), (date(2015, 6, 1), 80.0))
    both = replace(plan, assets=[a, b], deposits=[Deposit(START, 20_000.0)])
    halves = [order(START, 0, end, share=0.5), order(START, 1, date(2015, 7, 1), share=0.5)]
    less = replay(both, halves, FLAT)
    assert asked(less) == pytest.approx(0.05 * (total(less, "dividends") - 2000.0 - THRESHOLD))
    adds_up(less)
    # Rules that give no dividend tax back leave the dividend whole, though a loss from abroad is
    # spent on it (``ledger.tax`` counts it so).
    abroad = replace(
        both, assets=[replace(x, foreign=True, abroad=True) for x in both.assets],
        taxes=replace(both.taxes, losses=LossRules(dividends=False)),
    )  # fmt: skip
    strict = replay(abroad, halves, FLAT)
    assert total(strict, "set_off") == 0.0
    assert asked(strict) == pytest.approx(0.05 * (total(strict, "dividends") - THRESHOLD))
    # A bank deposit: 10% on 20,000, taxed apart and income all the same.
    bank = replace(plan, deposits=[Deposit(START, 20_000.0)], cash=Cash(0.1, deposit=True))
    waited = replay(bank, [order(START, CASH, end)], FLAT)
    earned = total(waited, "cash")
    assert asked(waited) == pytest.approx(0.05 * (earned - THRESHOLD))
    adds_up(waited)


def by_year(done: Replay, assets: list[AssetData]) -> float:
    """A scalar model of the whole plan's surtax from its rows alone, for a plan with nothing but
    trades: each sale's gain, the year's losses against them, and what is left carried on."""
    gains: dict[int, float] = defaultdict(float)
    for x in done.actions:
        if x.kind == "sell" and x.asset != CASH:
            gains[(EPOCH + timedelta(days=x.day)).year] += x.profit + x.tax
    due = carried = 0.0
    for year in sorted(gains):
        left = gains[year] - carried
        carried = max(-left, 0.0)
        above = max(left, 0.0) - THRESHOLD
        due += 0.05 * max(above, 0.0)
    assert assets
    return due


@pytest.mark.parametrize("seed", range(6))
def test_every_year_of_a_plan_against_a_scalar_model(seed: int) -> None:
    plan, cpi = plan_of(seed, Limits(), switch=Rhythm(3, None))
    ones = [
        replace(a, factor=np.ones(len(a.days)), foreign=False, abroad=False) for a in plan.assets
    ]
    plan = replace(
        plan, assets=ones, fees=replace(plan.fees, management=0.0), cash=Cash(0.0), conversion=0.0,
        taxes=Taxes(base=TaxBase.NOMINAL), surtax=surtax(),
    )  # fmt: skip
    route = find(plan, cpi)
    done = replay(plan, route.orders, cpi)
    assert asked(done) > 0.0
    assert asked(done) == pytest.approx(by_year(done, ones), rel=1e-9)
    assert route.bound is not None
    assert done.final <= route.bound * (1 + 1e-12)
    assert agrees(route, done, plan) is None
    adds_up(done)


@pytest.mark.parametrize("seed", range(4))
def test_the_net_line_is_the_plan_ended_on_that_day(seed: int) -> None:
    plan, cpi = plan_of(seed, Limits())
    plan = replace(plan, deposits=plan.deposits[:12], surtax=surtax())
    route = find(plan, cpi)
    done = replay(plan, route.orders, cpi)
    for k in np.linspace(500, len(done.days) - 30, 5).astype(int).tolist():
        day = int(done.days[k])
        cut = replace(plan, end=EPOCH + timedelta(days=day))
        orders = [Order(o.day, o.asset, min(o.until, day), o.dollars, o.share)
                  for o in route.orders if o.day < day]  # fmt: skip
        assert replay(cut, orders, cpi).final == pytest.approx(done.net[k], rel=1e-9)


def test_far_above_every_gain_it_is_the_plan_without_it() -> None:
    plan, cpi = plan_of(1, Limits())
    route = find(plan, cpi)
    high = replace(plan, surtax=surtax(threshold=1e12))
    one, two = (replay(p, route.orders, cpi) for p in (plan, high))
    assert np.array_equal(one.net, two.net)


def test_what_leaves_it_out() -> None:
    """The random routes are measured without it, and it is one of the inputs that cost."""
    plan, cpi = plan_of(0, Limits())
    plan = replace(plan, surtax=surtax())
    assert plain(plan).surtax is None
    rows = {r.key: r.done.final for r in costs(plan, cpi, lambda _: None)}
    assert rows["surtax"] > rows["plan"]
    assert rows["taxes"] > rows["surtax"]
    no_losses = replace(plan, taxes=replace(plan.taxes, losses=LossRules(set_off=False)))
    assert "surtax" in {r.key for r in costs(no_losses, cpi, lambda _: None)}


@pytest.mark.parametrize("whole", [False, True])
def test_a_surtax_with_no_cash_is_paid_out_of_the_stock(whole: bool) -> None:
    """A dividend passes the threshold and nothing is sold: at the year's end the account sells what
    pays it, and what that sale adds to it."""
    a = pays(path((START, 100.0), (date(2015, 2, 1), 200.0)), date(2015, 3, 1), 0.3)
    end = date(2016, 6, 1)
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 100_000.0)], end=end, whole_shares=whole,
        taxes=Taxes(dividend=0.0), surtax=surtax(),
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    year = np.searchsorted(
        done.days, np.datetime64("2016-01-01").astype("datetime64[D]").astype(int)
    )
    paid = total(done, "dividends")
    assert paid > 50_000.0
    assert done.values[:, year].sum() < done.values[:, year - 2].sum()
    assert asked(done) > 0.05 * (paid - THRESHOLD)
    assert len(done.actions) < 12
    adds_up(done)
