"""The line a graph is drawn from and the net profit between deposits (MX3b)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from itertools import pairwise

import numpy as np
import pytest

from app.hindsight import line
from app.hindsight.line import MONTHS, Cut, drawn, stretches
from app.hindsight.replay import Replay, replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Cash, Order, Plan, Rhythm
from app.planner.deposits import EPOCH, Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import Fees, TaxBase, Taxes
from tests.golden.hindsight_model import world
from tests.unit.hindsight.test_summary import CPI, END, START, grows, held

CUTS: tuple[Cut, ...] = ("deposits", "month", "quarter", "year")
FIRST = date(2016, 3, 17)


@pytest.fixture(scope="module")
def many() -> tuple[Replay, CpiPath]:
    """A route of three stocks with every cost, the law's tax and deposits on many days."""
    assets, cpi = world(3, 3, FIRST, 3.4)
    days = [FIRST, date(2016, 3, 18), *(add_months(date(2016, 5, 31), 5 * k) for k in range(7))]
    plan = Plan(
        assets, [Deposit(d, 1000.0 * (k + 1)) for k, d in enumerate(days)], date(2019, 7, 1),
        Rhythm(6, 7), Rhythm(6, 7), Fees(0.01, 0.0008, 0.0006, 0.006, 3.0), conversion=0.002,
        taxes=Taxes(base=TaxBase.LAW), cash=Cash(0.03),
    )  # fmt: skip
    return replay(plan, find(plan, cpi).orders, cpi), cpi


@pytest.mark.parametrize("by", CUTS)
def test_the_stretches_add_up(many: tuple[Replay, CpiPath], by: Cut) -> None:
    done, cpi = many
    rows = stretches(done, cpi, by)
    level = cpi.at(done.days) / float(cpi.at(int(done.days[0])))
    put = float(done.deposits.sum())
    assert sum(r.profit for r in rows) == pytest.approx(done.final - put, rel=1e-9)
    assert sum(r.put for r in rows) == pytest.approx(put)
    real = done.final / level[-1] - (done.deposits / level).sum()
    assert sum(r.real for r in rows) == pytest.approx(real, rel=1e-9)
    assert (rows[0].start, rows[-1].end) == (0.0, done.final)
    assert (rows[0].since, rows[-1].until) == (done.days[0], done.days[-1])
    for before, after in pairwise(rows):
        assert after.start == before.end
        assert after.since - before.until == (0 if by == "deposits" else 1)
    for r in rows:
        assert r.profit == pytest.approx(r.end - r.start - r.put, abs=1e-6)
        assert r.change == pytest.approx(r.profit / (r.start + r.put))


@pytest.mark.parametrize("by", CUTS)
def test_a_stretch_by_hand(many: tuple[Replay, CpiPath], by: Cut) -> None:
    """Each one again from the replay's own days, one after another."""
    done, cpi = many
    groups: list[list[int]] = []
    last: object = None
    for d, day in enumerate(done.days.tolist()):
        at = EPOCH.fromordinal(EPOCH.toordinal() + day)
        key: object = (at.year, (at.month - 1) // MONTHS.get(by, 1))
        if by == "deposits":
            key = last if done.deposits[d] == 0.0 else d
        if key != last:
            groups.append([])
            last = key
        groups[-1].append(d)
    rows = stretches(done, cpi, by)
    assert [r.since for r in rows] == [done.days[g[0]] for g in groups]
    worth = 0.0
    for r, g in zip(rows, groups, strict=True):
        after = g[-1] + 1
        end = (
            done.net[-1]
            if after == len(done.days)
            else (done.before[after] if by == "deposits" else done.net[g[-1]])
        )
        assert r.put == pytest.approx(done.deposits[g].sum())
        assert r.profit == pytest.approx(end - worth - done.deposits[g].sum(), abs=1e-6)
        days = done.values[:, g].sum(axis=1)
        named = {k % len(days) for k in r.held}
        assert named == {k for k in range(len(days)) if days[k] > 0.01 * days.sum()}
        assert [days[k] for k in r.held] == sorted((days[k] for k in r.held), reverse=True)
        worth = float(end)


def test_ten_percent_a_year_and_the_day_of_the_deposit() -> None:
    """A stock that grows 10% a year: each stretch grows by its own days, whatever came in."""
    years = (day_number(END) - day_number(START)) / 365.25
    second = date(2016, 1, 1)
    asset = grows((START, 100.0), (END, 100.0 * 1.1**years))
    done = held(asset, [Deposit(START, 1000.0), Deposit(second, 5000.0)])
    a, b = stretches(done, CPI, "deposits")
    one = (day_number(second) - day_number(START)) / 365.25
    assert (a.start, a.put, a.end) == pytest.approx((0.0, 1000.0, 1000 * 1.1**one))
    assert (b.start, b.put) == pytest.approx((a.end, 5000.0))
    assert a.change == pytest.approx(1.1**one - 1)
    assert b.change == pytest.approx(1.1 ** (years - one) - 1)
    assert b.real_change == pytest.approx((1.1 / 1.03) ** (years - one) - 1)
    assert a.held == b.held == [0]


def test_money_in_cash_is_named_and_a_day_of_it_is_not() -> None:
    asset = grows((START, 100.0), (END, 130.0))
    plan = Plan([asset], [Deposit(START, 1000.0)], END, fees=Fees(), taxes=Taxes(gains=0.0),
                cash=Cash(0.0))  # fmt: skip
    first, day, half, end = (
        day_number(d) for d in (START, date(2015, 1, 3), date(2016, 7, 1), END)
    )
    orders = [Order(first, CASH, day), Order(day, 0, half), Order(half, CASH, end)]
    by_year = stretches(replay(plan, orders, CPI), CPI, "year")
    assert [r.held for r in by_year] == [[0], [CASH, 0], [CASH], [CASH]]
    assert by_year[-1].since == by_year[-1].until == end  # 1 January 2018, a day of its own
    assert (by_year[2].profit, by_year[2].change) == (0.0, 0.0)


def test_a_short_plan_is_drawn_from_every_day(many: tuple[Replay, CpiPath]) -> None:
    done, _ = many
    assert drawn(done, ()).tolist() == list(range(len(done.days)))


def test_a_long_plan_keeps_its_falls_its_tops_and_every_row(
    many: tuple[Replay, CpiPath], monkeypatch: pytest.MonkeyPatch
) -> None:
    done, _ = many
    monkeypatch.setattr(line, "PARTS", 40)
    decided = int(done.days[501])  # a decision that did nothing has a row too
    at = drawn(done, {decided, *(x.day for x in done.actions)})
    assert (np.diff(at) > 0).all()
    assert (at[0], at[-1]) == (0, len(done.days) - 1)
    kept = set(at.tolist())
    acted = {x.day - int(done.days[0]) for x in done.actions}
    assert acted | {500, 501} <= kept
    assert {max(d - 1, 0) for d in acted} <= kept
    assert len(at) <= 2 * 40 + 2 * len(acted) + 4
    assert int(np.argmin(done.net)) in kept
    assert int(np.argmax(done.net)) in kept
    # Nowhere does the drawn line leave the days between two kept ones: they lie inside its parts.
    spans = np.linspace(0, len(done.days), 41).astype(int)
    for a, b in pairwise(spans):
        inside = done.net[[k for k in at if a <= k < b]]
        assert (inside.min(), inside.max()) == (done.net[a:b].min(), done.net[a:b].max())


def test_a_switch_moves_the_net_line_by_its_commissions_alone() -> None:
    """A tripled stock is sold for another on a day no price moves: its tax was off the line before
    the sale, so what the line loses is the purchase's commission and the next sale's, less the
    tax that they save."""
    day = date(2016, 7, 1)
    flat = date(2016, 6, 1)
    grown = grows((START, 100.0), (flat, 300.0), (END, 300.0))
    other = replace(grows((START, 50.0), (END, 50.0)), symbol="B")
    plan = Plan(
        [grown, other], [Deposit(START, 1000.0)], END, fees=Fees(buy=0.0008, sell=0.0006),
        taxes=Taxes(gains=0.25), cash=Cash(0.0),
    )  # fmt: skip
    first, switch, end = (day_number(d) for d in (START, day, END))
    done = replay(plan, [Order(first, 0, switch), Order(switch, 1, end)], CPI)
    d = switch - first
    assert done.values[0, d - 1] == pytest.approx(3000, rel=1e-3)
    assert (done.values[0, d], done.values[1, d - 1]) == (0.0, 0.0)
    lost = 1 - 0.9994 / 1.0008
    assert done.net[d] / done.net[d - 1] == pytest.approx(1 - 0.75 * lost)
    assert done.net[d - 1] == pytest.approx(done.net[d - 20])


def test_a_plan_that_ends_with_its_year() -> None:
    asset = grows((START, 100.0), (END, 130.0))
    done = held(asset, [Deposit(START, 1000.0)], end=date(2016, 12, 31))
    rows = stretches(done, CPI, "year")
    assert [(r.since, r.until) for r in rows] == [
        (day_number(date(y, 1, 1)), day_number(date(y, 12, 31))) for y in (2015, 2016)
    ]
    assert replace(rows[0], held=[]) != replace(rows[1], held=[])
