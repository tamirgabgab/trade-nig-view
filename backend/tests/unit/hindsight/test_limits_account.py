"""At most so many switches, at most so many stocks, and the best days of trade (MX4), against
every plan there is on invented legs."""

from __future__ import annotations

from itertools import combinations, pairwise

import numpy as np
import pytest

from app.hindsight import subset
from app.hindsight.account import bound_switches, solve_switches
from app.hindsight.free import solve_free, solve_held
from app.hindsight.split import solve_split
from app.hindsight.table import Table
from app.models.bars import FloatArray
from tests.unit.hindsight.invented import deposits, every_switch, invent


@pytest.mark.parametrize("seed", range(30))
def test_so_many_switches(seed: int) -> None:
    rng = np.random.default_rng(seed)
    n, most = int(rng.integers(4, 7)), int(rng.integers(0, 4))
    t = invent(seed, n, 2, keep=[1.0, 0.97][seed % 2], cash=[1.0, 1.02][seed % 3 == 0])
    money = deposits(seed, n)
    found, stretches = solve_switches(t, money, most)
    assert found == pytest.approx(every_switch(t, money, most), rel=1e-9)
    assert sum(x.until != n - 1 for x in stretches) <= most
    assert all(a.until <= b.since for a, b in pairwise(stretches))
    # Whatever its losses save, and whenever it comes back.
    bound = bound_switches(t, money, most)
    assert bound is not None
    assert bound >= every_switch(t, money, most, late=True) * (1 - 1e-9)
    assert solve_switches(t, money, most + 1)[0] >= found * (1 - 1e-12)


def left(t: Table, money: FloatArray, *, refunds: bool = False) -> float:
    count = len(t.net)
    choices = solve_split(t, np.zeros(count), np.ones(count), refunds=refunds)
    return float(money @ choices.shekels)


@pytest.mark.parametrize("seed", range(24))
def test_so_many_stocks(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    rng = np.random.default_rng(seed)
    n, stocks, count = int(rng.integers(5, 9)), 6, int(rng.integers(1, 5))
    t = invent(seed, n, stocks, keep=[1.0, 0.97][seed % 2], cash=[1.0, 1.02][seed % 3 == 0])
    money, most = deposits(seed, n), np.full(stocks, [1.0, 0.4][seed % 4 == 0])

    def split(group: tuple[int, ...], *, refunds: bool) -> float:
        some = list(group)
        choices = solve_split(t.only(stocks=some), 0 * most[some], most[some], refunds=refunds)
        return float(money @ choices.shekels)

    groups = list(combinations(range(stocks), count))
    best = max(split(g, refunds=False) for g in groups)
    group, bound = subset.solve_subset(t, money, count, most)
    assert split(tuple(group), refunds=False) == pytest.approx(best, rel=1e-9)
    assert bound == pytest.approx(max(split(g, refunds=True) for g in groups), rel=1e-9)
    # Too many groups to try: one is grown and improved, and nothing is known above it.
    monkeypatch.setattr(subset, "GROUPS", 0)
    grown, unknown = subset.solve_subset(t, money, count, most)
    assert unknown is None
    assert len(set(grown)) == count
    assert split(tuple(sorted(grown)), refunds=False) >= 0.97 * best


def sets(far: np.ndarray) -> list[list[int]]:
    """Every set of days that are far enough from each other."""
    count = len(far)
    return [
        list(r)
        for k in range(count + 1)
        for r in combinations(range(count), k)
        if all(far[a, b] for a, b in pairwise(r))
    ]


def on(t: Table, rows: list[int], *, switched: bool) -> Table:
    buys = np.isin(np.arange(len(t.buys)), rows)
    last = t.sells == len(t.cash) - 1
    return t.only(buys=buys, sells=last | (np.isin(t.sells, t.buys[buys]) & switched))


@pytest.mark.parametrize("seed", range(24))
def test_the_best_days_never_sold(seed: int) -> None:
    rng = np.random.default_rng(seed)
    n, gap = int(rng.integers(5, 10)), int(rng.integers(1, 5))
    t = invent(seed, n, 3, keep=[1.0, 0.97][seed % 2], cash=[1.0, 1.02][seed % 3 == 0])
    t, money = t.only(sells=t.sells == n - 1), deposits(seed, n)
    far = t.buys[None] - t.buys[:, None] >= gap
    days, bound = solve_held(t, money, far)
    every = [on(t, rows, switched=False) for rows in sets(far)]
    assert days.left == pytest.approx(max(left(x, money) for x in every), rel=1e-9)
    assert left(on(t, days.rows, switched=False), money) == pytest.approx(days.left, rel=1e-9)
    assert bound >= max(left(x, money, refunds=True) for x in every) * (1 - 1e-9)


def test_the_best_days_with_switches() -> None:
    """The climb is not proved: on small calendars it finds the best nearly always."""
    found: list[float] = []
    for seed in range(12):
        n, gap = 9, 2 + seed % 3
        t, money = invent(seed, n, 3), deposits(seed, n)
        far = t.buys[None] - t.buys[:, None] >= gap

        def value(rows: list[int], t: Table = t, money: FloatArray = money) -> float:
            return left(on(t, rows, switched=True), money)

        days = solve_free(far, value)
        assert all(far[a, b] for a, b in pairwise(days.rows))
        found.append(days.left / max(value(rows) for rows in sets(far) if rows))
    assert np.median(found) == pytest.approx(1.0, rel=1e-12)
    assert min(found) > 0.95
