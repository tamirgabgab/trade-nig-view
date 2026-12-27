"""The hindsight search (MX1): worked cases, the recorded answers of a linear programme, what a
route adds up to, and what is exact."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.hindsight.legs import Legs
from app.hindsight.route import CASH, Holding, Market, Route, find, in_order, solve
from app.hindsight.spec import Cash, Plan, Rhythm
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, TaxBase, Taxes
from tests.golden.hindsight_model import world

START = date(2015, 1, 1)
LP: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[2] / "fixtures" / "hindsight" / "lp.json").read_text(encoding="utf-8")
)
FLAT = CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))
YEARLY = Rhythm(12, None)


def stock(symbol: str, *yearly: float, foreign: bool = False) -> AssetData:
    """A bar on every day, each year from START growing by one of ``yearly``."""
    marks = [day_number(add_months(START, 12 * k)) for k in range(len(yearly) + 1)]
    days = np.arange(marks[0], marks[-1] + 1, dtype=np.int64)
    levels = np.log(100.0 * np.cumprod([1.0, *(1.0 + y for y in yearly)]))
    close = np.exp(np.interp(days, marks, levels))
    ones = np.ones(len(days))
    return AssetData(
        symbol, 1.0, days, close, close, close, close, ones, ones.copy(), foreign=foreign
    )


def years(route: Route, plan: Plan) -> list[tuple[str, int, int]]:
    """The route as (what, from year, to year)."""

    def at(day: int) -> int:
        return round((day - day_number(START)) / 365.25)

    return [
        ("cash" if x.asset == CASH else plan.assets[x.asset].symbol, at(x.bought), at(x.sold))
        for x in route.holdings
    ]


# ---------------------------------------------------------------- worked by hand


def test_two_stocks_two_years() -> None:
    """A rises 40% and falls 20%, B falls 10% and rises 50%: A then B, 1.3 x 1.375."""
    plan = Plan(
        [stock("A", 0.4, -0.2), stock("B", -0.1, 0.5)],
        [Deposit(START, 10_000.0), Deposit(add_months(START, 12), 5_000.0)],
        add_months(START, 24),
        YEARLY,
        YEARLY,
        Fees(),
    )
    route = find(plan, FLAT)
    assert route.final == pytest.approx(10_000 * 1.3 * 1.375 + 5_000 * 1.375)
    assert years(route, plan) == [("A", 0, 1), ("B", 1, 2)]
    assert (route.exact, route.deposited) == (True, 15_000.0)
    assert route.holdings[1].paid == pytest.approx(13_000 + 5_000)


def test_the_tax_of_a_switch_can_cost_more_than_the_better_stock_adds() -> None:
    """After A tripled, B rises 22% and A 20%: keeping A leaves 2.95, moving to B 2.9125."""
    plan = Plan(
        [stock("A", 2.0, 0.2), stock("B", 0.0, 0.22)],
        [Deposit(START, 10_000.0)],
        add_months(START, 24),
        YEARLY,
        YEARLY,
        Fees(),
    )
    route = find(plan, FLAT)
    assert route.final == pytest.approx(29_500.0)
    assert years(route, plan) == [("A", 0, 2)]
    untaxed = find(replace(plan, taxes=Taxes(gains=0.0)), FLAT)
    assert untaxed.final == pytest.approx(10_000 * 3 * 1.22)
    assert years(untaxed, plan) == [("A", 0, 1), ("B", 1, 2)]


def test_cash_when_nothing_rises_and_between_two_holdings() -> None:
    fall = Plan([stock("A", -0.3, -0.1)], [Deposit(START, 1000.0)], add_months(START, 24), YEARLY,
                YEARLY, Fees(), cash=Cash(0.02))  # fmt: skip
    waits = find(fall, FLAT)
    length = (day_number(fall.end) - day_number(START)) / 365.25
    assert years(waits, fall) == [("cash", 0, 2)]
    assert waits.final == pytest.approx(1000 * (1 + 0.75 * (1.02**length - 1)))
    dip = replace(fall, assets=[stock("A", 0.3, -0.5, 0.2)], end=add_months(START, 36))
    assert years(find(dip, FLAT), dip) == [("A", 0, 1), ("cash", 1, 2), ("A", 2, 3)]


def test_commissions_and_the_deposit_fee() -> None:
    plan = Plan([stock("A", 0.5)], [Deposit(START, 1000.0)], add_months(START, 12))
    bought = 1 / 1.0008
    assert find(plan, FLAT).final == pytest.approx(
        1000 * (sold := bought * 1.5 * 0.9994) - 250 * (sold - 1)
    )
    fee = find(replace(plan, fees=replace(plan.fees, deposit=0.02)), FLAT)
    assert fee.final == pytest.approx(0.98 * find(plan, FLAT).final)
    assert fee.deposited == 1000.0


def test_dollars_stay_dollars_between_two_dollar_stocks() -> None:
    """The conversion is paid on the way in and on the way out, not on the switch between them."""
    plan = Plan(
        [stock("A", 0.4, 0.0, foreign=True), stock("B", 0.0, 0.4, foreign=True)],
        [Deposit(START, 1000.0)],
        add_months(START, 24),
        YEARLY,
        YEARLY,
        Fees(),
        conversion=0.01,
    )
    route = find(plan, FLAT)
    assert route.final == pytest.approx(1000 * 0.99 * 1.3 * 1.3 * 0.99)
    assert [x.converted for x in route.holdings] == pytest.approx([10.0, 990 * 1.69 * 0.01])
    home = replace(plan, assets=[plan.assets[0], replace(plan.assets[1], foreign=False)])
    assert find(home, FLAT).final == pytest.approx(1000 * 0.99 * 1.3 * 0.99 * 1.3)


def test_a_dear_conversion_keeps_the_money_in_dollars() -> None:
    """Out to cash and back would cost 2 x 10%: a dollar stock that falls 5% is the better wait.
    Its loss could save tax elsewhere, so the answer is a range."""
    plan = Plan(
        [stock("A", 1.0, -0.05, 1.0, foreign=True)],
        [Deposit(START, 1000.0)],
        add_months(START, 36),
        YEARLY,
        YEARLY,
        Fees(),
        conversion=0.1,
        taxes=Taxes(gains=0.0),
    )
    assert years(find(plan, FLAT), plan) == [("A", 0, 3)]


def test_the_longest_holding_ends_on_its_very_day() -> None:
    plan = Plan(
        [stock("A", 0.2, 0.2, 0.2)],
        [Deposit(START, 1000.0)],
        add_months(START, 36),
        YEARLY,
        YEARLY,
        Fees(),
        most_months=12,
    )
    assert years(find(plan, FLAT), plan) == [("A", 0, 1), ("A", 1, 2), ("A", 2, 3)]
    assert years(find(replace(plan, most_months=11), FLAT), plan) == [("cash", 0, 3)]
    assert years(find(replace(plan, most_months=0), FLAT), plan) == [("A", 0, 3)]


def test_the_least_holding_ends_on_its_very_day() -> None:
    plan = Plan(
        [stock("A", 0.4, -0.2), stock("B", -0.1, 0.5)],
        [Deposit(START, 1000.0)],
        add_months(START, 24),
        YEARLY,
        YEARLY,
        Fees(),
        least_months=12,
    )
    assert years(find(plan, FLAT), plan) == [("A", 0, 1), ("B", 1, 2)]
    # A month more, and A cannot be left in time for B: cash, then B, which the end sells.
    later = find(replace(plan, least_months=13), FLAT)
    assert years(later, plan) == [("cash", 0, 1), ("B", 1, 2)]


def test_the_least_holding_time_and_the_stock_that_stops_trading() -> None:
    stops = stock("A", 0.5, 0.5)  # its last bar is after two years
    plan = Plan(
        [stops, stock("B", 0.1, 0.1, 0.1, 0.1)],
        [Deposit(START, 1000.0)],
        add_months(START, 48),
        YEARLY,
        YEARLY,
        Fees(),
        least_months=36,
    )
    route = find(plan, FLAT)
    # A is sold on its last bar though three years were asked; B then has two years to the end.
    assert years(route, plan) == [("A", 0, 2), ("B", 2, 4)]


def test_a_switch_calendar_of_its_own() -> None:
    plan = Plan(
        [stock("A", 0.4, -0.2), stock("B", -0.1, 0.5)],
        [Deposit(START, 1000.0)],
        add_months(START, 24),
        buy=YEARLY,
        switch=Rhythm(0),
        fees=Fees(),
        cash=Cash(0.02),
    )
    route = find(plan, FLAT)  # B kept for two years: 1.35; or cash, then B: 1.015 x 1.375
    assert route.final == pytest.approx(1000 * 1.015 * 1.375, rel=1e-4)


# ---------------------------------------------------------------- against a linear programme


@pytest.mark.parametrize("case", LP, ids=lambda c: f"n{len(c['cash'])}keep{c['keep']}")
def test_nothing_is_gained_by_splitting_a_sum(case: dict[str, Any]) -> None:
    buys, sells = np.array(case["buys"]), np.array(case["sells"])
    markets = Market.empty((len(buys), len(sells))), Market.empty((len(buys), len(sells)))
    for a, x in enumerate(case["stocks"]):
        net = np.array(x["net"])
        market = markets[1] if x["dollars"] else markets[0]
        market.add(a, Legs(net, np.zeros_like(net)))
    values = solve(np.array(case["cash"]), *markets, buys, sells, case["keep"])
    assert float(np.array(case["money"]) @ values.shekels) == pytest.approx(
        case["answer"], rel=1e-9
    )


# ---------------------------------------------------------------- what a route is


@pytest.mark.parametrize("conversion", [0.0, 0.003])
def test_the_holdings_add_up_to_the_final_sum(conversion: float) -> None:
    assets, cpi = world(11, 5, START, 6)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(60)]
    plan = Plan(assets, deposits, date(2020, 12, 1), Rhythm(6), Rhythm(6), conversion=conversion)
    route = find(plan, cpi)
    gained = sum(x.received - x.paid - x.converted for x in route.holdings)
    assert route.final == pytest.approx(60_000 + gained, rel=1e-12)
    # Every holding starts where money came in: a deposit or a sale of the same day.
    came = {day_number(d.day) for d in deposits} | {x.sold for x in route.holdings}
    assert {x.bought for x in route.holdings} <= came
    assert {x.sold for x in route.holdings if x.asset == CASH} <= came | {
        x.bought for x in route.holdings
    }


def test_a_loss_the_search_did_not_use_widens_the_bound() -> None:
    """A stock that pays 10% a year and falls 3%: above cash after its dividends, below its cost
    for the tax. What its loss could save is in the bound only."""
    a = stock("A", -0.03)
    paid = replace(a, factor=np.exp(np.linspace(-0.1, 0.0, len(a.days))))
    plan = Plan([paid], [Deposit(START, 1000.0)], add_months(START, 12), fees=Fees(),
                cash=Cash(0.02))  # fmt: skip
    route = find(plan, FLAT)
    (held,) = route.holdings
    assert (held.asset, route.exact) == (0, False)
    assert held.received > 1000.0
    assert held.loss > 0.0
    later = 1.02 / (1 + 0.75 * 0.02)  # what waiting in cash can cost
    assert route.bound == pytest.approx(route.final + 0.25 * later * held.loss, rel=1e-6)
    assert find(replace(plan, assets=[stock("A", 0.1)]), FLAT).exact


@pytest.mark.parametrize("base", list(TaxBase))
def test_cash_never_loses_whatever_the_cpi_does(base: TaxBase) -> None:
    a = stock("A", -0.5)
    plan = Plan([a], [Deposit(START, 1000.0)], add_months(START, 12), fees=Fees(),
                taxes=Taxes(base=base), cash=Cash(0.0))  # fmt: skip
    for yearly in (0.9, 1.05):
        cpi = CpiPath(a.days, 100 * yearly ** ((a.days - a.days[0]) / 365.25))
        route = find(plan, cpi)
        assert (route.final, route.exact) == (1000.0, True)


def test_a_year_from_january_to_january_is_twelve_months() -> None:
    """The first trading day moves by a few days a year; the calendar's own dates do not."""
    days = np.array([d for d in stock("A", *[0.1] * 9).days if (d + 3) % 7 < 5], dtype=np.int64)
    price = 100 * 1.1 ** ((days - days[0]) / 365.25)
    ones = np.ones(len(days))
    a = AssetData("A", 1.0, days, price, price, price, price, ones, ones)
    plan = Plan([a], [Deposit(START, 1000.0)], date(2023, 12, 28), fees=Fees())
    held = find(replace(plan, most_months=12), FLAT).holdings
    assert [x.asset for x in held if x.sold - x.bought > 7] == [0] * 9
    other = replace(a, close=price[::-1].copy())  # it falls: A is left for nothing
    least = find(replace(plan, assets=[a, other], least_months=12), FLAT)
    assert least.final == pytest.approx(find(plan, FLAT).final)


def test_a_later_purchase_sold_first_is_said() -> None:
    """Bought low and high; the later lot has less gain to tax, so it is the one moved to B."""
    plan = Plan(
        [stock("A", 3.0, 0.1, 0.3), stock("B", 0.0, 0.0, 0.35)],
        [Deposit(START, 1000.0), Deposit(add_months(START, 12), 1000.0)],
        add_months(START, 36),
        YEARLY,
        YEARLY,
        Fees(),
    )
    route = find(plan, FLAT)
    assert years(route, plan) == [("A", 0, 3), ("A", 1, 2), ("B", 2, 3)]
    assert not route.in_order
    assert find(replace(plan, taxes=Taxes(gains=0.0)), FLAT).in_order


def test_cash_has_an_order_too() -> None:
    """A money-market fund is a security: the tax takes its oldest units first."""

    def held(asset: int, bought: int, sold: int) -> Holding:
        return Holding(asset, bought, sold, 1.0, 1.0, 0.0, 0.0)

    assert in_order([held(CASH, 1, 5), held(CASH, 2, 5), held(0, 1, 9), held(1, 2, 3)])
    assert not in_order([held(CASH, 1, 5), held(CASH, 2, 4)])
    assert not in_order([held(0, 1, 5), held(0, 2, 4)])


def test_the_conversion_fee_is_a_share() -> None:
    plan = Plan([stock("A", 0.1)], [Deposit(START, 1.0)], add_months(START, 12), conversion=1.0)
    with pytest.raises(ValueError, match="share"):
        find(plan, FLAT)


# ---------------------------------------------------------------- the module


def test_only_the_planner_s_tab_may_read_a_search_that_knows_the_future() -> None:
    app = Path(__file__).parents[3] / "app"
    readers = [
        f.relative_to(app).as_posix()
        for f in app.rglob("*.py")
        if "app.hindsight" in f.read_text(encoding="utf-8")
    ]
    assert [f for f in readers if not f.startswith(("hindsight/", "api/hindsight"))] == []


def test_sixty_stocks_over_thirty_years(budget: Callable[[float, float], None]) -> None:
    assets, cpi = world(3, 60, START, 30, holidays=False)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(355)]
    plan = Plan(assets, deposits, date(2044, 11, 1), Rhythm(1), Rhythm(1), cash=Cash(0.02),
                taxes=Taxes(base=TaxBase.LAW))  # fmt: skip
    started = time.perf_counter()
    route = find(plan, cpi)
    budget(time.perf_counter() - started, 2.0)
    assert route.final > route.deposited
