"""Properties of the hindsight search (MX1): more to choose from never leaves less, a dearer plan
never leaves more, the sums scale with the deposits, the currency does nothing without a dollar
stock, no route drawn at random passes the best one, and the bound is never below it. The replay
(MX2) leaves what the search said wherever the search left nothing out, never more than its bound,
and its steps add up to its final sum."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.hindsight.dates import nodes
from app.hindsight.legs import cash_legs, legs
from app.hindsight.replay import agrees, replay
from app.hindsight.route import find
from app.hindsight.spec import CASH, Cash, Plan, Rhythm
from app.hindsight.summary import Summary, summarise
from app.planner.deposits import EPOCH, Deposit, Recurring, expand
from app.planner.inflation import CpiPath
from app.planner.market import Fees, TaxBase, Taxes
from tests.golden.hindsight_model import world

FIRST, END = date(2018, 5, 9), date(2021, 11, 20)
#: A sum may differ by the rounding of equal routes.
SAME = 1 + 1e-9


@st.composite
def plans(draw: st.DrawFn) -> tuple[Plan, CpiPath]:
    assets, cpi = world(draw(st.integers(0, 10_000)), draw(st.integers(3, 5)), FIRST, 3.6)
    every = st.sampled_from([0, 3, 6, 12, 24])
    month = draw(st.sampled_from([None, 1, 6, 11]))
    base = draw(st.sampled_from([TaxBase.NOMINAL, TaxBase.LAW]))
    deposits = expand(
        [Deposit(FIRST, 1000.0)],
        [Recurring(date(2018, 8, 30), 300.0, draw(st.integers(1, 7)), draw(st.integers(1, 5)))],
    )
    plan = Plan(
        assets,
        deposits,
        END,
        Rhythm(draw(every), month, draw(st.booleans())),
        Rhythm(draw(every), month),
        Fees(
            deposit=draw(st.sampled_from([0.0, 0.01])),
            buy=draw(st.floats(0, 0.01)),
            sell=draw(st.floats(0, 0.01)),
            management=draw(st.sampled_from([0.0, 0.005])),
        ),
        conversion=draw(st.sampled_from([0.0, 0.004])),
        taxes=Taxes(base=base),
        cash=Cash(draw(st.floats(0, 0.05)), draw(st.booleans())),
    )
    return plan, cpi


@settings(max_examples=60)
@given(plans())
def test_more_to_choose_from_never_leaves_less(case: tuple[Plan, CpiPath]) -> None:
    plan, cpi = case
    best = find(plan, cpi).final
    # The last stock's market has another one here, so the dates one may decide on stay.
    assert find(replace(plan, assets=plan.assets[:-1]), cpi).final <= best * SAME
    assert find(replace(plan, switch=Rhythm(0)), cpi).final <= best * SAME
    if plan.buy.every:
        rarer = replace(plan, buy=replace(plan.buy, every=2 * plan.buy.every))
        assert find(rarer, cpi).final <= best * SAME
    limited = replace(plan, least_months=7, most_months=19)
    assert find(limited, cpi).final <= best * SAME


@settings(max_examples=60)
@given(plans())
def test_a_dearer_plan_never_leaves_more(case: tuple[Plan, CpiPath]) -> None:
    plan, cpi = case
    best = find(plan, cpi).final
    for cost in ("deposit", "buy", "sell", "management"):
        dearer = replace(plan.fees, **{cost: getattr(plan.fees, cost) + 0.004})
        assert find(replace(plan, fees=dearer), cpi).final <= best * SAME
    taxed = replace(plan.taxes, gains=0.3, dividend=0.3)
    assert find(replace(plan, taxes=taxed), cpi).final <= best * SAME
    assert find(replace(plan, conversion=0.01), cpi).final <= best * SAME
    assert isinstance(plan.cash.rate, float)
    richer = replace(plan.cash, rate=plan.cash.rate + 0.02)
    assert find(replace(plan, cash=richer), cpi).final >= best / SAME


@settings(max_examples=60)
@given(plans())
def test_the_sums_scale_and_the_currency_needs_a_dollar_stock(case: tuple[Plan, CpiPath]) -> None:
    plan, cpi = case
    route = find(plan, cpi)
    assert route.bound is not None
    assert route.bound >= route.final > 0
    twice = [Deposit(d.day, 2 * d.amount) for d in plan.deposits]
    assert np.isclose(find(replace(plan, deposits=twice), cpi).final, 2 * route.final, rtol=1e-9)
    home = replace(plan, assets=[a for a in plan.assets if not a.foreign])
    free = replace(home, conversion=0.0)
    assert find(home, cpi).final == find(free, cpi).final


@settings(max_examples=60)
@given(plans(), st.integers(0, 1000))
def test_no_random_route_passes_the_best(case: tuple[Plan, CpiPath], seed: int) -> None:
    plan, cpi = case
    plan = replace(plan, conversion=0.0)
    at = nodes(plan)
    cash, _ = cash_legs(plan, at, cpi)
    stocks = [
        legs(a, at.days, at.buys, at.sells, fees=plan.fees, taxes=plan.taxes, cpi=cpi).net
        for a in plan.assets
    ]
    row = {int(i): k for k, i in enumerate(at.buys)}
    free = np.flatnonzero(at.free)
    rng = np.random.default_rng(seed)
    best = find(plan, cpi).final
    for _ in range(40):
        money = at.money.copy()
        for i in range(len(money) - 1):
            to = int(rng.integers(i + 1, len(money)))
            net = cash[i, to]
            if (k := row.get(i)) is not None and rng.random() < 0.8:
                j = int(rng.choice(free))
                got = stocks[int(rng.integers(len(stocks)))][k, j]
                if got > 0:
                    to, net = int(at.sells[j]), got
            money[to] += money[i] * net
        assert money[-1] <= best * SAME


@settings(max_examples=60)
@given(plans(), st.sampled_from([0.0, 9.0, 400.0]), st.sampled_from([0.0, 4.0]), st.booleans())
def test_the_replay_agrees_and_stays_under_the_bound(
    case: tuple[Plan, CpiPath], monthly: float, least: float, whole: bool
) -> None:
    plan, cpi = case
    route = find(plan, cpi)
    done = replay(plan, route.orders, cpi)
    assert agrees(route, done, plan) in (True, None)
    dearer = replace(
        plan,
        fees=replace(plan.fees, monthly=monthly),
        least_commission=least,
        whole_shares=whole,
    )
    left = replay(dearer, route.orders, cpi)
    for x in (done, left):
        moved = sum(float(step.sum()) for step in x.steps.values())
        assert np.isclose(x.deposits.sum() + moved, x.final, rtol=1e-9)
        assert x.values.min() >= 0.0
        assert x.net.min() >= 0.0  # 400 a month empties most of the accounts
        assert all(isinstance(v, float) and np.isfinite(v) for v in _rates(summarise(x, cpi)))
        if x is done or not whole:  # with whole shares dividends wait in cash
            assert route.bound is not None
            assert x.final <= route.bound * SAME
    # The net line of a day with no deposit or purchase is the plan ended there.
    day = int(left.days[len(left.days) // 2])
    if whole:
        assert all(abs(a.units - round(a.units)) < 1e-9 for a in left.actions if a.asset != CASH)
    if any(a.day == day and a.kind != "sell" for a in left.actions):
        return
    until = EPOCH + timedelta(days=day)
    short = replace(dearer, end=until, deposits=[x for x in plan.deposits if x.day <= until])
    ended = replay(short, [x for x in route.orders if x.day < day], cpi)
    assert np.isclose(ended.final, left.net[len(left.days) // 2], rtol=1e-9, atol=1e-6)


def _rates(s: Summary) -> list[object]:
    years = [y[1] for y in (s.best_year, s.worst_year) if y]
    return [*years, s.weighted, s.in_cash, *(x for x in (s.yearly, s.months_up) if x is not None)]
