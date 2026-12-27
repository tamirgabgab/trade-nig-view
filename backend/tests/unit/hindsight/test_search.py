"""The search a plan's limits call for (MX4), from the plan to the account: the replay against what
the search said, the bound that nothing passes, limits that clash, and the speed."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from itertools import pairwise

import pytest

from app.hindsight.replay import Replay, agrees, replay
from app.hindsight.route import Route, find
from app.hindsight.search import CLASHES, calendar, check, limits_on, search
from app.hindsight.spec import CASH, Cash, Limits, Plan, Rhythm
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import Fees, PlanError, TaxBase, Taxes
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
@pytest.mark.parametrize("seed", range(4))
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


def test_the_best_days_are_no_worse_than_the_calendar() -> None:
    for switch in (HALF, Rhythm(0)):
        plan, cpi = plan_of(2, Limits(apart=12), switch=switch)
        route, done = run(plan, cpi)
        regular = calendar(plan)
        assert regular.switch.every == (12 if switch.every else 0)
        assert done.final >= find(regular, cpi).final * (1 - 1e-12)
        traded = sorted({x.day for x in done.actions if x.kind == "buy"})
        assert all(b - a > 360 for a, b in pairwise(traded))
        assert route.bound is not None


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
