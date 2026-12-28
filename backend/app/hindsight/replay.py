r"""The replay (MX2, ADR 0280): an account run day by day on a list of orders, as a broker's
statement would show it.

It is written apart from the search and shares no code with it: the search prices a purchase and its
sale with one formula, and the replay walks the calendar with units, lots and a year's tax. Where
the search leaves nothing out the two must agree (:func:`agrees`), and every number on screen is the
replay's.

**A day**, in this order:

1. *Dividends.* Yahoo's adjusted close over the close steps up by :math:`r` on an ex-dividend bar:
   the dividend is :math:`U P (r - 1)` on :math:`U` units at the close :math:`P`. After its tax it
   buys more of the same stock, without a commission and into the same lots; with whole shares it
   waits in cash.
2. *Deposits*, less the deposit fee, and what is due that day out of cash.
3. *Sales* due that day. A sale's units leave the stock's lots in the order they were bought (first
   in, first out). It pays the commission and its own tax.
4. *Purchases*, by the orders. A trade costs its commission, a share of it or the least one. With
   whole shares what does not buy one waits in cash until the next purchase. On a day with a
   *target* (MX4) the money in hand goes to what is under its share of the account instead, after
   the sales of what is over it when the target sells (:class:`_Aim`).
5. *A month's end:* the management fee's share of every stock, and the flat fee, first out of cash
   and then of every stock. As in the Market plan these sales pay no commission, and their gain is
   taxed when the rest of the lot is sold. With whole shares both come out of cash, and what is
   missing out of plain sales, the largest holding first. A fee that is more than the account has
   left sells it all and takes what there is.
6. *A year's end:* the year is settled and its unused loss carried on.

**The tax.** Every sale pays the tax of its own gains. Then the year so far is settled as if it
closed that day (``capital_gains.settle``, by the plan's loss rules): what its losses save comes
back on that day, never before the loss, so the search's bound holds. What a later dividend or sale
makes owed again is paid out of the day's money, and then as a fee is. A bank deposit's interest is
taxed apart.

**The surtax** (``spec.Surtax``, when the plan has one) is settled with the year so far too: after a
sale, and at the year's end for what a dividend added. Its income is the gains the year is taxed on,
the dividends no loss was set against, and a bank deposit's interest, as the portfolio's tax page
counts it (``ledger.tax``).

**The net line** of a day is what would be in hand had the plan ended there, everything sold at the
close: after the commissions, the conversion and the year's tax, and before that day's month-end
fees, as a sale on that day goes before them. The last day's is the final sum.

**Every shekel has a name** (:data:`STEPS`). Between two closes a stock's value moves by
:math:`U (c' x' - c x)`, split evenly: :math:`U (c' - c)(x + x')/2` is the price's and
:math:`U (x' - x)(c + c')/2` the dollar's. The steps, the deposits and nothing else add up to the
final sum. A step is by stock; what is of no stock (cash, the flat fee, the deposit fee, what the
losses save) is on the last row.

**Whole shares** let dividends wait in cash, which the search does not do, so its bound is none for
them. For every other cost the search leaves out, it is one: each only takes money.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import timedelta
from typing import Literal

import numpy as np

from app.hindsight.route import Route
from app.hindsight.spec import CASH, DEPOSIT_TAX, Order, Plan, Target
from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import Paid, YearResults, first_in, settle, taxable
from app.planner.deposit_rules import Rates
from app.planner.deposits import EPOCH, day_number
from app.planner.inflation import CpiPath
from app.planner.market import (
    DAYS_PER_YEAR,
    MAX_STALE_DAYS,
    PlanError,
    TaxBase,
    dividend_rate,
    index_level,
    month_ends,
)

#: What moved the money, in the order shown. Each is a sum by stock, cash and the account itself
#: last; the costs and the taxes are negative.
STEPS = (
    "price", "dollar", "dividends", "cash", "deposit_fee", "commission", "conversion",
    "management", "monthly", "dividend_tax", "gains_tax", "set_off", "surtax",
)  # fmt: skip
#: Less than this share of a sum is rounding.
DUST = 1e-12
#: The replay and the search are one number up to this share.
SAME = 1e-9
#: ``until`` of money left over: it waits for the next purchase.
NEXT = -1

Kind = Literal["deposit", "buy", "sell", "wait"]


@dataclass(slots=True)
class Action:
    """A row of what was done. ``wait`` puts money in cash until a later date."""

    day: int
    kind: Kind
    asset: int
    #: Shekels: put in, brought by the sale before its costs, or left to wait.
    amount: float
    units: float = 0.0
    #: In the stock's currency, and the shekels per unit of it.
    price: float = 0.0
    rate: float = 1.0
    commission: float = 0.0
    converted: float = 0.0
    #: The tax of the sale by itself, and what it made after it.
    tax: float = 0.0
    profit: float = 0.0
    #: ``NEXT`` for a purchase that a later target sold a part of, or may have.
    until: int = NEXT
    #: After the day: what is in cash, and the net line.
    cash: float = 0.0
    worth: float = 0.0

    @property
    def net(self) -> float:
        """What a sale left, before a conversion."""
        return self.amount - self.commission - self.tax


@dataclass(frozen=True, slots=True)
class Replay:
    #: Every calendar day, from the first deposit to the end.
    days: IntArray
    #: What everything would leave if sold at the day's close.
    net: FloatArray
    #: The same before the day's deposit and trades (``net`` on a day with no deposit).
    before: FloatArray
    #: The value of each stock (rows) on each day, cash last, before any cost of selling.
    values: FloatArray
    #: Put in on each day, before the deposit fee.
    deposits: FloatArray
    actions: list[Action]
    #: ``STEPS`` by stock, cash and the account itself last.
    steps: dict[str, FloatArray]
    final: float


class _Account:
    """The lots and the holdings of every stock and of cash (``CASH``, the last row), and the tax
    year in hand. A lot is a purchase, for the tax; a holding is what an order keeps, until when.
    """

    def __init__(self, plan: Plan, cpi: CpiPath, days: IntArray) -> None:
        self.plan, self.days = plan, days
        n, stocks = len(days), len(plan.assets)
        self.close = np.ones((stocks + 1, n))
        self.rate = np.ones((stocks + 1, n))
        self.dividend = np.zeros((stocks + 1, n))  # per unit, in shekels
        self.level = np.ones((stocks + 1, n))
        self.open = np.zeros((stocks + 1, n), dtype=bool)
        for a, x in enumerate(plan.assets):
            bar = np.searchsorted(x.days, days, "right") - 1
            has = bar >= 0
            self.open[a, has] = x.days[bar[has]] == days[has]
            self.close[a, has], self.rate[a, has] = x.close[bar[has]], x.fx[bar[has]]
            self.level[a, has] = index_level(x, plan.taxes.base, cpi)[bar[has]]
            grown = np.ones(len(x.days))
            grown[1:] = x.factor[1:] / x.factor[:-1]
            grown[1:] *= (1.0 + x.dividend_yield) ** (np.diff(x.days) / DAYS_PER_YEAR)
            paid = (grown - 1.0) * x.close * x.fx
            self.dividend[a, self.open[a]] = paid[bar[self.open[a]]]
        self.close[CASH], self.cash_fee = self._cash()
        #: The law's caps: a gain is taxed on no more than its nominal part.
        self.capped = np.full(stocks + 1, plan.taxes.base is TaxBase.LAW)
        if plan.taxes.base in (TaxBase.LAW, TaxBase.REAL) and not plan.cash.deposit:
            self.capped[CASH], self.level[CASH] = True, cpi.at(days)
        self.price = self.close * self.rate
        self.foreign = np.array([*(a.foreign for a in plan.assets), False])
        self.keep = np.where(self.foreign, 1.0 - plan.conversion, 1.0)
        end = int(days[-1])
        #: The day each stock is sold at the latest: the end, or its last bar when it stops before.
        self.leaves = [
            int(a.days[-1]) if a.days[-1] < end - MAX_STALE_DAYS else end for a in plan.assets
        ]
        self.lost = np.array([*(dividend_rate(a, plan.taxes.dividend) for a in plan.assets), 0.0])
        # The lots, in the order they were bought: whose, the units, the cost as paid and over the
        # index of its day, and what the fee sales already brought.
        self.whose = np.zeros(0, dtype=np.int64)
        self.units, self.cost, self.linked, self.brought = (np.zeros(0) for _ in range(4))
        self.holdings: dict[tuple[int, int], float] = {}  # (whose, until): units
        self.year, self.carried, self.withheld = YearResults(), 0.0, 0.0
        #: Of the calendar year in hand: which it is, a bank deposit's interest, the surtax paid.
        self.calendar, self.interest, self.surtax = 0, 0.0, 0.0
        self.paid_out = np.zeros(stocks + 1)  # the year's dividends, gross
        self.steps = {name: np.zeros(stocks + 1) for name in STEPS}
        self.actions: list[Action] = []

    def _cash(self) -> tuple[FloatArray, FloatArray]:
        """A price for cash on every day, and the part of it the account's fee took that day."""
        cash = self.plan.cash
        price, fee = np.ones(len(self.days)), np.zeros(len(self.days))
        managed = self.plan.fees.management if cash.managed else 0.0
        for d in range(1, len(self.days)):
            yearly = cash.rate
            if isinstance(yearly, Rates):
                yearly = yearly.on(int(self.days[d - 1]))
            gross = (1.0 + yearly) ** (1.0 / DAYS_PER_YEAR)
            net = ((1.0 + yearly) * (1.0 - managed)) ** (1.0 / DAYS_PER_YEAR)
            if (
                net <= 1.0 and not cash.locked
            ):  # money steps out of a fund that yields no more than the fee
                gross = net = 1.0
            price[d] = price[d - 1] * net
            fee[d] = price[d - 1] * (gross - net)
        return price, fee

    # ------------------------------------------------------------ the lots

    def held(self) -> FloatArray:
        """The units of each stock and of cash."""
        return np.bincount(self.whose % len(self.keep), self.units, len(self.keep))

    def add(self, asset: int, units: float, cost: float, d: int, until: int) -> None:
        self.whose = np.append(self.whose, asset)
        self.units = np.append(self.units, units)
        self.cost = np.append(self.cost, cost)
        self.linked = np.append(self.linked, cost / self.level[asset, d])
        self.brought = np.append(self.brought, 0.0)
        self.holdings[asset, until] = self.holdings.get((asset, until), 0.0) + units

    def results(self, share: FloatArray, kept: FloatArray, d: int) -> FloatArray:
        """The taxable result of selling ``share`` of each lot, ``kept[lot]`` of its price left by
        the commission."""
        whose = self.whose
        proceeds = share * (self.units * self.price[whose, d] * kept + self.brought)
        cost, linked = share * self.cost, share * self.linked * self.level[whose, d]
        return np.where(self.capped[whose], taxable(proceeds, cost, linked), proceeds - linked)

    def commission(self, values: FloatArray, rate: float, d: int) -> FloatArray:
        """Of trading ``values`` of each stock and of cash: a share of it, or the least there is
        in the stock's own currency. Cash pays none."""
        paid = np.maximum(rate * values, self.plan.least_commission * self.rate[:, d])
        paid[CASH] = 0.0
        return np.where(values > 0.0, paid, 0.0)

    def fee(self, asset: int, value: float, rate: float, d: int) -> float:
        values = np.zeros(len(self.keep))
        values[asset] = value
        return float(self.commission(values, rate, d)[asset])

    # ------------------------------------------------------------ the tax

    def own_tax(self, results: FloatArray) -> FloatArray:
        """Each lot's tax by itself."""
        rate = np.full(len(results), self.plan.taxes.gains)
        if self.plan.cash.deposit:
            rate[self.whose == CASH] = DEPOSIT_TAX
        return rate * np.maximum(results, 0.0)

    def note(self, year: YearResults, results: FloatArray) -> float:
        """The results in the tax year; a bank deposit's interest, which is taxed apart."""
        interest = 0.0
        for sign in (1.0, -1.0):
            sums = np.bincount(
                self.whose % len(self.keep), np.maximum(sign * results, 0.0), len(self.keep)
            )
            if self.plan.cash.deposit:
                interest, sums[CASH] = max(interest, sign * float(sums[CASH])), 0.0
            for a in np.flatnonzero(sums).tolist():
                stock = a < len(self.plan.assets)
                year.add(sign * float(sums[a]), stock and self.plan.assets[a].abroad)
        return interest

    def due(self, year: YearResults, interest: float) -> tuple[float, float, float]:
        """The gains tax of ``year`` if it closed now, less the dividend tax its losses return; its
        surtax; and the loss it carries on."""
        taxes = self.plan.taxes
        paid = np.flatnonzero(self.paid_out).tolist()
        dividends = [
            Paid(
                float(self.paid_out[k]),
                max(taxes.dividend - a.withheld, 0.0),
                a.abroad,
                a.fund,
                min(a.withheld, taxes.dividend),
            )
            for k, a in ((k, self.plan.assets[k]) for k in paid)
        ]
        settled = settle(year, self.carried, dividends, taxes.dividend, taxes.losses)
        surtax = 0.0
        if self.plan.surtax is not None:
            dividend = float(self.paid_out.sum())
            if taxes.losses.dividends:  # else a loss from abroad is spent on them, and they stay
                dividend -= settled.against_dividends
            surtax = self.plan.surtax.of(self.calendar, settled.taxable + dividend + interest)
        return taxes.gains * settled.taxable - settled.refund, surtax, settled.carried

    # ------------------------------------------------------------ selling

    def priced(self, asset: int, units: float, d: int) -> tuple[Action, FloatArray, FloatArray]:
        """The sale of ``units`` of ``asset``, its oldest lots first; the share it takes of each
        lot, and the lot's result."""
        mine = np.where(self.whose == asset, self.units, 0.0)
        taken = first_in(mine[None, :], np.array([units]))[0]
        share = np.divide(taken, self.units, out=np.zeros(len(taken)), where=self.units > 0.0)
        gross = float(taken.sum() * self.price[asset, d])
        commission = min(self.fee(asset, gross, self.plan.fees.sell, d), gross)
        kept = np.full(len(taken), 1.0 - commission / gross if gross > 0.0 else 1.0)
        results = self.results(share, kept, d)
        tax = float(self.own_tax(results).sum())
        cost = float((share * self.cost).sum() - (share * self.brought).sum())
        sale = Action(
            int(self.days[d]), "sell", asset, gross, float(taken.sum()),
            float(self.close[asset, d]), float(self.rate[asset, d]), commission, tax=tax,
            profit=gross - commission - tax - cost,
        )  # fmt: skip
        return sale, share, results

    def sell(self, asset: int, units: float, d: int) -> Action:
        sale, share, results = self.priced(asset, units, d)
        self.interest += self.note(self.year, results)
        if not (asset == CASH and self.plan.cash.deposit):
            self.withheld += sale.tax
        self.steps["commission"][asset] -= sale.commission
        self.steps["gains_tax"][asset] -= sale.tax
        stay = 1.0 - share
        left = stay > DUST
        self.whose, self.units = self.whose[left], (self.units * stay)[left]
        self.cost, self.linked = (self.cost * stay)[left], (self.linked * stay)[left]
        self.brought = (self.brought * stay)[left]
        return sale

    def due_today(self, day: int, *, everything: bool, spare: bool) -> dict[int, float]:
        """The units of every holding that ends on ``day``, taken off the list; ``spare``: the
        money left over too."""
        out: dict[int, float] = defaultdict(float)
        for asset, until in [*self.holdings]:
            if everything or until == day or (spare and until == NEXT):
                out[asset] += self.holdings.pop((asset, until))
        return out

    def true_up(self) -> float:
        """What the year's losses save so far, against what its sales paid, less what its surtax
        grew by (negative: owed)."""
        owed, surtax, _ = self.due(self.year, self.interest)
        saved, self.withheld = self.withheld - owed, owed
        added, self.surtax = surtax - self.surtax, surtax
        self.steps["set_off"][CASH] += saved
        self.steps["surtax"][CASH] -= added
        return saved - added

    def would_leave(self, units: FloatArray, d: int) -> tuple[float, float]:
        """The shekels and the dollars that selling ``units`` of each stock and of cash would leave,
        less their commissions and what the year then owes."""
        if not units.any():
            return 0.0, 0.0
        year, withheld, interest = replace(self.year), self.withheld, self.interest
        left = [0.0, 0.0]
        for asset in [a for a in (*range(len(units) - 1), CASH) if units[a] > 0.0]:
            sale, _, results = self.priced(asset, float(units[asset]), d)
            interest += self.note(year, results)
            if not (asset == CASH and self.plan.cash.deposit):
                withheld += sale.tax
            left[int(self.foreign[asset])] += sale.net
        owed, surtax, _ = self.due(year, interest)
        return left[0] + withheld - owed + self.surtax - surtax, left[1]

    # ------------------------------------------------------------ buying

    def buy(self, asset: int, shekels: float, dollars: float, d: int, until: int) -> float:
        """Buy ``asset`` with what the money allows; the shekels left over."""
        if not self.open[asset, d]:
            day = EPOCH + timedelta(days=int(self.days[d]))
            raise PlanError(f"{self.plan.assets[asset].symbol} did not trade on {day}")
        keep, price = float(self.keep[asset]), float(self.price[asset, d])
        budget = dollars + shekels * keep
        rate = self.plan.fees.buy
        value = budget / (1.0 + rate)
        if self.fee(asset, value, rate, d) > rate * value:
            value = budget - self.fee(asset, value, rate, d)
        if self.plan.whole_shares:
            value = np.floor(value / price * (1.0 + 1e-12)) * price
        if value <= 0.0:
            self.steps["conversion"][asset] -= dollars * (1.0 - keep)
            return shekels + dollars * keep
        commission = self.fee(asset, value, rate, d)
        in_shekels, in_dollars = shekels, dollars
        if self.plan.whole_shares:
            in_dollars = min(dollars, value + commission)
            in_shekels = min((value + commission - in_dollars) / keep, shekels)
        spent = in_dollars + in_shekels * keep
        converted = (in_shekels + dollars - in_dollars) * (1.0 - keep)
        self.steps["commission"][asset] -= commission
        self.steps["conversion"][asset] -= converted
        self.add(asset, value / price, spent, d, until)
        self.actions.append(
            Action(
                int(self.days[d]), "buy", asset, value, value / price, float(self.close[asset, d]),
                float(self.rate[asset, d]), commission, converted, until=until,
            )
        )  # fmt: skip
        return shekels - in_shekels + (dollars - in_dollars) * keep

    def wait(self, shekels: float, d: int, until: int) -> None:
        if shekels > 0.0:
            self.add(CASH, shekels / float(self.price[CASH, d]), shekels, d, until)

    # ------------------------------------------------------------ the days

    def pay_dividends(self, d: int) -> None:
        per_unit = self.dividend[:, d]
        if not per_unit.any():
            return
        gross = self.held() * per_unit
        net = gross * (1.0 - self.lost)
        self.paid_out += gross
        self.steps["dividends"] += gross
        self.steps["dividend_tax"] -= gross - net
        if self.plan.whole_shares:
            self.steps["conversion"] -= net * (1.0 - self.keep)
            self.wait(float((net * self.keep).sum()), d, NEXT)
            return
        added = self.units * (per_unit * (1.0 - self.lost))[self.whose]
        grow = 1.0 + per_unit * (1.0 - self.lost) / self.price[:, d]
        self.units = self.units * grow[self.whose]
        self.cost, self.linked = self.cost + added, self.linked + added / self.level[self.whose, d]
        self.holdings = {key: units * float(grow[key[0]]) for key, units in self.holdings.items()}

    def month_end(self, d: int) -> None:
        fees, whole = self.plan.fees, self.plan.whole_shares
        share = 1.0 - (1.0 - fees.management) ** (1.0 / 12.0)
        managed = share * (self.held() * self.price[:, d])[:CASH]
        due = fees.monthly
        if whole:
            due += float(managed.sum())
        else:
            self.shave(share, d)
        paid = due - self.pay(due, d)
        if whole:
            if paid < managed.sum():  # the flat fee goes short first
                managed *= paid / float(managed.sum())
            paid -= float(managed.sum())
        self.steps["management"][:CASH] -= managed
        self.steps["monthly"][CASH] -= paid

    def pay(self, amount: float, d: int) -> float:
        """Take ``amount`` out of cash and then out of the stocks; what is missing in the end."""
        missing = amount - self.out_of_cash(amount, d)
        if missing <= DUST * amount:
            return 0.0
        whole = self.plan.whole_shares
        values = (self.held() * self.price[:, d])[:CASH]
        if not whole and missing < self.after_tax(d)[self.whose != CASH].sum():
            self.shave(missing / float(values.sum()), d)
            return 0.0
        for asset in np.argsort(-values).tolist():
            if missing <= 0.0 or values[asset] <= 0.0:
                break
            held, price = float(self.held()[asset]), float(self.price[asset, d])
            keep = float(self.keep[asset])
            units = min(float(np.ceil(missing / price)), held) if whole else held
            while (left := self.priced(asset, units, d)[0].net * keep) < missing and units < held:
                units = min(units + float(np.ceil((missing - left) / price)), held)
            if left <= 0.0:  # the least commission takes it all
                continue
            sale = self.sell(asset, units, d)
            self.leave(asset, units)
            if self.foreign[asset]:
                self.convert({asset: sale}, sale.net)
            self.actions.append(sale)
            self.wait(left - missing, d, NEXT)
            missing -= left
        return max(missing, 0.0)

    def after_tax(self, d: int) -> FloatArray:
        """What each lot is worth less its own tax."""
        whole = np.ones(len(self.units))
        own = self.own_tax(self.results(whole, whole, d))
        return self.units * self.price[self.whose, d] - own

    def out_of_cash(self, amount: float, d: int) -> float:
        """Take ``amount`` out of the oldest cash, and its own tax on top; what it could give."""
        mine = self.whose == CASH
        if amount <= 0.0 or not mine.any():
            return 0.0
        left = np.where(mine, self.after_tax(d), 0.0)
        got = min(amount, float(left.sum()))
        taken = first_in(left[None, :], np.array([got]))[0]
        share = np.divide(taken, left, out=np.zeros(len(left)), where=left > 0.0)
        units = float((share * self.units).sum())
        self.leave(CASH, units)
        self.sell(CASH, units, d)
        return got

    def leave(self, asset: int, units: float) -> None:
        """``units`` of a stock or of cash were sold outside the orders: its first holdings lose
        them."""
        for key, held in [x for x in self.holdings.items() if x[0][0] == asset]:
            cut = min(held, units)
            units -= cut
            self.holdings[key] = held - cut  # in its place: the first ones stay the first
            if self.holdings[key] <= DUST * held:
                del self.holdings[key]

    def shave(self, share: float, d: int) -> None:
        """Sell ``share`` of every stock for a fee: taxed with the rest of its lot."""
        cut = np.where(self.whose == CASH, 0.0, share)
        self.brought = self.brought + cut * self.units * self.price[self.whose, d]
        self.units = self.units * (1.0 - cut)
        self.holdings = {
            key: units if key[0] == CASH else units * (1.0 - share)
            for key, units in self.holdings.items()
        }

    def convert(self, sales: dict[int, Action], dollars: float) -> float:
        """Turn ``dollars`` of what ``sales`` left into shekels; the fee, on each stock's step."""
        fee = self.plan.conversion * max(dollars, 0.0)
        total = sum(x.net for x in sales.values())
        for asset, x in sales.items():
            part = fee * x.net / total if total > 0.0 else 0.0
            x.converted += part
            self.steps["conversion"][asset] -= part
        return fee

    def settle_up(self, hand: float, d: int) -> float:
        """``hand`` with what the year's losses saved (``true_up``) in it. A tax it cannot pay is
        paid out of the account, whose sales have a tax or a loss of their own; what the whole
        account cannot pay goes unpaid."""
        while hand < 0.0:
            missing = self.pay(-hand, d)
            if missing >= -hand:
                self.steps["set_off"][CASH] += missing
                return 0.0
            hand = self.true_up() - missing
        return hand

    def close_year(self, d: int) -> None:
        self.wait(self.settle_up(self.true_up(), d), d, NEXT)
        _, _, self.carried = self.due(self.year, self.interest)
        self.year, self.withheld, self.interest, self.surtax = YearResults(), 0.0, 0.0, 0.0
        self.paid_out = np.zeros(len(self.paid_out))

    def worth(self, d: int) -> float:
        """The net line: what is in hand if everything is sold at the day's close. A tax that is
        more than all of it goes unpaid."""
        values = self.held() * self.price[:, d]
        costs = np.minimum(self.commission(values, self.plan.fees.sell, d), values)
        kept = 1.0 - np.divide(costs, values, out=np.zeros(len(values)), where=values > 0.0)
        results = self.results(np.ones(len(self.whose)), kept[self.whose], d)
        own = np.bincount(self.whose % len(values), self.own_tax(results), len(values))
        year = replace(self.year)
        owed, surtax, _ = self.due(year, self.interest + self.note(year, results))
        noted = float(own.sum()) - (float(own[CASH]) if self.plan.cash.deposit else 0.0)
        left = values * kept - own
        fee = self.plan.conversion * max(float(left[self.foreign].sum()), 0.0)
        due = owed + surtax - self.surtax
        return max(float(left.sum()) - fee + self.withheld + noted - due, 0.0)


def replay(
    plan: Plan, orders: Sequence[Order], cpi: CpiPath, tick: Callable[[float], None] | None = None,
    *, targets: Sequence[Target] = (), daily: bool = True,
) -> Replay:  # fmt: skip
    """Run ``plan``'s deposits on ``orders`` and ``targets`` (see the module docstring); ``tick``
    hears the share done at every month's end. Not ``daily``: ``net`` and ``before`` are of the last
    day alone, which takes a third of the time when only the end is asked for."""
    put: dict[int, float] = defaultdict(float)
    for x in plan.deposits:
        put[day_number(x.day)] += x.amount
    first, end = min(put), day_number(plan.end)
    days = np.arange(first, end + 1, dtype=np.int64)
    account = _Account(plan, cpi, days)
    todays, aims = _by_day(orders, account), {x.day: x for x in targets}
    month_end = set(month_ends(first, end).tolist())
    shape = (len(account.keep), len(days))
    night, values, net = np.zeros(shape), np.zeros(shape), np.zeros(len(days))
    before, done = np.full(len(days), np.nan), 0
    worth: Callable[[int], float] = account.worth if daily else lambda _: 0.0
    for d, day in enumerate(days.tolist()):
        account.calendar = (EPOCH + timedelta(days=day)).year
        account.pay_dividends(d)
        done, last = len(account.actions), day == end
        if day in put:
            before[d] = worth(d)
        if last:  # what was held to the end
            values[:, d] = account.held() * account.price[:, d]
        hand = _trade(account, d, put.get(day, 0.0), todays[day], aims.get(day), last=last)
        if last:
            net[d] = hand
            break
        values[:, d], net[d] = account.held() * account.price[:, d], worth(d)
        if day in month_end:
            account.month_end(d)
            if tick is not None:
                tick(d / len(days))
        if (EPOCH + timedelta(days=day + 1)).timetuple().tm_yday == 1:
            account.close_year(d)
        night[:, d] = account.held()
        cash = float(night[CASH, d] * account.price[CASH, d])
        for action in account.actions[done:]:
            action.cash, action.worth = cash, float(net[d])
    for action in account.actions[done:]:
        action.worth = float(net[-1])
    # What a target may sell a part of has no day it is held until.
    trims = max((x.day for x in targets if x.sell), default=first)
    for action in account.actions:
        if action.kind == "buy" and action.day < trims:
            action.until = NEXT
    _moves(account, night)
    return Replay(
        days=days,
        net=net,
        before=np.where(np.isnan(before), net, before),
        values=values,
        deposits=np.array([put.get(day, 0.0) for day in days.tolist()]),
        actions=account.actions,
        steps=account.steps,
        final=float(net[-1]),
    )


def _by_day(orders: Sequence[Order], account: _Account) -> dict[int, list[Order]]:
    todays: dict[int, list[Order]] = defaultdict(list)
    asked: dict[tuple[int, bool], float] = defaultdict(float)
    for x in orders:
        todays[x.day].append(x)
        asked[x.day, x.dollars] += x.share
        if x.dollars and not account.foreign[x.asset]:
            raise PlanError("Dollars buy a dollar stock only; turn them into shekels first")
    if max(asked.values(), default=0.0) > 1.0 + SAME:
        raise PlanError("The orders of one day ask for more than the money in hand")
    return todays


def _trade(
    account: _Account, d: int, put: float, orders: list[Order], aim: Target | None, *, last: bool
) -> float:
    """The day's deposit, sales and purchases; the shekels in hand after the sales."""
    fee = put * account.plan.fees.deposit
    if put:
        account.steps["deposit_fee"][CASH] -= fee
        account.actions.append(Action(int(account.days[d]), "deposit", CASH, put, commission=fee))
    shekels, sales = _sales(account, d, orders, last=last, spare=aim is not None)
    shekels += put - fee
    if aim is not None and not last:
        return _aim(account, d, shekels, sales, aim)
    keep = 1.0 - account.plan.conversion
    dollars = sum(x.net for x in sales.values())
    free = max(dollars - max(-shekels, 0.0) / keep, 0.0)  # a tax that is owed comes first
    wanted: dict[tuple[int, int], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for o in orders:
        if o.dollars and sales:
            wanted[o.asset, o.until][1] += o.share * free
    spare = dollars - sum(abroad for _, abroad in wanted.values())
    shekels = account.settle_up(shekels + spare - account.convert(sales, spare), d)
    if last:
        return shekels
    left = shekels
    for o in orders:
        if not o.dollars and shekels > 0.0:
            wanted[o.asset, o.until][0] += o.share * shekels
            left -= o.share * shekels
    for (asset, until), (home, abroad) in wanted.items():
        if asset == CASH:
            day = int(account.days[d])
            account.actions.append(Action(day, "wait", CASH, home, until=until))
            account.wait(home, d, until)
        else:
            left += account.buy(asset, home, abroad, d, until)
    if left > DUST * shekels:
        account.wait(left, d, NEXT)
    return shekels


#: The steps that find the level a target brings the account to, and how close is there.
STEPS_TO_LEVEL, CLOSE = 60, 1e-13


class _Aim:
    r"""The account on a day with a target. With :math:`V_a` what is held and :math:`w_a` its share,
    there is one level :math:`L` at which the stocks under :math:`w_a L` are bought up to it, those
    over it are sold down to it (when the target sells), and what the purchases cost is what is in
    hand after the sales and their tax. More in hand buys more and a lower level sells more, so it
    is found between nothing and all there is."""

    def __init__(
        self, account: _Account, d: int, shekels: float, dollars: float, aim: Target
    ) -> None:
        self.account, self.d, self.shekels, self.dollars = account, d, shekels, dollars
        self.keep = 1.0 - account.plan.conversion
        self.price = account.price[:, d]
        self.held = account.held()
        self.values = self.held * self.price
        self.weights = np.array(aim.weights)
        whole = float(self.values.sum())
        off = np.abs(self.values / whole - self.weights).max() if whole > 0.0 else 0.0
        self.sells = aim.sell and bool(off > aim.band)
        self.most = max(whole + shekels + dollars, 0.0)

    def over(self, level: float) -> FloatArray:
        """The units to sell for a level."""
        if not self.sells:
            return np.zeros(len(self.values))
        above = np.maximum(self.values - self.weights * level, 0.0)
        units = above / np.where(self.price > 0.0, self.price, 1.0)
        return np.where(units > CLOSE * self.held, np.minimum(units, self.held), 0.0)

    def cost(self, level: float) -> FloatArray:
        """What bringing the others up to it costs."""
        under = np.maximum(self.weights * level - self.values, 0.0)
        return under + self.account.commission(under, self.account.plan.fees.buy, self.d)

    def spare(self, level: float) -> float:
        """What is left in hand, in shekels, after the sales and the purchases of a level."""
        home, dollars = self.account.would_leave(self.over(level), self.d)
        cost = self.cost(level)
        abroad = self.account.foreign
        left = self.dollars + dollars - float(cost[abroad].sum())
        return (
            self.shekels + home - float(cost[~abroad].sum())
            + (left * self.keep if left > 0.0 else left / self.keep)
        )  # fmt: skip

    def level(self) -> float:
        """False position, the end that stays halved (Illinois)."""
        low, high = 0.0, self.most
        at_low, at_high = self.spare(low), self.spare(high)
        while at_high > 0.0 and high > 0.0:  # a loss that saves tax leaves more than there was
            low, at_low, high = high, at_high, high * 1.25
            at_high = self.spare(high)
        level = high
        for _ in range(STEPS_TO_LEVEL):
            if at_low <= 0.0 or high - low <= CLOSE * high:
                break
            level = (low * at_high - high * at_low) / (at_high - at_low)
            now = self.spare(level)
            if abs(now) <= CLOSE * high:
                break
            if now > 0.0:
                low, at_low, at_high = level, now, at_high / 2.0
            else:
                high, at_high, at_low = level, now, at_low / 2.0
        return level


def _aim(
    account: _Account, d: int, shekels: float, sales: dict[int, Action], target: Target
) -> float:
    """Bring the account to the shares of ``target`` as far as it may (:class:`_Aim`); the shekels
    in hand after the sales."""
    aim = _Aim(account, d, shekels, sum(x.net for x in sales.values()), target)
    level = aim.level()
    units = aim.over(level)
    if account.plan.whole_shares:
        units[:CASH] = np.minimum(np.ceil(units[:CASH]), aim.held[:CASH])
    everyone = [*range(len(units) - 1), CASH]
    for asset in [a for a in everyone if units[a] > 0.0]:
        sale = account.sell(asset, float(units[asset]), d)
        account.leave(asset, float(units[asset]))
        account.actions.append(sale)
        if account.foreign[asset]:
            sales[asset] = sale
        else:
            shekels += sale.net
    if units.any():
        shekels += account.true_up()
    cost = aim.cost(level)
    # Dollars buy the dollar stocks first, and what they leave is turned into shekels.
    dollars = sum(x.net for x in sales.values())
    abroad = np.where(account.foreign, cost, 0.0)
    straight = abroad * min(dollars / float(abroad.sum()), 1.0) if abroad.any() else abroad
    left = dollars - float(straight.sum())
    shekels = account.settle_up(shekels + left - account.convert(sales, left), d)
    cost = np.where(account.foreign, (cost - straight) / aim.keep, cost)
    share = shekels / float(cost.sum()) if cost.any() else 0.0
    rest = shekels
    for asset in [a for a in everyone if cost[a] + straight[a] > 0.0]:
        home = float(cost[asset]) * share
        rest -= home
        if asset == CASH:
            until = NEXT if target.waits else int(account.days[-1])
            account.actions.append(Action(int(account.days[d]), "wait", CASH, home, until=until))
            account.wait(home, d, until)
        else:
            rest += account.buy(asset, home, float(straight[asset]), d, account.leaves[asset])
    if rest > DUST * max(shekels, 1.0):
        account.wait(rest, d, NEXT)
    return shekels


def _sales(
    account: _Account, d: int, orders: list[Order], *, last: bool, spare: bool = False
) -> tuple[float, dict[int, Action]]:
    """What is due that day: the shekels it left, less a tax the year owes again (they may be below
    zero), and the sales that left dollars."""
    buying = spare or any(o.asset != CASH and not o.dollars for o in orders)
    due = account.due_today(int(account.days[d]), everything=last, spare=buying)
    shekels, sales = 0.0, dict[int, Action]()
    for asset, held in due.items():
        sale = account.sell(asset, held, d)
        account.actions.append(sale)
        if account.foreign[asset]:
            sales[asset] = sale
        else:
            shekels += sale.net
    return shekels + (account.true_up() if due or last else 0.0), sales


def _moves(account: _Account, units: FloatArray) -> None:
    """The price's and the dollar's steps, and what cash earned: the units held overnight times
    the move to the next close."""
    held, close, rate = units[:, :-1], account.close, account.rate
    price = held * np.diff(close) * (rate[:, 1:] + rate[:, :-1]) / 2.0
    dollar = held * np.diff(rate) * (close[:, 1:] + close[:, :-1]) / 2.0
    fee = held[CASH] * account.cash_fee[1:]
    account.steps["price"][:CASH] = price[:CASH].sum(axis=1)
    account.steps["dollar"][:CASH] = dollar[:CASH].sum(axis=1)
    account.steps["cash"][CASH] = price[CASH].sum() + fee.sum()
    account.steps["management"][CASH] -= fee.sum()


def agrees(route: Route, done: Replay, plan: Plan) -> bool | None:
    """Whether the replay leaves what the search said; None where the search leaves something out:
    a flat or a least fee, whole shares, the surtax, a loss to set off, lots sold out of their
    order, or an account brought to its shares, with no holdings of its own (``mix.leaves``)."""
    left_out = plan.fees.monthly or plan.least_commission or plan.whole_shares or plan.surtax
    known = route.holdings and route.in_order
    if left_out or not known or any(x.loss > 0.0 for x in route.holdings):
        return None
    return abs(done.final - route.final) <= SAME * route.final
