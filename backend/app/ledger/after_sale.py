r"""After each sale (RM8, ADR 0238): the symbol sold against what its money bought and against an
index, 1, 3, 6 and 12 months on; and whether gains were sold more readily than losses.

**A sale** is everything sold of a symbol in an account on a day. Its money, after the commission,
goes to the same account's buys from that day to :data:`INTO_DAYS` after it, in the ledger's order
(the earlier sale first, a buy's money counted once), in the sale's currency at the rate of the
buy's day; the rest is cash in it. Units sold on the day they were bought are no sale's: by its
close they are money again. With :math:`w_j` of the money in the symbol :math:`j` on the day
:math:`b_j`, :math:`G` a close with its dividends and :math:`C` the sale's currency, both in the
view's currency,

.. math::
    \text{sold}_h = \frac{G_{s+h}}{G_s} - 1, \qquad
    \text{into}_h = \sum_j w_j \frac{C_{b_j}}{C_s} \frac{G_{j,s+h}}{G_{j,b_j}}
                    + \Bigl(1 - \sum_j w_j\Bigr) \frac{C_{s+h}}{C_s} - 1

where a buy made after :math:`s + h` is still cash then. Before tax and commissions, and between the
days' closes: the bars are adjusted for every split, the ledger need not know one after the last
unit was sold, so the trades' own prices cannot stand beside them.

**The mean** (:func:`mean_of`) of the gaps :math:`e_i`. Sales whose months overlap are not separate
evidence, so with :math:`K_{ij} = \max(0, 1 - |s_i - s_j|/h)` and :math:`m` months-long windows that
do not overlap,

.. math::
    \bar e \pm t_{0.975,\,m-1} \sqrt{\frac{m}{m-1}\,
        \frac{1}{n^2} \sum_{i,j} K_{ij} (e_i - \bar e)(e_j - \bar e)}

In simulation it holds the truth in 94% to 100% of the runs, the plain interval in 82% to 96%.

**Gains and losses sold** (Odean 1998). On each day an account sold, each holding it had at the
close before is a gain or a loss: a sold one by its sale's price against its average cost, any other
by that day's close. ``PGR`` is the gains sold of the gains there were, ``PLR`` the same of the
losses; a day with one holding, or that sold none of them (a unit bought and sold in it), is left
out. **By chance** (:func:`habit`): had as many been picked at random from what was held, the gains
sold on a day are hypergeometric; their exact sum over the days gives the mean and the two-sided
chance of what was done.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Literal

import numpy as np

from app.ledger import book
from app.ledger.book import Currency, Txn
from app.ledger.decisions import t_quantile
from app.ledger.performance import EMPTY, STALE_DAYS, FloatArray, PriceOf, View
from app.planner.deposits import add_months
from app.planner.xirr import DAYS_PER_YEAR

HORIZONS = (1, 3, 6, 12)
#: A buy this many days after a sale is still with its money.
INTO_DAYS = 30
#: Sales from which a mean is given.
MIN_SALES = 10
#: The chance under which a habit is told from luck.
TOLD = 0.05
DECEMBER = 12


@dataclass(frozen=True, slots=True)
class Into:
    """A share of a sale's money that bought ``symbol`` on ``day``."""

    symbol: str
    day: date
    share: float


@dataclass(slots=True)
class Sale:
    account_id: int
    symbol: str
    currency: Currency
    day: date
    #: Before and of the commission, in the sale's currency.
    amount: float = 0.0
    fee: float = 0.0
    into: list[Into] = field(default_factory=list[Into])

    @property
    def back(self) -> bool:
        """Most of its money went into the symbol it sold."""
        return sum(i.share for i in self.into if i.symbol == self.symbol) > 0.5  # noqa: PLR2004


@dataclass(frozen=True, slots=True)
class After:
    """The three returns ``months`` after a sale; None: too early, or no price near a day."""

    months: int
    sold: float | None = None
    into: float | None = None
    index: float | None = None


class World:
    """What money was worth on each day, in the view's currency."""

    def __init__(self, days: Sequence[date], x: FloatArray, price_of: PriceOf, view: View) -> None:
        self.first, self.last = days[0], days[-1]
        self.x, self.price_of = x, price_of
        self.view: View = view
        #: The symbols a comparison lacked a close of.
        self.missing: set[str] = set()

    def cash(self, currency: Currency, day: date) -> float:
        """One of ``currency`` on ``day``."""
        if currency == self.view:
            return 1.0
        x = float(self.x[(day - self.first).days])
        return x if currency == "USD" else 1.0 / x

    def growth(
        self, symbol: str, start: date, end: date, splits: Iterable[Txn] = ()
    ) -> float | None:
        """What one put in ``symbol`` at ``start``'s close is at ``end``'s, dividends in; None (and
        ``missing``) without a close near each. ``splits`` are the ledger's, for prices that are
        as they were typed."""
        prices = self.price_of(symbol)
        worth: list[float] = []
        for d in (start, end):
            at = -1 if prices is None else prices.at(d.toordinal())
            if prices is None or at < 0 or d.toordinal() - int(prices.days[at]) > STALE_DAYS:
                self.missing.add(symbol)
                return None
            worth.append(float(prices.adj[at]) * self.cash(prices.currency, d))
            if not prices.split_adjusted:
                mine = (t for t in splits if t.symbol == symbol and start < t.day <= d)
                worth[-1] *= math.prod(t.ratio or 1.0 for t in mine)
        return worth[1] / worth[0]


def taken_back(txns: Sequence[Txn]) -> dict[tuple[int, date, str], float]:
    """Of what each account bought of a symbol on a day, the units its sales of the day took: an
    opening lot of the day is sold before the day's buys, and is none of them."""
    taken: dict[tuple[int, date, str], float] = defaultdict(float)
    for t in txns:
        if t.kind == "opening_lot":
            taken[t.account_id, t.day, t.symbol or ""] -= t.units or 0.0
    for p in book.run(txns, lambda _: None).sold:
        if p.buy_day == p.day:
            taken[p.account_id, p.day, p.symbol] += p.units
    return taken


def sales(txns: Sequence[Txn], world: World) -> list[Sale]:
    """Every sale, in the ledger's order, with what its money bought."""
    out: dict[tuple[int, date, str], Sale] = {}
    buys: list[Txn] = []
    taken = taken_back(txns)
    for t in book.ordered(txns):
        if t.kind == "sell":
            key = (t.account_id, t.day, t.symbol or "")
            sale = out.setdefault(key, Sale(t.account_id, t.symbol or "", t.currency, t.day))
            sale.amount += t.amount or 0.0
            sale.fee += t.fee
        elif t.kind == "buy":
            buys.append(t)
    # In each sale's own currency: its money waits in it until a buy.
    whole = {k: s.amount - s.fee for k, s in out.items() if s.amount > s.fee}
    left = dict(whole)
    for t in buys:
        key, units = (t.account_id, t.day, t.symbol or ""), t.units or 0.0
        gone = min(max(taken[key], 0.0), units)
        taken[key] -= gone
        cost = ((t.amount or 0.0) + t.fee) * world.cash(t.currency, t.day) * (1.0 - gone / units)
        for k, money in left.items():
            if k[0] != t.account_id or not 0 <= (t.day - k[1]).days <= INTO_DAYS:
                continue
            one = world.cash(out[k].currency, t.day)
            took = min(cost / one, money)
            if took > EMPTY:
                out[k].into.append(Into(t.symbol or "", t.day, took / whole[k]))
                left[k] -= took
                cost -= took * one
    return list(out.values())


def after(sale: Sale, world: World, index: str | None, splits: Sequence[Txn]) -> list[After]:
    """The returns of each of :data:`HORIZONS` after ``sale``; ``splits`` its account's."""
    out: list[After] = []
    then = world.cash(sale.currency, sale.day)
    for months in HORIZONS:
        end = add_months(sale.day, months)
        if end > world.last:
            out.append(After(months))
            continue
        parts = [i for i in sale.into if i.day <= end]
        grown = [world.growth(i.symbol, i.day, end, splits) for i in parts]
        into = max(1.0 - sum(i.share for i in parts), 0.0) * world.cash(sale.currency, end) / then
        for part, by in zip(parts, grown, strict=True):
            into += part.share * world.cash(sale.currency, part.day) / then * (by or 0.0)
        sold = world.growth(sale.symbol, sale.day, end, splits)
        held = None if index is None else world.growth(index, sale.day, end)
        out.append(
            After(
                months,
                sold=None if sold is None else sold - 1.0,
                into=None if None in grown else into - 1.0,
                index=None if held is None else held - 1.0,
            )
        )
    return out


@dataclass(frozen=True, slots=True)
class Mean:
    """The mean gap of ``n`` sales, ``windows`` of them apart, and its 95% interval; None under
    :data:`MIN_SALES`, or (the interval) when they are all one window."""

    n: int
    windows: int
    mean: float | None = None
    low: float | None = None
    high: float | None = None

    @property
    def told(self) -> bool:
        return self.low is not None and self.high is not None and (self.low > 0 or self.high < 0)


def windows_of(days: Iterable[date], months: int) -> int:
    """How many windows of ``months`` from the ``days`` do not overlap."""
    windows, free = 0, date.min
    for day in sorted(days):
        if day >= free:
            windows, free = windows + 1, add_months(day, months)
    return windows


def mean_of(gaps: Sequence[tuple[date, float]], months: int) -> Mean:
    """The mean of the ``gaps`` ``months`` after each one's day (module docstring)."""
    windows = windows_of([d for d, _ in gaps], months)
    n = len(gaps)
    if n < MIN_SALES:
        return Mean(n, windows)
    e = np.array([g for _, g in gaps])
    mean = float(e.mean())
    if windows < 2:  # noqa: PLR2004 - one window has no spread
        return Mean(n, windows, mean)
    s = np.array([float(d.toordinal()) for d, _ in gaps])
    length = months * DAYS_PER_YEAR / 12
    k = np.clip(1.0 - np.abs(s[:, None] - s[None, :]) / length, 0.0, None)
    r = e - mean
    spread = max(float(r @ k @ r), 0.0) / n**2 * windows / (windows - 1)
    half = t_quantile(0.975, windows - 1) * math.sqrt(spread)
    return Mean(n, windows, mean, mean - half, mean + half)


# Gains and losses sold


@dataclass(slots=True)
class Choice:
    """What an account held on a day it sold: how many were gains and losses, and how many of each
    it sold."""

    day: date
    gains: int = 0
    losses: int = 0
    gains_sold: int = 0
    losses_sold: int = 0

    @property
    def sold(self) -> int:
        return self.gains_sold + self.losses_sold


def choices(txns: Sequence[Txn], world: World) -> list[Choice]:
    """Every day an account (its ``txns``) sold one of two or more (module docstring)."""
    out: list[Choice] = []
    sold: dict[date, dict[str, list[Txn]]] = defaultdict(lambda: defaultdict(list))
    splits = [t for t in txns if t.kind == "split"]
    for t in txns:
        if t.kind == "sell":
            sold[t.day][t.symbol or ""].append(t)
    before: list[book.Holding] = []
    for day, state in book.replay(txns, lambda _: None):
        if day in sold:
            c = Choice(day)
            for h in before:
                mine = sold[day].get(h.symbol)
                gain = _gain(h, day, mine, [t for t in splits if t.symbol == h.symbol], world)
                if gain is None or abs(gain) <= EMPTY:
                    continue
                if gain > 0:
                    c.gains += 1
                    c.gains_sold += mine is not None
                else:
                    c.losses += 1
                    c.losses_sold += mine is not None
            if c.sold and c.gains + c.losses > 1:
                out.append(c)
        before = [
            replace(h, lots=[replace(lot) for lot in h.lots])
            for h in state.holdings.values()
            if h.lots
        ]
    return out


def _gain(
    h: book.Holding, day: date, sold: Sequence[Txn] | None, splits: Sequence[Txn], world: World
) -> float | None:
    """What a unit of ``h`` had made on ``day``: at the price it was ``sold`` for, else at the
    close (None: no close near)."""
    # A split of the day itself comes before its sales.
    units = h.units * math.prod(t.ratio or 1.0 for t in splits if t.day == day)
    if sold is not None:
        price = sum(t.amount or 0.0 for t in sold) / sum(t.units or 0.0 for t in sold)
        return price - h.cost / units
    p = world.price_of(h.symbol)
    at = -1 if p is None else p.at(day.toordinal())
    if p is None or at < 0 or day.toordinal() - int(p.days[at]) > STALE_DAYS:
        return None
    close = float(p.close[at])
    if p.split_adjusted:
        close *= math.prod(t.ratio or 1.0 for t in splits if t.day > day)
    if p.currency != h.currency:
        close *= world.cash(p.currency, day) / world.cash(h.currency, day)
    return close - h.cost / units


@dataclass(frozen=True, slots=True)
class Habit:
    """The gains and the losses there were on the days of a sale, and how many were sold; then, on
    the ``days`` that left a choice, the gains sold, how many a random pick would give and the
    chance of a number as far from it."""

    gains: int
    gains_sold: int
    losses: int
    losses_sold: int
    days: int
    picked: int
    expected: float
    chance: float
    #: ``few``: no number of gains sold could be told from luck yet.
    verdict: Literal["few", "luck", "gains", "losses"]


def _random(c: Choice) -> FloatArray:
    """The chance of each number of gains sold, from 0, had the day's sales been picked at
    random (hypergeometric)."""
    ways = [math.comb(c.gains, k) * math.comb(c.losses, c.sold - k) for k in range(c.sold + 1)]
    return np.array(ways, dtype=float) / math.comb(c.gains + c.losses, c.sold)


def habit(chosen: Iterable[Choice]) -> Habit:
    """The days of ``chosen`` together (module docstring)."""
    chosen = list(chosen)
    # A day that sold all it held, or held only gains or only losses, left no choice.
    free = [c for c in chosen if c.gains and c.losses and c.sold < c.gains + c.losses]
    odds = np.ones(1)
    for c in free:
        odds = np.convolve(odds, _random(c))
    picked = sum(c.gains_sold for c in free)
    possible = np.flatnonzero(odds > 0)
    ends = min(float(odds[possible[0]]), float(odds[possible[-1]]))
    up, down = float(odds[picked:].sum()), float(odds[: picked + 1].sum())
    chance = min(1.0, 2 * min(up, down))
    if 2 * ends >= TOLD:
        verdict = "few"
    elif chance >= TOLD:
        verdict = "luck"
    else:
        verdict = "gains" if up < down else "losses"
    return Habit(
        gains=sum(c.gains for c in chosen),
        gains_sold=sum(c.gains_sold for c in chosen),
        losses=sum(c.losses for c in chosen),
        losses_sold=sum(c.losses_sold for c in chosen),
        days=len(free),
        picked=picked,
        expected=float(odds @ np.arange(len(odds))),
        chance=chance,
        verdict=verdict,
    )
