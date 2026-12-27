"""A purchase that is split and a standing order (MX4) against every choice there is, on invented
legs."""

from __future__ import annotations

from dataclasses import replace
from itertools import product

import numpy as np
import pytest

from app.hindsight.split import fill, next_purchase, solve_split, solve_standing
from app.hindsight.table import Table
from app.models.bars import FloatArray
from tests.unit.hindsight.invented import best_leg, deposits, invent


def by_every_split(t: Table, least: FloatArray, most: FloatArray, *, invested: bool) -> FloatArray:
    """What a shekel on each node is worth, every split in tenths tried."""
    n = len(t.cash)
    f = np.ones(n)
    row = {int(b): k for k, b in enumerate(t.buys)}
    tenths = np.arange(11) / 10
    for i in range(n - 2, -1, -1):
        # With no waiting, what no stock takes is in cash until the next purchase date alone.
        later = [next_purchase(t, i)] if invested else range(i + 1, n)
        idle = f[i] = max(t.cash[i, j] * f[j] for j in later)
        if i not in row:
            continue
        worth = [best_leg(t, a, row[i], f) for a in range(len(t.net))]
        room = sum(most[a] for a, x in enumerate(worth) if x > 0)
        ways = [
            [x for x in tenths if least[a] - 1e-9 <= x <= most[a] + 1e-9] if worth[a] > 0 else [0.0]
            for a in range(len(worth))
        ]
        whole = min(room, 1.0) if invested else 0.0
        f[i] = max(
            sum(x * y for x, y in zip(shares, worth, strict=True)) + (1 - sum(shares)) * idle
            for shares in product(*ways)
            if whole - 1e-9 <= sum(shares) <= 1 + 1e-9
        )
    return f


@pytest.mark.parametrize("invested", [False, True])
@pytest.mark.parametrize("seed", range(20))
def test_a_split_inside_a_range(seed: int, invested: bool) -> None:
    rng = np.random.default_rng(seed)
    t = invent(seed, 7, 3, cash=1.02)
    least, most = rng.choice([0.0, 0.1, 0.2], 3), rng.choice([0.3, 0.4, 0.5, 1.0], 3)
    found = solve_split(t, least, most, invested=invested).shekels
    assert found == pytest.approx(by_every_split(t, least, most, invested=invested), rel=1e-9)
    # A lost shekel given back is never worth less, and a wider range neither.
    high = solve_split(t, least, most, invested=invested, refunds=True).shekels
    assert (high >= found * (1 - 1e-12)).all()
    wider = solve_split(t, least / 2, np.minimum(1.2 * most, 1.0)).shekels
    assert (wider >= solve_split(t, least, most).shekels * (1 - 1e-12)).all()


def test_a_split_by_hand() -> None:
    worth, can = np.array([3.0, 5.0, 2.0, 9.0]), np.array([True, True, True, False])
    least, most = np.array([0.1, 0.0, 0.2, 0.5]), np.array([0.4, 0.5, 1.0, 1.0])
    value, shares = fill(worth, can, 1.0, least, most, invested=False)
    assert shares == pytest.approx([0.3, 0.5, 0.2, 0.0])  # the last one does not trade
    assert value == pytest.approx(0.3 * 3 + 0.5 * 5 + 0.2 * 2)
    value, shares = fill(worth, can, 4.0, least, most, invested=False)
    assert shares == pytest.approx([0.1, 0.5, 0.2, 0.0])  # cash, worth more than the first
    assert value == pytest.approx(0.1 * 3 + 0.5 * 5 + 0.2 * 2 + 0.2 * 4)
    _, shares = fill(worth, can, 4.0, least, most, invested=True)
    assert shares == pytest.approx([0.3, 0.5, 0.2, 0.0])


def by_every_order(t: Table, decided: set[int], money: FloatArray) -> float:
    """The most of every choice of a stock, or of cash, for the money between two buying days."""
    n = len(t.cash)
    row = {int(b): k for k, b in enumerate(t.buys)}
    days, best = sorted(decided), 0.0
    for picks in product(range(-1, len(t.net)), repeat=len(days)):
        f = np.ones(n)
        for i in range(n - 2, -1, -1):
            idle = max(t.cash[i, j] * f[j] for j in range(i + 1, n) if j in decided or j == n - 1)
            if i not in row:
                f[i] = t.cash[i, next_purchase(t, i)] * f[next_purchase(t, i)]
            elif i in decided:
                f[i] = max(idle, *(best_leg(t, a, row[i], f) for a in range(len(t.net))))
            else:
                a = picks[sum(d < i for d in days) - 1]
                f[i] = (best_leg(t, a, row[i], f) if a >= 0 else 0.0) or idle
        best = max(best, float(money @ f))
    return best


@pytest.mark.parametrize("seed", range(20))
def test_a_standing_order(seed: int) -> None:
    n = 9
    t = invent(seed + 100, n, 3, cash=1.02)
    on = np.random.default_rng(seed).random(len(t.buys)) < 0.5
    on[0] = True
    decided = {int(b) for b in t.buys[on]}
    t = t.only(sells=np.isin(t.sells, [*decided, n - 1]))
    money = deposits(seed, n)
    found = float(money @ solve_standing(t, on, money).shekels)
    assert found == pytest.approx(by_every_order(t, decided, money), rel=1e-9)
    assert float(money @ solve_standing(t, on, money, refunds=True).shekels) >= found * (1 - 1e-12)


def test_a_dollar_purchase_pays_its_fee_unless_dollars_buy_it() -> None:
    """One stock in dollars: a shekel loses the fee on the way in and on the way out, and dollars
    that go on into it lose none."""
    t = invent(3, 5, 1)
    t = replace(t, foreign=np.array([True]), keep=0.98)
    whole, none = np.ones(1), np.zeros(1)
    found = solve_split(t, none, whole)
    free = solve_split(replace(t, keep=1.0), none, whole)
    assert (found.shekels <= free.shekels + 1e-12).all()
    assert (found.dollars >= found.shekels * 0.98 - 1e-12).all()
    i = int(t.buys[-1])
    if found.of_shekels[i][0][0] == 0:
        assert found.shekels[i] == pytest.approx(0.98 * found.dollars[i])
