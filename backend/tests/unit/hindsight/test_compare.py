"""The same plan with one thing changed (MX5): the ladder never goes down, every rhythm and month is
the plan asked by itself, a cost or a limit removed never leaves less, and one sum is one sum."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest

from app.api.jobs import Cancelled
from app.hindsight import compare
from app.hindsight.replay import replay
from app.hindsight.search import search
from app.hindsight.spec import Limits, Plan, Rhythm
from app.planner.deposits import Deposit, add_months
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees
from tests.unit.hindsight.test_search import COUNT, plan_of


def quiet(_: float) -> None: ...


def short(seed: int, limits: Limits) -> tuple[Plan, CpiPath]:
    """The first two years, so that many runs take little."""
    plan, cpi = plan_of(seed, limits)
    return replace(plan, end=date(2016, 12, 5), deposits=plan.deposits[::3][:7]), cpi


def alone(plan: Plan, cpi: CpiPath) -> float:
    route = search(plan, cpi, quiet)
    return replay(plan, route.orders, cpi, targets=route.targets).final


@pytest.mark.parametrize("seed", range(6))
def test_the_ladder_never_goes_down(seed: int) -> None:
    """Whatever the plan's own rhythm and limits are, and with stocks that join and stop."""
    limits = [Limits(), Limits(switches=1), Limits(apart=7)][seed % 3]
    plan, cpi = plan_of(seed, limits)
    plan = replace(plan, buy=Rhythm(12, 1))
    equal, one, each, switched = rows = compare.ladder(plan, cpi, quiet)
    assert [r.key for r in rows] == ["equal", "one_stock", "each_deposit", "switches"]
    assert max(equal.done.final, one.done.final) <= each.done.final <= switched.done.final
    assert len({x.asset for x in one.done.actions if x.kind == "buy"}) == 1
    # Nothing is sold before the end but a stock that stops trading.
    stops = {int(a.days[-1]) for a in plan.assets} | {int(each.done.days[-1])}
    for row in (equal, one, each):
        sold = {x.day for x in row.done.actions if x.kind == "sell" and x.asset >= 0}
        assert sold <= stops


def test_a_plan_that_never_switches_has_no_rung_for_it() -> None:
    plan, cpi = plan_of(0, Limits(), switch=Rhythm(0))
    assert [r.key for r in compare.ladder(plan, cpi, quiet)][-1] == "each_deposit"


def test_a_rung_keeps_what_the_one_before_it_left(monkeypatch: pytest.MonkeyPatch) -> None:
    """A search that did worse than an earlier rung does not lower the ladder."""
    plan, cpi = plan_of(0, Limits())
    good = compare.ladder(plan, cpi, quiet)
    run = compare._run  # pyright: ignore[reportPrivateUsage]

    def poor(there: Plan, cpi: CpiPath, tick: compare.Tick):  # noqa: ANN202
        route, done = run(there, cpi, tick)
        return route, replace(done, final=1.0) if there.switch.every else done

    monkeypatch.setattr(compare, "_run", poor)
    assert compare.ladder(plan, cpi, quiet)[-1].done.final == good[-2].done.final


def test_every_rhythm_and_month_is_the_plan_asked_by_itself() -> None:
    plan, cpi = short(3, Limits("range", (0.0,) * COUNT, (0.4,) * COUNT))
    rows = compare.often(plan, cpi, quiet)
    assert len(rows) == 2 * (12 + 12 + 6 + 3 + 1)
    by = {(r.key, r.month, r.switches): r.done.final for r in rows}
    for every, month, switches in ((12, 5, True), (6, 4, False), (3, 2, True), (24, 9, True)):
        rhythm = Rhythm(every, month)
        there = replace(plan, buy=rhythm, switch=rhythm if switches else Rhythm(0))
        assert by[str(every), month, switches] == pytest.approx(alone(there, cpi), rel=1e-12)
    # The plan's own row is among them.
    assert by["6", 1, True] == pytest.approx(alone(plan, cpi), rel=1e-12)


def test_a_rhythm_keeps_the_days_of_the_deposits() -> None:
    """A plan that buys with every deposit does so at every rhythm: its own row is there."""
    plan, cpi = short(1, Limits(invested=True))
    plan = replace(plan, buy=Rhythm(12, 1, deposits=True), switch=Rhythm(12, 1))
    rows = {(r.key, r.month, r.switches): r.done for r in compare.often(plan, cpi, quiet)}
    assert rows["12", 1, True].final == pytest.approx(alone(plan, cpi), rel=1e-12)
    bought = {x.day for x in rows["24", 5, False].actions if x.kind == "buy"}
    assert len(bought) == len(plan.deposits)


def test_a_heavy_search_has_one_month_and_the_best_days_none() -> None:
    plan, cpi = short(0, Limits("best", (0.0,) * COUNT, (0.4,) * COUNT))
    plan = replace(plan, buy=Rhythm(6, 3), switch=Rhythm(6, 3))
    rows = compare.often(plan, cpi, quiet)
    assert [(r.key, r.month) for r in rows] == [
        (str(e), 3) for _ in range(2) for e in compare.RHYTHMS
    ]
    plan, cpi = short(0, Limits(apart=9))
    rows = compare.often(plan, cpi, quiet)
    assert [(r.key, r.month, r.switches) for r in rows] == [
        (str(e), None, s) for s in (True, False) for e in compare.RHYTHMS
    ]


@pytest.mark.parametrize("seed", range(4))
@pytest.mark.parametrize(
    "limits",
    [Limits(), Limits("range", (0.05,) * COUNT, (0.4,) * COUNT), Limits(switches=1),
     Limits("best", (0.0,) * COUNT, (0.4,) * COUNT, keep="always"), Limits(standing=True)],
    ids=["none", "range", "switches", "best", "standing"],
)  # fmt: skip
def test_a_cost_or_a_limit_removed_never_leaves_less(seed: int, limits: Limits) -> None:
    plan, cpi = short(seed, limits)
    plan = replace(plan, fees=Fees(0.01, 0.002, 0.001, 0.006, 5.0), conversion=0.003,
                   least_commission=2.0)  # fmt: skip
    own, *rows = compare.costs(plan, cpi, quiet)
    assert own.key == "plan"
    assert own.done.final == pytest.approx(alone(plan, cpi), rel=1e-12)
    names = [r.key for r in rows]
    assert names[:6] == [
        "deposit_fee", "commissions", "management", "monthly", "conversion", "taxes",
    ]  # fmt: skip
    assert names[-1] == "all_costs"
    for row in rows:
        if row.key != "standing":
            assert row.done.final >= own.done.final, row.key
    steps = rows[-1].done.steps
    for cost in ("deposit_fee", "commission", "management", "monthly", "conversion", "gains_tax"):
        assert steps[cost].sum() == 0.0


def test_only_what_the_plan_has_is_removed() -> None:
    plan, cpi = plan_of(0, Limits(stocks=2))
    plan = replace(plan, fees=Fees(), least_months=6, whole_shares=True)
    dollar = replace(plan, assets=[replace(a, fx=np.ones(len(a.days))) for a in plan.assets])
    rows = compare.costs(plan, cpi, quiet, undollared=dollar)
    assert [r.key for r in rows] == [
        "plan", "whole_shares", "taxes", "stocks", "holding", "all_costs", "dollar",
    ]  # fmt: skip
    assert rows[-1].done.final == pytest.approx(alone(dollar, cpi), rel=1e-12)


def test_a_route_that_changed_is_said() -> None:
    """A commission of 20% keeps one stock; without it the account switches."""
    days = np.arange(16436, 16436 + 731, dtype=np.int64)
    ones = np.ones(len(days))
    half = np.arange(len(days)) < 365

    def stock(symbol: str, first: float, then: float) -> AssetData:
        close = 100 * np.exp(np.cumsum(np.where(half, first, then) / 365))
        return AssetData(symbol, 1.0, days, close, close, close, close, ones, ones)

    plan = Plan(
        [stock("A", 0.3, 0.0), stock("B", 0.0, 0.3)], [Deposit(date(2015, 1, 1), 1000.0)],
        date(2016, 12, 31), fees=Fees(buy=0.2, sell=0.2),
    )  # fmt: skip
    cpi = CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0]))
    changed = {r.key: r.changed for r in compare.costs(plan, cpi, quiet)}
    assert changed == {"plan": False, "commissions": True, "taxes": False, "all_costs": True}


def test_another_split_of_the_same_stocks_is_another_route() -> None:
    """Not a part that moved by less than half a percent, nor one whole share more."""
    plan, cpi = short(0, Limits("range", (0.0,) * COUNT, (0.4,) * COUNT))
    plan = replace(plan, deposits=[Deposit(d.day, 100 * d.amount) for d in plan.deposits])
    route = search(plan, cpi, quiet)
    own = replay(plan, route.orders, cpi)
    day = next(o.day for o in route.orders if o.share == pytest.approx(0.4))

    def moved(by: float, there: Plan = plan) -> bool:
        first, second = [k for k, o in enumerate(route.orders) if o.day == day][:2]
        orders = [*route.orders]
        orders[first] = replace(orders[first], share=orders[first].share - by)
        orders[second] = replace(orders[second], share=orders[second].share + by)
        other = replace(route, orders=orders)
        done = replay(there, orders, cpi)
        return compare._changed(other, done, route, own)  # pyright: ignore[reportPrivateUsage]

    assert not moved(0.0)
    assert not moved(0.002)
    assert moved(0.02)
    assert not moved(0.0, replace(plan, whole_shares=True))


def test_one_sum_put_in_every_way() -> None:
    plan, cpi = plan_of(2, Limits(invested=True))
    total = sum(d.amount for d in plan.deposits)
    rows = compare.schedules(plan, cpi, quiet)
    assert [r.key for r in rows] == ["0", "12", "6", "3", "1"]
    for row in rows:
        assert row.done.deposits.sum() == pytest.approx(total, rel=1e-12)
        put = row.done.deposits[row.done.deposits > 0]
        assert put == pytest.approx(put[0])
        assert row.done.deposits[0] > 0
    assert [int((r.done.deposits > 0).sum()) for r in rows] == [1, 5, 10, 20, 59]
    # Too short for a second yearly deposit: that way is the first one again, so it is left out.
    short = replace(plan, end=add_months(plan.deposits[0].day, 7), deposits=plan.deposits[:3])
    assert [r.key for r in compare.schedules(short, cpi, quiet)] == ["0", "6", "3", "1"]


def test_one_sum_is_switched_on_the_plan_s_own_days() -> None:
    """A plan that decides with every deposit goes on deciding on those days, however its sum is put
    in: as if a millionth of a shekel came on each of them."""
    every = Rhythm(0, None, deposits=True)
    plan, cpi = plan_of(0, Limits())
    plan = replace(plan, buy=every, switch=every)
    first, *others = plan.deposits
    total = sum(d.amount for d in plan.deposits)
    marks = [replace(d, amount=1e-6) for d in others]
    once = compare.schedules(plan, cpi, quiet)[0].done
    same = alone(replace(plan, deposits=[replace(first, amount=total), *marks]), cpi)
    assert once.final == pytest.approx(same, rel=1e-6)
    assert len({x.day for x in once.actions if x.kind == "sell"}) > 10


def test_the_best_days_switch_whenever_the_form_was_left_at_every_deposit() -> None:
    """Of the best days only whether one switches is asked of the calendar, not when."""
    plan, cpi = plan_of(1, Limits(apart=12))
    left = [
        [r.done.final for r in compare.ladder(replace(plan, switch=x), cpi, quiet)]
        for x in (Rhythm(12, 1), Rhythm(0, None, deposits=True))
    ]
    assert left[0] == left[1]
    assert left[1][-1] > left[1][-2] * 1.01


@pytest.mark.parametrize("of", [compare.ladder, compare.often, compare.costs, compare.schedules])
def test_the_share_done_rises_and_a_stop_is_heard(of) -> None:  # noqa: ANN001  # pyright: ignore
    plan, cpi = short(0, Limits())
    heard: list[float] = []
    of(plan, cpi, heard.append)
    assert heard == sorted(heard)
    assert 0.0 == heard[0] < heard[-1] <= 1.0

    def stop(done: float) -> None:
        if done > 0.3:
            raise Cancelled

    with pytest.raises(Cancelled):
        of(plan, cpi, stop)


def test_a_standing_order_buys_on_the_better_day_too() -> None:
    """A deposit that is moved is bought on its new day, by what the last decision chose: the day
    of the plan's first deposit counts wherever it goes."""
    plan, cpi = plan_of(0, Limits(standing=True))
    plan = replace(
        plan, buy=Rhythm(12, 1), switch=Rhythm(12, 1),
        deposits=[replace(d, amount=1000.0) for d in plan.deposits[:2]],
    )  # fmt: skip
    rows = {r.key: r.done for r in compare.timing(plan, cpi, lambda _: None)}
    assert rows["one_best"].final > rows["yours"].final * 1.01
    day = int(rows["one_best"].days[rows["one_best"].deposits > 0][0])
    assert day in {x.day for x in rows["one_best"].actions if x.kind == "buy"}
