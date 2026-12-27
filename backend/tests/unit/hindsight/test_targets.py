"""An account kept at its shares (MX4): worked by hand, against the Market plan's yearly rebalance,
and what must hold on every day a target acts on."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.hindsight.replay import Replay, replay
from app.hindsight.spec import CASH, Cash, Order, Plan, Target
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.market import Fees, TaxBase, Taxes
from tests.golden.hindsight_model import world
from tests.unit.hindsight.test_replay import FLAT, PLAIN, START, adds_up, path

END = date(2016, 1, 1)
UP = date(2015, 3, 1)
MID = date(2015, 6, 1)


def aim(day: date, *weights: float, sell: bool = False, band: float = 0.0) -> Target:
    """The stocks' shares; cash takes the rest."""
    return Target(day_number(day), (*weights, 1.0 - sum(weights)), sell, band)


def shares(done: Replay, day: date) -> list[float]:
    values = done.values[:, day_number(day) - int(done.days[0])]
    return (values / values.sum()).tolist()


#: Two stocks from 100: the first doubles in March, the second stays.
TWO = replace(
    PLAIN,
    assets=[path((START, 100.0), (UP, 200.0)), path((START, 100.0))],
    deposits=[Deposit(START, 10_000.0), Deposit(MID, 3_000.0)],
    end=END,
)


def test_new_money_goes_to_what_is_under_its_share() -> None:
    """10,000 / 5,000 and 3,000 more: all of it to the second, and nothing is sold."""
    done = replay(TWO, [], FLAT, targets=[aim(START, 0.5, 0.5), aim(MID, 0.5, 0.5)])
    assert shares(done, START) == pytest.approx([0.5, 0.5, 0.0])
    bought = [(x.asset, x.amount) for x in done.actions if x.kind == "buy"]
    assert bought == [(0, 5000.0), (1, 5000.0), (1, 3000.0)]
    assert not any(x.kind == "sell" and x.day < day_number(END) for x in done.actions)
    # 5,000 gained, a quarter of it taxed at the end.
    assert done.final == pytest.approx(18_000 - 1250)
    adds_up(done)


def test_more_new_money_than_the_gap_raises_both() -> None:
    plan = replace(TWO, deposits=[TWO.deposits[0], Deposit(MID, 7000.0)])
    done = replay(plan, [], FLAT, targets=[aim(START, 0.5, 0.5), aim(MID, 0.5, 0.5)])
    assert shares(done, MID) == pytest.approx([0.5, 0.5, 0.0])
    assert [x.amount for x in done.actions if x.kind == "buy"][2:] == pytest.approx([1000, 6000])


def test_a_rebalance_pays_its_tax_out_of_the_account() -> None:
    """10,000 / 5,000 and 3,000 in hand. Down to a level L the first sells 10,000 - L / 2, half of
    it gain, and pays an eighth of it: L = 18,000 - (10,000 - L / 2) / 8."""
    level = (18_000 - 1250) / (1 - 1 / 16)
    done = replay(TWO, [], FLAT, targets=[aim(START, 0.5, 0.5), aim(MID, 0.5, 0.5, sell=True)])
    assert shares(done, MID) == pytest.approx([0.5, 0.5, 0.0])
    k = day_number(MID) - day_number(START)
    assert done.values[:, k].sum() == pytest.approx(level)
    (sold,) = [x for x in done.actions if x.kind == "sell" and x.day == day_number(MID)]
    assert (sold.asset, sold.amount) == (0, pytest.approx(10_000 - level / 2))
    assert sold.tax == pytest.approx(sold.amount / 8)
    adds_up(done)


@pytest.mark.parametrize(("band", "sells"), [(0.16, True), (0.17, False)])
def test_a_band_sells_only_past_it(band: float, sells: bool) -> None:
    """Two thirds against a half is a sixth off."""
    targets = [aim(START, 0.5, 0.5), aim(MID, 0.5, 0.5, sell=True, band=band)]
    done = replay(TWO, [], FLAT, targets=targets)
    assert any(x.kind == "sell" and x.day == day_number(MID) for x in done.actions) == sells
    assert (shares(done, MID)[0] == pytest.approx(0.5)) == sells


def test_cash_has_a_share_too() -> None:
    """A third in each: when the first doubles, new money goes to the second and to cash alike."""
    third = 1 / 3
    done = replay(TWO, [], FLAT, targets=[aim(START, third, third), aim(MID, third, third)])
    k = day_number(MID) - day_number(START)
    assert done.values[:, k] == pytest.approx([20_000 * third, *[10_000 * third + 1500] * 2])
    back = [aim(START, third, third), aim(MID, third, third, sell=True)]
    done = replay(TWO, [], FLAT, targets=back)
    assert shares(done, MID) == pytest.approx([third] * 3)
    adds_up(done)


def test_whole_shares_come_near_and_nothing_is_lost() -> None:
    plan = replace(TWO, whole_shares=True, least_commission=3.0)
    done = replay(plan, [], FLAT, targets=[aim(START, 0.5, 0.5), aim(MID, 0.5, 0.5, sell=True)])
    assert shares(done, MID)[:2] == pytest.approx([0.5, 0.5], abs=0.02)
    units = [x.units for x in done.actions if x.kind == "buy" or x.asset == 0]
    assert all(u == pytest.approx(round(u)) for u in units)
    adds_up(done)


COSTS = {
    "plain": Fees(),
    "all of them": Fees(0.01, 0.002, 0.001, 0.01, 4.0),
}


@pytest.mark.parametrize("fees", COSTS.values(), ids=COSTS)
@pytest.mark.parametrize("base", list(TaxBase))
@pytest.mark.parametrize("conversion", [0.0, 0.01])
def test_the_shares_hold_and_every_shekel_has_a_name(
    fees: Fees, base: TaxBase, conversion: float
) -> None:
    """Four invented stocks, two in dollars, with every cost: a target that sells leaves its very
    shares, one that does not leaves no stock under another's level that money could still raise."""
    assets, cpi = world(5, 4, START, 4.0)
    weights = (0.4, 0.1, 0.25, 0.15)
    days = assets[0].days
    dates = [date.fromordinal(date(1970, 1, 1).toordinal() + int(d)) for d in days[40:900:86]]
    plan = Plan(
        assets, [Deposit(add_months(date(2015, 1, 2), k), 1000.0) for k in range(44)],
        date(2018, 12, 3), fees=fees, conversion=conversion, taxes=Taxes(base=base),
        cash=Cash(0.03),
    )  # fmt: skip
    common = set.intersection(*(set(a.days.tolist()) for a in assets))
    dates = [d for d in dates if day_number(d) in common]
    assert len(dates) > 6
    done = replay(plan, [], cpi, targets=[aim(d, *weights, sell=True) for d in dates])
    for d in dates:
        assert shares(done, d) == pytest.approx([*weights, 0.1], abs=1e-9)
    adds_up(done)
    kept = replay(plan, [], cpi, targets=[aim(d, *weights) for d in dates])
    sold = [x for x in kept.actions if x.kind == "sell" and x.day < day_number(plan.end)]
    assert not [x for x in sold if x.asset != CASH] or fees.monthly
    adds_up(kept)
    for d in dates:
        today = {x.asset for x in kept.actions if x.kind == "buy" and x.day == day_number(d)}
        level = np.array(shares(kept, d)) / [*weights, 0.1]
        assert all(level[a] <= level.min() * (1 + 1e-9) for a in today)


def test_shares_of_one_purchase_are_orders() -> None:
    """The same first day by a target and by orders with shares."""
    end = day_number(END)
    first = day_number(START)
    plan = replace(TWO, deposits=TWO.deposits[:1], fees=Fees(buy=0.002, sell=0.001))
    by_order = replay(
        plan, [Order(first, 0, end, share=0.7), Order(first, 1, end, share=0.3)], FLAT
    )
    by_target = replay(plan, [], FLAT, targets=[aim(START, 0.7, 0.3)])
    assert by_target.final == pytest.approx(by_order.final, rel=1e-12)
