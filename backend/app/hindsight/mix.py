r"""Fixed shares (MX4, ADR 0283): an account kept at them, and the best ones there are.

Given shares need no search: ``shares_on`` says what each day's are, as a stock that does not trade
yet leaves its share to the others by theirs (to cash when there are none), and ``held_to`` turns
them into what the replay carries out: orders when each purchase alone is split so, targets when
the account is steered back to them.

**The best shares** are in whole percents, each between its least and its most, with cash beside
them. What a mix leaves ties every purchase and sale to the others, so there is no recursion: many
mixes at once are run over the days of trade (``leaves``), and the best is improved by moving a part
of one share to another, large parts first, until no single move of any size leaves more. It starts
from the stocks that are best alone. Without costs, tax and deposits the logarithm of the final sum
is concave in the shares and there is one top; with them there may be others, so the answer is the
best mix **found**, with no bound.

``leaves`` is the replay in short: the legs of ``legs`` for what a purchase is worth and what its
sale is taxed, the oldest sold first, a year's losses against its gains and carried on. It leaves
out what a loss returns of the dividends' tax, the flat fee, the least commission and whole shares,
and counts the conversion on every purchase and sale of a dollar stock. It ranks the mixes; the sum
on screen is the replay's.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import timedelta
from itertools import pairwise
from typing import Literal

import numpy as np

from app.hindsight.dates import Nodes
from app.hindsight.legs import fund, legs
from app.hindsight.spec import CASH, DEPOSIT_TAX, Keep, Order, Plan, Target
from app.hindsight.table import BoolArray
from app.models.bars import FloatArray, IntArray
from app.planner.deposits import EPOCH
from app.planner.inflation import CpiPath
from app.planner.market import Fees, TaxBase

#: The parts of a share moved at a time, in percents: all of it first; and at the end every size, as
#: a band makes the sum jump.
MOVES = ((100,), (25,), (10,), (5,), (2,), (1,))
EVERY = tuple(range(1, 100))
#: The stocks that are best alone a search starts from, each by itself.
STARTS = 3
#: The lots read at a time, and in the whole search (about 20 seconds).
CHUNK, WORK = 3_000_000, 500_000_000
#: How often a day's tax and its sales are matched to each other, and how close is enough.
MATCHES, CLOSE = 12, 1e-10


@dataclass(frozen=True, slots=True)
class World:
    """A plan's days of trade, and every purchase on one of them seen from the later ones. Cash is
    the last asset."""

    days: IntArray
    #: Money in hand is put to work; stocks may be sold for others.
    buys: BoolArray
    switches: BoolArray
    #: ``[asset, day]``: may be bought; is sold whole, as it stops trading or the plan ends.
    trades: BoolArray
    stops: BoolArray
    #: ``[sale day, asset, purchase day]``: the value of a shekel put in, before the cost of its
    #: sale, and the taxable part of each shekel of that value.
    grown: FloatArray
    taxed: FloatArray
    #: What the deposits bring to each day, and what a shekel in hand is on the next.
    came: FloatArray
    waits: FloatArray
    #: The last day of trade of its tax year.
    closes: BoolArray
    #: By asset: what of a shekel gets in, what buying 1 of value costs, and what selling it brings.
    enters: FloatArray
    costs: FloatArray
    brings: FloatArray
    tax: float
    set_off: bool
    carry: bool


def world(plan: Plan, at: Nodes, cpi: CpiPath) -> World:
    trade = np.unique(np.concatenate([at.buys, at.sells]))
    days, n = at.days[trade], len(trade)
    taxes = plan.taxes
    every = np.arange(n)
    shape = (n, len(plan.assets) + 1, n)
    grown, taxed = np.zeros(shape), np.zeros(shape)

    def see(a: int, value: FloatArray, result: FloatArray) -> None:
        grown[:, a] = value.T
        taxed[:, a] = np.divide(result, value, out=np.zeros_like(value), where=value > 0.0).T

    for a, asset in enumerate(plan.assets):
        leg = legs(asset, days, every, every, fees=plan.fees, taxes=taxes, cpi=cpi)
        gain = leg.tax / taxes.gains if taxes.gains else np.zeros_like(leg.tax)
        see(a, (leg.net + leg.tax) / (1.0 - plan.fees.sell), gain - leg.loss)
    # Cash, from every node to every other.
    own = replace(taxes, gains=DEPOSIT_TAX, base=TaxBase.NOMINAL) if plan.cash.deposit else taxes
    if own.base is TaxBase.REAL:
        own = replace(own, base=TaxBase.LAW)
    each = np.arange(len(at.days))
    held = fund(plan, int(at.days[0]), int(at.days[-1]))
    cash = legs(held, at.days, each, each, fees=Fees(), taxes=own, cpi=cpi)
    between = np.ix_(trade, trade)
    if plan.cash.deposit or not own.gains:  # its tax is paid apart
        see(CASH, cash.net[between], np.zeros((n, n)))
    else:
        see(CASH, (cash.net + cash.tax)[between], cash.tax[between] / own.gains)
    came = np.zeros(n)
    for i in np.flatnonzero(at.money).tolist():
        k = int(np.searchsorted(trade, i))
        came[k] += at.money[i] * (1.0 if trade[k] == i else cash.net[i, trade[k]])
    first = np.array([a.days[0] for a in plan.assets])[:, None]
    last = np.array([a.days[-1] for a in plan.assets])[:, None]
    always = np.ones((1, n), dtype=bool)
    end = np.arange(n) == n - 1
    years = np.array([(EPOCH + timedelta(days=int(d))).year for d in days])
    abroad = np.array([*(a.foreign for a in plan.assets), False])
    keep = np.where(abroad, 1.0 - plan.conversion, 1.0)
    stock = np.arange(len(abroad)) < len(plan.assets)
    return World(
        days=days,
        buys=np.isin(trade, at.buys),
        switches=np.isin(trade, at.sells[at.free]) & ~end,
        trades=np.concatenate([(first <= days) & (days < last), always]),
        stops=np.concatenate([(days == last) | end, end[None]]),
        grown=grown,
        taxed=taxed,
        came=came,
        waits=np.append(cash.net[trade[:-1], trade[1:]], 1.0),
        closes=np.append(years[1:] != years[:-1], True),
        enters=keep,
        costs=np.where(stock, 1.0 + plan.fees.buy, 1.0) / keep,
        brings=np.where(stock, (1.0 - plan.fees.sell) * keep, 1.0),
        tax=taxes.gains,
        set_off=taxes.losses.set_off,
        carry=taxes.losses.carry,
    )


# ---------------------------------------------------------------- given shares


def shares_on(shares: FloatArray, trades: BoolArray) -> FloatArray:
    """The day's shares, cash last (each row a mix): what the stocks that do not trade leave goes to
    the others by their shares, and to cash when there are none."""
    stocks = shares[..., :CASH]
    now = np.where(trades[..., :CASH], stocks, 0.0)
    whole, left = stocks.sum(axis=-1, keepdims=True), now.sum(axis=-1, keepdims=True)
    now = now * np.divide(whole, left, out=np.ones_like(left), where=left > 0.0)
    return np.concatenate([now, 1.0 - now.sum(axis=-1, keepdims=True)], axis=-1)


def held_to(
    w: World, plan: Plan, shares: FloatArray, keep: Keep | Literal["range"], band: float = 0.0
) -> tuple[list[Order], list[Target]]:
    """What keeps the account at ``shares`` (``leaves``): the orders of what is split purchase by
    purchase, and the targets of the days the account is steered to its shares."""
    decided = np.flatnonzero(w.buys | w.switches).tolist()
    end = int(w.days[-1])
    until = [int(w.days[np.argmax(w.stops[a])]) for a in range(len(plan.assets))]
    orders: list[Order] = []
    targets: list[Target] = []
    for t, after in pairwise([*decided, len(w.days) - 1]):
        day, now = int(w.days[t]), shares_on(shares[min(t, len(shares) - 1)], w.trades[:, t])
        sells = keep in ("always", "band", "range") and bool(w.switches[t])
        if keep == "purchase" or (keep == "range" and not sells):
            into = np.flatnonzero(now > CLOSE).tolist() if w.buys[t] else []
            for a in into:
                stock = a < len(until)
                waits = int(w.days[after]) if keep == "range" else end
                orders.append(
                    Order(day, a if stock else CASH, until[a] if stock else waits,
                          share=float(now[a]))
                )  # fmt: skip
        elif sells or w.buys[t]:
            off = band if keep == "band" else 0.0
            targets.append(Target(day, tuple(now.tolist()), sells, off, waits=keep == "range"))
    return orders, targets


# ---------------------------------------------------------------- many mixes at once


def leaves(
    w: World, mixes: FloatArray, keep: Keep | Literal["range"], band: float = 0.0
) -> FloatArray:
    """What each mix leaves at the end. ``[mix, day, asset]``, cash last: its shares on each day of
    trade, or on one row for all of them."""
    who, shares = _held(mixes)
    size = max(CHUNK // (who.shape[1] * len(w.days)), 1)
    return np.concatenate(
        [_leaves(w, who[k : k + size], shares[k : k + size], keep, band)
         for k in range(0, len(who), size)]
    )  # fmt: skip


def _held(mixes: FloatArray) -> tuple[IntArray, FloatArray]:
    """The assets of each mix, as many for every one, cash last; and their shares."""
    stocks = mixes[:, :, :CASH].max(axis=1)
    most = max(int((stocks > 0.0).sum(axis=1).max()), 1)
    who = np.argsort(stocks <= 0.0, axis=1, kind="stable")[:, :most]
    cash = np.full((len(mixes), 1), mixes.shape[-1] - 1)
    who = np.concatenate([who, cash], axis=1)
    return who, np.take_along_axis(mixes, who[:, None], axis=2)


class _Year:
    """The tax years of many mixes: what the year's sales made, what it paid, what it carries."""

    def __init__(self, w: World, count: int) -> None:
        self.w = w
        self.made, self.paid, self.carried = (np.zeros(count) for _ in range(3))

    def owes(self, results: FloatArray) -> tuple[FloatArray, FloatArray]:
        """The year's result with ``results`` (by mix, asset and lot), and the tax they add."""
        if not self.w.set_off:
            results = np.maximum(results, 0.0)
        made = self.made + results.sum(axis=(1, 2))
        return made, self.w.tax * np.maximum(made - self.carried, 0.0) - self.paid

    def pay(self, results: FloatArray) -> FloatArray:
        self.made, tax = self.owes(results)
        self.paid = self.paid + tax
        return tax

    def close(self) -> None:
        left = np.maximum(self.carried - self.made, 0.0)
        self.carried = left if self.w.carry else np.zeros(len(left))
        self.made, self.paid = np.zeros(len(left)), np.zeros(len(left))


def _leaves(
    w: World, who: IntArray, shares: FloatArray, keep: Keep | Literal["range"], band: float
) -> FloatArray:
    count, n = len(who), len(w.days)
    put, hand, year = np.zeros((*who.shape, n)), np.zeros(count), _Year(w, count)
    costs, brings, enters = w.costs[who], w.brings[who], w.enters[who]
    for t in range(n):
        if t:
            hand = hand * w.waits[t - 1]
            if w.closes[t - 1]:
                year.close()
        hand = hand + w.came[t]
        lots, taxed = put[:, :, :t] * w.grown[t][who, :t], w.taxed[t][who, :t]
        stops = w.stops[:, t][who]
        if stops.any() and t:
            gone = lots * stops[:, :, None]
            hand = hand + (gone.sum(axis=2) * brings).sum(axis=1) - year.pay(gone * taxed)
            put[stops] = 0.0
            lots = lots - gone
        if t == n - 1 or not (w.buys[t] or w.switches[t]):
            continue
        now = shares_on(shares[:, min(t, shares.shape[1] - 1)], w.trades[:, t][who])
        if keep == "purchase" or (keep == "range" and not w.switches[t]):
            if w.buys[t]:
                if keep == "range":  # what is in cash is in hand again
                    cash = lots * (who == len(w.trades) - 1)[:, :, None]
                    hand = hand + cash.sum(axis=(1, 2)) - year.pay(cash * taxed)
                    put[:, CASH] = 0.0
                put[:, :, t], hand = now * hand[:, None] * enters, np.zeros(count)
            continue
        sells = np.zeros(count, dtype=bool)
        values = lots.sum(axis=2)
        if keep in ("always", "band", "range") and w.switches[t]:
            whole = values.sum(axis=1, keepdims=True)
            held = np.divide(values, whole, out=now.copy(), where=whole > 0.0)
            sells = np.abs(held - now).max(axis=1) > (band if keep == "band" else 0.0)
        elif not w.buys[t]:
            continue
        if sells.any():
            hand, values = _sell(year, put, lots, taxed, now, hand, sells, costs, brings)
        level = _Levels(now, values, costs, np.zeros_like(brings)).at(hand)
        bought = np.maximum(now * level[:, None] - values, 0.0)
        cost = (costs * bought).sum(axis=1)
        part = np.divide(hand, cost, out=np.zeros(count), where=cost > 0.0)
        put[:, :, t] = bought * part[:, None] * costs * enters
        hand = np.where(cost > 0.0, 0.0, hand)
    return hand


def _sell(
    year: _Year, put: FloatArray, lots: FloatArray, taxed: FloatArray, now: FloatArray,
    hand: FloatArray, sells: BoolArray, costs: FloatArray, brings: FloatArray,
) -> tuple[FloatArray, FloatArray]:  # fmt: skip
    """Sell what is over its share, the oldest first, where ``sells``; the money in hand and what is
    still held. The level depends on the tax and the tax on the level: matched in turns."""
    values = lots.sum(axis=2)
    before = np.cumsum(lots, axis=2) - lots
    pays = brings * sells[:, None]
    levels = _Levels(now, values, costs, pays)
    tax, level, gone = np.zeros(len(hand)), np.zeros(len(hand)), lots
    for _ in range(MATCHES):
        old, level = level, levels.at(hand - tax)
        over = np.maximum(values - now * level[:, None], 0.0) * sells[:, None]
        gone = np.clip(over[:, :, None] - before, 0.0, lots)
        tax = year.owes(gone * taxed)[1]
        if np.all(np.abs(level - old) <= CLOSE * level):
            break
    hand = hand + (gone.sum(axis=2) * brings).sum(axis=1) - year.pay(gone * taxed)
    kept = np.divide(lots - gone, lots, out=np.zeros_like(lots), where=lots > 0.0)
    put[:, :, : lots.shape[2]] *= kept
    return hand, values - gone.sum(axis=2)


class _Levels:
    """The level at which buying what is under its share of it, and selling what is over it for
    ``brings``, takes all that is in hand: a line between each two of the levels the assets are
    at."""

    def __init__(
        self, now: FloatArray, values: FloatArray, costs: FloatArray, brings: FloatArray
    ) -> None:
        at = np.divide(values, now, out=np.full(values.shape, np.inf), where=now > 0.0)
        order, row = np.argsort(at, axis=1), np.arange(len(at))[:, None]
        at, w, v, c, s = (x[row, order] for x in (at, now, values, costs, brings))
        self.slope, self.less = _sums(w, c, s), _sums(v, c, s)
        with np.errstate(invalid="ignore"):
            spent = self.slope[:, 1:] * at - self.less[:, 1:]
        self.spent = np.where(np.isfinite(at), spent, np.inf)

    def at(self, hand: FloatArray) -> FloatArray:
        k, row = (self.spent <= hand[:, None]).sum(axis=1), np.arange(len(hand))
        steep = self.slope[row, k]
        return np.divide(hand + self.less[row, k], steep, out=np.zeros(len(k)), where=steep > 0.0)


def _sums(per: FloatArray, costs: FloatArray, brings: FloatArray) -> FloatArray:
    """The sum of ``per``, the first k assets bought and the others sold, for every k."""
    out = np.empty((per.shape[0], per.shape[1] + 1))
    sold = brings * per
    out[:, 0] = sold.sum(axis=1)
    out[:, 1:] = out[:, :1] + np.cumsum(costs * per - sold, axis=1)
    return out


# ---------------------------------------------------------------- the best shares


def best_shares(
    w: World, least: IntArray, most: IntArray, keep: Keep, band: float,
    tick: Callable[[float], None] | None = None,
) -> tuple[IntArray, float]:  # fmt: skip
    """The best shares found, in whole percents with cash last, each between its ``least`` and its
    ``most``; and what they leave."""
    count, read = len(least), 0

    def value(mixes: IntArray) -> FloatArray:
        nonlocal read
        read += len(mixes) * int((mixes > 0).sum(axis=1).max()) * len(w.days) ** 2
        if tick is not None:
            tick(min(read / WORK, 1.0))
        return leaves(w, mixes[:, None] / 100.0, keep, band)

    def filled(first: list[int]) -> IntArray:
        """The leasts, and then as much as may be to each of ``first`` in turn."""
        mix = least.copy()
        for a in first:
            mix[a] += min(most[a] - mix[a], 100 - mix.sum())
        mix[CASH] += 100 - mix.sum()
        return mix

    def climbed(mix: IntArray, sizes: Sequence[tuple[int, ...]]) -> tuple[IntArray, float]:
        """``mix`` moved while some part of ``sizes`` is worth moving."""
        at, k, since = float(value(mix[None])[0]), 0, 0
        while since < len(sizes) and read < WORK:
            moved = _moved(mix, least, most, sizes[k])
            left = value(moved) if len(moved) else np.zeros(1)
            if left.max() > at * (1.0 + 1e-10):
                mix, at, since = moved[int(np.argmax(left))], float(left.max()), 0
            else:
                k, since = (k + 1) % len(sizes), since + 1
        return mix, at

    alone = np.array([filled([a]) for a in range(count)])
    rank = np.argsort(-value(alone), kind="stable").tolist()
    tops = [climbed(filled([a, *(b for b in rank if b != a)]), MOVES) for a in rank[:STARTS]]
    return climbed(max(tops, key=lambda x: x[1])[0], (*MOVES, EVERY))


def _moved(mix: IntArray, least: IntArray, most: IntArray, parts: tuple[int, ...]) -> IntArray:
    """Every mix that is one move of one of ``parts`` away (100: of all that may move)."""
    out: list[IntArray] = []
    for a in np.flatnonzero(mix > least).tolist():
        for b in np.flatnonzero(mix < most).tolist():
            room = min(int(mix[a] - least[a]), int(most[b] - mix[b]))
            for by in [room] if parts == MOVES[0] else [x for x in parts if x <= room]:
                if a != b:
                    new = mix.copy()
                    new[a], new[b] = new[a] - by, new[b] + by
                    out.append(new)
    return np.array(out)
