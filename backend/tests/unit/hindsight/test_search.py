"""The search a plan's limits call for (MX4), from the plan to the account: the replay against what
the search said, the bound that nothing passes, limits that clash, and the speed."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from itertools import pairwise

import numpy as np
import pytest

from app.hindsight import account
from app.hindsight.replay import Replay, agrees, replay
from app.hindsight.route import Route, find
from app.hindsight.search import CLASHES, Monthly, calendar, check, limits_on, search
from app.hindsight.spec import CASH, Cash, Limits, Plan, Rhythm
from app.planner.deposits import EPOCH, Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, PlanError, TaxBase, Taxes
from tests.golden.hindsight_model import cut, world

START = date(2015, 1, 2)
COUNT = 5
HALF = Rhythm(6, 1)
NONE, ALL = (0.0,) * COUNT, (1.0,) * COUNT
OPEN = Limits("range", NONE, (0.5,) * COUNT)

LIMITS: dict[str, Limits] = {
    "none": Limits(),
    "a range of each purchase": Limits("range", (0.05,) * COUNT, (0.4,) * COUNT),
    "always invested": Limits(invested=True),
    "invested in a range": replace(OPEN, invested=True),
    "no switch": Limits(switches=0),
    "two switches": Limits(switches=2),
    "two stocks": Limits(stocks=2),
    "two stocks, each up to 60%": Limits("range", NONE, (0.6,) * COUNT, stocks=2),
    "a standing order": Limits(standing=True),
    "the best days": Limits(apart=9),
    "a range kept": Limits("range", (0.05,) * COUNT, (0.4,) * COUNT, keep="always"),
    "fixed": Limits("fixed", (0.3, 0.2, 0.2, 0.1, 0.1)),
    "best": Limits("best", NONE, (0.4,) * COUNT, keep="always"),
}


def plan_of(seed: int, limits: Limits, *, switch: Rhythm = HALF) -> tuple[Plan, CpiPath]:
    """Odd seeds: by the law, with a management fee and cash that earns; every third: a stock that
    joins late and one that stops; every fourth: a conversion fee."""
    assets, cpi = world(seed + 300, COUNT, START, 5.0)
    if seed % 3 == 1:
        assets[1], assets[2] = cut(assets[1], 300, None), cut(assets[2], 0, -400)
    odd = seed % 2 == 1
    plan = Plan(
        assets, [Deposit(add_months(START, k), 1000.0) for k in range(55)], date(2019, 11, 3),
        HALF, switch, Fees(0.0, 0.0008, 0.0006, 0.006 if odd else 0.0),
        conversion=0.003 if seed % 4 == 3 else 0.0,
        taxes=Taxes(base=TaxBase.LAW if odd else TaxBase.NOMINAL),
        cash=Cash(0.02 if odd else 0.0), limits=limits,
    )  # fmt: skip
    return plan, cpi


def run(plan: Plan, cpi: CpiPath) -> tuple[Route, Replay]:
    route = search(plan, cpi, lambda _: None)
    return route, replay(plan, route.orders, cpi, targets=route.targets)


@pytest.mark.parametrize("limits", LIMITS.values(), ids=LIMITS)
@pytest.mark.parametrize("seed", [*range(4), 25])  # 25: deposits that wait long at a yield
def test_the_account_is_what_the_search_said_and_never_above_its_bound(
    seed: int, limits: Limits
) -> None:
    plan, cpi = plan_of(seed, limits)
    route, done = run(plan, cpi)
    assert done.final == pytest.approx(route.final, rel=0.02)
    assert agrees(route, done, plan) is not False
    if limits.split in ("fixed", "best"):
        assert route.bound is None
        assert route.weights is not None
        assert sum(route.weights) == pytest.approx(1.0)
    else:
        assert route.bound is not None
        assert done.final <= route.bound * (1 + 1e-9)
    if limits.switches is not None:
        end = day_number(plan.end)
        sold = {x.day for x in done.actions if x.kind == "sell" and x.asset != CASH and x.day < end}
        assert len(sold) <= limits.switches
    if limits.stocks:
        assert len({x.asset for x in done.actions if x.kind == "buy"}) <= limits.stocks


def test_a_looser_limit_never_leaves_less() -> None:
    for seed in (0, 2):
        plan, cpi = plan_of(seed, Limits())
        most = search(plan, cpi, lambda _: None).final

        def left(limits: Limits, plan: Plan = plan, cpi: CpiPath = cpi) -> float:
            return search(replace(plan, limits=limits), cpi, lambda _: None).final

        chains = (
            [left(Limits(switches=k)) for k in range(4)],
            [left(Limits(stocks=k)) for k in range(1, COUNT + 1)],
            [left(Limits("range", NONE, (x,) * COUNT)) for x in (0.2, 0.3, 0.5, 1.0)],
        )
        for chain in chains:
            assert chain == sorted(chain)
            assert chain[-1] <= most * (1 + 1e-12)
        # With no limit in them they are the search with none.
        for limits in (Limits(stocks=COUNT), Limits("range", NONE, ALL)):
            assert left(limits) == pytest.approx(most, rel=1e-12)


def months(day: int) -> int:
    named = EPOCH + timedelta(days=day)
    return 12 * named.year + named.month


@pytest.mark.parametrize("seed", [*range(6), 26])
@pytest.mark.parametrize("switch", [HALF, Rhythm(0)], ids=["switched", "held"])
def test_the_best_days_are_no_worse_than_the_calendar(seed: int, switch: Rhythm) -> None:
    """Even from the form's first day, 2 January, and with one deposit (review): the calendar beside
    them trades a year later on the first trading day of January, and so may they."""
    plan, cpi = plan_of(seed, Limits(apart=12), switch=switch)
    if seed % 2 or seed == 26:
        plan = replace(plan, deposits=plan.deposits[:1])
    route, done = run(plan, cpi)
    regular = calendar(plan, cpi)
    assert route.final >= regular.final * (1 - 1e-12)
    assert route.bound is not None
    assert max(done.final, regular.final) <= route.bound * (1 + 1e-9)
    for orders in (route.orders, regular.orders):
        traded = sorted({x.day for x in orders if x.asset != CASH})
        assert all(months(b) - months(a) >= 12 for a, b in pairwise(traded))
    if switch.every == 0 and seed % 3 != 1:  # nothing stops trading, so it is solved whole
        assert route.exact


def test_a_stock_is_sold_on_its_last_bar_whatever_the_days_are() -> None:
    """Also when that is the first trading day of a month, and not a day chosen (review)."""
    days = np.arange(day_number(START), day_number(date(2019, 1, 1)), dtype=np.int64)
    ones = np.ones(len(days))
    flat = 100 * ones
    held = AssetData("LONG", 1.0, days, flat, flat, flat, flat, ones, ones)
    last = day_number(date(2017, 6, 1))
    gone = cut(replace(held, symbol="GONE", close=100 * 1.001 ** (days - days[0])), 0,
               last - int(days[-1]))  # fmt: skip
    plan = Plan([held, gone], [Deposit(START, 1000.0)], date(2018, 12, 1), HALF, HALF,
                limits=Limits(apart=12))  # fmt: skip
    monthly = Monthly(plan, CpiPath(np.array([0, 40_000]), np.array([100.0, 100.0])))
    january = monthly.on([0, 12, 24])
    assert monthly.at.days[january.sells].tolist() == [
        *(day_number(d) for d in (START, date(2016, 1, 1), date(2017, 1, 1))), last,
        day_number(plan.end),
    ]  # fmt: skip
    route = monthly.route([0, 12, 24], None)
    assert [(x.asset, x.sold) for x in route.holdings][:1] == [(1, last)]


def test_always_invested_skips_no_buying_day() -> None:
    """Half-yearly purchases of monthly deposits: what waits, waits for the next one (review)."""
    plan, cpi = plan_of(25, Limits(invested=True))
    _, done = run(plan, cpi)
    buying = sorted({x.day for x in done.actions if x.kind == "buy"})
    for x in done.actions:
        if x.kind == "wait":
            assert not [d for d in buying if x.day < d < x.until]
    capped = replace(plan, limits=Limits("range", NONE, (0.15,) * COUNT, invested=True))
    done = run(capped, cpi)[1]
    # All that the stocks may take, on every buying day.
    for day in buying:
        trading = sum(a.days[0] <= day < a.days[-1] for a in plan.assets)
        put = sum(x.amount for x in done.actions if x.day == day and x.kind == "buy")
        waits = sum(x.amount for x in done.actions if x.day == day and x.kind == "wait")
        assert put / (put + waits) == pytest.approx(0.15 * trading, abs=2e-3)


def test_the_best_weights_are_whole_percents_inside_the_range() -> None:
    plan, cpi = plan_of(0, Limits("best", (0.125,) * COUNT, (0.375,) * COUNT))
    weights = run(plan, cpi)[0].weights
    assert weights is not None
    assert all(0.125 <= w <= 0.375 for w in weights[:CASH])
    # 7%, not the 7.000000000000001 of 100 x 0.07.
    exact = replace(plan, limits=Limits("best", (0.07,) * COUNT, (0.29,) * COUNT))
    weights = run(exact, cpi)[0].weights
    assert weights is not None
    assert max(weights[:CASH]) == pytest.approx(0.29)
    for least, most in (((0.195,) * 4 + (0.215,), (0.5,) * 5), ((0.121,) * 5, (0.128,) * 5)):
        none = replace(plan, limits=Limits("best", least, most))
        with pytest.raises(PlanError, match="whole percents"):
            search(none, cpi, lambda _: None)


def test_a_standing_order_and_a_year_of_holding() -> None:
    """A deposit of 2 January 2017 buys on the trading day of the decision named the 1st: a year
    from the decision is the next one, not a day short of it (review). With every deposit on a
    decision, a year of holding forbids nothing."""
    for seed in range(6):
        plan, cpi = plan_of(seed, Limits(standing=True), switch=Rhythm(12, 1))
        deposits = [Deposit(date(2015, 1, 1), 1000.0), Deposit(date(2017, 1, 2), 9000.0)]
        plan = replace(plan, buy=Rhythm(12, 1), deposits=deposits)
        free = search(plan, cpi, lambda _: None)
        held = search(replace(plan, least_months=12), cpi, lambda _: None)
        assert held.final == pytest.approx(free.final, rel=1e-12)


def test_many_switches_do_not_take_long(budget: Callable[[float, float], None]) -> None:
    """A switch a decision at most, and past some work the bound of the plan without the limit
    (review)."""
    plan, cpi = plan_of(0, Limits(switches=1000), switch=Rhythm(1, 1))
    plan = replace(plan, buy=Rhythm(1, 1))
    heard: list[float] = []
    since = time.perf_counter()
    route = search(plan, cpi, heard.append)
    budget(time.perf_counter() - since, 20.0)
    assert heard
    assert route.bound is not None
    free = find(replace(plan, limits=Limits()), cpi)
    assert route.final <= free.bound * (1 + 1e-9) if free.bound is not None else False
    monkey = pytest.MonkeyPatch()
    with monkey.context() as m:
        m.setattr(account, "WORK", 0)
        assert search(plan, cpi, heard.append).bound == pytest.approx(free.bound)


SETS: dict[str, Limits] = {
    "switches": Limits(switches=2),
    "stocks": Limits(stocks=2),
    "standing": Limits(standing=True),
    "apart": Limits(apart=9),
    "invested": Limits(invested=True),
    "range": OPEN,
    "least": Limits("range", (0.1,) * COUNT, (0.5,) * COUNT),
    "kept": replace(OPEN, keep="always"),
    "shares": Limits("fixed", (0.2,) * COUNT),
}


def test_limits_that_clash_are_refused_with_what_to_change() -> None:
    base, _ = plan_of(0, Limits())
    fields = ("switches", "stocks", "standing", "apart", "invested")
    for clash in CLASHES:
        plan = base
        for name in (clash.one, clash.other):
            if name == "holding":
                plan = replace(plan, least_months=6)
                continue
            has = SETS[name]
            mine = {k: getattr(has, k) for k in fields if getattr(has, k) != getattr(Limits(), k)}
            if has.split != "one":
                mine |= {k: getattr(has, k) for k in ("split", "least", "most", "keep")}
            plan = replace(plan, limits=replace(plan.limits, **mine))
        assert {clash.one, clash.other} <= limits_on(plan)
        with pytest.raises(PlanError, match="change one of the two"):
            check(plan)
    for limits in LIMITS.values():
        check(replace(base, limits=limits))


@pytest.mark.parametrize(
    ("limits", "why"),
    [
        (Limits("fixed", (0.5,) * COUNT), "more than 100%"),
        (Limits("fixed", (0.5,)), "Every stock needs its weight"),
        (Limits("range", (0.5,) * 2 + (0.0,) * 3, (0.4,) * COUNT), "above its most"),
        (Limits("range", NONE, (1.5,) * COUNT), "between 0% and 100%"),
        (replace(OPEN, keep="band"), "a band already"),
    ],
)
def test_shares_that_cannot_be(limits: Limits, why: str) -> None:
    plan, cpi = plan_of(0, limits)
    with pytest.raises(PlanError, match=why):
        search(plan, cpi, lambda _: None)


def test_a_standing_order_sells_on_buying_days_only() -> None:
    plan, cpi = plan_of(0, Limits(standing=True), switch=Rhythm(3, 1))
    with pytest.raises(PlanError, match="sold on a buying day"):
        search(plan, cpi, lambda _: None)


def test_the_heavy_searches_have_a_limit(budget: Callable[[float, float], None]) -> None:
    """Thirty stocks, twenty years, a decision every six months: the two that try plan by plan."""
    first = date(1995, 1, 3)
    assets, cpi = world(7, 30, first, 20.0)
    deposits = [Deposit(add_months(first, k), 1000.0) for k in range(238)]
    for split in ("range", "best"):
        limits = Limits(split, (0.0,) * 30, (0.2,) * 30, keep="always")
        plan = Plan(assets, deposits, add_months(first, 239), HALF, HALF, limits=limits)
        since = time.perf_counter()
        route = search(plan, cpi, lambda _: None)
        budget(time.perf_counter() - since, 40.0)
        assert route.final > route.deposited
