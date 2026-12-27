"""The replay (MX2): cases worked by hand, the Market plan's engine, the search it is the check of,
and what must add up on every day."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.replay import Replay, agrees, replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Cash, Order, Plan, Rhythm
from app.planner.capital_gains import LossRules
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, PlanError, TaxBase, Taxes, run_market
from tests.golden.hindsight_model import day_of, world

START = date(2015, 1, 1)
FLAT = CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))
#: Nothing but the tax: no commission, and cash that earns nothing.
PLAIN = Plan([], [], START, fees=Fees(), cash=Cash(0.0))


def path(*marks: tuple[date, float], foreign: bool = False, fx: float = 1.0) -> AssetData:
    """A bar on every day; each price holds until the next one's date."""
    days = np.arange(day_number(START), day_number(date(2020, 1, 1)), dtype=np.int64)
    at = np.searchsorted([day_number(d) for d, _ in marks], days, "right") - 1
    close = np.array([p for _, p in marks])[np.maximum(at, 0)]
    ones = np.ones(len(days))
    return AssetData(
        "A", 1.0, days, close, close, close, close, ones, ones * fx, foreign=foreign, abroad=foreign
    )


def pays(asset: AssetData, day: date, share: float) -> AssetData:
    """The asset with a dividend of ``share`` of its price on ``day``."""
    grown = np.where(asset.days >= day_number(day), 1.0 + share, 1.0)
    return replace(asset, factor=asset.factor * grown / grown[-1])


def order(day: date, asset: int, until: date, **kw: float | bool) -> Order:
    return Order(day_number(day), asset, day_number(until), **kw)  # type: ignore[arg-type]


def total(done: Replay, step: str) -> float:
    return float(done.steps[step].sum())


def adds_up(done: Replay) -> None:
    moved = sum(float(x.sum()) for x in done.steps.values())
    assert done.deposits.sum() + moved == pytest.approx(done.final, rel=1e-10, abs=1e-6)


# ---------------------------------------------------------------- worked by hand


def test_whole_shares_and_a_least_commission() -> None:
    """10,000 at 1,850 a share: five shares, 10 of commission, 740 left. At 2,590 they bring 12,950
    less 10, and the gain of 3,680 pays 920."""
    end = date(2016, 1, 1)
    a = path((START, 1850.0), (date(2015, 6, 1), 2590.0))
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 10_000.0)], end=end,
        fees=Fees(buy=0.0008, sell=0.0006), least_commission=10.0, whole_shares=True,
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    assert done.final == pytest.approx(12_760.0)
    _, bought, sold, _ = done.actions
    assert (bought.units, bought.amount, bought.commission) == (5.0, 9250.0, 10.0)
    assert bought.cash == pytest.approx(740.0)
    assert (sold.units, sold.commission, sold.tax, sold.profit) == pytest.approx(
        (5.0, 10.0, 920.0, 2760.0)
    )
    fractions = replay(
        replace(plan, whole_shares=False, least_commission=0.0), [order(START, 0, end)], FLAT
    )
    assert fractions.final == pytest.approx(12_985.31, abs=0.01)
    adds_up(done)


def test_a_least_commission_is_in_the_stock_s_currency() -> None:
    end = date(2015, 6, 1)
    plan = replace(
        PLAIN, assets=[path((START, 100.0), foreign=True, fx=4.0)], end=end,
        deposits=[Deposit(START, 1000.0)], least_commission=5.0,
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    assert done.final == pytest.approx(1000.0 - 2 * 5 * 4)
    # A sum the least commission would eat stays in cash.
    small = replace(plan, deposits=[Deposit(START, 20.0)])
    assert replay(small, [order(START, 0, end)], FLAT).final == pytest.approx(20.0)


LOSS, GAIN = date(2015, 3, 1), date(2015, 9, 1)


@pytest.mark.parametrize("loss_first", [True, False])
def test_a_loss_is_set_against_the_year_s_gain(loss_first: bool) -> None:
    """A gain of 20,000 and a loss of 3,000 in one year pay 4,250, whichever came first."""
    end = date(2015, 12, 1)
    down = path((START, 100.0), (LOSS if loss_first else GAIN, 70.0))
    up = path((START, 100.0), (GAIN if loss_first else LOSS, 300.0))
    plan = replace(PLAIN, assets=[down, up], deposits=[Deposit(START, 20_000.0)], end=end)
    orders = [
        order(START, 0, LOSS if loss_first else GAIN, share=0.5),
        order(START, 1, GAIN if loss_first else LOSS, share=0.5),
    ]
    done = replay(plan, orders, FLAT)
    assert done.final == pytest.approx(7_000 + 30_000 - 4_250)
    assert total(done, "set_off") == pytest.approx(750.0)
    alone = replace(plan, taxes=Taxes(losses=LossRules(set_off=False)))
    assert replay(alone, orders, FLAT).final == pytest.approx(37_000 - 5_000)
    adds_up(done)


def test_a_loss_is_carried_to_a_later_year() -> None:
    later, end = date(2016, 9, 1), date(2016, 12, 1)
    plan = replace(
        PLAIN, end=end, deposits=[Deposit(START, 20_000.0)],
        assets=[path((START, 100.0), (LOSS, 70.0)), path((START, 100.0), (later, 300.0))],
    )  # fmt: skip
    orders = [order(START, 0, LOSS, share=0.5), order(START, 1, later, share=0.5)]
    assert replay(plan, orders, FLAT).final == pytest.approx(37_000 - 4_250)
    kept = replace(plan, taxes=Taxes(losses=LossRules(carry=False)))
    assert replay(kept, orders, FLAT).final == pytest.approx(37_000 - 5_000)


def test_a_loss_returns_the_tax_of_the_year_s_dividends() -> None:
    """1,000 of dividends paid 250; a loss of 600 set against them returns 150."""
    end = date(2015, 12, 1)
    fall = pays(path((START, 100.0), (GAIN, 94.0)), LOSS, 0.0)
    payer = pays(path((START, 100.0)), LOSS, 0.1)
    plan = replace(
        PLAIN, assets=[fall, payer], deposits=[Deposit(START, 20_000.0)], end=end, whole_shares=True
    )
    orders = [order(START, 0, GAIN, share=0.5), order(START, 1, end, share=0.5)]
    done = replay(plan, orders, FLAT)
    assert total(done, "dividend_tax") == pytest.approx(-250.0)
    assert total(done, "set_off") == pytest.approx(150.0)
    assert done.final == pytest.approx(9_400 + 10_000 + 750 + 150)


def test_the_oldest_units_are_sold_first() -> None:
    """100 units at 10 and 50 at 20. The order sells the later ones at 40; the tax takes 50 of the
    first: a gain of 1,500 and not of 1,000."""
    second, sale, end = date(2015, 3, 1), date(2015, 6, 1), date(2016, 6, 1)
    a = path((START, 10.0), (second, 20.0), (sale, 40.0))
    plan = replace(
        PLAIN, assets=[a], deposits=[Deposit(START, 1000.0), Deposit(second, 1000.0)], end=end
    )
    done = replay(plan, [order(START, 0, end), order(second, 0, sale)], FLAT)
    sold = [x for x in done.actions if x.kind == "sell" and x.asset == 0]
    assert (sold[0].units, sold[0].tax) == pytest.approx((50.0, 375.0))
    # Then 50 bought at 10 and 50 bought at 20, sold at 40.
    assert (sold[1].units, sold[1].tax) == pytest.approx((100.0, 625.0))
    assert done.final == pytest.approx(6000.0 - 1000.0)


def test_the_flat_fee_is_taken_from_cash_first() -> None:
    """Half in cash and half in a stock: twelve fees of 10 leave the stock whole; with no cash they
    come out of it."""
    end = date(2016, 1, 15)
    plan = replace(
        PLAIN, assets=[path((START, 100.0))], deposits=[Deposit(START, 1000.0)], end=end,
        fees=Fees(monthly=10.0),
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end, share=0.5), order(START, CASH, end, share=0.5)], FLAT)
    assert done.final == pytest.approx(880.0)
    assert done.values[0, -1] == pytest.approx(500.0)
    assert done.values[CASH, -1] == pytest.approx(380.0)
    alone = replay(plan, [order(START, 0, end)], FLAT)
    assert alone.final == pytest.approx(880.0)
    assert alone.values[0, -1] == pytest.approx(880.0)
    # An account that has less than the fee is emptied, not overdrawn.
    poor = replace(plan, deposits=[Deposit(START, 25.0)])
    emptied = replay(poor, [order(START, 0, end)], FLAT)
    assert emptied.final == pytest.approx(0.0, abs=1e-9)
    assert total(emptied, "monthly") == pytest.approx(-25.0)


def test_a_fee_out_of_cash_pays_the_tax_of_what_it_sold() -> None:
    """Cash at 10% a year: what is taken for the fee has a gain of its own."""
    end = date(2015, 2, 15)
    plan = replace(
        PLAIN, assets=[path((START, 100.0))], deposits=[Deposit(START, 1000.0)], end=end,
        fees=Fees(monthly=100.0), cash=Cash(0.1),
    )  # fmt: skip
    done = replay(plan, [order(START, CASH, end)], FLAT)
    month, whole = (1.1 ** (n / 365.25) for n in (30, 45))
    sold = 100.0 / (month - 0.25 * (month - 1.0))  # of the shekels put in
    assert done.final == pytest.approx((1000.0 - sold) * (whole - 0.25 * (whole - 1.0)))
    adds_up(done)


def test_whole_shares_pay_the_fees_by_selling_one() -> None:
    """No cash and a fee of 30: one share of 100 is sold and 70 waits, which pays the next two."""
    end = date(2015, 4, 15)
    plan = replace(
        PLAIN, assets=[path((START, 100.0))], deposits=[Deposit(START, 1000.0)], end=end,
        fees=Fees(monthly=30.0), whole_shares=True,
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    assert [(x.kind, x.units) for x in done.actions if x.asset == 0] == [
        ("buy", 10.0),
        ("sell", 1.0),
        ("sell", 9.0),
    ]
    assert done.final == pytest.approx(910.0)
    # A sale at a month's end has the day's cash after it, and the line's value.
    fee_sale = done.actions[2]
    assert (fee_sale.cash, fee_sale.worth) == (pytest.approx(70.0), pytest.approx(1000.0))
    adds_up(done)
    # A shekel stock sold for a fee crosses no currency.
    dear = replay(replace(plan, conversion=0.1), [order(START, 0, end)], FLAT)
    assert dear.final == pytest.approx(910.0)
    adds_up(dear)


def test_a_fee_sale_covers_its_own_commission() -> None:
    """A fee of 15 and a least commission of 5: five shares of 4 are sold once, not one by one."""
    end = date(2015, 2, 10)
    plan = replace(
        PLAIN, assets=[path((START, 4.0))], deposits=[Deposit(START, 4005.0)], end=end,
        fees=Fees(monthly=15.0), whole_shares=True, least_commission=5.0,
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    assert [x.units for x in done.actions if x.kind == "sell"] == [5.0, 995.0]
    assert done.final == pytest.approx(995 * 4.0 - 5.0)
    adds_up(done)
    # One share of 4 would leave nothing after the commission: it stays, and the fees go unpaid.
    small = replace(plan, deposits=[Deposit(START, 9.0)], fees=Fees(monthly=15.0, management=0.01))
    one = replay(small, [order(START, 0, end)], FLAT)
    assert [(x.day, x.units) for x in one.actions if x.kind == "sell"] == [(day_number(end), 1.0)]
    assert total(one, "monthly") == total(one, "management") == 0.0
    adds_up(one)


def test_whole_shares_stay_whole_after_a_fee_sale() -> None:
    """Ten to March and five to April; one is sold for January's fee, out of the first ones."""
    march, april = date(2015, 3, 10), date(2015, 4, 10)
    plan = replace(
        PLAIN, assets=[path((START, 100.0))], deposits=[Deposit(START, 1500.0)], end=april,
        fees=Fees(monthly=30.0), whole_shares=True,
    )  # fmt: skip
    orders = [order(START, 0, march, share=2 / 3), order(START, 0, april, share=1 / 3)]
    done = replay(plan, orders, FLAT)
    assert [x.units for x in done.actions if x.kind == "sell" and x.asset == 0] == [1.0, 9.0, 5.0]
    adds_up(done)


def test_a_flat_fee_that_empties_the_account() -> None:
    """25 become 50, the fee of 48 takes what they leave after a tax of 6.25, and nothing is owed on
    a stock that is gone: a later deposit is whole."""
    later, end = date(2015, 3, 5), date(2015, 3, 20)
    plan = replace(
        PLAIN, assets=[path((START, 100.0), (date(2015, 1, 10), 200.0))], end=end,
        deposits=[Deposit(START, 25.0), Deposit(later, 1000.0)], fees=Fees(monthly=48.0),
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end)], FLAT)
    assert total(done, "monthly") == pytest.approx(-43.75)
    gone = day_number(date(2015, 2, 1)) - int(done.days[0])
    assert np.all(done.net[gone : gone + 32] == 0.0)
    assert done.final == pytest.approx(1000.0)
    adds_up(done)
    # Cash too: what the fee could not take is not on the statement.
    cash = replace(plan, deposits=[Deposit(START, 1000.0)], end=date(2015, 9, 1),
                   cash=Cash(0.1), fees=Fees(monthly=300.0))  # fmt: skip
    empty = replay(cash, [order(START, CASH, end)], FLAT)
    assert empty.final == 0.0
    adds_up(empty)


@pytest.mark.parametrize("conversion", [None, 0.1])
def test_a_stock_worth_less_than_its_tax(conversion: float | None) -> None:
    """100 become 400 and January's fee takes 320, whose tax waits for the rest. The rest falls from
    80 to 8, and owes 57 on a gain of 228: nothing is left, or February's deposit pays it."""
    end, later = date(2015, 2, 20), date(2015, 2, 8)
    marks = ((START, 100.0), (date(2015, 1, 10), 400.0), (date(2015, 2, 5), 40.0))
    foreign = conversion is not None
    first = Deposit(START, 100.0 / (1.0 - (conversion or 0.0)))
    plan = replace(
        PLAIN, assets=[path(*marks, foreign=foreign)], deposits=[first], end=end,
        fees=Fees(monthly=320.0), conversion=conversion or 0.0,
    )  # fmt: skip
    alone = replay(plan, [order(START, 0, end)], FLAT)
    assert (alone.final, alone.net[-2]) == (0.0, 0.0)
    adds_up(alone)
    joined = replace(plan, deposits=[first, Deposit(later, 1000.0)])
    done = replay(joined, [order(START, 0, end)], FLAT)
    assert done.final == pytest.approx(1000.0 + 8.0 - 57.0)
    assert done.net[-2] == pytest.approx(done.final)
    adds_up(done)


def test_what_a_loss_saves_is_paid_on_the_last_day_too() -> None:
    """January's fee sells everything: a gain of 1,000 pays 250, and a loss of 800 takes 200 of it
    back. The plan ends in February, with nothing left to sell but those 200."""
    move, end = date(2015, 1, 10), date(2015, 2, 10)
    plan = replace(
        PLAIN, end=end, deposits=[Deposit(START, 2000.0)], fees=Fees(monthly=9000.0),
        assets=[path((START, 100.0), (move, 200.0)), path((START, 100.0), (move, 20.0))],
    )  # fmt: skip
    orders = [order(START, 0, end, share=0.5), order(START, 1, end, share=0.5)]
    done = replay(plan, orders, FLAT)
    assert total(done, "monthly") == pytest.approx(-(2000.0 - 250.0 + 200.0))
    assert done.final == pytest.approx(200.0) == done.net[-2]
    adds_up(done)


def test_what_does_not_buy_a_share_waits_for_the_next_purchase() -> None:
    """150 buys one share of 100; the 50 left join the next 150 and buy two."""
    second, end = date(2015, 3, 1), date(2015, 6, 1)
    plan = replace(
        PLAIN, assets=[path((START, 100.0))], end=end, whole_shares=True,
        deposits=[Deposit(START, 150.0), Deposit(second, 150.0)],
    )  # fmt: skip
    done = replay(plan, [order(START, 0, end), order(second, 0, end)], FLAT)
    assert [x.units for x in done.actions if x.kind == "buy"] == [1.0, 2.0]
    assert done.final == pytest.approx(300.0)


def test_dollars_left_by_whole_shares_are_turned_into_shekels() -> None:
    """400 dollars' worth of a sale buys one share of 300; the other 100 pays the conversion."""
    switch, end = date(2015, 3, 1), date(2015, 6, 1)
    first, second = path((START, 400.0), foreign=True), path((START, 300.0), foreign=True)
    plan = replace(
        PLAIN, assets=[first, second], deposits=[Deposit(START, 500.0)], end=end,
        conversion=0.1, whole_shares=True,
    )  # fmt: skip
    orders = [order(START, 0, switch), order(switch, 1, end, dollars=True)]
    done = replay(plan, orders, FLAT)
    in_shekels = 400.0 / 0.9
    assert done.final == pytest.approx(500.0 - in_shekels + 100.0 * 0.9 + 300.0 * 0.9)
    assert total(done, "conversion") == pytest.approx(-(in_shekels * 0.1 + 10.0 + 30.0))
    adds_up(done)


def test_a_loss_abroad_that_meets_a_later_dividend_owes_tax_at_the_year_s_end() -> None:
    """By the law a loss from abroad goes first against the year's income from abroad. In June it
    saved an Israeli gain its tax; December's foreign dividend, whose tax was withheld abroad whole,
    takes the loss, so the gain's tax is due after all."""
    end = date(2016, 6, 1)
    down = path((START, 100.0), (LOSS, 70.0), foreign=True)
    up = path((START, 100.0), (date(2015, 6, 1), 130.0))
    payer = pays(path((START, 100.0), foreign=True), date(2015, 12, 1), 0.3)
    payer = replace(payer, withheld=0.25)
    plan = replace(
        PLAIN, assets=[down, up, payer], deposits=[Deposit(START, 30_000.0)], end=end,
        cash=Cash(0.0),
    )  # fmt: skip
    third = 1 / 3
    orders = [
        order(START, 0, LOSS, share=third),
        order(START, 1, date(2015, 6, 1), share=third),
        order(START, 2, end, share=third),
    ]
    done = replay(plan, orders, FLAT)
    # The plan may also end that very year: what is owed comes out of the last day's sales.
    ends = replace(plan, end=date(2015, 12, 20))
    assert replay(ends, orders, FLAT).final == pytest.approx(done.final)
    # The loss of 3,000 is spent on the dividend of 3,000, and returns nothing: the foreign tax
    # already covered Israel's. The gain of 3,000 pays 750.
    assert total(done, "gains_tax") + total(done, "set_off") == pytest.approx(-750.0)
    assert done.final == pytest.approx(7_000 + 13_000 - 750 + 10_000 + 3_000 * 0.75)
    adds_up(done)


@pytest.mark.parametrize("monthly", [2515.0, 2550.0])
def test_a_tax_owed_by_an_account_the_fees_emptied(monthly: float) -> None:
    """The same with a fee that leaves less than the tax in December, or nothing: no more is paid
    than there is."""
    june = date(2015, 6, 1)
    payer = pays(path((START, 100.0), foreign=True), date(2015, 12, 1), 0.3)
    plan = replace(
        PLAIN, deposits=[Deposit(START, 30_000.0)], end=date(2016, 6, 1),
        assets=[
            path((START, 100.0), (LOSS, 70.0), foreign=True), path((START, 100.0), (june, 130.0)),
            replace(payer, withheld=0.25),
        ],
        fees=Fees(monthly=monthly),
    )  # fmt: skip
    ends = (LOSS, june, plan.end)
    done = replay(plan, [order(START, k, ends[k], share=1 / 3) for k in range(3)], FLAT)
    assert total(done, "gains_tax") < 0.0
    assert done.final == 0.0
    adds_up(done)


def test_a_stock_sold_to_pay_a_tax_has_a_loss_of_its_own() -> None:
    """The same, but what is left falls to almost nothing before the year ends: it cannot pay the
    tax, and selling it is a loss that cancels it. What is left is what it brought."""
    end, june = date(2016, 6, 1), date(2015, 6, 1)
    down = path((START, 100.0), (LOSS, 70.0), foreign=True)
    up = path((START, 100.0), (june, 130.0))
    payer = pays(path((START, 100.0), (date(2015, 12, 2), 0.01), foreign=True),
                 date(2015, 12, 1), 0.3)  # fmt: skip
    plan = replace(
        PLAIN, assets=[down, up, replace(payer, withheld=0.25)], end=end,
        deposits=[Deposit(START, 30_000.0)],
    )  # fmt: skip
    orders = [
        order(START, 0, LOSS, share=1 / 3),
        order(START, 1, june, share=1 / 3),
        order(START, 2, end, share=1 / 3),
        order(LOSS, 2, end),
        order(june, 2, end),
    ]
    done = replay(plan, orders, FLAT)
    assert 0.0 < done.final < 5.0
    assert done.net.min() >= 0.0
    adds_up(done)


def test_orders_that_cannot_be() -> None:
    end = date(2015, 6, 1)
    plan = replace(
        PLAIN, assets=[path((START, 100.0)), path((START, 100.0), foreign=True)], end=end,
        deposits=[Deposit(START, 1000.0)],
    )  # fmt: skip
    for asset in (0, CASH):
        with pytest.raises(PlanError, match="dollar stock only"):
            replay(plan, [order(START, asset, end, dollars=True)], FLAT)
    with pytest.raises(PlanError, match="more than the money"):
        replay(plan, [order(START, 0, end, share=0.6), order(START, CASH, end, share=0.6)], FLAT)


@pytest.mark.parametrize("base", list(TaxBase))
def test_cash_pays_nothing_for_a_fall_of_the_cpi(base: TaxBase) -> None:
    a = path((START, 100.0), (LOSS, 50.0))
    cpi = CpiPath(a.days, 100 * 0.9 ** ((a.days - a.days[0]) / 365.25))
    plan = replace(PLAIN, assets=[a], deposits=[Deposit(START, 1000.0)], end=date(2016, 6, 1),
                   taxes=Taxes(base=base))  # fmt: skip
    route = find(plan, cpi)
    done = replay(plan, route.orders, cpi)
    assert done.final == pytest.approx(1000.0)
    assert agrees(route, done, plan) is True


def test_a_bank_deposit_s_interest_is_taxed_apart() -> None:
    end = date(2016, 1, 1)
    plan = replace(
        PLAIN, assets=[path((START, 100.0), (LOSS, 50.0))], end=end,
        deposits=[Deposit(START, 2000.0)], cash=Cash(0.04, deposit=True),
    )  # fmt: skip
    orders = [order(START, 0, end, share=0.5), order(START, CASH, end, share=0.5)]
    done = replay(plan, orders, FLAT)
    earned = 1000.0 * (1.04 ** (365 / 365.25) - 1.0)
    assert done.final == pytest.approx(500.0 + 1000.0 + 0.85 * earned)  # the loss saves nothing
    fund = replay(replace(plan, cash=Cash(0.04)), orders, FLAT)
    assert fund.final == pytest.approx(500.0 + 1000.0 + earned)
    alone = replay(plan, [order(START, CASH, end)], FLAT)
    assert alone.final == pytest.approx(2000.0 + 0.85 * 2 * earned)


def test_a_stock_that_did_not_trade_is_not_bought() -> None:
    assets, cpi = world(5, 1, START, 2)
    closed = next(d for d in range(day_number(START), day_number(START) + 200)
                  if d not in set(assets[0].days.tolist()))  # fmt: skip
    plan = replace(PLAIN, assets=assets, deposits=[Deposit(START, 1.0)], end=date(2016, 6, 1))
    with pytest.raises(PlanError, match=f"S0 did not trade on {day_of(closed)}"):
        replay(plan, [Order(closed, 0, day_number(plan.end))], cpi)


# ---------------------------------------------------------------- the Market plan's engine


@pytest.mark.parametrize("base", list(TaxBase))
@pytest.mark.parametrize("monthly", [0.0, 25.0])
def test_an_equal_split_is_the_market_plan(base: TaxBase, monthly: float) -> None:
    """Three stocks in equal parts on every deposit, sold at the end, some at a loss."""
    fees = Fees(buy=0.0008, sell=0.0006, management=0.01, deposit=0.01, monthly=monthly)
    taxes = Taxes(base=base, losses=LossRules(dividends=False))  # the tax at the end alone
    end, losing = date(2017, 11, 30), 0
    for seed in range(4):
        assets, cpi = world(seed, 3, START, 3, holidays=False)
        if seed == 3:
            assets = [replace(a, close=a.close * np.exp(-0.001 * np.arange(len(a.days))))
                      for a in assets]  # fmt: skip
        on = [d for d in assets[0].days if d >= day_number(START)][::23][:28]
        deposits = [Deposit(day_of(d), 1000.0 + k) for k, d in enumerate(on)]
        plan = Plan(assets, deposits, end, fees=fees, taxes=taxes)
        orders = [Order(int(d), a, day_number(end), share=1 / 3) for d in on for a in range(3)]
        done = replay(plan, orders, cpi)
        market = run_market(assets, deposits, end, fees=fees, taxes=taxes, cpi=cpi)
        assert done.final == pytest.approx(market.net_value, rel=1e-9)
        costs = -total(done, "management") - total(done, "monthly")
        assert costs == pytest.approx(market.account_fees, rel=1e-9, abs=1e-9)
        assert -total(done, "dividend_tax") == pytest.approx(market.dividend_tax, rel=1e-9)
        assert -total(done, "commission") == pytest.approx(market.commissions, rel=1e-9)
        losing += market.taxable_gain < 0
        adds_up(done)
    assert losing


# ---------------------------------------------------------------- the search


def test_it_agrees_with_the_search_only_where_nothing_was_left_out() -> None:
    assets, cpi = world(4, 4, START, 4)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(40)]
    plan = Plan(assets, deposits, date(2018, 11, 20), fees=Fees(0.01, 0.0008, 0.0006, 0.005))
    route = find(plan, cpi)
    done = replay(plan, route.orders, cpi)
    assert agrees(route, done, plan) is True
    assert agrees(route, replace(done, final=done.final * 1.001), plan) is False
    flat = replace(plan, fees=replace(plan.fees, monthly=10.0))
    dearer = replay(flat, route.orders, cpi)
    assert agrees(route, dearer, flat) is None
    assert dearer.final < done.final
    whole = replace(plan, whole_shares=True)
    assert agrees(route, replay(whole, route.orders, cpi), whole) is None


# ---------------------------------------------------------------- what adds up on every day


@pytest.mark.parametrize("cash", [Cash(0.02), Cash(0.05, deposit=True)])
def test_the_net_line_is_the_plan_ended_on_that_day(cash: Cash) -> None:
    """On a day in every fortnight: the same orders, the plan ending there."""
    assets, cpi = world(9, 4, START, 3)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(0, 30, 2)]
    fees = Fees(buy=0.0008, sell=0.0006, management=0.01, monthly=7.0)
    plan = Plan(
        assets, deposits, date(2017, 11, 20), Rhythm(6), Rhythm(6), fees,
        conversion=0.002, least_commission=3.0, cash=cash,
    )  # fmt: skip
    orders = find(plan, cpi).orders
    whole = replay(plan, orders, cpi)
    for d in range(20, len(whole.days) - 1, 14):
        day = int(whole.days[d])
        paid = [x for x in deposits if day_number(x.day) < day]
        short = replace(plan, deposits=paid, end=day_of(day))
        if any(x.day == day for x in orders) or any(day_number(x.day) == day for x in deposits):
            continue
        cut = replay(short, [x for x in orders if x.day < day], cpi)
        assert cut.final == pytest.approx(whole.net[d], rel=1e-9)


def test_the_days_add_up() -> None:
    assets, cpi = world(12, 5, START, 4)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(40)]
    plan = Plan(assets, deposits, date(2018, 11, 20), Rhythm(6), Rhythm(6), conversion=0.002,
                fees=Fees(0.01, 0.0008, 0.0006, 0.006, 5.0), whole_shares=True)  # fmt: skip
    done = replay(plan, find(plan, cpi).orders, cpi)
    adds_up(done)
    assert done.deposits.sum() == 40_000.0
    # The net line is the value less at most the tax and the costs of selling it all. It can be
    # over the value: a loss still held gives back tax that a sale of the same year paid.
    assert np.all(done.net >= 0.7 * done.values.sum(axis=0))
    assert done.values.min() >= 0.0
    # A switch pays its tax off the net line before it, so the line does not jump by it.
    switches = [x for x in done.actions if x.kind == "sell" and x.asset != CASH and x.tax > 100.0]
    assert len(switches) > 3
    for x in switches[:-1]:
        d = x.day - int(done.days[0])
        assert abs(done.net[d] - done.net[d - 1] - done.deposits[d]) < 0.12 * done.net[d]
    # Whole shares are bought and sold, and every action names the money after its day.
    bought = [x for x in done.actions if x.kind == "buy"]
    assert all(x.units == round(x.units) for x in bought)
    assert all(x.worth == done.net[x.day - done.days[0]] for x in done.actions)


def test_thirty_years_of_sixty_stocks(budget: Callable[[float, float], None]) -> None:
    assets, cpi = world(3, 60, START, 30, holidays=False)
    deposits = [Deposit(add_months(START, k), 1000.0) for k in range(355)]
    plan = Plan(assets, deposits, date(2044, 11, 1), Rhythm(1), Rhythm(1))
    route = find(plan, cpi)
    started = time.perf_counter()
    done = replay(plan, route.orders, cpi)
    budget(time.perf_counter() - started, 4.0)
    assert agrees(route, done, plan) is True
