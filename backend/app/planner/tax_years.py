"""The market account taxed as it goes (M4, ADR 0096): each sale realizes its gain, and each tax
year sets its losses against its gains, carries the rest forward and pays, by the rules of
``app.planner.capital_gains``. The deposits, the fills, the dividends and the fees are
``app.planner.market``'s (its ``prepare``); only the sales and the tax differ.

**Lots.** Every asset keeps its purchases in the order they were made (first in, first out):
the deposits, and one purchase an asset at every year's end (a rebalance, a refund reinvested).
A lot is held in "bar 0 units" :math:`u` (units over :math:`G_i`), so it keeps its size between
sales while net dividends grow its units; its nominal cost is :math:`a + u R_s` and its cost in
index units :math:`b + u \\hat R_s`, with :math:`R_s` the net dividends reinvested per bar 0 unit up
to bar :math:`s` (:math:`\\hat R_s` each divided by its bar's index). Selling the fraction
:math:`f` of a lot scales :math:`u`, :math:`a` and :math:`b` by :math:`1 - f`.

**A sold piece**: its proceeds :math:`P`, its cost :math:`C` and its indexed cost
:math:`\\hat C = (b + u \\hat R_s) I_s` in proportion; its result is :math:`P - \\hat C` on the
nominal, real and currency bases, and ``capital_gains.taxable`` by the law.

**Every month end**, as at the end: the fee :math:`\\min(V, V(1 - (1 - \\mu)^{1/12}) + F)` sells
the same fraction of every asset (first in, first out inside it), without a commission. **Every
year's last month end** then:

1. *rebalance* (when asked): the assets above their weight are sold and those below bought, so
   that after the sell commission :math:`\\sigma` and the buy commission :math:`\\beta` every asset
   holds :math:`w_a V'`, with
   :math:`V' = ((1 - \\sigma)\\sum_S v_a + (1 + \\beta)\\sum_B v_a) /
   ((1 - \\sigma)\\sum_S w_a + (1 + \\beta)\\sum_B w_a)` over the sellers :math:`S` and the buyers
   :math:`B`;
2. *close the year*: its pieces and its dividends are settled by the loss rules of Settings > Tax
   (``capital_gains.settle``: by the law, a loss from abroad first against income from abroad); the
   tax :math:`\\tau \\cdot \\text{taxable}` is paid by selling the fraction :math:`\\psi` of every
   asset, whose own pieces belong to the same year. What that sale leaves after the commission
   rises with :math:`\\psi` faster than the tax it adds (a unit never costs more tax than it
   brings): :math:`g(\\psi)`, what it leaves less the tax, is increasing and piecewise linear
   (a lot at a time), so :math:`\\psi` is its root by regula falsi (the Illinois variant, exact
   on a linear piece in a few steps); a year's tax larger than the account sells
   everything and the rest is unpaid. A refund of dividend tax buys the weights.

**The end** sells everything (with the commission) and closes its year. The same account,
closed on the end day without selling it, is what Withdraw takes over (``Handover``).

Shortcuts, said on screen: the tax of a year is paid on its last month end (a broker in Israel
withholds it at each sale; with a foreign broker it is paid with the return); the fee sales pay
no commission, the tax and rebalance sales do.
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import TYPE_CHECKING

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.planner.capital_gains import Paid, YearResults, first_in, settle, taxable
from app.planner.deposits import Deposit
from app.planner.inflation import CpiPath
from app.planner.market import (
    MAX_FEE_FRACTION,
    AssetData,
    DepositRow,
    Fees,
    Handover,
    Lot,
    MarketResult,
    Prepared,
    TaxBase,
    Taxes,
    TaxYear,
    decide,
    dividend_rate,
    index_level,
)
from app.planner.xirr import xirr

if TYPE_CHECKING:
    from app.planner.deposit_rules import Averaging, Glide

#: At most this many steps find the fraction a year's tax sells (a handful on a linear piece).
ROOT_STEPS = 60
#: The root is close enough when the sale overpays by this share of what it brings, or the
#: fraction is pinned to the last bits of a double.
ROOT_OVERPAY, ROOT_WIDTH = 1e-12, 1e-15
EPOCH = date(1970, 1, 1)


def _year(day: int) -> int:
    return (EPOCH + timedelta(days=int(day))).year


@dataclass(slots=True)
class _Year(YearResults):
    """What a tax year has gathered so far."""

    commissions: float = 0.0

    def sold(self, pieces: FloatArray, used: Sequence[AssetData]) -> None:
        """``pieces`` by asset (rows, as ``used``)."""
        up = np.where(pieces > 0, pieces, 0.0).sum(axis=1).tolist()
        down = np.where(pieces < 0, pieces, 0.0).sum(axis=1).tolist()
        for gain, loss, asset in zip(up, down, used, strict=True):
            self.add(gain, asset.abroad)
            self.add(loss, asset.abroad)


class _Account:
    """The lots of every asset (rows) in the order they were bought (columns), on the bar of
    the event in hand (``at``)."""

    def __init__(self, assets: int, lots: int, dividend_lost: FloatArray) -> None:
        self.u = np.zeros((assets, lots))
        self.a = np.zeros((assets, lots))  # nominal cost less u R
        self.b = np.zeros((assets, lots))  # cost in index units less u R-hat
        self.mark = np.zeros((assets, lots))  # gross dividends per bar 0 unit when last counted
        self.dividends = np.zeros(assets)  # this year's, gross
        self.lost = dividend_lost
        self.carried = 0.0
        self.left = 0.0  # the last closed year's unused loss, carried on or not
        self.year = _Year()

    def copy(self) -> _Account:
        return copy.deepcopy(self)


@dataclass(frozen=True, slots=True)
class _Bars:
    """Per asset (rows) and event (columns; the last is the end): what a bar 0 unit is worth,
    the net dividends reinvested up to it (plain and over the index), the gross dividends, and
    the index."""

    price: FloatArray
    reinvest: FloatArray
    reinvest_indexed: FloatArray
    gross: FloatArray
    level: FloatArray


def run_yearly(  # noqa: PLR0912, PLR0915 - the account's months, in order; the docstring is the map
    p: Prepared,
    deposits: Sequence[Deposit],
    *,
    fees: Fees,
    taxes: Taxes,
    cpi: CpiPath,
    averaging: Averaging | None = None,
    glide: Glide | None = None,
) -> MarketResult:
    """The account of ``prepare``'s purchases, taxed as it goes (see the module docstring);
    ``averaging`` and ``glide`` as in ``run_market`` (TY4): a rebalance and a refund buy the
    glide path's weights of their year's end, and a sale above the path is made at the month
    end its deposit would have joined."""
    assets, n, events = len(p.used), len(deposits), len(p.fee_days)
    # A year's last month end: the next day is in another year.
    closes = [m for m, day in enumerate(p.fee_days.tolist()) if _year(day + 1) != _year(day)]
    slot_at = {m: c for c, m in enumerate(closes)}
    slots = len(closes) + 1  # a purchase at every year's end, and one when the end day closes
    lots = n + slots
    target = np.array([a.weight for a in p.used])
    target = target / target.sum()
    # The weights a year's end returns to (a glide path's of that day; the last is the end's).
    yearly = (
        None
        if glide is None
        else glide.at(target, np.array([*p.fee_days[closes].tolist(), p.end_day], dtype=np.int64))
    )
    keep = 1.0 - fees.sell
    law = taxes.base is TaxBase.LAW

    # The bars of every event, and the end's.
    columns = np.zeros((assets, events + 1), dtype=np.int64)
    rows: dict[str, list[FloatArray]] = {k: [] for k in _Bars.__slots__}
    initial: list[tuple[FloatArray, FloatArray, FloatArray]] = []
    lost = np.zeros(assets)
    for a, asset in enumerate(p.used):
        g, shekel, i = p.g_all[a], p.shekel[a], p.buy_index[a]
        level = index_level(asset, taxes.base, cpi)
        step = np.zeros(len(g))
        step[1:] = g[:-1] * (g[1:] / g[:-1] - 1.0) * shekel[1:]
        gross = np.zeros(len(g))
        gross[1:] = g[:-1] * (p.gross_all[a][1:] - 1.0) * shekel[1:]
        series = {
            "price": g * shekel,
            "reinvest": np.cumsum(step),
            "reinvest_indexed": np.cumsum(step / level),
            "gross": np.cumsum(gross),
            "level": level,
        }
        columns[a, :events] = np.maximum(p.event_index[a], 0)
        columns[a, events] = p.last_index[a]
        for key, values in series.items():
            rows[key].append(values[columns[a]])
        u = p.per_g[a]
        initial.append(
            (
                p.cost[a] - u * series["reinvest"][i],
                p.cost[a] / level[i] - u * series["reinvest_indexed"][i],
                series["gross"][i],
            )
        )
        lost[a] = dividend_rate(asset, taxes.dividend)
    bars = _Bars(**{k: np.stack(v) for k, v in rows.items()})
    withheld = np.array([a.withheld for a in p.used])
    credited = np.minimum(withheld, taxes.dividend)
    israeli = np.maximum(lost - withheld, 0.0)  # what Israel keeps of a dividend, after the credit

    # Columns oldest first: the deposits by their purchase bar, each year's purchase after them.
    column_of = np.zeros((assets, n), dtype=np.int64)
    slot_of = np.zeros((assets, slots), dtype=np.int64)
    bought_on = np.zeros((assets, lots), dtype=np.int64)  # the bar of each column
    for a in range(assets):
        keys = [(int(p.buy_index[a][j]), 0, j) for j in range(n)]
        keys += [(int(columns[a, m]), 1, c) for c, m in enumerate([*closes, events])]
        for column, (bar, kind, index) in enumerate(sorted(keys)):
            bought_on[a, column] = bar
            if kind == 0:
                column_of[a, index] = column
            else:
                slot_of[a, index] = column
    starts = np.full((assets, lots), -1, dtype=np.int64)
    start_u, start_a, start_b, start_mark = (np.zeros((assets, lots)) for _ in range(4))
    for a in range(assets):
        cols = column_of[a]
        starts[a, cols] = p.first_event[a]
        start_u[a, cols] = p.per_g[a]
        start_a[a, cols], start_b[a, cols], start_mark[a, cols] = initial[a]

    account = _Account(assets, lots, lost)
    years: list[TaxYear] = []

    def activate(acc: _Account, m: int) -> None:
        new = starts == m
        acc.u = np.where(new, start_u, acc.u)
        acc.a = np.where(new, start_a, acc.a)
        acc.b = np.where(new, start_b, acc.b)
        acc.mark = np.where(new, start_mark, acc.mark)

    def count_dividends(acc: _Account, m: int) -> None:
        now = bars.gross[:, m][:, None]
        acc.dividends += (acc.u * (now - acc.mark)).sum(axis=1)
        acc.mark = np.broadcast_to(now, acc.mark.shape).copy()

    def pieces(acc: _Account, taken: FloatArray, m: int, factor: float) -> FloatArray:
        """The result of each sold piece (``taken`` bar 0 units, proceeds times ``factor``)."""
        held = np.where(acc.u > 0, acc.u, 1.0)
        part = taken / held
        cost = part * (acc.a + acc.u * bars.reinvest[:, m][:, None])
        indexed = part * (acc.b + acc.u * bars.reinvest_indexed[:, m][:, None])
        indexed *= bars.level[:, m][:, None]
        proceeds = factor * taken * bars.price[:, m][:, None]
        return taxable(proceeds, cost, indexed) if law else proceeds - indexed

    def take(acc: _Account, fraction: float) -> FloatArray:
        if fraction >= 1.0:
            return acc.u.copy()
        return first_in(acc.u, fraction * acc.u.sum(axis=1))

    def remove(acc: _Account, taken: FloatArray) -> None:
        left = 1.0 - taken / np.where(acc.u > 0, acc.u, 1.0)
        acc.u, acc.a, acc.b = acc.u * left, acc.a * left, acc.b * left
        if not np.any(acc.u):  # nothing left: no rounding dust stays behind
            acc.a, acc.b = np.zeros_like(acc.a), np.zeros_like(acc.b)

    def sell(acc: _Account, taken: FloatArray, m: int, factor: float) -> float:
        """Sell ``taken``; its pieces join the year; the proceeds."""
        acc.year.sold(pieces(acc, taken, m, factor), p.used)
        proceeds = float((taken * bars.price[:, m][:, None]).sum())
        remove(acc, taken)
        return factor * proceeds

    def buy(acc: _Account, money: FloatArray, m: int, slot: int) -> None:
        """Spend ``money[a]`` on asset ``a`` (its buy commission included) at event ``m``."""
        units = money / ((1.0 + fees.buy) * bars.price[:, m])
        cols = slot_of[:, slot]
        rows_ = np.arange(assets)
        acc.u[rows_, cols] += units
        acc.a[rows_, cols] += money - units * bars.reinvest[:, m]
        acc.b[rows_, cols] += money / bars.level[:, m] - units * bars.reinvest_indexed[:, m]
        acc.mark[rows_, cols] = bars.gross[:, m]
        acc.year.commissions += float(money.sum()) * fees.buy / (1.0 + fees.buy)

    def rebalance(acc: _Account, m: int, slot: int) -> None:
        weights = target if yearly is None else yearly[slot]
        value = acc.u.sum(axis=1) * bars.price[:, m]
        total = float(value.sum())
        if total <= 0 or keep <= 0:
            return
        after = total
        sellers = value > weights * after
        for _ in range(assets + 1):
            gives, gets = keep, 1.0 + fees.buy
            after = float(
                (gives * value[sellers].sum() + gets * value[~sellers].sum())
                / (gives * weights[sellers].sum() + gets * weights[~sellers].sum())
            )
            moved = value > weights * after
            if np.array_equal(moved, sellers):
                break
            sellers = moved
        sold = np.where(sellers, value - weights * after, 0.0)
        units = sold / np.where(bars.price[:, m] > 0, bars.price[:, m], 1.0)
        acc.year.commissions += float(sold.sum()) * fees.sell
        sell(acc, first_in(acc.u, units), m, keep)
        buy(acc, np.where(sellers, 0.0, (1.0 + fees.buy) * (weights * after - value)), m, slot)

    def close(acc: _Account, m: int, slot: int, year: int, *, sold_out: bool = False) -> TaxYear:
        """Settle the year and pay its tax by a sale (see the module docstring); ``sold_out``:
        the account was just sold, its tax is paid and its refund kept in cash."""
        value = float((acc.u.sum(axis=1) * bars.price[:, m]).sum())
        dividends = [
            Paid(float(d), float(rate), asset.abroad, asset.fund, float(there))
            for d, rate, there, asset in zip(acc.dividends, israeli, credited, p.used, strict=True)
        ]

        def due(fraction: float) -> float:
            results = copy.copy(acc.year)
            if fraction > 0:
                results.sold(pieces(acc, take(acc, fraction), m, keep), p.used)
            settled = settle(results, acc.carried, dividends, taxes.dividend, taxes.losses)
            return taxes.gains * settled.taxable - settled.refund

        fraction, unpaid, brings = 0.0, 0.0, keep * value
        owed = 0.0 if sold_out else due(0.0)
        if owed > 0:
            if value <= 0 or due(1.0) >= brings:
                fraction = 1.0
                unpaid = due(1.0) - brings
            else:
                # g(low) < 0 <= g(high); the smallest fraction that pays the tax is wanted.
                low, high, g_low, g_high, side = 0.0, 1.0, -owed, brings - due(1.0), 0
                over = g_high  # what selling ``high`` brings above its tax (g_high is scaled)
                for _ in range(ROOT_STEPS):
                    mid = min(max((low * g_high - high * g_low) / (g_high - g_low), low), high)
                    g = mid * brings - due(mid)
                    if g < 0:
                        low, g_low = mid, g
                        g_high, side = (g_high / 2, -1) if side == -1 else (g_high, -1)
                    else:
                        high, g_high, over = mid, g, g
                        g_low, side = (g_low / 2, 1) if side == 1 else (g_low, 1)
                    if over <= ROOT_OVERPAY * brings or high - low <= ROOT_WIDTH:
                        break
                fraction = high
        if fraction > 0:
            acc.year.commissions += fraction * value * fees.sell
            sell(acc, take(acc, fraction), m, keep)
        settled = settle(acc.year, acc.carried, dividends, taxes.dividend, taxes.losses)
        # A refund, or what the sale brought above the tax, is put back in the account.
        back = fraction * brings - (taxes.gains * settled.taxable - settled.refund)
        if back > 0 and not sold_out:
            buy(acc, back * (target if yearly is None else yearly[slot]), m, slot)
        if m < events:  # the year's tax left the account (a refund came in)
            paid_out[m] = fraction * brings - max(back, 0.0)
        gross = float(acc.dividends.sum())
        row = TaxYear(
            year=year,
            gains=acc.year.gains + acc.year.gains_abroad,
            losses=acc.year.losses + acc.year.losses_abroad,
            dividends=gross,
            dividend_tax=float((acc.dividends * israeli).sum()),
            foreign_tax=float((acc.dividends * withheld).sum()),
            set_off=settled.used,
            against_dividends=settled.against_dividends,
            refund=settled.refund,
            taxable=settled.taxable,
            tax=taxes.gains * settled.taxable,
            carried=settled.carried,
            unpaid=max(unpaid, 0.0),
        )
        acc.carried, acc.left = settled.carried, settled.left
        acc.dividends = np.zeros(assets)
        acc.year = _Year(commissions=acc.year.commissions)
        return row

    # Taxed every year, the lots are sold first in, first out and rebalanced into the years'
    # purchases: a deposit's row is its share of the one account, from the event it joins it.
    pool = np.zeros(n)

    def join(acc: _Account, m: int) -> None:
        """``activate``, and each deposit it brings buys shares of the account at its value."""
        before = float((acc.u.sum(axis=1) * bars.price[:, m]).sum())
        activate(acc, m)
        worth = np.where(starts == m, start_u, 0.0) * bars.price[:, m][:, None]
        brought = worth[np.arange(assets)[:, None], column_of].sum(axis=0)
        if before <= 0:
            pool[:] = 0.0
        shares = float(pool.sum())
        pool[:] += brought / (before / shares if shares > 0 else 1.0)

    def averaged(m: int) -> float:
        """Value averaging's deposits joining at ``m`` (their lots scaled), and the share of
        the account it sells there."""
        if averaging is None:
            return 0.0
        got, share = decide(p, averaging, joins, m, account.u.sum(axis=1).tolist())
        for j, ratio in got:
            rows_, cols = np.arange(assets), column_of[:, j]
            start_u[rows_, cols] *= ratio
            start_a[rows_, cols] *= ratio
            start_b[rows_, cols] *= ratio
        return share

    joins = np.min(np.stack(p.first_event), axis=0)
    sales: list[tuple[int, float]] = []
    phi = np.zeros(events)
    paid = np.zeros(events)
    paid_out = np.zeros(events)
    path_value = np.zeros(events)
    for m in range(events):
        share = averaged(m)
        join(account, m)
        count_dividends(account, m)
        if share > 0:
            worth = float((account.u.sum(axis=1) * bars.price[:, m]).sum())
            account.year.commissions += share * worth * fees.sell
            sales.append((int(p.fee_days[m]), sell(account, take(account, share), m, keep)))
        value = float((account.u.sum(axis=1) * bars.price[:, m]).sum())
        fee = min(value, value * p.monthly_rate + fees.monthly) if value > 0 else 0.0
        phi[m] = min(fee / value, MAX_FEE_FRACTION) if value > 0 else 0.0
        paid[m] = sell(account, take(account, phi[m]), m, 1.0) if phi[m] > 0 else 0.0
        slot = slot_at.get(m)
        if slot is not None:
            if taxes.rebalance:
                rebalance(account, m, slot)
            years.append(close(account, m, slot, _year(int(p.fee_days[m]))))
        path_value[m] = float((account.u.sum(axis=1) * bars.price[:, m]).sum())

    end = events
    averaged(end)  # nothing is sold on the end day: the account is sold whole
    join(account, end)
    count_dividends(account, end)
    unit_value = bars.price[:, end][:, None]
    held = account.u * unit_value  # what each lot is worth on the end day, unsold

    def costs(acc: _Account) -> tuple[FloatArray, FloatArray, FloatArray]:
        """Each lot's cost on the end day, as paid and indexed, and its result if sold."""
        paid = acc.a + acc.u * bars.reinvest[:, end][:, None]
        indexed = acc.b + acc.u * bars.reinvest_indexed[:, end][:, None]
        indexed *= bars.level[:, end][:, None]
        worth = keep * (acc.u * unit_value)
        return paid, indexed, taxable(worth, paid, indexed) if law else worth - indexed

    # The account handed on unsold: its year closed by a sale of its tax.
    kept = account.copy()
    close(kept, end, slots - 1, _year(p.end_day))
    kept_value = kept.u * unit_value
    kept_plain, kept_cost, kept_gain = costs(kept)
    handover = Handover(
        lots=[
            Lot(
                deposit=column,
                symbol=asset.symbol,
                day=int(asset.days[bought_on[a, column]]),
                price=0.0,
                fx=float(asset.fx[bought_on[a, column]]),
                units=float(kept.u[a, column] * p.g_all[a][p.last_index[a]]),
                cost=float(kept_cost[a, column]),
                value=float(kept_value[a, column]),
                fees_paid=0.0,
                reinvested=0.0,
                gain=float(kept_gain[a, column]),
                plain=float(kept_plain[a, column]),
                indexed=float(kept_cost[a, column]),
            )
            for a, asset in enumerate(p.used)
            for column in range(lots)
        ],
        value=float(kept_value.sum()),
        carried=kept.left,
    )

    # The Market tab's answer: everything sold on the end day.
    plain, indexed, gain = costs(account)
    value_total = float(held.sum())
    proceeds = keep * value_total
    commissions = float(p.amounts.sum()) * (1.0 - fees.deposit) / (1.0 + fees.buy) * fees.buy
    commissions += account.year.commissions + value_total * fees.sell
    sell(account, account.u.copy(), end, keep)
    final = close(account, end, slots - 1, _year(p.end_day), sold_out=True)
    years.append(final)
    tax = sum(y.tax for y in years)
    # The earlier years' tax was paid from the account; what it could not pay is still owed.
    net_value = proceeds - final.tax + final.refund - sum(y.unpaid for y in years)
    if taxes.shield:  # the loss left at the end, worth its tax (as when taxed once)
        net_value += taxes.gains * final.carried
        tax -= taxes.gains * final.carried

    shares = float(pool.sum())
    value_by_deposit = pool / shares * value_total if shares > 0 else np.zeros(n)
    lot_rows: list[Lot] = []
    for a, asset in enumerate(p.used):
        cols = column_of[a]
        lot_rows.extend(
            Lot(
                deposit=j,
                symbol=asset.symbol,
                day=int(asset.days[p.buy_index[a][j]]),
                price=float(p.prices[a][j]),
                fx=float(asset.fx[p.buy_index[a][j]]),
                units=float(p.units0[a][j]),
                cost=float(p.cost[a][j]),
                value=float(held[a, cols[j]]),
                fees_paid=0.0,
                reinvested=0.0,
                gain=float(gain[a, cols[j]]),
                plain=float(plain[a, cols[j]]),
                indexed=float(indexed[a, cols[j]]),
            )
            for j in range(n)
        )
    amounts = p.amounts
    deposit_rows = [
        DepositRow(
            day=deposits[j].day,
            amount=float(amounts[j]),
            value=float(value_by_deposit[j]),
            proceeds=float(keep * value_by_deposit[j]),
            gross_gain=float(keep * value_by_deposit[j] - amounts[j]),
            tax=0.0,
            net_gain=float(keep * value_by_deposit[j] - amounts[j]),
        )
        for j in range(n)
    ]
    dep_days: IntArray = p.dep_days
    flow_days = np.concatenate((dep_days, [p.end_day]))
    net_flows = np.concatenate((-amounts, [net_value]))
    if sales:  # what value averaging sold above its path reached the hand on its day
        flow_days = np.concatenate((dep_days, [d for d, _ in sales], [p.end_day]))
        net_flows = np.concatenate((-amounts, [v for _, v in sales], [net_value]))
    deflate = float(cpi.at(int(dep_days.min()))) / cpi.at(flow_days)
    path_days = [*p.fee_days.tolist(), p.end_day]
    deposited = float(amounts.sum())
    return MarketResult(
        deposits=deposit_rows,
        lots=lot_rows,
        deposited=deposited,
        value=value_total,
        proceeds=proceeds,
        taxable_gain=sum(y.taxable for y in years),
        tax=tax,
        net_value=net_value,
        deposit_fees=deposited * fees.deposit,
        commissions=commissions,
        account_fees=float(paid.sum()),
        dividend_tax=sum(y.dividend_tax + y.foreign_tax - y.refund for y in years),
        # Before tax: the years' tax counts as money taken out of the account.
        xirr_gross=xirr(
            np.concatenate((flow_days, p.fee_days)),
            np.concatenate((net_flows[:-1], [proceeds], paid_out)),
        ),
        xirr_net=xirr(flow_days, net_flows),
        net_value_real=net_value * float(deflate[-1]),
        xirr_net_real=xirr(flow_days, net_flows * deflate),
        path_days=path_days,
        path_value=[*path_value.tolist(), value_total],
        path_deposited=[float(amounts[p.invested_day <= d].sum()) for d in path_days],
        foreign_tax=sum(y.foreign_tax for y in years),
        years=years,
        handover=handover,
        sales=sales,
    )
