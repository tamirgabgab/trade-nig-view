r"""Every leg of a plan by stock, and a route as shares (MX4, ADR 0283).

The search with no limits (``route``) keeps the best stock of each pair of dates alone. A limit
needs them all: ``Table`` has each stock's. A limited search answers with ``Choices``: on each node,
what becomes of a shekel in hand and of a shekel's worth of dollars just received, as shares of
legs. ``follow`` runs the deposits along them, and gives the holdings and the orders for the replay.

**What a loss can still save.** The search taxes each sale by itself. A loss :math:`L` comes back
later as at most :math:`\tau^* L`, :math:`\tau^* = \max(\tau, \tau_d)`, on its day or after it.
Where money may always wait in cash an early shekel is worth no less than a late one, and ``route``
uses that. Under a limit it may be worth less (it is made to buy), so the bounds here take the best
day there is: with :math:`f_k` the most a shekel in hand on node :math:`k` can be worth, a leg to
:math:`j` is worth :math:`M f_j + \tau^* L \max(f_j, \rho \max_{k > j} f_k)`. A refund between two
nodes waits in cash as a deposit does, and :math:`\rho` (``legs.cash_legs``) covers its shorter
wait.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import prod

import numpy as np
import numpy.typing as npt

from app.hindsight.dates import Nodes
from app.hindsight.legs import cash_legs, legs
from app.hindsight.route import EQUAL, Holding, Route, held_long, in_order
from app.hindsight.spec import CASH, Order, Plan
from app.models.bars import FloatArray, IntArray
from app.planner.inflation import CpiPath
from app.planner.market import PlanError

BoolArray = npt.NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class Table:
    """The legs a search chooses from; plain arrays, so a test can invent them."""

    #: ``[node, node]``: a shekel that waits in cash until a purchase date or the end.
    cash: FloatArray
    #: ``[stock, purchase date, sale date]``: what a shekel put in leaves; 0: it cannot be done.
    net: FloatArray
    #: What of it was taxed away, and the taxable loss of the sale.
    tax: FloatArray
    loss: FloatArray
    #: The nodes of the purchase and of the sale dates.
    buys: IntArray
    sells: IntArray
    foreign: BoolArray
    #: 1 less the conversion fee.
    keep: float = 1.0
    #: What a shekel of loss takes off the tax of a gain of the same day (0: never set off).
    offset: float = 0.0
    #: The most a shekel of loss can ever save, and how much more it can when it comes later.
    credit: float = 0.0
    later: float = 1.0

    def only(
        self, *, stocks: Sequence[int] | None = None, buys: BoolArray | None = None,
        sells: BoolArray | None = None,
    ) -> Table:  # fmt: skip
        """The same with some of the stocks or of the dates alone."""
        a = np.arange(len(self.net)) if stocks is None else np.asarray(stocks, dtype=np.int64)
        b = np.ones(len(self.buys), dtype=bool) if buys is None else buys
        s = np.ones(len(self.sells), dtype=bool) if sells is None else sells
        cut = np.ix_(a, np.flatnonzero(b), np.flatnonzero(s))
        cash = self.cash.copy()
        cash[:, self.buys[~b]] = 0.0  # cash waits for a purchase date
        return replace(
            self, cash=cash, net=self.net[cut], tax=self.tax[cut], loss=self.loss[cut],
            buys=self.buys[b], sells=self.sells[s], foreign=self.foreign[a],
        )  # fmt: skip


#: The most legs a table may have: 24 bytes each, and a search copies some of them (ADR 0287).
MOST_LEGS = 40_000_000


def table(plan: Plan, at: Nodes, cpi: CpiPath) -> Table:
    cash, later = cash_legs(plan, at, cpi)
    shape = (len(plan.assets), len(at.buys), len(at.sells))
    if prod(shape) > MOST_LEGS:
        raise PlanError(
            f"Too many decisions for {len(plan.assets)} stocks: decide less often, or choose fewer"
        )
    net, tax, loss = np.zeros(shape), np.zeros(shape), np.zeros(shape)
    for a, asset in enumerate(plan.assets):
        leg = legs(asset, at.days, at.buys, at.sells, fees=plan.fees, taxes=plan.taxes, cpi=cpi)
        can = held_long(plan, asset, at)
        net[a], tax[a], loss[a] = (np.where(can, x, 0.0) for x in (leg.net, leg.tax, leg.loss))
    taxes, set_off = plan.taxes, plan.taxes.losses.set_off
    return Table(
        cash, net, tax, loss, at.buys, at.sells,
        np.array([a.foreign for a in plan.assets], dtype=bool), 1.0 - plan.conversion,
        taxes.gains if set_off else 0.0,
        max(taxes.gains, taxes.dividend) if set_off else 0.0, later,
    )  # fmt: skip


#: A share of the money: the stock or ``CASH``, the node it is left on, and how much of it.
Part = tuple[int, int, float]


@dataclass(slots=True)
class Choices:
    """:math:`f` and :math:`h` (``route``), and what each node does with a shekel and with a
    shekel's worth of dollars."""

    shekels: FloatArray
    dollars: FloatArray
    of_shekels: dict[int, list[Part]]
    of_dollars: dict[int, list[Part]]

    @classmethod
    def blank(cls, n: int, keep: float) -> Choices:
        return cls(np.ones(n), np.full(n, keep), {}, {})


@dataclass(frozen=True, slots=True)
class Worth:
    """What a shekel in hand on a node is worth in each stock, sold on its best date."""

    shekels: FloatArray
    dollars: FloatArray
    until: IntArray
    can: BoolArray


def worths(t: Table, f: FloatArray, h: FloatArray, row: int, *, refunds: bool) -> Worth:
    """By stock, on purchase date ``row``; ``refunds``: with every loss given back on the best day
    there is."""
    net = t.net[:, row]
    end = np.where(t.foreign[:, None], h[t.sells], f[t.sells])
    value = net * end
    if refunds:
        value = value + t.credit * t.loss[:, row] * refund_worth(t, f)[t.sells]
    value = np.where(net > 0.0, value, -np.inf)
    best = value.max(axis=1)
    can = np.isfinite(best)
    best = np.where(can, best, 0.0)
    # The last date that has it: a longer holding before a shorter one.
    column = value.shape[1] - 1 - np.argmax((value >= (best * (1.0 - EQUAL))[:, None])[:, ::-1], 1)
    return Worth(
        np.where(t.foreign, t.keep * best, best), np.where(t.foreign, best, t.keep * best),
        t.sells[column], can,
    )  # fmt: skip


def refund_worth(t: Table, f: FloatArray) -> FloatArray:
    """The most a shekel of tax saved by a loss on each node can be worth, whenever it comes."""
    best = np.maximum.accumulate(f[::-1])[::-1]
    return np.maximum(f, t.later * np.append(best[1:], 0.0))


def wait(t: Table, f: FloatArray, i: int) -> tuple[float, int]:
    """The most a shekel that waits in cash from node ``i`` is worth, and until when."""
    values = t.cash[i, i + 1 :] * f[i + 1 :]
    top = float(values.max())
    return top, i + 1 + int(np.flatnonzero(values >= top * (1.0 - EQUAL))[-1])


def follow(t: Table, plan: Plan, at: Nodes, choices: Choices, bound: float | None) -> Route:
    """The deposits along ``choices``. With no conversion fee dollars are shekels, so a purchase is
    split alike whatever paid for it, a loss's returned tax too; with one, the shares of a day's
    shekels make up for what its dollars did not buy, and that tax is split by them."""
    last = len(at.days) - 1
    row = {int(node): k for k, node in enumerate(t.buys)}
    column = {int(node): k for k, node in enumerate(t.sells)}
    shekels, dollars = at.money.copy(), np.zeros(last + 1)
    holdings: list[Holding] = []
    orders: list[Order] = []
    for i in range(last):
        day, home, abroad = int(at.days[i]), float(shekels[i]), float(dollars[i])
        if t.keep == 1.0:
            home, abroad = home + abroad, 0.0
        into: dict[tuple[int, int], list[float]] = {}  # the sum put in, and the fee on it
        turned: dict[tuple[int, int], float] = {}  # dollars into shekels, by what they go to
        for a, j, share in choices.of_dollars.get(i, [(CASH, i, 1.0)]) if abroad > 0.0 else []:
            if a != CASH and t.foreign[a]:
                into[a, j] = [share * abroad, 0.0]
                orders.append(Order(day, a, int(at.days[j]), dollars=True, share=share))
            else:
                turned[a, j] = share * abroad * t.keep
        # Dollars that are only turned into shekels go where the shekels go.
        home += turned.pop((CASH, i), 0.0)
        parts = {(a, j): share * home for a, j, share in choices.of_shekels.get(i, [])}
        for key, amount in turned.items():
            parts[key] = parts.get(key, 0.0) + amount
        total = sum(parts.values())
        for (a, j), amount in parts.items():
            if amount <= 0.0:
                continue
            orders.append(Order(day, a, int(at.days[j]), share=min(amount / total, 1.0)))
            fee = (1.0 - t.keep) * amount if a != CASH and t.foreign[a] else 0.0
            put = into.setdefault((a, j), [0.0, 0.0])
            put[0] += amount - fee
            put[1] += fee
        for (a, j), (paid, converted) in into.items():
            abroad_too = a != CASH and bool(t.foreign[a])
            if a == CASH:
                net, loss = float(t.cash[i, j]), 0.0
            else:
                net = float(t.net[a, row[i], column[j]])
                loss = float(t.loss[a, row[i], column[j]])
            received = paid * net
            (dollars if abroad_too else shekels)[j] += received
            holdings.append(
                Holding(a, day, int(at.days[j]), paid, received, converted, paid * loss)
            )
    final = float(shekels[last] + t.keep * dollars[last])
    return Route(
        deposited=sum(d.amount for d in plan.deposits),
        final=final,
        bound=None if bound is None else max(bound, final),
        holdings=holdings,
        orders=orders,
        in_order=in_order(holdings),
    )
