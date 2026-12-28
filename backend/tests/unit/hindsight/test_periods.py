"""Other periods and better days (MX6): a period is the plan asked by itself, only what has prices
is run, and no day of deposit leaves more than the one picked."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pytest

from app.hindsight import compare, periods
from app.hindsight.dates import open_days
from app.hindsight.replay import Replay, replay
from app.hindsight.search import search
from app.hindsight.spec import CASH, Limits, Plan, Rhythm
from app.hindsight.summary import summarise
from app.hindsight.timing import best_days, in_shekels, worth
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import PlanError
from tests.unit.hindsight.test_search import COUNT, plan_of


def quiet(_: float) -> None: ...


def alone(plan: Plan, cpi: CpiPath) -> Replay:
    route = search(plan, cpi, quiet)
    return replay(plan, route.orders, cpi, targets=route.targets)


def sparse(seed: int, limits: Limits | None = None) -> tuple[Plan, CpiPath]:
    """A deposit every half year, bought on its day."""
    plan, cpi = plan_of(seed, limits or Limits())
    return replace(
        plan, deposits=plan.deposits[::6], buy=replace(plan.buy, deposits=True)
    ), cpi  # fmt: skip


@pytest.mark.parametrize("seed", [0, 1, 3, 4])
def test_a_shekel_is_worth_what_the_whole_plan_leaves_it(seed: int) -> None:
    """Of one deposit on a day the search has only that shekel: fees, tax base, conversion and
    stocks that join or stop."""
    plan, cpi = sparse(seed)
    plan = replace(plan, buy=Rhythm(6, 1, deposits=True))
    known = open_days(plan.assets)
    first, end = day_number(plan.deposits[0].day), day_number(plan.end)
    days = known[(known >= first) & (known < end)][5::97]
    left = worth(plan, cpi, days)
    bought = 0
    for day, value in zip(days.tolist(), (1000.0 * left).tolist(), strict=True):
        route = search(
            replace(plan, deposits=[Deposit(EPOCH + timedelta(days=day), 1000.0)]), cpi, quiet
        )
        if route.orders[0].asset == CASH:  # it had better wait in the plan for the calendar
            assert route.final >= value * (1.0 - 1e-9)
        else:
            bought += 1
            assert route.final == pytest.approx(value, rel=1e-9)
    assert bought > 3


@pytest.mark.parametrize("seed", range(6))
def test_no_day_leaves_more_than_the_one_picked(seed: int) -> None:
    plan, cpi = sparse(seed)
    each, one = best_days(plan, cpi)
    total = sum(d.amount for d in plan.deposits)
    known = open_days(plan.assets)
    first, end = day_number(plan.deposits[0].day), day_number(plan.end)
    known = known[(known >= first) & (known < end)]

    def left(day: int) -> float:
        there = replace(plan, deposits=[Deposit(EPOCH + timedelta(days=day), total)])
        return search(there, cpi, quiet).final

    best = left(day_number(one[0].day))
    assert best >= max(left(int(d)) for d in known[::50]) * (1.0 - 1e-9)
    # Put off until the next one comes, never before its own day, and the same sums.
    days = [d.day for d in plan.deposits]
    for k, (own, moved) in enumerate(zip(plan.deposits, each, strict=True)):
        assert own.day <= moved.day < (days[k + 1] if k + 1 < len(days) else plan.end)
        assert moved.amount == own.amount
    assert sum(d.amount for d in one) == pytest.approx(total)


@pytest.mark.parametrize(
    "limits",
    [Limits(), Limits("range", (0.0,) * COUNT, (0.4,) * COUNT), Limits(switches=1),
     Limits(standing=True), Limits("fixed", (0.2,) * COUNT, keep="money")],
    ids=["none", "range", "switches", "standing", "fixed"],
)  # fmt: skip
def test_better_days_never_leave_less(limits: Limits) -> None:
    plan, cpi = sparse(2, limits)
    plan = replace(plan, buy=replace(plan.buy, deposits=False))
    rows = {r.key: r.done for r in compare.timing(plan, cpi, quiet)}
    assert rows["yours"].final == pytest.approx(alone(plan, cpi).final, rel=1e-12)
    own = rows["yours" if limits.standing else "on_the_day"]
    assert ("on_the_day" in rows) is not limits.standing
    assert own.final >= rows["yours"].final
    assert min(rows["each_best"].final, rows["one_best"].final) >= own.final
    put = [r.deposits.sum() for r in rows.values()]
    assert put == pytest.approx([put[0]] * len(put))


def test_the_best_days_of_trade_have_no_better_deposits() -> None:
    plan, cpi = sparse(0, Limits(apart=9))
    assert [r.key for r in compare.timing(plan, cpi, quiet)] == ["yours"]


def test_a_deposit_in_dollars_is_worth_the_rate_of_its_new_day() -> None:
    plan, cpi = sparse(0)

    def rate(days: IntArray) -> FloatArray:
        return 3.0 + (days - 16_000) / 1_000.0

    paid = np.array([day_number(d.day) for d in plan.deposits], dtype=np.int64)
    plan = replace(
        plan,
        deposits=[
            Deposit(d.day, 100.0 * r) for d, r in zip(plan.deposits, rate(paid), strict=True)
        ],
    )
    each, one = best_days(plan, cpi, rate)
    for d in each:
        assert d.amount / rate(np.array([day_number(d.day)]))[0] == pytest.approx(100.0)
    on = rate(np.array([day_number(one[0].day)]))[0]
    assert one[0].amount / on == pytest.approx(100.0 * len(paid))
    assert best_days(plan, cpi, in_shekels)[0] != each


def moving(plan: Plan, cpi: CpiPath) -> periods.At:
    def at(shift: int, end: date) -> tuple[Plan, CpiPath]:
        put = [Deposit(add_months(d.day, shift), d.amount) for d in plan.deposits]
        return replace(plan, deposits=[d for d in put if d.day < end], end=end), cpi

    return at


def test_each_period_is_the_plan_asked_by_itself() -> None:
    plan, cpi = sparse(1)
    plan = replace(plan, end=date(2017, 12, 5), deposits=plan.deposits[:6])
    known = date(2019, 12, 31)
    spans = periods.map_spans(plan, known)
    first = plan.deposits[0].day
    assert all(s.end == add_months(s.start, 12 * (s.years or 0)) <= known for s in spans)
    assert {s.shift % 12 for s in spans} == {0}
    assert 0 in {s.shift for s in spans}
    at, heard = moving(plan, cpi), list[float]()
    found = periods.run(at, spans, heard.append)[0]
    assert [x.span for x in found] == spans
    assert heard == sorted(heard)
    for x in found[::4]:
        there = at(x.span.shift, x.span.end)[0]
        done = alone(there, cpi)
        assert x.route.final == pytest.approx(done.final, rel=1e-12)
        s = summarise(done, cpi)
        assert (x.route.yearly, x.route.yearly_real) == pytest.approx((s.yearly, s.yearly_real))
        assert x.trading == sum(a.days[0] <= day_number(x.span.start) <= a.days[-1]
                                for a in plan.assets)  # fmt: skip
    # The plan's own length from every month: its own start is one, and equals the plan.
    own = periods.start_spans(plan, known)
    assert [s.shift for s in own] == [*range(own[0].shift, own[-1].shift + 1)]
    (here,) = periods.run(at, [s for s in own if s.shift == 0], quiet)[0]
    assert (here.span.start, here.span.end) == (first, plan.end)
    assert here.route.final == pytest.approx(alone(plan, cpi).final, rel=1e-12)


def test_only_periods_with_prices_and_not_too_many(monkeypatch: pytest.MonkeyPatch) -> None:
    plan, _ = sparse(0)
    plan = replace(plan, end=date(2016, 12, 5), deposits=plan.deposits[:3])
    known = date(2019, 12, 31)
    opens = min(int(a.days[0]) for a in plan.assets)
    own = periods.start_spans(plan, known)
    assert min(day_number(s.start) for s in own) >= opens
    assert max(s.end for s in own) <= known
    monkeypatch.setattr(periods, "MOST_STARTS", 10)
    few = periods.start_spans(plan, known)
    assert 5 <= len(few) <= 10
    assert 0 in {s.shift for s in few}
    # A search that takes long: fewer of them.
    heavy = replace(plan, limits=Limits("best", (0.0,) * COUNT, (0.4,) * COUNT))
    assert len(periods.start_spans(heavy, known)) <= periods.FEW_STARTS
    assert {s.shift % 24 for s in periods.map_spans(heavy, known)} == {0}
    assert {s.years for s in periods.map_spans(heavy, known)} <= {*periods.FEW_LENGTHS}


def test_a_start_needs_a_rate_and_an_index() -> None:
    """Months that cannot run would only make the ones that can fewer."""
    plan, _ = sparse(0)
    plan = replace(plan, end=date(2016, 12, 5), deposits=plan.deposits[:3])
    known, abroad = date(2019, 12, 31), plan.assets[0]
    from_ = int(abroad.days[200])
    unknown = replace(abroad, fx=np.where(abroad.days < from_, np.nan, 3.5))
    dollar = replace(plan, assets=[unknown, *plan.assets[1:]])
    first = min(day_number(s.start) for s in periods.start_spans(dollar, known))
    assert from_ <= first < from_ + 31
    later = min(day_number(s.start) for s in periods.map_spans(plan, known, since=from_))
    assert from_ <= later < from_ + 366


def test_a_period_that_cannot_run_is_left_out() -> None:
    plan, cpi = sparse(0)
    at = moving(plan, cpi)

    def some(shift: int, end: date) -> tuple[Plan, CpiPath]:
        if shift:
            raise PlanError("No index before 1994")
        return at(shift, end)

    spans = periods.map_spans(plan, date(2019, 12, 31))
    found, left_out = periods.run(some, spans, quiet)
    assert {x.span.shift for x in found} == {0}
    assert {why for _, why in left_out} == {"No index before 1994"}
    assert len(found) + len(left_out) == len(spans)


def test_the_plans_own_start_is_on_the_map_however_old_it_is() -> None:
    plan, _ = sparse(0)
    known = add_months(plan.deposits[0].day, 12 * 30)
    for limits in (Limits(), Limits(apart=6)):
        shifts = {s.shift for s in periods.map_spans(replace(plan, limits=limits), known)}
        assert 0 in shifts
        assert len(shifts) <= periods.MOST_YEARS


def test_a_plan_with_a_long_search_has_few_periods() -> None:
    plan, _ = sparse(0)
    plan = replace(plan, assets=[*plan.assets] * 4)  # 20: 15,504 groups of 5
    known = date(2030, 12, 31)
    for limits in (Limits(apart=1), Limits(stocks=5)):
        there = replace(plan, limits=limits)
        assert len(periods.start_spans(there, known)) <= periods.FEW_STARTS
    assert len(periods.start_spans(replace(plan, limits=Limits(stocks=1)), known)) > 30


@pytest.mark.parametrize("rhythm", [Rhythm(12, None), Rhythm(24, 1), Rhythm(9, None)])
@pytest.mark.parametrize("seed", [1, 4])
def test_the_calendar_stays_when_the_deposits_move(seed: int, rhythm: Rhythm) -> None:
    """Counted from the first deposit, moving it would move every decision after it, and the day
    that was priced would not be the day that is run."""
    plan, cpi = sparse(seed)
    plan = replace(plan, buy=replace(rhythm, deposits=True), switch=rhythm)
    _, one = best_days(plan, cpi)
    value = worth(plan, cpi, np.array([day_number(one[0].day)], dtype=np.int64))[0]
    row = compare.timing(plan, cpi, quiet)[-1]
    assert row.key == "one_best"
    assert row.done.final == pytest.approx(value * one[0].amount, rel=0.01)
