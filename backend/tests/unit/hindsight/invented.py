"""Invented legs for the searches of the limits (MX4), and every plan there is on them, tried one
by one: slow, plain, and written apart from the searches they check."""

from __future__ import annotations

import numpy as np

from app.hindsight.mix import World
from app.hindsight.split import arrivals
from app.hindsight.table import Table
from app.models.bars import FloatArray

GAINS = 0.25


def invent(seed: int, n: int, stocks: int, *, keep: float = 1.0, cash: float = 1.0) -> Table:
    """``n`` nodes with some of them purchase and sale dates, and stocks on random paths."""
    rng = np.random.default_rng(seed)
    buys = np.append(0, 1 + np.flatnonzero(rng.random(n - 1)[1:] < 0.7)).astype(np.int64)
    sells = np.append(np.flatnonzero(rng.random(n - 1) < 0.7), n - 1).astype(np.int64)
    # Taxed when it is taken out, so one long wait leaves more than two short ones.
    grown = np.power(cash, np.arange(n)[None] - np.arange(n)[:, None], dtype=float)
    waits = np.triu(1.0 + (1.0 - GAINS) * (grown - 1.0), 1)
    waits[:, [j for j in range(n - 1) if j not in buys]] = 0.0
    net, tax, loss = (np.zeros((stocks, len(buys), len(sells))) for _ in range(3))
    for a in range(stocks):
        path = np.exp(np.cumsum(rng.normal(0.02, 0.18, n)))
        grown = path[sells][None] / path[buys][:, None] * 0.998
        result = grown - 1.0 - 0.01 * rng.random()
        can = sells > buys[:, None]
        tax[a] = np.where(can, GAINS * np.maximum(result, 0.0), 0.0)
        net[a] = np.where(can, grown - tax[a], 0.0)
        loss[a] = np.where(can, np.maximum(-result, 0.0), 0.0)
    return Table(
        waits, net, tax, loss, buys, sells, rng.random(stocks) < 0.5, keep, GAINS, GAINS,
        1.0 if cash == 1.0 else 1.05,
    )  # fmt: skip


def deposits(seed: int, n: int) -> FloatArray:
    money = 100.0 * np.random.default_rng(seed + 1000).integers(0, 4, n).astype(np.float64)
    money[0], money[-1] = 100.0, 0.0
    return money


def best_leg(t: Table, a: int, k: int, f: FloatArray) -> float:
    """The most a shekel put into stock ``a`` on purchase date ``k`` is worth, with no conversion
    fee (0: it cannot be bought)."""
    worth = [float(t.net[a, k, s] * f[j]) for s, j in enumerate(t.sells) if j > t.buys[k]]
    return max(worth, default=0.0)


def every_switch(t: Table, money: FloatArray, most: int, *, late: bool = False) -> float:
    """The most that ``most`` switches of the whole account leave, by trying them all. ``late``: the
    tax a loss saves beyond its own day may come back on any later purchase, or at the end."""
    end = len(t.cash) - 1
    put: list[float] = arrivals(t, money).tolist()
    buys: list[int] = t.buys.tolist()
    row = {b: k for k, b in enumerate(buys)}
    column = {s: k for k, s in enumerate(t.sells.tolist())}
    top = 0.0

    def waits(i: int, j: int) -> float:
        return 1.0 if i == j else float(t.cash[i, j])

    def idle(i: int, j: int) -> float:
        """The deposits that reach the purchase dates from i to j, in cash until j."""
        sums = 0.0
        for d in np.flatnonzero(money).tolist():
            into = d if d in buys else min((b for b in buys if b > d), default=end)
            if i <= into <= j:
                sums += float(money[d]) * waits(d, j)
        return sums

    def go(i: int, hand: float, dollars: bool, left: int, owed: float) -> None:
        """``hand`` after a sale on node ``i``; ``owed``: a refund that has not come yet."""
        nonlocal top
        home = hand * (t.keep if dollars else 1.0)
        top = max(top, home * waits(i, end) + idle(i, end) + owed)
        for b in (x for x in buys if x >= i):
            for a in range(len(t.net)):
                for came in {0.0, owed}:
                    foreign = bool(t.foreign[a])
                    pay = t.keep if foreign else 1.0
                    into = pay * (home * waits(i, b) + idle(i, b) + came)
                    if dollars and foreign and b == i:
                        into = hand + pay * (put[b] + came)
                    sell(a, b, into, left, owed - came)

    def sell(a: int, b: int, into: float, left: int, owed: float) -> None:
        nonlocal top
        foreign = bool(t.foreign[a])
        pay = t.keep if foreign else 1.0
        for j in t.sells.tolist():
            if j <= b or t.net[a, row[b], column[j]] <= 0.0 or (j != end and left == 0):
                continue
            lots = [(into, row[b]), *((pay * put[x], row[x]) for x in buys if b < x < j)]
            net, tax, loss = (
                float(sum(q * float(m[a, k, column[j]]) for q, k in lots))
                for m in (t.net, t.tax, t.loss)
            )
            now = min(t.offset * loss, tax)
            rest = owed + (t.credit * loss - now if late else 0.0)
            if j == end:
                top = max(top, (net + now) * pay + put[end] + rest)
            else:
                go(j, net + now, foreign, left - 1, rest)

    go(0, 0.0, False, most, 0.0)
    return top


def world_of(
    paths: FloatArray, came: FloatArray, buys: list[int], switches: list[int], *,
    buy: float = 0.0, sell: float = 0.0, tax: float = 0.0,
) -> World:  # fmt: skip
    """A plan of stocks at ``paths`` (cash is added) and what is deposited on each day: every sale
    is taxed by itself on what it leaves over what was put in."""
    count, n = len(paths) + 1, len(came)
    paths = np.concatenate([paths, np.ones((1, n))])
    stock = np.arange(count) < count - 1
    enters = np.ones(count)
    costs, brings = np.where(stock, 1.0 + buy, 1.0), np.where(stock, 1.0 - sell, 1.0)
    after = np.arange(n)[:, None] > np.arange(n)
    grown = np.where(after[:, None, :], paths.T[:, :, None] / paths[None] / costs[:, None], 0.0)
    result = grown * brings[:, None] - 1.0
    ends = np.arange(n) == n - 1
    return World(
        days=np.arange(n, dtype=np.int64),
        buys=np.isin(np.arange(n), buys),
        switches=np.isin(np.arange(n), switches),
        trades=np.tile(~ends, (count, 1)) | ~stock[:, None],
        stops=np.tile(ends, (count, 1)),
        grown=grown,
        taxed=np.divide(result, grown, out=np.zeros_like(grown), where=grown > 0.0),
        came=came,
        waits=np.ones(n),
        closes=np.zeros(n, dtype=bool),
        enters=enters,
        costs=costs,
        brings=brings,
        tax=tax,
        set_off=False,
        carry=False,
    )
