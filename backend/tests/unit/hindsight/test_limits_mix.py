"""Fixed shares, the best ones, and a range kept on every switch day (MX4): against the replay,
every mix of a grid, and the recorded answers of a linear programme."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from app.hindsight.dates import nodes
from app.hindsight.kept import solve_kept
from app.hindsight.mix import World, best_shares, held_to, leaves, shares_on, world
from app.hindsight.replay import replay
from app.hindsight.spec import CASH, Keep, Plan, Rhythm
from app.planner.capital_gains import LossRules
from app.planner.deposits import Deposit, add_months
from app.planner.market import Fees, TaxBase, Taxes
from tests.golden.hindsight_model import cut
from tests.golden.hindsight_model import world as invented
from tests.unit.hindsight.invented import world_of

START = date(2015, 1, 2)
KEEPS: tuple[Keep, ...] = ("purchase", "money", "always", "band")
KEPT: list[dict[str, Any]] = json.loads(
    (Path(__file__).parents[2] / "fixtures" / "hindsight" / "kept.json").read_text(encoding="utf-8")
)


def quiet(_: float) -> None: ...


@pytest.mark.parametrize("keep", KEEPS)
@pytest.mark.parametrize("seed", range(4))
def test_many_mixes_at_once_are_the_replay(seed: int, keep: Keep) -> None:
    """With fees, the management's too, a stock that joins late and one that leaves early, switch
    days that are not all the buying days, and a year's losses against its gains."""
    assets, cpi = invented(seed + 40, 4, START, 5.0)
    if seed % 2:
        assets[1], assets[2] = cut(assets[1], 300, None), cut(assets[2], 0, -400)
    plan = Plan(
        assets, [Deposit(add_months(START, 3 * k), 1000.0 * (1 + k % 3)) for k in range(18)],
        date(2019, 11, 3), Rhythm(6, 1), Rhythm([6, 12][seed // 2], 1),
        fees=Fees(buy=0.002, sell=0.001, management=0.006),
        taxes=Taxes(base=[TaxBase.NOMINAL, TaxBase.LAW][seed % 2],
                    losses=LossRules(set_off=seed != 1, dividends=False)),
    )  # fmt: skip
    w = world(plan, nodes(plan), cpi)
    mixes = np.array([[0.4, 0.2, 0.3, 0.0, 0.1], [0.0, 0.0, 1.0, 0.0, 0.0], [0.25] * 4 + [0.0]])
    found = leaves(w, mixes[:, None], keep, 0.05)
    for mix, left in zip(mixes, found, strict=True):
        orders, targets = held_to(w, plan, mix[None], keep, 0.05)
        assert bool(orders) == (keep == "purchase") != bool(targets)
        assert left == pytest.approx(replay(plan, orders, cpi, targets=targets).final, rel=1e-9)


def test_a_stock_that_does_not_trade_leaves_its_share_to_the_others() -> None:
    shares = np.array([0.5, 0.2, 0.2, 0.1])
    on = np.array([True, True, True, True])
    assert shares_on(shares, on) == pytest.approx(shares)
    on[0] = False
    assert shares_on(shares, on) == pytest.approx([0.0, 0.45, 0.45, 0.1])
    on[1:3] = False
    assert shares_on(shares, on) == pytest.approx([0.0, 0.0, 0.0, 1.0])


def small(seed: int) -> World:
    rng = np.random.default_rng(seed)
    paths = np.exp(np.cumsum(rng.normal(0.02, 0.2, (3, 10)), axis=1))
    came = np.array([300.0, *rng.integers(0, 3, 8) * 100.0, 0.0])
    if seed % 3 == 0:
        came = np.where(np.arange(10) == 0, 1000.0, 0.0)
    return world_of(paths, came, [*range(9)], [*range(9)], buy=0.001, sell=0.001, tax=0.25)


@pytest.mark.parametrize("keep", KEEPS)
@pytest.mark.parametrize("seed", range(8))
def test_no_mix_of_a_grid_leaves_more(seed: int, keep: Keep) -> None:
    w = small(seed)
    grid = np.array(
        [(a, b, c, 100 - a - b - c) for a in range(0, 101, 5) for b in range(0, 101 - a, 5)
         for c in range(0, 101 - a - b, 5)]
    )  # fmt: skip
    every = leaves(w, grid[:, None] / 100.0, keep, 0.05)
    least, most = np.zeros(4, dtype=np.int64), np.full(4, 100)
    mix, left = best_shares(w, least, most, keep, 0.05)
    assert mix.sum() == 100
    assert left >= every.max() * (1 - 1e-9)
    # Inside a range too.
    least, most = np.array([10, 0, 5, 0]), np.array([50, 40, 60, 100])
    held = ((grid >= least) & (grid <= most)).all(axis=1)
    mix, left = best_shares(w, least, most, keep, 0.05)
    assert ((mix >= least) & (mix <= most)).all()
    assert left >= every[held].max() * (1 - 1e-9)


@pytest.mark.parametrize("case", KEPT)
def test_a_range_kept_is_between_the_plan_and_the_bound(case: dict[str, Any]) -> None:
    """The linear programme's answer is the most there is: the plan is a real one, so it is not
    above it, and the bound is not below it."""
    paths, least, most = (np.array(case[k]) for k in ("paths", "least", "most"))
    w = world_of(
        paths, np.array(case["money"]), case["buys"], case["switches"], buy=case["buy"],
        sell=case["sell"], tax=case["tax"],
    )  # fmt: skip
    kept = solve_kept(w, least, most, invested=False, credit=0.0, later=1.0, tick=quiet)
    assert kept.left <= case["answer"] * (1 + 1e-9)
    assert kept.bound >= case["answer"] * (1 - 1e-9)
    assert kept.bound <= case["answer"] * 1.005
    assert kept.left >= case["answer"] * 0.98
    stocks = kept.shares[:-1, :CASH]
    assert (stocks >= least - 1e-9).all()
    assert (stocks <= most + 1e-9).all()
    assert kept.shares.sum(axis=1) == pytest.approx(1.0)


def test_a_range_kept_with_no_cash() -> None:
    """Four falling stocks: cash is best, unless the plan is always invested."""
    paths = np.exp(-0.1 * np.outer(np.arange(1, 5), np.arange(6)))
    w = world_of(paths, np.array([100.0, *[0.0] * 5]), [*range(5)], [*range(5)])
    least, most = np.zeros(4), np.full(4, 0.4)
    free = solve_kept(w, least, most, invested=False, credit=0.0, later=1.0, tick=quiet)
    assert free.left == pytest.approx(100.0)
    kept = solve_kept(w, least, most, invested=True, credit=0.0, later=1.0, tick=quiet)
    assert kept.shares[:-1] == pytest.approx(np.tile([0.4, 0.4, 0.2, 0.0, 0.0], (5, 1)))
    grows = 0.4 * np.exp(-0.1) + 0.4 * np.exp(-0.2) + 0.2 * np.exp(-0.3)
    assert kept.left == pytest.approx(100.0 * grows**5)


def test_the_range_is_kept_in_the_account() -> None:
    """The whole way: on every switch day each stock is inside its range, and a purchase between two
    of them is split inside it."""
    assets, cpi = invented(9, 4, START, 4.0)
    plan = Plan(
        assets, [Deposit(add_months(START, k), 1000.0) for k in range(40)], date(2018, 11, 1),
        Rhythm(3, 1), Rhythm(12, 1),
    )  # fmt: skip
    w = world(plan, nodes(plan), cpi)
    least, most = np.array([0.1, 0.0, 0.0, 0.05]), np.array([0.3, 0.5, 0.4, 0.4])
    kept = solve_kept(w, least, most, invested=False, credit=0.25, later=1.0, tick=quiet)
    orders, targets = held_to(w, plan, kept.shares, "range")
    done = replay(plan, orders, cpi, targets=targets)
    assert done.final == pytest.approx(kept.left, rel=2e-3)  # but for the dividends' tax returned
    for t in np.flatnonzero(w.switches).tolist():
        values = done.values[:, w.days[t] - done.days[0]]
        shares = values[:CASH] / values.sum()
        assert (shares >= least - 1e-9).all()
        assert (shares <= most + 1e-9).all()
    for t in np.flatnonzero(w.buys & ~w.switches).tolist():
        today = [x for x in done.actions if x.day == w.days[t]]
        put = {x.asset: x.amount for x in today if x.kind in ("buy", "wait")}
        whole = sum(put.values())
        for a in range(4):
            assert least[a] - 1e-3 <= put.get(a, 0.0) / whole <= most[a] + 1e-3
        assert not [x for x in today if x.kind == "sell" and x.asset != CASH]


def test_nothing_is_sold_when_only_new_money_keeps_the_shares() -> None:
    assets, cpi = invented(3, 3, START, 4.0)
    plan = Plan(
        assets, [Deposit(add_months(START, k), 1000.0) for k in range(40)], date(2018, 11, 1),
        Rhythm(3, 1), Rhythm(3, 1),
    )  # fmt: skip
    w = world(plan, nodes(plan), cpi)
    mix = np.array([[0.5, 0.3, 0.1, 0.1]])
    for keep in ("purchase", "money"):
        orders, targets = held_to(w, plan, mix, keep)
        done = replay(plan, orders, cpi, targets=targets)
        last = int(done.days[-1])
        assert not [
            x for x in done.actions if x.kind == "sell" and x.asset != CASH and x.day < last
        ]
    orders, targets = held_to(w, replace(plan, switch=Rhythm(0)), mix, "always")
    assert targets
