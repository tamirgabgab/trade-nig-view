r"""The real portfolio's allocation, targets and rebalancing plan (XY14, ADR 0194), and the
allocation by day (DH5, ADR 0295).

**Positions** are the real accounts' holdings on the last day, in shekels, as XY13's engine values
them (``app.ledger.performance``): an account of securities gives each holding at its close (or
its cost, flagged) and its cash per currency, so its positions add up to its last value; a fund of
balances gives its last value split by its basket (each member and the cash share), or one line
when it has none. A Model portfolio is never in it. Only an account of securities trades (the
user's answer 3): a fund counts in the allocation and the targets, and the plan moves the rest.

**Groups** by one dimension (answer 1): the holding (a symbol, ``Cash``, or a fund with no
basket), the asset type and the sector (the universe's ``type`` and ``sector``, ``Unclassified``
when missing, answer 20), the currency (a fund's foreign member counts :math:`1 - h` in its
currency and :math:`h` in the fund's, :math:`h` the hedged share) and the account. Cash is a group
of its own, except in the currency dimension, where it is in its currency (answer 19).

**By day** (:func:`by_day`), each line is the same line on every day, so the last day's groups are
the table's. A symbol's type and sector and a fund's basket are today's: the ledger keeps no
earlier ones.

**The plan** (answers 4 to 8). With the new money :math:`M` and the total :math:`P`, a group's
target value is :math:`T_g = w_g (P + M)`; a held group with no target line has :math:`w_g = 0`.

1. *With sales*: each group above its target sells :math:`V_g - T_g` from its tradable holdings,
   split by their values; a symbol held in several accounts sells first where the tax per shekel
   is lowest (an exempt account, then a loss, then the least tax), whole units rounded down so no
   group crosses its target. A sale's tax is its lots' pieces taken first in, first out
   (``book.sell``) through ``app.ledger.tax.taxable_ils``. A sale's tax is what it adds to the
   tax year after the sales listed before it (``tax.Taxed.added``, RM1), so the year's earlier
   sales and the carried loss are in it and the lines add up to the plan's tax; an exempt
   account's is 0, and a loss's is below 0, what it saves. An account's sales' tax above 0 is
   withheld from its cash at the sale; a saving is never spent. Money never moves between
   accounts, so the account dimension sells nothing.
2. *The money to spend*: where cash is a group, every tradable account's cash above the cash
   target (kept in proportion to each account's cash); otherwise the new money and the sales'
   proceeds. The new money is in shekels and lands in the account picked.
3. *Buys*: each group below its target gets its share of that money in proportion to its
   deficit (never more than the deficit), split between its tradable holdings by their values (a
   holding-dimension target for a symbol not held buys that symbol); the picked account buys
   first, then the others with money of their own. In the account dimension a group is an
   account, and only its own money fills it. Units are whole: :math:`n = \lfloor \min(A /
   (p(1 + f)), (A - f_{min}) / p) \rfloor` keeps the cost and the fee :math:`\max(f_{min}, f p n)`
   within the amount :math:`A`; the money left buys one more unit of the holding furthest below
   its amount while that is at least a unit and affordable.
4. A trade below the smallest amount, or whose fee is above the largest share, is dropped and
   listed (answer 6). A currency an account lacks for its buys is converted from its other cash at
   the day's Bank of Israel rate (the bank's spread is not counted). In the currency dimension a
   buy is paid from the money to spend, converted where it is in the other currency, so cash
   already in the buy's currency does not pay for it.

The plan is a list to read: nothing is sent anywhere.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Literal, get_args

import numpy as np

from app.display import fmt
from app.ledger import book, performance
from app.ledger.book import Currency, Txn
from app.ledger.performance import EMPTY, Account, FloatArray, PriceOf
from app.ledger.tax import Indexes, sold_pieces

Dimension = Literal["holding", "asset_type", "sector", "currency", "account"]
DIMENSIONS: tuple[Dimension, ...] = get_args(Dimension)
Mode = Literal["new_money", "with_sales"]
CASH = "Cash"
UNCLASSIFIED = "Unclassified"
#: The universe's ``type`` as a group's name.
ASSET_TYPES = {
    "stock": "Stocks",
    "etf": "ETFs",
    "index": "Indices",
    "future": "Futures",
    "forex": "Forex",
    "crypto": "Crypto",
}
#: A symbol's (asset type, sector) from the universe; None where it has none.
Classify = Callable[[str], tuple[str | None, str | None]]
#: A symbol's price today and its currency, for a target on a symbol not held (None: none).
Quote = Callable[[str], tuple[float, Currency] | None]
Shares = tuple[tuple[str, float], ...]
#: A sold piece and its taxable shekels (None: unknown).
SoldPiece = tuple[book.Piece, float | None]


@dataclass(frozen=True, slots=True)
class Position:
    """One line of the portfolio today: a holding, an account's cash in one currency, a fund's
    basket member or cash share, or a fund with no basket. ``value`` is in shekels; ``units`` and
    ``price`` (in ``currency``, today's) for a holding of securities."""

    account_id: int
    symbol: str | None
    currency: Currency
    value: float
    groups: Mapping[Dimension, Shares]
    units: float = 0.0
    price: float | None = None
    #: In an account of securities (its cash too): the plan may trade it.
    tradable: bool = False

    @property
    def cash(self) -> bool:
        return self.symbol is None and self.groups["holding"] == ((CASH, 1.0),)


def _ils(amount: float, currency: Currency, rate: float) -> float:
    return amount * rate if currency == "USD" else amount


def _from_ils(amount: float, currency: Currency, rate: float) -> float:
    return amount / rate if currency == "USD" else amount


def groups_of(
    holding: str, kind: tuple[str | None, str | None] | None, currency: Shares, account: str
) -> dict[Dimension, Shares]:
    """A line's group in each dimension; ``kind`` None for cash."""
    if kind is None:
        asset = sector = CASH
    else:
        asset = ASSET_TYPES.get(kind[0] or "", UNCLASSIFIED)
        sector = kind[1] or UNCLASSIFIED
    return {
        "holding": ((holding, 1.0),),
        "asset_type": ((asset, 1.0),),
        "sector": ((sector, 1.0),),
        "currency": currency,
        "account": ((account, 1.0),),
    }


def positions(
    accounts: Sequence[Account],
    names: Mapping[int, str],
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
    classify: Classify,
) -> tuple[list[Position], list[str]]:
    """The real accounts' lines on the last of ``days`` (module docstring), and XY13's warnings."""
    out: list[Position] = []
    warnings: list[str] = []
    last, rate = days[-1], float(x[-1])
    for a in accounts:
        mine = [t for t in txns if t.account_id == a.id]
        if a.model or not mine:
            continue
        v = performance.values(a, mine, days, price_of, x)
        warnings += v.warnings
        name = names[a.id]
        if performance.by_balances(a, mine):
            out += fund(
                a,
                name,
                float(v.ils[-1] if a.currency == "ILS" else v.usd[-1]),
                rate,
                price_of,
                classify,
            )
            continue
        left = {"ILS": float(v.ils[-1]), "USD": float(v.usd[-1])}
        flags = performance.Flags()
        for h in book.run(mine, lambda _: None).holdings.values():
            prices = price_of(h.symbol)
            splits = [t for t in mine if t.kind == "split" and t.symbol == h.symbol]
            value = performance.holding_value(h, prices, last, splits, rate, flags)
            left[h.currency] -= value
            priced = prices is not None and prices.at(last.toordinal()) >= 0 and h.units > 0
            # The exposure is the security's own currency, as a fund's member and the risk read it
            # (a dollar share bought in shekels is dollars).
            exposure: Currency = h.currency if prices is None else prices.currency
            out.append(
                Position(
                    a.id,
                    h.symbol,
                    h.currency,
                    _ils(value, h.currency, rate),
                    groups_of(h.symbol, classify(h.symbol), ((exposure, 1.0),), name),
                    h.units,
                    value / h.units if priced else None,
                    tradable=priced,
                )
            )
        for currency in ("ILS", "USD"):
            amount = left[currency]
            if abs(amount) > EMPTY:
                out.append(
                    Position(
                        a.id,
                        None,
                        currency,
                        _ils(amount, currency, rate),
                        groups_of(CASH, None, ((currency, 1.0),), name),
                        tradable=True,
                    )
                )
    return out, list(dict.fromkeys(warnings))


def fund(
    a: Account, name: str, total: float, rate: float, price_of: PriceOf, classify: Classify
) -> list[Position]:
    """A fund's last value split by its basket, or one line without a basket."""
    c = a.currency
    value = _ils(total, c, rate)
    if abs(value) <= EMPTY:
        return []
    if a.basket is None:
        holding = f"{name} (fund)" if name == CASH else name  # never the cash group
        groups = groups_of(holding, (None, None), ((c, 1.0),), name)
        return [Position(a.id, None, c, value, groups)]
    out: list[Position] = []
    h = a.basket.hedged
    for symbol, w in a.basket.members:
        prices = price_of(symbol)
        currency: Currency = c if prices is None else prices.currency
        shares: Shares = ((c, 1.0),) if currency == c else ((currency, 1.0 - h), (c, h))
        groups = groups_of(symbol, classify(symbol), tuple(s for s in shares if s[1] > 0), name)
        out.append(Position(a.id, symbol, currency, w * value, groups))
    if a.basket.cash > 0:
        out.append(
            Position(a.id, None, c, a.basket.cash * value, groups_of(CASH, None, ((c, 1.0),), name))
        )
    return out


def by_day(
    accounts: Sequence[Account],
    names: Mapping[int, str],
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
    classify: Classify,
    dimension: Dimension,
) -> dict[str, FloatArray]:
    """Each group's value in shekels on every one of ``days`` (module docstring)."""
    out: dict[str, FloatArray] = {}

    def add(groups: Mapping[Dimension, Shares], value: FloatArray) -> None:
        for name, share in groups[dimension]:
            out[name] = out.get(name, 0.0) + value * share

    for a in accounts:
        mine = [t for t in txns if t.account_id == a.id]
        if a.model or not mine:
            continue
        v = performance.values(a, mine, days, price_of, x)
        name = names[a.id]
        if performance.by_balances(a, mine):
            whole = v.ils + v.usd * x
            for p in fund(a, name, 1.0, 1.0, price_of, classify):
                add(p.groups, p.value * whole)
            continue
        left = {"ILS": v.ils.copy(), "USD": v.usd.copy()}
        for symbol, h in v.holdings.items():
            left["ILS"] -= h.ils
            left["USD"] -= h.usd
            prices = price_of(symbol)
            own: Currency = "USD" if h.usd.any() else "ILS"
            exposure = own if prices is None else prices.currency
            add(
                groups_of(symbol, classify(symbol), ((exposure, 1.0),), name),
                h.ils + h.usd * x,
            )
        add(groups_of(CASH, None, (("ILS", 1.0),), name), left["ILS"])
        add(groups_of(CASH, None, (("USD", 1.0),), name), left["USD"] * x)
    return out


def largest(groups: Mapping[str, FloatArray]) -> list[str]:
    """The groups ever held, the largest first by their mean weight over the days and the last
    day's together: one that was large and is gone, and one that is large since yesterday."""
    if not groups:
        return []
    total = np.sum(list(groups.values()), axis=0)
    base = np.where(np.abs(total) > EMPTY, total, np.inf)
    size = {name: float((v / base).mean() + v[-1] / base[-1]) for name, v in groups.items()}
    held = [name for name, v in groups.items() if (np.abs(v) > EMPTY).any()]
    return sorted(held, key=lambda name: (-size[name], name))


@dataclass(frozen=True, slots=True)
class Group:
    """A group's value (shekels) and weight, its target and the drift from it (fractions)."""

    name: str
    value: float
    weight: float
    target: float | None
    drift: float | None
    drift_value: float | None


def group_values(lines: Sequence[Position], dimension: Dimension) -> dict[str, float]:
    out: dict[str, float] = defaultdict(float)
    for p in lines:
        for name, share in p.groups[dimension]:
            out[name] += p.value * share
    return dict(out)


def table(
    lines: Sequence[Position], dimension: Dimension, targets: Mapping[str, float] | None
) -> list[Group]:
    """Every group held or targeted, largest first; a held group with no target line is 0."""
    values = group_values(lines, dimension)
    total = sum(p.value for p in lines)
    names = set(values) | set(targets or {})
    out: list[Group] = []
    for name in names:
        value = values.get(name, 0.0)
        weight = value / total if abs(total) > EMPTY else 0.0
        target = None if targets is None else targets.get(name, 0.0)
        out.append(
            Group(
                name,
                value,
                weight,
                target,
                None if target is None else weight - target,
                None if target is None else value - target * total,
            )
        )
    return sorted(out, key=lambda g: (-g.value, g.name))


# The plan


@dataclass(frozen=True, slots=True)
class Terms:
    """An account's trading fee (the minimum in the account's currency, a fraction of the trade),
    whether it is exempt from capital-gains tax and whether the tax is withheld at a sale."""

    currency: Currency = "ILS"
    fee_min: float = 0.0
    fee_pct: float = 0.0
    exempt: bool = False
    withholds: bool = True

    def fee_floor(self, currency: Currency, rate: float) -> float:
        """The minimum fee in ``currency``."""
        if currency == self.currency:
            return self.fee_min
        return self.fee_min / rate if currency == "USD" else self.fee_min * rate

    def fee(self, gross: float, currency: Currency, rate: float) -> float:
        return max(self.fee_floor(currency, rate), self.fee_pct * gross)


@dataclass(frozen=True, slots=True)
class Rules:
    """The smallest trade (shekels), the largest fee share, the indexes, and the tax of sales."""

    min_trade: float
    max_fee_share: float
    indexes: Indexes
    #: What sold pieces add to this year's tax.
    added: Callable[[Sequence[SoldPiece]], float]
    #: A sale's losses are set against its gains (Settings > Tax).
    set_off: bool = True


@dataclass(slots=True)
class Trade:
    """A line of the plan; amounts in ``currency`` except the ``_ils`` ones and the tax."""

    account_id: int
    symbol: str
    side: Literal["buy", "sell"]
    units: float
    price: float
    currency: Currency
    group: str
    gross: float = 0.0
    fee: float = 0.0
    gross_ils: float = 0.0
    fee_ils: float = 0.0
    #: A sale's taxable shekels (None: a piece with no shekel cost or rate), and what it adds to
    #: the year's tax after the sales before it (below 0: a loss that saves tax).
    taxable: float | None = None
    tax: float = 0.0
    reason: str = ""


@dataclass(frozen=True, slots=True)
class Conversion:
    account_id: int
    sell: Currency
    buy: Currency
    amount: float
    received: float


@dataclass(slots=True)
class Plan:
    trades: list[Trade] = field(default_factory=list[Trade])
    conversions: list[Conversion] = field(default_factory=list[Conversion])
    dropped: list[Trade] = field(default_factory=list[Trade])
    #: What each account's sales add to the year's tax (shekels; 0 when exempt).
    tax_by_account: dict[int, float] = field(default_factory=dict[int, float])
    #: Groups below their target that nothing tradable can fill, with the shekels missing.
    unfilled: list[tuple[str, float]] = field(default_factory=list[tuple[str, float]])
    before: list[Group] = field(default_factory=list[Group])
    after: list[Group] = field(default_factory=list[Group])
    warnings: list[str] = field(default_factory=list[str])

    @property
    def fees(self) -> float:
        return sum(t.fee_ils for t in self.trades)

    @property
    def tax(self) -> float:
        return sum(self.tax_by_account.values())


@dataclass(slots=True)
class _Book:
    """The plan's working state: units and cash of the tradable accounts, the lines that do not
    trade, and how to make a new line (a symbol bought where it is not held)."""

    fixed: list[Position]
    units: dict[tuple[int, str], float]
    cash: dict[tuple[int, Currency], float]
    lines: dict[tuple[int, str], Position]
    names: Mapping[int, str]
    classify: Classify
    rate: float

    def line(self, account_id: int, symbol: str, price: float, currency: Currency) -> Position:
        key = (account_id, symbol)
        if key not in self.lines:
            groups = groups_of(
                symbol, self.classify(symbol), ((currency, 1.0),), self.names[account_id]
            )
            self.lines[key] = Position(
                account_id, symbol, currency, 0.0, groups, 0.0, price, tradable=True
            )
            self.units.setdefault(key, 0.0)
        return self.lines[key]

    def positions(self) -> list[Position]:
        out = list(self.fixed)
        for key, units in self.units.items():
            p = self.lines[key]
            if units > EMPTY and p.price is not None:
                value = _ils(units * p.price, p.currency, self.rate)
                out.append(replace(p, units=units, value=value))
        for (account_id, currency), amount in self.cash.items():
            if abs(amount) > EMPTY:
                groups = groups_of(CASH, None, ((currency, 1.0),), self.names[account_id])
                out.append(
                    Position(
                        account_id,
                        None,
                        currency,
                        _ils(amount, currency, self.rate),
                        groups,
                        tradable=True,
                    )
                )
        return out


def _start(
    held: Sequence[Position], names: Mapping[int, str], classify: Classify, rate: float
) -> _Book:
    fixed = [p for p in held if not p.tradable]
    units: dict[tuple[int, str], float] = {}
    cash: dict[tuple[int, Currency], float] = defaultdict(float)
    lines: dict[tuple[int, str], Position] = {}
    for p in held:
        if not p.tradable:
            continue
        if p.symbol is None:
            cash[(p.account_id, p.currency)] += _from_ils(p.value, p.currency, rate)
        else:
            units[(p.account_id, p.symbol)] = p.units
            lines[(p.account_id, p.symbol)] = p
    return _Book(fixed, units, cash, lines, names, classify, rate)


def _sale(
    p: Position,
    units: float,
    lots: book.Holding | None,
    terms: Terms,
    rules: Rules,
    rate: float,
    today: date,
    group: str,
) -> tuple[Trade, list[SoldPiece]]:
    """A sale of ``units`` of ``p`` with its fee and its lots' taxable shekels, and its pieces."""
    price = p.price or 0.0
    gross = units * price
    fee = terms.fee(gross, p.currency, rate)
    pieces = [] if lots is None else sold_pieces(lots, units, gross, fee, today, rules.indexes)
    known = [v for _, v in pieces if v is not None]
    taxable = None
    if len(known) == len(pieces):
        taxable = sum(known) if rules.set_off else sum(max(v, 0.0) for v in known)
    trade = Trade(
        p.account_id,
        p.symbol or "",
        "sell",
        units,
        price,
        p.currency,
        group,
        gross,
        fee,
        _ils(gross, p.currency, rate),
        _ils(fee, p.currency, rate),
        taxable,
    )
    return trade, pieces


def _refused(t: Trade, rules: Rules) -> str:
    if t.gross_ils < rules.min_trade:
        return "Below the smallest trade"
    if t.gross > 0 and t.fee / t.gross > rules.max_fee_share:
        return "Its fee is above the largest share a trade may pay"
    return ""


def plan(  # noqa: PLR0912, PLR0915 - the module docstring's four steps, in order
    held: Sequence[Position],
    dimension: Dimension,
    targets: Mapping[str, float],
    mode: Mode,
    new_money: float,
    account_id: int | None,
    terms: Mapping[int, Terms],
    lots: Mapping[tuple[int, str], book.Holding],
    rules: Rules,
    rate: float,
    today: date,
    names: Mapping[int, str],
    classify: Classify,
    quote: Quote,
) -> Plan:
    """The rebalancing plan (module docstring). ``targets`` are fractions summing to 1."""
    out = Plan(before=table(held, dimension, targets))
    state = _start(held, names, classify, rate)
    total = sum(p.value for p in held) + new_money
    goal = {g: w * total for g, w in targets.items()}

    def terms_of(a: int) -> Terms:
        return terms.get(a, Terms())

    # 1. Sales.
    proceeds: dict[tuple[int, Currency], float] = defaultdict(float)
    sold: dict[int, list[Trade]] = defaultdict(list)
    taxed: list[SoldPiece] = []
    owed = 0.0
    if mode == "with_sales" and dimension == "account":
        out.warnings.append("Money does not move between accounts: only new money changes them")
    elif mode == "with_sales":
        for g, value in sorted(group_values(held, dimension).items()):
            excess = value - goal.get(g, 0.0)
            if excess <= EMPTY or (g == CASH and dimension != "currency"):
                continue
            mine = [p for p in held if p.tradable and p.symbol and dict(p.groups[dimension]).get(g)]
            by_symbol: dict[str, list[Position]] = defaultdict(list)
            for p in mine:
                by_symbol[p.symbol or ""].append(p)
            tradable_value = sum(p.value for p in mine)
            if tradable_value <= EMPTY:
                continue
            for symbol in sorted(by_symbol):
                ps = by_symbol[symbol]
                want = min(
                    excess * sum(p.value for p in ps) / tradable_value, sum(p.value for p in ps)
                )

                def cheapest(
                    p: Position, want: float = want, symbol: str = symbol, g: str = g
                ) -> tuple[int, float, int]:
                    t = terms_of(p.account_id)
                    unit = _ils(p.price or 0.0, p.currency, rate)
                    n = min(p.units, math.ceil(want / unit)) if unit > 0 else 0.0
                    held_lots = lots.get((p.account_id, symbol))
                    trial, _ = _sale(p, n, held_lots, t, rules, rate, today, g)
                    per = 0.0 if trial.gross_ils <= 0 else (trial.taxable or 0.0) / trial.gross_ils
                    return (0 if t.exempt else 1, per, p.account_id)

                for p in sorted(ps, key=cheapest):
                    unit = _ils(p.price or 0.0, p.currency, rate)
                    if want <= EMPTY or unit <= 0:
                        break
                    n = min(p.units, want / unit)
                    n = p.units if n >= p.units * (1 - 1e-9) else math.floor(n)
                    if n <= 0:
                        continue
                    t, pieces = _sale(
                        p,
                        n,
                        lots.get((p.account_id, symbol)),
                        terms_of(p.account_id),
                        rules,
                        rate,
                        today,
                        g,
                    )
                    if reason := _refused(t, rules):
                        out.dropped.append(replace(t, reason=reason))
                        continue
                    want -= t.gross_ils
                    if terms_of(p.account_id).exempt:
                        # Untaxed, but these units no longer replace a loss (``bought_back``).
                        taxed += [(piece, 0.0) for piece, _ in pieces]
                    else:
                        taxed += pieces
                        t.tax = rules.added(taxed) - owed
                        owed += t.tax
                    out.trades.append(t)
                    sold[p.account_id].append(t)
                    state.units[(p.account_id, symbol)] -= n
                    proceeds[(p.account_id, p.currency)] += t.gross - t.fee
    for a, sales in sold.items():
        if any(t.taxable is None for t in sales):
            out.warnings.append(f"{names[a]}: a lot with no shekel cost is left out of the tax")
        out.tax_by_account[a] = sum(t.tax for t in sales)
    due = {a: max(tax, 0.0) for a, tax in out.tax_by_account.items()}
    withheld = {a: tax for a, tax in due.items() if terms_of(a).withholds}
    for key, amount in proceeds.items():
        state.cash[key] += amount
    for a, tax in withheld.items():
        state.cash[(a, "ILS")] -= tax  # the bank withholds it at the sale
    # Nothing is withheld in the others: their tax stays in cash until it is paid, and buys nothing.
    kept = {a: tax for a, tax in due.items() if a not in withheld and tax > EMPTY}
    out.warnings += [
        f"{names[a]}: no tax is withheld there, so {fmt(tax, 'money', currency='ILS')} of its "
        "sales stays in cash for the year's tax"
        for a, tax in kept.items()
    ]
    if new_money > 0 and account_id is not None:
        state.cash[(account_id, "ILS")] += new_money

    # 2. The money to spend, by account (shekels).
    tradable = {a for (a, _) in state.cash} | {a for (a, _) in state.units}
    cash_ils = {
        a: sum(_ils(v, c, rate) for (b, c), v in state.cash.items() if b == a) - kept.get(a, 0.0)
        for a in tradable
    }
    if dimension in ("holding", "asset_type", "sector"):
        fund_cash = sum(p.value for p in state.fixed if p.cash)
        keep = max(goal.get(CASH, 0.0) - fund_cash, 0.0)
        whole = sum(max(v, 0.0) for v in cash_ils.values())
        spend_all = max(whole - keep, 0.0)
        budget = {
            a: spend_all * max(v, 0.0) / whole if whole > EMPTY else 0.0
            for a, v in cash_ils.items()
        }
    else:
        budget = {
            a: sum(_ils(v, c, rate) for (b, c), v in proceeds.items() if b == a) - due.get(a, 0.0)
            for a in tradable
        }
        if new_money > 0 and account_id is not None:
            budget[account_id] = budget.get(account_id, 0.0) + new_money
    budget = {a: max(v, 0.0) for a, v in budget.items()}

    # 3. Buys.
    now = group_values(state.positions(), dimension)
    deficit = {
        g: goal[g] - now.get(g, 0.0)
        for g in goal
        if g != CASH and goal[g] - now.get(g, 0.0) > EMPTY
    }
    money = sum(budget.values())
    need = sum(deficit.values())
    scale = min(1.0, money / need) if need > EMPTY else 0.0
    amounts: dict[tuple[str, str], tuple[float, Currency, float]] = {}  # price, currency, ils
    for g in sorted(deficit):
        if dimension == "account":  # an account's money only fills its own group
            mine_budget = sum(v for a, v in budget.items() if names[a] == g)
            give = min(deficit[g], mine_budget)
        else:
            give = deficit[g] * scale
        if give <= EMPTY:
            continue
        mine = [
            p
            for p in state.positions()
            if p.tradable and p.symbol and p.price and dict(p.groups[dimension]).get(g)
        ]
        worth: dict[str, float] = defaultdict(float)
        info: dict[str, tuple[float, Currency]] = {}
        for p in mine:
            worth[p.symbol or ""] += p.value
            info[p.symbol or ""] = (p.price or 0.0, p.currency)
        if not worth and dimension == "holding" and (q := quote(g)) is not None:
            worth[g], info[g] = 1.0, q
        if not worth:
            out.unfilled.append((g, deficit[g]))
            continue
        whole = sum(worth.values())
        for symbol, w in worth.items():
            price, currency = info[symbol]
            amounts[(g, symbol)] = (price, currency, give * w / whole)
    order = ([account_id] if account_id in budget else []) + sorted(
        a for a in budget if a != account_id
    )
    bought: dict[tuple[int, str], Trade] = {}
    got: dict[tuple[str, str], float] = defaultdict(float)

    def buyers(g: str) -> list[int]:
        """The accounts that may buy for ``g``: in the account dimension only ``g`` itself."""
        return [a for a in order if dimension != "account" or names[a] == g]

    def buy(a: int, key: tuple[str, str], n: int) -> float:
        """Add ``n`` units to the account's buy line; the shekels it costs more (with fee)."""
        g, symbol = key
        price, currency, _ = amounts[key]
        t = bought.get((a, symbol)) or Trade(a, symbol, "buy", 0.0, price, currency, g)
        before = t.gross_ils + t.fee_ils
        t.units += n
        t.gross = t.units * price
        t.fee = terms_of(a).fee(t.gross, currency, rate)
        t.gross_ils, t.fee_ils = _ils(t.gross, currency, rate), _ils(t.fee, currency, rate)
        bought[(a, symbol)] = t
        got[key] += _ils(n * price, currency, rate)
        return t.gross_ils + t.fee_ils - before

    for key in sorted(amounts):
        price, currency, want = amounts[key]
        unit = _ils(price, currency, rate)
        for a in buyers(key[0]):
            left = want - got[key]
            take = min(left, budget[a])
            if take < unit or unit <= 0:
                continue
            t = terms_of(a)
            floor = _ils(t.fee_floor(currency, rate), currency, rate)
            n = math.floor(min(take / (unit * (1 + t.fee_pct)), (take - floor) / unit))
            if n > 0:
                budget[a] -= buy(a, key, n)
    for a in order:  # the money left: one more unit where it is furthest below its amount
        while True:
            fits: list[tuple[float, tuple[str, str]]] = []
            for key, (price, currency, want) in amounts.items():
                if a not in buyers(key[0]):
                    continue
                unit = _ils(price, currency, rate)
                held_line = bought.get((a, key[1]))
                gross = (0.0 if held_line is None else held_line.gross) + price
                extra = _ils(gross + terms_of(a).fee(gross, currency, rate), currency, rate) - (
                    0.0 if held_line is None else held_line.gross_ils + held_line.fee_ils
                )
                if want - got[key] >= unit > 0 and extra <= budget[a] + EMPTY:
                    fits.append((want - got[key], key))
            if not fits:
                break
            budget[a] -= buy(a, max(fits)[1], 1)
    for (a, symbol), t in sorted(bought.items()):
        if reason := _refused(t, rules):
            out.dropped.append(replace(t, reason=reason))
            continue
        out.trades.append(t)
        state.line(a, symbol, t.price, t.currency)
        state.units[(a, symbol)] += t.units
        state.cash[(a, t.currency)] -= t.gross + t.fee

    # 4. Conversions. In the currency dimension cash counts in its currency, so a buy is paid from
    # the money to spend (sales, new money), converted, never from cash already in its currency.
    if dimension == "currency":
        for a in sorted({t.account_id for t in out.trades if t.side == "buy"}):
            for c in ("ILS", "USD"):
                cost = sum(
                    t.gross + t.fee
                    for t in out.trades
                    if t.side == "buy" and t.account_id == a and t.currency == c
                )
                own = proceeds.get((a, c), 0.0)
                if c == "ILS":
                    own += (new_money if a == account_id else 0.0) - withheld.get(a, 0.0)
                short = cost - max(own, 0.0)
                if short > EMPTY:
                    o: Currency = "USD" if c == "ILS" else "ILS"
                    paid = _from_ils(_ils(short, c, rate), o, rate)
                    out.conversions.append(Conversion(a, o, c, paid, short))
                    state.cash[(a, c)] += short
                    state.cash[(a, o)] -= paid
    # Wherever a currency is still short.
    for (a, currency), amount in sorted(state.cash.items()):
        if amount >= -EMPTY:
            continue
        other: Currency = "USD" if currency == "ILS" else "ILS"
        need_other = _from_ils(_ils(-amount, currency, rate), other, rate)
        out.conversions.append(Conversion(a, other, currency, need_other, -amount))
        state.cash[(a, currency)] = 0.0
        state.cash[(a, other)] -= need_other
    out.after = table(state.positions(), dimension, targets)
    return out
