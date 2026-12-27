r"""At most so many different stocks in the whole plan (MX4, ADR 0283).

Which stocks are in it ties every purchase to the others, so the recursion of a purchase
(``split``) runs on every group of :math:`m` of them, many groups at once, and the best group is the
answer: exact. When there are more groups than that is worth (``GROUPS``, ``WORK``) a group is grown
a stock at a time and then improved a swap at a time: a real plan, whose bound is that of the plan
with no such limit.
"""

from __future__ import annotations

from collections.abc import Callable
from itertools import combinations
from math import comb

import numpy as np

from app.hindsight.route import EQUAL
from app.hindsight.table import Table
from app.models.bars import FloatArray, IntArray

#: The most groups tried, and the most legs read for them.
GROUPS = 20_000
WORK = 2_000_000_000
#: The legs read at a time.
CHUNK = 4_000_000


def every_group(t: Table, count: int) -> bool:
    """Whether every group of ``count`` stocks is tried."""
    groups = comb(len(t.net), count)
    return groups <= GROUPS and groups * count * t.net[0].size <= WORK


def solve_subset(
    t: Table, money: FloatArray, count: int, most: FloatArray,
    tick: Callable[[float], None] = lambda _: None,
) -> tuple[list[int], float | None]:  # fmt: skip
    """The best group of ``count`` stocks, each up to its ``most`` of a purchase, and what no group
    can pass (None: not every group was tried)."""
    stocks = len(t.net)
    if count >= stocks:
        return [*range(stocks)], None
    if every_group(t, count):
        groups = np.array([*combinations(range(stocks), count)], dtype=np.int64)
        left, bound = values(t, money, groups, most, bound=True, tick=tick)
        return groups[int(np.argmax(left))].tolist(), float(bound.max())
    group: list[int] = []
    while len(group) < count:
        more = [[*group, a] for a in range(stocks) if a not in group]
        group = more[int(np.argmax(values(t, money, np.array(more), most)[0]))]
    best = float(values(t, money, np.array([group]), most)[0][0])
    while True:
        tick(0.5)
        others = [a for a in range(stocks) if a not in group]
        swaps = [[*group[:k], a, *group[k + 1 :]] for k in range(count) for a in others]
        left, _ = values(t, money, np.array(swaps), most)
        if left.max() <= best * (1.0 + 1e-9):
            return sorted(group), None
        group, best = swaps[int(np.argmax(left))], float(left.max())


def values(
    t: Table, money: FloatArray, groups: IntArray, most: FloatArray, *, bound: bool = False,
    tick: Callable[[float], None] = lambda _: None,
) -> tuple[FloatArray, FloatArray]:  # fmt: skip
    """What each group (a row) leaves, and with every loss given back."""
    size = max(CHUNK // (groups.shape[1] * t.net[0].size), 1)
    parts = [groups[k : k + size] for k in range(0, len(groups), size)]
    left, high = list[FloatArray](), list[FloatArray]()
    for k, x in enumerate(parts):
        tick(k / len(parts))
        left.append(_values(t, money, x, most, refunds=False))
        high.append(_values(t, money, x, most, refunds=True) if bound else left[-1])
    return np.concatenate(left), np.concatenate(high)


def _values(
    t: Table, money: FloatArray, groups: IntArray, most: FloatArray, *, refunds: bool
) -> FloatArray:
    n = len(t.cash)
    f, h = np.ones((len(groups), n)), np.full((len(groups), n), t.keep)
    late = np.ones((len(groups), n))  # the most a refund on a node or after it is worth
    row = {int(node): k for k, node in enumerate(t.buys)}
    abroad = t.foreign[groups]
    most_of = most[groups]
    everyone = np.arange(len(groups))[:, None]
    for i in range(n - 2, -1, -1):
        f[:, i] = (t.cash[i, i + 1 :] * f[:, i + 1 :]).max(axis=1)
        h[:, i] = t.keep * f[:, i]
        if (k := row.get(i)) is not None:
            net = t.net[:, k][groups]
            ends = np.where(abroad[:, :, None], h[:, None, t.sells], f[:, None, t.sells])
            value = net * ends
            if refunds:
                value = value + t.credit * t.loss[:, k][groups] * late[:, None, t.sells]
            worth = np.where(net > 0.0, value, 0.0).max(axis=2)
            cash = f[:, i].copy()
            for out, of, idle in (
                (f, np.where(abroad, t.keep * worth, worth), cash),
                (h, np.where(abroad, worth, t.keep * worth), t.keep * cash),
            ):
                order = np.argsort(-of, axis=1)
                best, cap = of[everyone, order], most_of[everyone, order]
                better = best > idle[:, None] * (1.0 + EQUAL)
                room = np.cumsum(np.where(better, cap, 0.0), axis=1)
                share = np.clip(1.0 - (room - cap), 0.0, cap) * better
                out[:, i] = (share * best).sum(axis=1) + (1.0 - share.sum(axis=1)) * idle
        late[:, i] = np.maximum(f[:, i], t.later * np.maximum(f[:, i + 1 :].max(axis=1), 0.0))
    return f @ money
