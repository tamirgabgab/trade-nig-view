r"""The user's own rules on the real portfolio's trades: kept or broken, and what breaking one cost
(RM9, ADR 0242).

**A trade** is everything an account bought, or everything it sold, of a symbol on a day.

**The rules** (:data:`RULES`), each a number :math:`v` read at the trade's day against its limit
:math:`L`, broken when :math:`v > L` (``held``: :math:`v < L`; ``back``: :math:`v \le L`):

- ``weight``: the symbol's percent of the whole portfolio at the close of the day it was bought.
- ``pace``: which buy of its calendar month it is, over all the accounts.
- ``held``: the days since the newest lot a sale took was bought (first in, first out).
- ``back``: the days since the symbol was last sold, in any account.
- ``thesis``: 0 when a thesis of the symbol was written by the day it was bought, else 1.
- ``fee``: the commission's percent of the trade.
- ``rise``: what the symbol made in the month to the close before it was bought, in percent of its
  own currency, dividends in.
- ``fall``: what SPY lost in the month to the close before a sale, in percent of dollars.

A number that cannot be read (no close near a day) is None: such a trade is neither kept nor broken.

**When.** A rule is switched on, changed and switched off on days of its own. A trade is judged by
the rule as it was on the trade's day; one from before it, or from days it was off, by today's limit
and apart (:attr:`Judged.since`): a rule picked after the trades looks better than it is.

**What it cost.** :math:`e_i` is what a trade was worth ``months`` after its day against the index:
the symbol's return less the index's for a buy, the other way for a sale, so a plus is a trade that
paid. With :math:`B` broken and :math:`K` kept, :math:`\Delta = \bar e_B - \bar e_K`, the residuals
:math:`r_i` from each one's own mean, :math:`c_i = 1/|B|` or :math:`-1/|K|`, the kernel
:math:`K_{ij}` of overlapping months (``app.ledger.after_sale``) and :math:`m` the fewer of the two
sides' windows that do not overlap,

.. math::
    \Delta \pm t_{0.975,\,m-1} \sqrt{\frac{m}{m-1} \sum_{i,j} K_{ij}\, c_i r_i\, c_j r_j}

A trade whose units were all bought and sold in the day has nothing to follow after it, and one of
the index itself nothing to be set against.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal, get_args

import numpy as np

from app.ledger import book
from app.ledger.after_sale import MIN_SALES, World, taken_back, windows_of
from app.ledger.book import UNITS_RTOL, Currency, Txn
from app.ledger.decisions import t_quantile
from app.planner.deposits import add_months
from app.planner.xirr import DAYS_PER_YEAR

RuleName = Literal["weight", "pace", "held", "back", "thesis", "fee", "rise", "fall"]
Side = Literal["buy", "sell"]
NAMES: tuple[RuleName, ...] = get_args(RuleName)
#: The index a sale after a fall is judged by, whatever index the page compares with.
FALL_INDEX = "SPY"
#: A number that is the limit but for its last bits has not passed it.
ROUNDING = 1e-9


@dataclass(frozen=True, slots=True)
class Rule:
    """A rule's first limit, the least and the most it takes, and the trades it is of."""

    first: float
    least: float
    most: float
    sides: tuple[Side, ...]


RULES: dict[RuleName, Rule] = {
    "weight": Rule(20.0, 1.0, 100.0, ("buy",)),
    "pace": Rule(3.0, 1.0, 100.0, ("buy",)),
    "held": Rule(90.0, 1.0, 3650.0, ("sell",)),
    "back": Rule(30.0, 1.0, 3650.0, ("buy",)),
    "thesis": Rule(0.0, 0.0, 0.0, ("buy",)),
    "fee": Rule(0.5, 0.0, 100.0, ("buy", "sell")),
    "rise": Rule(20.0, 0.0, 1000.0, ("buy",)),
    "fall": Rule(10.0, 0.0, 100.0, ("sell",)),
}

#: (account, day, symbol, side)
Key = tuple[int, date, str, Side]


@dataclass(slots=True)
class Trade:
    account_id: int
    day: date
    symbol: str
    side: Side
    currency: Currency
    #: Before and of the commission, in the trade's currency.
    amount: float = 0.0
    fee: float = 0.0
    units: float = 0.0
    #: Every unit was bought and sold in the day: nothing of it to follow.
    gone: bool = False

    @property
    def key(self) -> Key:
        return self.account_id, self.day, self.symbol, self.side


def trades(txns: Sequence[Txn]) -> list[Trade]:
    """Every trade, in the ledger's order."""
    out: dict[Key, Trade] = {}
    for t in book.ordered(txns):
        if t.kind in ("buy", "sell"):
            one = Trade(t.account_id, t.day, t.symbol or "", t.kind, t.currency)
            one = out.setdefault(one.key, one)
            one.amount += t.amount or 0.0
            one.fee += t.fee
            one.units += t.units or 0.0
    taken = taken_back(txns)
    for t in out.values():
        t.gone = taken[t.account_id, t.day, t.symbol] >= t.units * (1.0 - UNITS_RTOL)
    return list(out.values())


@dataclass(frozen=True, slots=True)
class Facts:
    """What the numbers are read from, beside the ledger: ``world`` a view for each currency a price
    is in, ``share`` a symbol's percent of the whole portfolio at a day's close (None: no price) and
    ``written`` the day of each symbol's first thesis."""

    world: Callable[[str], World]
    share: Callable[[str, date], float | None]
    written: Mapping[str, date]


def _month(symbol: str, day: date, facts: Facts, splits: Sequence[Txn]) -> float | None:
    """The percent ``symbol`` made in the month to the close before ``day``."""
    end = day - timedelta(days=1)
    grown = facts.world(symbol).growth(symbol, add_months(end, -1), end, splits)
    return None if grown is None else 100.0 * (grown - 1.0)


def numbers(txns: Sequence[Txn], facts: Facts) -> list[tuple[Trade, dict[RuleName, float | None]]]:
    """Every trade with the number of each rule that is of its side (module docstring)."""
    newest: dict[tuple[int, date, str], date] = {}
    for p in book.run(txns, lambda _: None).sold:
        key = (p.account_id, p.day, p.symbol)
        newest[key] = max(newest.get(key, p.buy_day), p.buy_day)
    splits: dict[int, list[Txn]] = defaultdict(list)
    for t in txns:
        if t.kind == "split":
            splits[t.account_id].append(t)
    made = trades(txns)
    # Units bought and sold in a day are no sale the symbol could be bought back after.
    left: dict[str, list[date]] = defaultdict(list)
    for t in made:
        if t.side == "sell" and not t.gone:
            left[t.symbol].append(t.day)
    count: dict[tuple[int, int], int] = defaultdict(int)
    out: list[tuple[Trade, dict[RuleName, float | None]]] = []
    for t in made:
        got: dict[RuleName, float | None] = {
            "fee": 100.0 * t.fee / t.amount if t.amount > 0 else None
        }
        mine = splits[t.account_id]
        if t.side == "buy":
            count[t.day.year, t.day.month] += 1
            wrote = facts.written.get(t.symbol)
            since = [(t.day - d).days for d in left[t.symbol] if d <= t.day]
            got["weight"] = facts.share(t.symbol, t.day)
            got["pace"] = float(count[t.day.year, t.day.month])
            got["back"] = float(min(since, default=math.inf))
            got["thesis"] = 0.0 if wrote is not None and wrote <= t.day else 1.0
            got["rise"] = _month(t.symbol, t.day, facts, mine)
        else:
            fell = _month(FALL_INDEX, t.day, facts, ())
            got["held"] = float((t.day - newest[t.account_id, t.day, t.symbol]).days)
            got["fall"] = None if fell is None else -fell
        out.append((t, got))
    return out


def broken(rule: RuleName, number: float, limit: float) -> bool:
    if rule == "held":
        return number < limit
    return number <= limit if rule == "back" else number > limit + ROUNDING


@dataclass(frozen=True, slots=True)
class Version:
    """A rule's limit from ``day`` on; None: switched off."""

    day: date
    limit: float | None


def in_force(history: Sequence[Version], day: date) -> float | None:
    """The limit on ``day``: of the last version by then (None: it was off)."""
    return next((v.limit for v in reversed(history) if v.day <= day), None)


@dataclass(frozen=True, slots=True)
class Judged:
    trade: Trade
    rule: RuleName
    #: None: it cannot be read, so the trade neither kept nor broke the rule.
    number: float | None
    limit: float
    #: The rule was on that day; else judged by today's limit.
    since: bool

    @property
    def broke(self) -> bool | None:
        return None if self.number is None else broken(self.rule, self.number, self.limit)


def judge(
    read: Sequence[tuple[Trade, Mapping[RuleName, float | None]]],
    history: Mapping[RuleName, Sequence[Version]],
) -> list[Judged]:
    """Every trade by every rule that is on today (its last version has a limit)."""
    out: list[Judged] = []
    for trade, got in read:
        for rule, number in got.items():
            versions = history.get(rule, ())
            today = versions[-1].limit if versions else None
            if today is None:
                continue
            then = in_force(versions, trade.day)
            limit = today if then is None else then
            out.append(Judged(trade, rule, number, limit, then is not None))
    return out


def paid(
    t: Trade, months: int, index: str | None, world: World, splits: Sequence[Txn]
) -> float | None:
    """What ``t`` was worth ``months`` on against ``index`` (module docstring); None: too early, no
    close near a day, or nothing to follow or to compare with."""
    end = add_months(t.day, months)
    if index is None or index == t.symbol or t.gone or end > world.last:
        return None
    own = world.growth(t.symbol, t.day, end, splits)
    other = world.growth(index, t.day, end)
    if own is None or other is None:
        return None
    return own - other if t.side == "buy" else other - own


@dataclass(frozen=True, slots=True)
class Cost:
    """The mean of the trades that kept a rule and of the ones that broke it, and the second less
    the first with its 95% interval; None under :data:`MIN_SALES` on either side, or (the interval)
    when one side is all one window."""

    kept: int
    broke: int
    kept_mean: float | None = None
    broke_mean: float | None = None
    gap: float | None = None
    low: float | None = None
    high: float | None = None

    @property
    def told(self) -> bool:
        return self.low is not None and self.high is not None and (self.low > 0 or self.high < 0)


Gaps = Sequence[tuple[date, float]]


def cost_of(kept: Gaps, broke: Gaps, months: int) -> Cost:
    """What breaking a rule cost, from each side's :func:`paid` (module docstring)."""
    if min(len(kept), len(broke)) < MIN_SALES:
        return Cost(len(kept), len(broke))
    e = [np.array([g for _, g in side]) for side in (broke, kept)]
    means = [float(x.mean()) for x in e]
    gap = means[0] - means[1]
    found = Cost(len(kept), len(broke), means[1], means[0], gap)
    m = min(windows_of([d for d, _ in side], months) for side in (kept, broke))
    if m < 2:  # noqa: PLR2004 - one window has no spread
        return found
    c = np.concatenate([(e[0] - means[0]) / len(e[0]), (means[1] - e[1]) / len(e[1])])
    s = np.array([float(d.toordinal()) for d, _ in (*broke, *kept)])
    length = months * DAYS_PER_YEAR / 12
    k = np.clip(1.0 - np.abs(s[:, None] - s[None, :]) / length, 0.0, None)
    half = t_quantile(0.975, m - 1) * math.sqrt(max(float(c @ k @ c), 0.0) * m / (m - 1))
    return replace(found, low=gap - half, high=gap + half)
