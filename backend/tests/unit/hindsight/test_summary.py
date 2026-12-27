"""The final numbers (MX2)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.replay import Replay, replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Cash, Order, Plan, Rhythm
from app.hindsight.summary import summarise
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, Taxes
from tests.golden.hindsight_model import world

START, END = date(2015, 1, 1), date(2018, 1, 1)
DAYS = np.arange(day_number(START), day_number(date(2019, 1, 1)), dtype=np.int64)
CPI = CpiPath(DAYS, 100 * 1.03 ** ((DAYS - DAYS[0]) / 365.25))


def grows(*marks: tuple[date, float]) -> AssetData:
    """A bar on every day, geometric between the marks."""
    at = [day_number(d) for d, _ in marks]
    close = np.exp(np.interp(DAYS, at, np.log([p for _, p in marks])))
    ones = np.ones(len(DAYS))
    return AssetData("A", 1.0, DAYS, close, close, close, close, ones, ones)


def held(asset: AssetData, deposits: list[Deposit], **changes: object) -> Replay:
    plan = replace(
        Plan([asset], deposits, END, fees=Fees(), taxes=Taxes(gains=0.0), cash=Cash(0.0)),
        **changes,
    )
    orders = [Order(day_number(d.day), 0, day_number(END)) for d in deposits]
    return replay(plan, orders, CPI)


def test_one_deposit_has_one_return() -> None:
    """10% a year: the equivalent return, the time-weighted one and the price's are the same."""
    years = (day_number(END) - day_number(START)) / 365.25
    done = held(grows((START, 100.0), (END, 100.0 * 1.1**years)), [Deposit(START, 1000.0)])
    s = summarise(done, CPI)
    assert (s.yearly, s.weighted) == pytest.approx((0.1, 0.1))
    assert s.yearly_real == pytest.approx(1.1 / 1.03 - 1)
    assert s.real == pytest.approx(1000 * (1.1 / 1.03) ** years)
    assert (s.profit, s.deposited) == pytest.approx((done.final - 1000, 1000))
    assert (s.fall, s.in_cash, s.months_up) == (None, 0.0, 1.0)
    assert (s.purchases, s.sales, s.best) == (1, 1, (0, 1.0))
    assert s.days_held == day_number(END) - day_number(START)


def test_the_equivalent_return_put_back_gives_the_final_sum() -> None:
    assets, cpi = world(7, 4, START, 3.5)
    deposits = [Deposit(add_months(START, k), 1000.0 + 50 * k) for k in range(30)]
    plan = Plan(assets, deposits, date(2018, 3, 1), Rhythm(6), Rhythm(6))
    done = replay(plan, find(plan, cpi).orders, cpi)
    s = summarise(done, cpi)
    assert s.yearly is not None
    end = day_number(plan.end)
    grown = sum(d.amount * (1 + s.yearly) ** ((end - day_number(d.day)) / 365.25) for d in deposits)
    assert grown == pytest.approx(done.final, rel=1e-9)
    # Taxes and costs are what stands between the returns.
    assert s.yearly_before_costs is not None
    assert s.yearly_before_tax is not None
    assert s.yearly < s.yearly_before_tax < s.yearly_before_costs
    taxes = sum(done.steps[k].sum() for k in ("dividend_tax", "gains_tax", "set_off"))
    assert s.before_tax == pytest.approx(done.final - taxes)


def test_a_deposit_does_not_hide_a_fall() -> None:
    """Half is lost while 1,000 more comes in: the money ends the fall where it began it."""
    top, low, back = date(2015, 7, 1), date(2015, 10, 1), date(2016, 4, 1)
    line = grows((START, 100.0), (top, 200.0), (low, 100.0), (back, 200.0), (END, 220.0))
    done = held(line, [Deposit(START, 1000.0), Deposit(low, 1000.0)])
    fall = summarise(done, CPI).fall
    assert fall is not None
    assert fall.share == pytest.approx(0.5)
    assert (fall.peak, fall.bottom, fall.over) == (top, low, back)
    never = held(grows((START, 100.0), (top, 200.0), (END, 100.0)), [Deposit(START, 1000.0)])
    unmade = summarise(never, CPI).fall
    assert unmade is not None
    assert (unmade.over, unmade.bottom) == (None, END)


def test_the_first_day_s_costs_are_a_fall() -> None:
    done = held(grows((START, 100.0)), [Deposit(START, 1000.0)], fees=Fees(deposit=0.05))
    fall = summarise(done, CPI).fall
    assert fall is not None
    assert (fall.share, fall.over) == (pytest.approx(0.05), None)


def test_the_years_and_the_months() -> None:
    """2015 rises 20%, 2016 falls 10%, 2017 rises 5%. The plan starts on the first day of a year,
    which is whole, and may end on the last day of one."""
    marks = [(START, 100.0), (date(2015, 12, 31), 120.0), (date(2016, 12, 31), 108.0)]
    line = grows(*marks, (date(2017, 12, 31), 113.4))
    s = summarise(held(line, [Deposit(START, 1000.0)]), CPI)
    assert s.worst_year == (2016, pytest.approx(-0.1))
    assert s.best_year == (2015, pytest.approx(0.2))
    assert s.months_up == pytest.approx(24 / 36)
    late = Plan([line], [Deposit(date(2015, 1, 2), 1000.0)], date(2017, 12, 31), fees=Fees(),
                taxes=Taxes(gains=0.0), cash=Cash(0.0))  # fmt: skip
    orders = [Order(day_number(date(2015, 1, 2)), 0, day_number(late.end))]
    ends = summarise(replay(late, orders, CPI), CPI)
    assert ends.best_year == (2017, pytest.approx(0.05))
    short = Plan([line], [Deposit(START, 1.0)], date(2015, 1, 20), cash=Cash(0.0), fees=Fees())
    brief = summarise(replay(short, find(short, CPI).orders, CPI), CPI)
    assert (brief.best_year, brief.worst_year, brief.months_up) == (None, None, None)


def test_the_time_in_cash_and_the_stock_that_made_the_most() -> None:
    middle = date(2016, 7, 2)
    first = grows((START, 100.0), (middle, 150.0), (END, 150.0))
    second = grows((START, 100.0), (END, 400.0))
    plan = Plan(
        [first, second], [Deposit(START, 1000.0)], END, fees=Fees(), taxes=Taxes(gains=0.0),
        cash=Cash(0.0),
    )  # fmt: skip
    begin, half, end = (day_number(d) for d in (START, middle, END))
    done = replay(
        plan,
        [Order(begin, 0, half, share=0.5), Order(begin, CASH, half, share=0.5),
         Order(half, 0, end)],
        CPI,
    )  # fmt: skip
    s = summarise(done, CPI)
    # Half in cash at first, less as the stock grows, none later.
    assert 0.2 < s.in_cash < 0.25
    assert s.best == (0, 1.0)
    waits = replay(plan, [Order(begin, CASH, end)], CPI)
    idle = summarise(waits, CPI)
    assert (idle.in_cash, idle.best, idle.purchases, idle.days_held) == (1.0, None, 0, None)
    assert idle.yearly == pytest.approx(0.0, abs=1e-9)


def test_an_account_the_fees_emptied() -> None:
    """Nothing left is a return of -100%, and no year or month is counted after it."""
    plan = Plan([grows((START, 100.0))], [Deposit(START, 1000.0)], END, cash=Cash(0.0),
                fees=Fees(monthly=300.0))  # fmt: skip
    s = summarise(replay(plan, [Order(day_number(START), CASH, day_number(END))], CPI), CPI)
    assert (s.final, s.weighted, s.months_up) == (0.0, -1.0, 0.0)
    assert s.best_year == s.worst_year == (2015, -1.0)
    assert s.fall is not None
    assert (s.fall.share, s.fall.over) == (1.0, None)
