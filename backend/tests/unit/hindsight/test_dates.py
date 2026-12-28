"""When one may decide (MX1)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.dates import asked, nodes, open_days
from app.hindsight.spec import Plan, Rhythm
from app.planner.deposits import Deposit, day_number
from app.planner.market import AssetData, PlanError
from tests.golden.hindsight_model import day_of

FIRST, END = date(2020, 3, 15), date(2022, 6, 1)


def bars(first: date, last: date, *closed: date) -> AssetData:
    days = np.arange(day_number(first), day_number(last) + 1, dtype=np.int64)
    days = days[[day_of(d).weekday() < 5 and day_of(d) not in closed for d in days]]
    ones = np.ones(len(days))
    return AssetData("A", 1.0, days, ones, ones, ones, ones, ones, ones)


@pytest.mark.parametrize(
    ("rhythm", "expected"),
    [
        (Rhythm(), [date(2021, 1, 1), date(2022, 1, 1)]),
        (Rhythm(6), [date(2020, 7, 1), date(2021, 1, 1), date(2021, 7, 1), date(2022, 1, 1)]),
        (Rhythm(12, 3), [date(2021, 3, 1), date(2022, 3, 1)]),
        (Rhythm(24), [date(2021, 1, 1)]),
        (Rhythm(5, 4), [date(2020, 4, 1), date(2020, 9, 1), date(2021, 2, 1), date(2021, 7, 1),
                        date(2021, 12, 1), date(2022, 5, 1)]),
        (Rhythm(12, None), [date(2021, 3, 15), date(2022, 3, 15)]),
        (Rhythm(0), []),
        (Rhythm(24, 3), [date(2021, 3, 1)]),
        (Rhythm(0, None), []),
    ],
)  # fmt: skip
def test_the_dates_a_rhythm_names(rhythm: Rhythm, expected: list[date]) -> None:
    assert asked(rhythm, FIRST, END) == expected


def test_a_plan_that_starts_on_the_calendar_s_own_day() -> None:
    first, end = date(2020, 1, 1), date(2025, 6, 1)
    assert asked(Rhythm(24), first, end) == [date(2022, 1, 1), date(2024, 1, 1)]
    assert asked(Rhythm(5, 4), date(2020, 4, 1), date(2021, 4, 1)) == [
        date(2020, 9, 1),
        date(2021, 2, 1),
    ]


def test_a_day_that_does_not_exist_is_the_month_s_last() -> None:
    assert asked(Rhythm(1, None), date(2021, 1, 31), date(2021, 5, 1)) == [
        date(2021, 2, 28),
        date(2021, 3, 31),
        date(2021, 4, 30),
    ]


def test_a_decision_waits_for_every_market() -> None:
    """New York is closed on the 1st and Tel Aviv on the 4th: the 5th is the first day of both."""
    york = bars(date(2020, 1, 1), END, date(2021, 1, 1))
    aviv = bars(date(2020, 1, 1), END, date(2021, 1, 4))
    plan = Plan([york, aviv], [Deposit(FIRST, 100.0)], END)
    at = nodes(plan)
    decided = [day_of(d) for d in at.days[at.buys]]
    assert decided == [date(2020, 3, 16), date(2021, 1, 5), date(2022, 1, 3)]  # 15/3: a Sunday
    assert day_of(at.days[0]) == FIRST  # the deposit goes into cash on its own day


def test_a_stock_counts_only_while_it_trades() -> None:
    whole = bars(date(2020, 1, 1), END)
    late = bars(date(2021, 6, 1), END, date(2022, 1, 3))
    early = bars(date(2020, 1, 1), date(2021, 5, 4), date(2020, 3, 16))
    known = {day_of(d) for d in open_days([whole, late, early])}
    assert date(2021, 1, 1) in known  # before ``late`` began
    assert date(2022, 1, 3) not in known
    assert date(2020, 3, 16) not in known
    at = nodes(Plan([whole, late, early], [Deposit(FIRST, 100.0)], END, switch=Rhythm(0)))
    sales = [day_of(d) for d in at.days[at.sells]]
    # The first day, the last bar of ``early``, and the end; only the middle one is not free.
    assert sales == [date(2020, 3, 17), date(2021, 5, 4), END]
    assert at.free.tolist() == [True, False, True]
    # A stock whose last bar is a few days before the end is sold at the end, as in a Market plan.
    ending = nodes(Plan([bars(FIRST, date(2022, 5, 27))], [Deposit(FIRST, 1.0)], END))
    assert date(2022, 5, 27) not in [day_of(d) for d in ending.days]


def test_deposits_on_their_days_and_after_the_fee() -> None:
    plan = Plan(
        [bars(date(2020, 1, 1), END)],
        [Deposit(date(2020, 5, 2), 50.0), Deposit(FIRST, 100.0), Deposit(FIRST, 20.0)],
        END,
        Rhythm(0, deposits=True),
        Rhythm(0),
    )
    at = nodes(replace(plan, fees=replace(plan.fees, deposit=0.1)))
    money = {day_of(d): m for d, m in zip(at.days, at.money, strict=True) if m}
    assert money == {FIRST: pytest.approx(108.0), date(2020, 5, 2): pytest.approx(45.0)}
    assert [day_of(d) for d in at.days[at.buys]] == [date(2020, 3, 16), date(2020, 5, 4)]


def test_the_days_of_decision_stay_when_the_money_moves() -> None:
    """When a plan decides with every deposit, a day the money moved to buys and sells nothing."""
    every = Rhythm(0, None, deposits=True)
    first, second, other = date(2016, 3, 15), date(2016, 6, 15), date(2016, 5, 4)
    plan = Plan(
        [bars(first, date(2016, 12, 30))],
        [Deposit(first, 100.0), Deposit(second, 100.0)], date(2016, 12, 30), every, every,
    )  # fmt: skip

    def decided(there: Plan) -> tuple[list[date], list[date]]:
        at = nodes(there)
        days = [day_of(d) for d in at.days]
        return [days[k] for k in at.buys], [days[k] for k in at.sells]

    assert decided(plan) == ([first, second], [first, second, plan.end])
    once = plan.moved([Deposit(first, 200.0)])
    assert decided(once) == decided(plan)
    assert decided(once.moved([Deposit(first, 100.0), Deposit(other, 100.0)])) == (
        [first, other, second], [first, second, plan.end],
    )  # fmt: skip
    # Before the money comes there is nothing to decide on.
    late = plan.moved([Deposit(other, 200.0)])
    assert decided(late) == ([other, second], [other, second, plan.end])


def test_what_is_refused() -> None:
    a = bars(date(2020, 1, 1), END)
    with pytest.raises(PlanError, match="at least one"):
        nodes(Plan([a], [], END))
    with pytest.raises(PlanError, match="at least one"):
        nodes(Plan([], [Deposit(FIRST, 1.0)], END))
    with pytest.raises(PlanError, match="positive"):
        nodes(Plan([a], [Deposit(FIRST, 0.0)], END))
    with pytest.raises(PlanError, match="after the last deposit"):
        nodes(Plan([a], [Deposit(END, 1.0)], END))
    with pytest.raises(PlanError, match="No stock has data after 2022-06-01") as late:
        nodes(Plan([a], [Deposit(FIRST, 1.0)], date(2022, 6, 9)))
    assert (late.value.field, late.value.fix) == ("sell", END)
    assert day_of(nodes(Plan([a], [Deposit(FIRST, 1.0)], date(2022, 6, 8))).days[-1]).day == 8
