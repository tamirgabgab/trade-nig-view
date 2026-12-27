"""Properties of the hindsight search (MX1): more to choose from never leaves less, a dearer plan
never leaves more, the sums scale with the deposits, the currency does nothing without a dollar
stock, no route drawn at random passes the best one, and the bound is never below it."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
from hypothesis import given, settings
from hypothesis import strategies as st

from app.hindsight.dates import nodes
from app.hindsight.legs import cash_legs, legs
from app.hindsight.route import find
from app.hindsight.spec import Cash, Plan, Rhythm
from app.planner.deposits import Deposit, Recurring, expand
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
    cash = cash_legs(plan, at, cpi).net
    stocks = [
        legs(a, at.days, at.buys, at.sells, fees=plan.fees, taxes=plan.taxes, cpi=cpi).net
        for a in plan.assets
    ]
    row = {int(i): k for k, i in enumerate(at.buys)}
    free = set(at.free.tolist())
    rng = np.random.default_rng(seed)
    best = find(plan, cpi).final
    for _ in range(40):
        money = at.money.copy()
        for i in range(len(money) - 1):
            to = int(rng.integers(i + 1, len(money)))
            net = cash[i, to]
            if (k := row.get(i)) is not None and rng.random() < 0.8:
                j = int(rng.choice(sorted(free)))
                got = stocks[int(rng.integers(len(stocks)))][k, j]
                if got > 0:
                    to, net = int(at.sells[j]), got
            money[to] += money[i] * net
        assert money[-1] <= best * SAME
