r"""A leg: buy one asset on one date, hold it, sell it on another (MX1, ADR 0279).

:math:`M(i, j)` is the shekels in hand after the sale and its tax, for each shekel put in. With the
close :math:`p_s` and the shekels per unit of currency :math:`x_s`, the units grown by net dividends
:math:`G_s` (``market.growth``), the monthly fee :math:`\varphi = 1 - (1 - \mu)^{1/12}` taken at
every month end from the purchase's day until before the sale's, :math:`K_s = (1 - \varphi)^{n_s}`
with :math:`n_s` the month ends before day :math:`s`, and the commissions :math:`\beta, \sigma`:

.. math::
    u_i = \frac{1}{(1 + \beta)\,p_i x_i G_i K_i}, \qquad
    S(i, j) = (1 - \sigma)\,u_i K_j G_j p_j x_j

are the units bought per shekel (in "bar 0 units") and what they sell for. The fee sales on the way
bring :math:`F(i, j) = u_i \sum_m \varphi K_m G_m p_m x_m`, and the reinvested dividends add
:math:`u_i (R_j - R_i)` to the cost, :math:`R_s = \sum_{t \le s} K_t (G_t - G_{t-1}) p_t x_t`; on
the index :math:`I` of the tax base every term is divided by its own day's level. So

.. math::
    C = 1 + u_i (R_j - R_i), \qquad
    \hat C = I_j \Big(\frac{1}{I_i} + u_i (\hat R_j - \hat R_i)\Big), \qquad
    T = S + F - \hat C

(by the law ``capital_gains.taxable`` of :math:`S + F`, :math:`C` and :math:`\hat C`), and
:math:`M = S - \tau \max(T, 0)`. Every sum is a difference of running sums over the bars, so a leg
costs a few operations whatever its length. It is ``market.run_market`` of one deposit, taxed at
the end.

**A loss.** :math:`\max(-T, 0)` is returned beside :math:`M`: the search taxes each sale by itself,
and what a loss could save elsewhere is only in its bound (``route``).

**Cash** is a leg too: a fund with a bar on every day, whose price grows by
:math:`\max((1 + r)(1 - \mu), 1)^{1/365.25}` a day at the rate :math:`r` of the day before. The
account's fee is taken from its yield day by day, not at a month end, and money steps out of a fund
that yields less than the fee. On the real base its tax is by the law's caps, so a fall of the CPI
is not a gain: cash never loses, and is never a loss to the tax.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import timedelta

import numpy as np

from app.hindsight.dates import Nodes
from app.hindsight.spec import DEPOSIT_TAX, Plan
from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import taxable as law_taxable
from app.planner.deposit_rules import Rates
from app.planner.deposits import EPOCH
from app.planner.inflation import CpiPath
from app.planner.market import (
    DAYS_PER_YEAR,
    MAX_STALE_DAYS,
    AssetData,
    Fees,
    PlanError,
    TaxBase,
    Taxes,
    growth,
    index_level,
    month_ends,
)


@dataclass(frozen=True, slots=True)
class Legs:
    """``[i, j]``: bought on the i-th purchase date and sold on the j-th sale date. 0 where the
    asset cannot be bought, sold or held so: cash, never below 1, is always better."""

    net: FloatArray
    #: The taxable loss, positive (0 for a gain).
    loss: FloatArray
    #: The tax taken off ``net``.
    tax: FloatArray = field(default_factory=lambda: np.zeros(0))


def legs(
    asset: AssetData,
    days: IntArray,
    buys: IntArray,
    sells: IntArray,
    *,
    fees: Fees,
    taxes: Taxes,
    cpi: CpiPath,
) -> Legs:
    """The legs of ``asset`` between the days ``days[buys]`` and ``days[sells]``; the last of
    ``days`` is the end, sold on the last bar at most ``MAX_STALE_DAYS`` before it."""
    first, end = int(days[0]), int(days[-1])
    kept = slice(*np.searchsorted(asset.days, [first, end + 1]))
    a = replace(asset, **{k: getattr(asset, k)[kept] for k in ("days", "close", "factor", "fx")})
    shape = (len(buys), len(sells))
    if len(a.days) == 0:
        return Legs(np.zeros(shape), np.zeros(shape), np.zeros(shape))
    if not np.all(np.isfinite(a.fx)):
        day = EPOCH + timedelta(days=int(a.days[np.argmin(np.isfinite(a.fx))]))
        raise PlanError(f"No exchange rate for {a.symbol} on {day}")

    price = a.close * a.fx
    grown, _ = growth(a, taxes.dividend)
    level = index_level(a, taxes.base, cpi)
    fee_days = month_ends(first, end)
    rate = 1.0 - (1.0 - fees.management) ** (1.0 / 12.0)
    kept_of = (1.0 - rate) ** np.arange(len(fee_days) + 1)  # after so many month ends
    step = np.zeros(len(price))
    step[1:] = np.diff(grown) * price[1:] * kept_of[np.searchsorted(fee_days, a.days[1:])]
    reinvested, reinvested_indexed = np.cumsum(step), np.cumsum(step / level)
    fee_bar = np.searchsorted(a.days, fee_days, "right") - 1
    taken = rate * kept_of[:-1] * np.where(fee_bar >= 0, (grown * price)[fee_bar], 0.0)
    fees_sold = np.concatenate(([0.0], np.cumsum(taken)))

    def at(nodes: IntArray) -> tuple[IntArray, IntArray, IntArray]:
        """The bar on or before each node, how old it is, and the month ends before the node."""
        bar = np.searchsorted(a.days, days[nodes], "right") - 1
        return bar, days[nodes] - a.days[bar], np.searchsorted(fee_days, days[nodes])

    i, late, paid_i = at(buys)
    j, stale, paid_j = at(sells)
    can_buy = (i >= 0) & (late == 0)
    can_sell = (j >= 0) & ((stale == 0) | ((days[sells] == end) & (stale <= MAX_STALE_DAYS)))
    units = 1.0 / ((1.0 + fees.buy) * price[i] * grown[i] * kept_of[paid_i])[:, None]
    sold = (1.0 - fees.sell) * units * (kept_of[paid_j] * grown[j] * price[j])
    proceeds = sold + units * (fees_sold[paid_j] - fees_sold[paid_i][:, None])
    indexed = level[j] * (
        1.0 / level[i][:, None] + units * (reinvested_indexed[j] - reinvested_indexed[i][:, None])
    )
    if taxes.base is TaxBase.LAW:
        cost = 1.0 + units * (reinvested[j] - reinvested[i][:, None])
        result = law_taxable(proceeds, cost, indexed)
    else:
        result = proceeds - indexed
    can = can_buy[:, None] & can_sell & (days[sells] > days[buys][:, None])
    tax = taxes.gains * np.maximum(result, 0.0)
    return Legs(
        np.where(can, sold - tax, 0.0),
        np.where(can, np.maximum(-result, 0.0), 0.0),
        np.where(can, tax, 0.0),
    )


def cash_legs(plan: Plan, nodes: Nodes, cpi: CpiPath) -> tuple[FloatArray, float]:
    """What a shekel in cash leaves from each node to a purchase date or to the end (0 to the other
    nodes: money waits for something); and the most one that joins later can leave over it."""
    taxes = cash_taxes(plan)
    every, last = np.arange(len(nodes.days)), len(nodes.days) - 1
    held = fund(plan, int(nodes.days[0]), int(nodes.days[-1]))
    left = legs(held, nodes.days, every, every, fees=Fees(), taxes=taxes, cpi=cpi).net
    grown = float(held.close[-1])
    return (
        np.where(np.isin(every, [*nodes.buys, last]), left, 0.0),
        grown / (1.0 + (1.0 - taxes.gains) * (grown - 1.0)),
    )


def cash_taxes(plan: Plan) -> Taxes:
    """The tax of what cash earns."""
    if plan.cash.deposit:
        return replace(plan.taxes, gains=DEPOSIT_TAX, base=TaxBase.NOMINAL)
    law = plan.taxes.base is TaxBase.REAL
    return replace(plan.taxes, base=TaxBase.LAW) if law else plan.taxes


def fund(plan: Plan, first: int, end: int) -> AssetData:
    """What cash is held in, as an asset with a bar on every day."""
    days = np.arange(first, end + 1, dtype=np.int64)
    rate = plan.cash.rate
    if isinstance(rate, Rates):
        yearly = rate.values[np.maximum(np.searchsorted(rate.days, days, "right") - 1, 0)]
    else:
        yearly = np.full(len(days), rate)
    fee = plan.fees.management if plan.cash.managed else 0.0
    least = 0.0 if plan.cash.locked else 1.0
    daily = np.maximum((1.0 + yearly[:-1]) * (1.0 - fee), least) ** (1.0 / DAYS_PER_YEAR)
    price = np.concatenate(([1.0], np.cumprod(daily)))
    ones = np.ones(len(days))
    return AssetData("Cash", 1.0, days, price, price, price, price, ones, ones)
