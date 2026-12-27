"""The hindsight search (MX1) against its scalar model, on every date and every route: the legs at
rtol=1e-9 on the four tax bases, with and without the currency, fees and dividends; the dates; and
the final sum against the best of every possible route."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight import legs as engine
from app.hindsight.dates import nodes
from app.hindsight.route import find
from app.hindsight.spec import Cash, Plan, Rhythm
from app.planner.deposits import Deposit, day_number
from app.planner.market import Fees, TaxBase, Taxes
from tests.golden.hindsight_model import cut, golden_dates, golden_leg, golden_search, world

FIRST = date(2016, 3, 17)
FEES = Fees(buy=0.0008, sell=0.0006, management=0.006)


@pytest.mark.parametrize("base", list(TaxBase))
@pytest.mark.parametrize("currency", [True, False])
def test_every_leg(base: TaxBase, currency: bool) -> None:
    assets, cpi = world(3, 3, FIRST, 1.6)
    assets[0] = replace(assets[0], withheld=0.3)  # above Israel's rate: it is what is lost
    if not currency:
        assets = [replace(a, fx=np.ones(len(a.days))) for a in assets]
    first, end = day_number(FIRST), day_number(date(2017, 9, 30))  # a Saturday, and a month end
    taxes = Taxes(base=base)
    days = np.unique([first, *range(first + 3, end, 23), first + 13, first + 14, end])
    every = np.arange(len(days))
    done = 0
    for a in assets:
        got = engine.legs(a, days, every, every, fees=FEES, taxes=taxes, cpi=cpi)
        for i in every:
            for j in every:
                net, loss = golden_leg(
                    a, int(days[i]), int(days[j]), end=end, buy=FEES.buy, sell=FEES.sell,
                    management=FEES.management, gains=taxes.gains, dividend=taxes.dividend,
                    base=base, cpi=cpi,
                )  # fmt: skip
                assert got.net[i, j] == pytest.approx(net, rel=1e-9, abs=1e-12)
                assert got.loss[i, j] == pytest.approx(loss, rel=1e-9, abs=1e-12)
                done += net > 0
    assert done > 300


#: (seed, stocks, years, the plan: its stocks, deposits and end are the test's)
BLANK = Plan([], [], FIRST, fees=FEES)
PLANS = [
    (1, 3, 3.2, BLANK),
    (2, 2, 2.6, replace(BLANK, buy=Rhythm(6, 7), switch=Rhythm(6, 7), conversion=0.004)),
    (3, 3, 2.4, replace(BLANK, buy=Rhythm(6, None), switch=Rhythm(12, None),
                        taxes=Taxes(base=TaxBase.LAW))),
    (4, 2, 2.2, replace(BLANK, buy=Rhythm(0, deposits=True), switch=Rhythm(6, 1),
                        cash=Cash(0.04, deposit=True))),
    (5, 3, 3.1, replace(BLANK, buy=Rhythm(5, 4), switch=Rhythm(10, 4), least_months=9,
                        most_months=21)),
    (6, 2, 2.9, replace(BLANK, buy=Rhythm(6, 2), switch=Rhythm(6, 2), cash=Cash(0.001),
                        conversion=0.01)),
    (7, 3, 2.3, replace(BLANK, buy=Rhythm(6, 1), switch=Rhythm(0),
                        fees=replace(FEES, deposit=0.01))),
    (9, 2, 3.4, replace(BLANK, buy=Rhythm(12), switch=Rhythm(12), most_months=12)),
    (10, 2, 3.4, replace(BLANK, buy=Rhythm(12), switch=Rhythm(6), least_months=12,
                         taxes=Taxes(base=TaxBase.REAL))),
    (8, 3, 3.0, replace(BLANK, buy=Rhythm(8, 11), switch=Rhythm(8, 11),
                        taxes=Taxes(base=TaxBase.CURRENCY))),
]  # fmt: skip


@pytest.mark.parametrize(("seed", "count", "years", "terms"), PLANS)
def test_the_search_against_every_route(seed: int, count: int, years: float, terms: Plan) -> None:
    assets, cpi = world(seed, count, FIRST, years)
    end = date.fromordinal(FIRST.toordinal() + int(years * 365.25) - 6)
    # One stock starts late and one stops early, but for a plan of two.
    if count == 3:
        assets[1] = cut(assets[1], 140, None)
        assets[2] = cut(assets[2], 0, -170)
    deposits = [
        Deposit(FIRST, 5000.0),
        Deposit(date(2016, 9, 3), 800.0),  # a Saturday
        Deposit(date(2017, 5, 31), 1700.0),
    ]
    plan = replace(terms, assets=assets, deposits=deposits, end=end)
    _same_dates(plan)
    found = find(plan, cpi)
    assert found.final == pytest.approx(golden_search(plan, cpi), rel=1e-9)
    assert found.bound is not None
    assert found.bound >= found.final


def _same_dates(plan: Plan) -> None:
    at, expected = nodes(plan), golden_dates(plan)
    assert dict(zip(at.days[at.buys].tolist(), at.buys_for.tolist(), strict=True)) == expected.buys
    sells = dict(zip(at.days[at.sells].tolist(), at.sells_for.tolist(), strict=True))
    free = set(at.days[at.sells[at.free]].tolist())
    assert {d: named for d, named in sells.items() if d in free} == expected.sells
    assert set(sells) - free == set(expected.stops) - free


@pytest.mark.parametrize("first", [date(2016, 1, 1), date(2016, 7, 1), date(2016, 7, 2), FIRST])
@pytest.mark.parametrize("month", [None, 1, 7])
def test_the_dates_of_every_rhythm(first: date, month: int | None) -> None:
    assets, _ = world(3, 3, date(2015, 12, 1), 5)
    deposits = [
        Deposit(first, 1.0),
        Deposit(date(2017, 1, 1), 1.0),
        Deposit(date(2018, 6, 30), 1.0),
    ]
    for end in (date(2020, 1, 1), date(2020, 1, 2), date(2020, 7, 5)):
        for every in (0, 1, 5, 6, 12, 24):
            plan = Plan(assets, deposits, end, Rhythm(every, month), Rhythm(every, month, True))
            _same_dates(plan)


def test_a_decision_that_waits_past_the_end_is_the_end() -> None:
    """1 July 2017 is a Saturday and the plan ends on the Sunday."""
    assets, _ = world(3, 2, date(2015, 12, 1), 3)
    plan = Plan(assets, [Deposit(FIRST, 1.0)], date(2017, 7, 2), Rhythm(12, 7), Rhythm(12, 7))
    _same_dates(plan)
    at = nodes(plan)
    assert (int(at.days[-1]), len(at.buys)) == (day_number(plan.end), 2)
    assert at.sells_for[-1] == day_number(date(2017, 7, 1))
