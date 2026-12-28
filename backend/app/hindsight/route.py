r"""The search (MX1, ADR 0279): the route that leaves the most, by dynamic programming.

**Values.** Let :math:`f_i` be the most one shekel in cash on node :math:`i` can be worth at the
end, and :math:`h_i` the same of a shekel's worth of dollars just received for a sale. With
:math:`\kappa` the conversion fee, :math:`M_0` cash's legs and :math:`M_a` a stock's (``legs``),
backwards from :math:`f_n = 1, h_n = 1 - \kappa`:

.. math::
    f_i &= \max\big(\max_{j > i} M_0(i, j) f_j,\;
        \max_{a \text{ in shekels},\, j} M_a(i, j) f_j,\;
        (1 - \kappa) \max_{a \text{ in dollars},\, j} M_a(i, j) h_j\big) \\
    h_i &= \max\big((1 - \kappa) f_i,\; \max_{a \text{ in dollars},\, j} M_a(i, j) h_j\big)

over the dates :math:`i` one may buy and :math:`j` one may sell. A purchase starts a new cost, so
all of its tax is inside its own leg, and every cost is a share of the sum: each shekel's best
route does not depend on the others, and what is left is :math:`\sum_d D_d f_d`. Dollars are not
kept waiting: between a sale and a purchase of another day the money is in cash, in shekels, and
cash waits for a purchase date or for the end. The conversion fee is a cost of the way, not of the
stock: it is not taken off the taxed gain.

**What is exact.** The search taxes each sale by itself. The law also sets a loss against gains and
dividends, which ties sales together. The most a loss :math:`L` can ever save is
:math:`\max(\tau, \tau_d) L`, on its own day at the earliest. A shekel in hand later is worth at
most :math:`\rho` of one in hand now, as this one could have waited in cash: with :math:`g` the
growth of cash before tax over the plan and :math:`\tau_0` its tax,
:math:`\rho = g / (1 + (1 - \tau_0)(g - 1))`. A dollar saved is worth at most
:math:`f / (1 - \kappa)`. So the same recursion with each leg worth
:math:`M + \rho \max(\tau, \tau_d) L / (1 - \kappa)^2` is a **bound** no plan can pass, whatever
it does with its losses. When the two are equal the answer is
exact, and that is most plans: a stock that ends below what was paid is worse than cash even with
its whole loss given back. But a stock can end above it and still be a loss to the tax, as its
reinvested dividends were added to its cost, or on the real base with a rise under the CPI's.

**Which units are sold.** Each purchase is sold on its own best date, so a later purchase of a
stock may be sold before an earlier one. The tax takes them in the order they were bought unless
the seller proves otherwise (``capital_gains.RULES``, "fifo"): ``Route.in_order`` says whether it
matters here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

import numpy as np
import numpy.typing as npt

from app.hindsight.dates import Nodes, nodes
from app.hindsight.legs import Legs, cash_legs, legs
from app.hindsight.spec import CASH, Order, Plan, Target
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.inflation import CpiPath
from app.planner.market import AssetData

#: Two values closer than this share are one: cash is taken before a stock, and a longer holding
#: before a shorter one.
EQUAL = 1e-12


@dataclass(frozen=True, slots=True)
class Holding:
    """Money that went into one asset on one date and out of it on another."""

    #: The position in the plan's assets, or ``CASH``.
    asset: int
    #: Day numbers.
    bought: int
    sold: int
    #: Shekels put in, and shekels out after the commission and the tax.
    paid: float
    received: float
    #: What the conversion on the way in and on the way out took.
    converted: float
    #: The taxable loss of the sale, which the search did not use.
    loss: float


@dataclass(frozen=True, slots=True)
class Route:
    #: Deposited, before the deposit fee.
    deposited: float
    #: What is left at the end, everything sold, each sale taxed by itself.
    final: float
    #: No plan under the same limits can leave more, however its losses are set off (None: not
    #: known).
    bound: float | None
    holdings: list[Holding]
    #: The same route as what to do on each date, for the replay.
    orders: list[Order]
    #: No purchase of a stock (or of cash) is sold before an earlier purchase of it.
    in_order: bool
    #: Instead of ``orders``: the shares the account is brought to on each day (MX4).
    targets: list[Target] = field(default_factory=list[Target])
    #: The fixed shares found or given, by stock, cash last.
    weights: tuple[float, ...] | None = None

    @property
    def exact(self) -> bool:
        return self.bound is not None and self.bound <= self.final * (1.0 + 1e-9)


@dataclass(slots=True)
class Market:
    """The best leg of one currency's stocks between each two dates, and whose it is."""

    net: FloatArray
    loss: FloatArray
    who: IntArray

    @classmethod
    def empty(cls, shape: tuple[int, int]) -> Market:
        return cls(np.zeros(shape), np.zeros(shape), np.full(shape, CASH, dtype=np.int64))

    def add(self, asset: int, leg: Legs, credit: float = 0.0) -> None:
        """Another stock, its loss worth ``credit`` of itself."""
        worth = leg.net + credit * leg.loss
        better = worth > self.net
        self.net = np.where(better, worth, self.net)
        self.loss = np.where(better, leg.loss, self.loss)
        self.who = np.where(better, asset, self.who)


@dataclass(frozen=True, slots=True)
class Values:
    """:math:`f` and :math:`h`, and each node's choice: the asset and the node it is left on
    (dollars: ``CASH`` turns them into shekels on the spot)."""

    shekels: FloatArray
    dollars: FloatArray
    from_shekels: list[tuple[int, int]]
    from_dollars: list[tuple[int, int]]


def solve(
    cash: FloatArray, home: Market, abroad: Market, buys: IntArray, sells: IntArray, keep: float
) -> Values:
    """The recursion of the module docstring; ``keep`` is :math:`1 - \\kappa`."""
    n = len(cash)
    f, h = np.ones(n), np.full(n, keep)
    from_f, from_h = [(CASH, n - 1)] * n, [(CASH, n - 1)] * n
    row = {int(node): k for k, node in enumerate(buys)}
    for i in range(n - 2, -1, -1):
        f[i], j = _best(cash[i, i + 1 :] * f[i + 1 :])
        from_f[i] = (CASH, i + 1 + j)
        dollars, choice = 0.0, (CASH, i)
        if (k := row.get(i)) is not None:
            value, j = _best(home.net[k] * f[sells])
            if value > f[i] * (1.0 + EQUAL):
                f[i], from_f[i] = value, (int(home.who[k, j]), int(sells[j]))
            dollars, j = _best(abroad.net[k] * h[sells])
            choice = (int(abroad.who[k, j]), int(sells[j]))
            if keep * dollars > f[i] * (1.0 + EQUAL):
                f[i], from_f[i] = keep * dollars, choice
        h[i], from_h[i] = keep * f[i], (CASH, i)
        if dollars > h[i] * (1.0 + EQUAL):
            h[i], from_h[i] = dollars, choice
    return Values(f, h, from_f, from_h)


def _best(values: FloatArray) -> tuple[float, int]:
    """The largest value and the last place that has it."""
    top = float(values.max())
    return top, int(np.flatnonzero(values >= top * (1.0 - EQUAL))[-1])


def find(plan: Plan, cpi: CpiPath, at: Nodes | None = None) -> Route:
    """The route that leaves the most under ``plan``'s rhythms and holding times (its ``Limits`` are
    ``search``'s), and the bound no plan can pass; ``at``: its nodes, when they are not
    ``nodes(plan)``."""
    if not 0.0 <= plan.conversion < 1.0:
        raise ValueError("The conversion fee is a share, less than the whole")
    at = at or nodes(plan)
    keep = 1.0 - plan.conversion
    cash, later = cash_legs(plan, at, cpi)
    credit = later * max(plan.taxes.gains, plan.taxes.dividend) / keep**2
    # As the search takes them and with every loss given back.
    taken, most = markets(plan, at, cpi, 0.0, credit)
    values = solve(cash, *taken, at.buys, at.sells, keep)
    high = solve(cash, *most, at.buys, at.sells, keep)
    final, holdings, orders = _follow(values, plan, at, cash, taken)
    return Route(
        deposited=sum(d.amount for d in plan.deposits),
        final=final,
        bound=max(float(at.money @ high.shekels), final),
        holdings=holdings,
        orders=orders,
        in_order=in_order(holdings),
    )


def markets(plan: Plan, at: Nodes, cpi: CpiPath, *credits: float) -> list[tuple[Market, Market]]:
    """The best legs in shekels and in dollars, once for each worth of a loss."""
    shape = (len(at.buys), len(at.sells))
    out = [(Market.empty(shape), Market.empty(shape)) for _ in credits]
    for a, asset in enumerate(plan.assets):
        leg = legs(asset, at.days, at.buys, at.sells, fees=plan.fees, taxes=plan.taxes, cpi=cpi)
        can = held_long(plan, asset, at)
        leg = Legs(np.where(can, leg.net, 0.0), np.where(can, leg.loss, 0.0))
        for pair, credit in zip(out, credits, strict=True):
            pair[asset.foreign].add(a, leg, credit)
    return out


def held_long(plan: Plan, asset: AssetData, at: Nodes) -> npt.NDArray[np.bool_]:
    """``[i, j]``: a purchase on the i-th date may be sold on the j-th. A stock's last bar and the
    end sell it however short it was held."""
    day, sold = at.days[at.sells], at.sells_for
    must = (day == asset.days[-1]) | (day == at.days[-1])

    def after(months: int) -> IntArray:
        bought = (EPOCH + timedelta(days=int(d)) for d in at.buys_for)
        return np.array([day_number(add_months(d, months)) for d in bought])[:, None]

    can = np.broadcast_to(must | at.free, (len(at.buys), len(sold)))
    if plan.least_months:
        can = must | (at.free & (sold >= after(plan.least_months)))
    if plan.most_months:
        can = can & (sold <= after(plan.most_months))
    return can


def _follow(
    values: Values, plan: Plan, at: Nodes, cash: FloatArray, markets: tuple[Market, Market]
) -> tuple[float, list[Holding], list[Order]]:
    """The deposits along the route: what is left at the end, every holding on the way, and the
    orders that make them."""
    keep = 1.0 - plan.conversion
    row = {int(node): k for k, node in enumerate(at.buys)}
    column = {int(node): k for k, node in enumerate(at.sells)}
    last = len(at.days) - 1
    shekels, dollars = at.money.copy(), np.zeros(last + 1)
    holdings: list[Holding] = []
    orders: list[Order] = []
    for i in range(last):
        into: dict[tuple[int, int], list[float]] = {}  # the sum put in, and the fee on it
        to = values.from_dollars[i]
        if dollars[i] > 0.0 and to[0] != CASH:
            into[to] = [float(dollars[i]), 0.0]
            orders.append(Order(int(at.days[i]), to[0], int(at.days[to[1]]), dollars=True))
        elif dollars[i] > 0.0:
            shekels[i] += keep * dollars[i]
        if shekels[i] > 0.0:
            to = values.from_shekels[i]
            orders.append(Order(int(at.days[i]), to[0], int(at.days[to[1]])))
            fee = plan.conversion * float(shekels[i]) if _foreign(plan, to[0]) else 0.0
            put = into.setdefault(to, [0.0, 0.0])
            put[0] += float(shekels[i]) - fee
            put[1] += fee
        for (a, j), (paid, converted) in into.items():
            if a == CASH:
                net, loss = cash[i, j], 0.0
            else:
                market = markets[_foreign(plan, a)]
                net, loss = (x[row[i], column[j]] for x in (market.net, market.loss))
            received = paid * float(net)
            back = _foreign(plan, a) and (j == last or values.from_dollars[j][0] == CASH)
            (dollars if _foreign(plan, a) else shekels)[j] += received
            holdings.append(
                Holding(
                    asset=a,
                    bought=int(at.days[i]),
                    sold=int(at.days[j]),
                    paid=paid,
                    received=received,
                    converted=converted + (plan.conversion * received if back else 0.0),
                    loss=paid * float(loss),
                )
            )
    return float(shekels[last] + keep * dollars[last]), holdings, orders


def _foreign(plan: Plan, asset: int) -> bool:
    return asset != CASH and plan.assets[asset].foreign


def in_order(holdings: list[Holding]) -> bool:
    """Whether the purchases of every stock, and of cash, are sold in the order they were made."""
    latest: dict[int, int] = {}
    for x in sorted(holdings, key=lambda x: (x.bought, x.sold)):
        if x.sold < latest.get(x.asset, x.sold):
            return False
        latest[x.asset] = x.sold
    return True
