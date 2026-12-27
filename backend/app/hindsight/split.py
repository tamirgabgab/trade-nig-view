r"""How a purchase is split: evenly, to compare with (MX3a, ADR 0281); inside a range for each
stock, or with no cash at all; and a standing order between two decisions (MX4, ADR 0283).

**A range of each purchase.** Each stock takes between :math:`l_a` and :math:`u_a` of every sum
that is put in. With :math:`v_a = \max_j M_a(i, j) f_j` what a shekel in it is worth, the best
purchase gives every stock its least and then fills the rest in the order of :math:`v_a`, each up to
its most, until cash is worth more:

.. math:: f_i = \sum_a w_a v_a + \Big(1 - \sum_a w_a\Big) v_0

Every shekel is split alike, so it is the route's own recursion and as exact. Dollars just received
and the shekels beside them are each split so, and the whole then is too; with a conversion fee
another way to pair them may be better, and the bound is of the same plan without the fee.

**Always invested:** the same with no cash while a stock may still take money, and what no stock can
take waits for the next purchase date, not for a better one.

**A standing order.** What arrives between two buying days buys at once, in the stock that the last
of them chose for it. The deposits of a period share one choice, each is sold on its own best date,
and money that a sale leaves waits for a buying day, so a period's choice does not depend on
another's:

.. math:: a_p = \arg\max_a \sum_{i \in p} D_i\, v_a(i)
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from app.hindsight.dates import nodes
from app.hindsight.route import EQUAL
from app.hindsight.spec import CASH, Order, Plan, Rhythm
from app.hindsight.table import BoolArray, Choices, Part, Table, Worth, wait, worths
from app.models.bars import FloatArray
from app.planner.deposits import day_number
from app.planner.market import MAX_STALE_DAYS


def even_split(plan: Plan) -> list[Order]:
    """Every deposit, on its first trading day, split evenly between the stocks that trade then,
    each held to the end. A stock that stops trading is sold on its last bar, and its money joins
    the next deposit."""
    at = nodes(replace(plan, buy=Rhythm(0, None, deposits=True), switch=Rhythm(0)))
    end = day_number(plan.end)
    orders: list[Order] = []
    for day in at.days[at.buys].tolist():
        trading = [k for k, a in enumerate(plan.assets) if a.days[0] <= day < a.days[-1]]
        for k in trading:
            last = int(plan.assets[k].days[-1])
            until = last if last < end - MAX_STALE_DAYS else end
            orders.append(Order(day, k, until, share=1.0 / len(trading)))
    return orders


def solve_split(
    t: Table, least: FloatArray, most: FloatArray, *, invested: bool = False, refunds: bool = False
) -> Choices:
    """The recursion of a purchase that is split (the module docstring); ``refunds``: for the
    bound, with every loss given back."""
    n = len(t.cash)
    out = Choices.blank(n, t.keep)
    f, h = out.shekels, out.dollars
    row = {int(node): k for k, node in enumerate(t.buys)}
    for i in range(n - 2, -1, -1):
        waiting, until = wait(t, f, i)
        if invested:
            until = next_purchase(t, i)
            waiting = float(t.cash[i, until] * f[until])
        k = row.get(i)
        if k is None:
            f[i], out.of_shekels[i] = waiting, [(CASH, until, 1.0)]
            h[i] = t.keep * waiting
            continue
        w = worths(t, f, h, k, refunds=refunds)
        for value, parts, worth, cash in (
            (f, out.of_shekels, w.shekels, waiting),
            (h, out.of_dollars, w.dollars, t.keep * waiting),
        ):
            value[i], shares = fill(worth, w.can, cash, least, most, invested=invested)
            parts[i] = _parts(w, shares, until)
    return out


def fill(
    worth: FloatArray, can: BoolArray, cash: float, least: FloatArray, most: FloatArray, *,
    invested: bool,
) -> tuple[float, FloatArray]:  # fmt: skip
    """The best split of one shekel, and what it is worth: the stocks that ``can`` take money, each
    between its least and its most, and ``cash``."""
    shares = np.where(can, least, 0.0)
    left = 1.0 - float(shares.sum())
    for a in np.argsort(-np.where(can, worth, -np.inf), kind="stable").tolist():
        if left <= 0.0 or not can[a] or (not invested and worth[a] <= cash * (1.0 + EQUAL)):
            break
        more = min(float(most[a]) - float(shares[a]), left)
        shares[a] += more
        left -= more
    left = max(left, 0.0)
    return float(shares @ worth) + left * cash, shares


def _parts(w: Worth, shares: FloatArray, until: int) -> list[Part]:
    parts = [(a, int(w.until[a]), float(shares[a])) for a in np.flatnonzero(shares > 0.0).tolist()]
    left = 1.0 - float(shares.sum())
    return [*parts, (CASH, until, left)] if left > EQUAL else parts


def solve_standing(
    t: Table, decided: BoolArray, money: FloatArray, *, refunds: bool = False
) -> Choices:
    """The recursion with a standing order: ``decided`` says which purchase dates are buying days,
    the others being of the deposits alone; ``money`` is what is deposited on each node. A stock
    that stops trading between two of them leaves money that its period's choice does not see."""
    n = len(t.cash)
    out = Choices.blank(n, t.keep)
    f, h = out.shekels, out.dollars
    row = {int(node): k for k, node in enumerate(t.buys)}
    chosen_on = {i for i, k in row.items() if decided[k]}
    ahead = np.array([j in chosen_on or j == n - 1 for j in range(n)])
    each: dict[int, Worth] = {}
    period: list[int] = []  # the nodes since the last buying day, the last one first
    put = arrivals(t, money)
    one, none = np.ones(len(t.net)), np.zeros(len(t.net))
    for i in range(n - 2, -1, -1):
        waiting, until = wait(t, np.where(ahead, f, 0.0), i)
        f[i], out.of_shekels[i] = waiting, [(CASH, until, 1.0)]
        h[i] = t.keep * waiting
        if i in row:
            each[i] = worths(t, f, h, row[i], refunds=refunds)
        if i not in chosen_on:
            period.append(i)
            continue
        days = [j for j in period if j in each]
        worth = [np.where(each[j].can, each[j].shekels, f[j]) for j in days]
        total = sum((put[j] * w for j, w in zip(days, worth, strict=True)), none)
        idle = sum(put[j] * f[j] for j in days)
        stock = int(np.argmax(total)) if days and total.max() > idle * (1.0 + EQUAL) else CASH
        _settle(t, out, period, each, stock)
        w, period = each[i], []
        for value, parts, worth_of, cash in (
            (f, out.of_shekels, w.shekels, waiting),
            (h, out.of_dollars, w.dollars, t.keep * waiting),
        ):
            value[i], shares = fill(worth_of, w.can, cash, none, one, invested=False)
            parts[i] = _parts(w, shares, until)
    _settle(t, out, period, each, CASH)
    return out


def _settle(t: Table, out: Choices, period: list[int], each: dict[int, Worth], stock: int) -> None:
    """The nodes between two buying days, the last first: a deposit's day buys ``stock``, and a day
    with no trading waits for the next that has."""
    f = out.shekels
    for j in period:
        if j in each:
            if stock != CASH and each[j].can[stock]:
                f[j] = each[j].shekels[stock]
                out.of_shekels[j] = [(stock, int(each[j].until[stock]), 1.0)]
            continue
        into = next_purchase(t, j)
        f[j] = t.cash[j, into] * f[into]
        out.of_shekels[j] = [(CASH, into, 1.0)]


def next_purchase(t: Table, i: int) -> int:
    """The first purchase date after node ``i``, or the end."""
    later = t.buys[t.buys > i]
    return int(later[0]) if len(later) else len(t.cash) - 1


def arrivals(t: Table, money: FloatArray) -> FloatArray:
    """What the deposits bring to each purchase date and to the end, having waited in cash."""
    return np.diagonal(gathered(t, money)).copy()


def gathered(t: Table, money: FloatArray) -> FloatArray:
    """``[i, j]``: what the deposits that reach the purchase dates (or the end) from i to j, both
    in, are together on j, each in cash since its own day: its tax is paid once."""
    n = len(t.cash)
    inside = np.isin(np.arange(n), [*t.buys, n - 1])
    each = np.zeros((n, n))
    for d in np.flatnonzero(money).tolist():
        into = d if inside[d] else next_purchase(t, d)
        each[into, into:] += money[d] * t.cash[d, into:]
        if into == d:
            each[d, d] += money[d]
    return np.cumsum(each[::-1], axis=0)[::-1] * (np.arange(n)[:, None] <= np.arange(n)) * inside
