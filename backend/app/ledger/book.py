"""The real portfolio's ledger played in date order (XY12): lots, cost basis and cash.

A ledger the user types or imports from a file (CLAUDE.md §10, ADR 0190): nothing here reaches a
broker. Every transaction has its own currency (ILS or USD); an account's currency is for display.

**Order.** Transactions run by day, and inside a day by kind (an opening lot, a split, the cash
coming in, the buys, the sells, the rest), then by id: a split moves a day's opening price, so it
comes before that day's trades. One after the last unit was sold is kept: it changes no lot, but
the closes of the days before it are in its terms (``app.ledger.performance``).

**Lots** (first in, first out, the Planner's rule): each buy or opening lot of a symbol in an
account is a lot of ``u`` units at cost :math:`C = A + f` (the gross amount and the buy
commission, form 1325, as ``app.planner.market``). A sell of :math:`s` units takes from the lots
what ``app.planner.capital_gains.first_in`` gives (oldest first) and each lot keeps the share
:math:`1 - t_i/u_i` of its cost, as ``app.planner.tax_years`` does: no second FIFO formula. A sell
of more than held is refused (``OversoldError``) before ``first_in``, which would clip it. A split
of ratio :math:`r` (new over old) multiplies every lot's units by :math:`r` and keeps its cost.

**Shekels.** A lot's cost in shekels is its cost times the Bank of Israel's representative rate of
its buy day (the last published on or before it: ``app.planner.data.FxSeries.on``), and keeps its
share as the lot shrinks; a shekel lot's is its cost. Unknown when that day has no rate.

**Cash** per account and currency: a deposit and a sell's net proceeds :math:`A - f` add, a
withdrawal, a fee, a tax and a buy's :math:`A + f` take away; a dividend and an interest received
(RM11) add their gross less the tax withheld; a conversion (``fx``) takes its amount and commission
in one currency and adds ``to_amount`` in the other. A balance (a fund's value on a day) is not a
cash flow.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from itertools import groupby
from typing import Literal, get_args

import numpy as np

from app.planner.capital_gains import first_in

Kind = Literal[
    "opening_lot",
    "buy",
    "sell",
    "dividend",
    "interest",
    "deposit",
    "withdrawal",
    "fee",
    "tax",
    "split",
    "fx",
    "balance",
]
Currency = Literal["ILS", "USD"]
KINDS: tuple[Kind, ...] = get_args(Kind)
CURRENCIES: tuple[Currency, ...] = get_args(Currency)
TRADES = frozenset({"opening_lot", "buy", "sell"})
WITH_SYMBOL = TRADES | {"dividend", "split"}
#: No row is older: a year typed as 0202 would make every day since then one of the ledger's.
FIRST_YEAR = 1900
_RANK = {"opening_lot": 0, "split": 1, "deposit": 2, "fx": 2, "buy": 3, "sell": 4}
#: A sell this much above the units held (relative) is rounding, not an oversell.
UNITS_RTOL = 1e-9

#: The shekels per dollar of a day, or None when it has none.
Rate = Callable[[date], float | None]


class LedgerError(Exception):
    """A transaction the ledger cannot hold; the message says why."""

    def __init__(self, detail: str, txn_id: int | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.txn_id = txn_id


class OversoldError(LedgerError):
    """A sell of more units than the account holds of the symbol on that day."""


@dataclass(frozen=True, slots=True)
class Txn:
    """One transaction, normalized (``normalize``): ``amount`` is a trade's gross total."""

    id: int
    account_id: int
    day: date
    kind: Kind
    currency: Currency
    symbol: str | None = None
    units: float | None = None
    amount: float | None = None
    fee: float = 0.0
    tax: float = 0.0
    ratio: float | None = None
    to_currency: Currency | None = None
    to_amount: float | None = None
    value_date: date | None = None
    note: str = ""
    import_id: int | None = None
    #: What its file gave, for a row of an import that was changed since (UI2).
    as_imported: Txn | None = None

    @property
    def price(self) -> float | None:
        """A trade's price per unit (its gross over its units)."""
        if self.kind not in TRADES or not self.units or self.amount is None:
            return None
        return self.amount / self.units


def _positive(value: float | None, name: str) -> float:
    if value is None or not math.isfinite(value) or value <= 0:
        raise LedgerError(f"{name} must be a number above 0")
    return value


def _not_negative(value: float, name: str) -> float:
    if not math.isfinite(value) or value < 0:
        raise LedgerError(f"{name} must be a number of 0 or more")
    return value


def normalize(t: Txn, price: float | None = None) -> Txn:  # noqa: PLR0911, PLR0912 - one kind a branch
    """``t`` checked and completed: a trade's gross from ``price`` when its amount is missing (the
    row's total wins when both are given), the symbol upper-cased, the fields a kind does not use
    cleared. Raises LedgerError naming the field."""
    symbol = (t.symbol or "").strip().upper() or None
    if t.day.year < FIRST_YEAR:
        raise LedgerError(f"The day {t.day.isoformat()} is before {FIRST_YEAR}: check its year")
    if t.kind in WITH_SYMBOL and symbol is None:
        raise LedgerError(f"A {t.kind.replace('_', ' ')} needs a symbol")
    fee = _not_negative(t.fee, "The fee")
    base = Txn(
        t.id,
        t.account_id,
        t.day,
        t.kind,
        t.currency,
        value_date=t.value_date,
        note=t.note.strip(),
        import_id=t.import_id,
    )
    if t.kind in TRADES:
        units = _positive(t.units, "Units")
        amount = t.amount
        if amount is None and price is not None:
            amount = units * _not_negative(price, "The price")
        if amount is None:
            raise LedgerError("A trade needs its price or its total amount")
        return replace(
            base, symbol=symbol, units=units, fee=fee, amount=_not_negative(amount, "The amount")
        )
    if t.kind == "split":
        return replace(base, symbol=symbol, ratio=_positive(t.ratio, "The split ratio"))
    if t.kind in ("dividend", "interest"):
        gross = _positive(t.amount, f"The gross {t.kind}")
        tax = _not_negative(t.tax, "The tax withheld")
        if tax > gross:
            raise LedgerError(f"The tax withheld is more than the gross {t.kind}")
        return replace(base, symbol=symbol if t.kind == "dividend" else None, amount=gross, tax=tax)
    if t.kind == "fx":
        if t.to_currency is None or t.to_currency == t.currency:
            raise LedgerError("A conversion needs the other currency")
        return replace(
            base,
            amount=_positive(t.amount, "The amount converted"),
            fee=fee,
            to_currency=t.to_currency,
            to_amount=_positive(t.to_amount, "The amount received"),
        )
    if t.kind == "tax":  # negative: a refund
        if t.amount is None or not math.isfinite(t.amount) or t.amount == 0:
            raise LedgerError("The tax must be a number other than 0 (negative: a refund)")
        return replace(base, amount=t.amount)
    if t.kind == "balance":
        return replace(base, amount=_not_negative(t.amount or 0.0, "The balance"))
    return replace(base, amount=_positive(t.amount, "The amount"))


@dataclass(slots=True)
class Lot:
    day: date
    units: float
    cost: float
    cost_ils: float | None
    #: The row that bought it (WV8's explanation of its cost).
    bought: Txn | None = field(default=None, compare=False, repr=False)


@dataclass(slots=True)
class Holding:
    account_id: int
    symbol: str
    currency: Currency
    lots: list[Lot] = field(default_factory=list[Lot])

    @property
    def units(self) -> float:
        return sum(lot.units for lot in self.lots)

    @property
    def cost(self) -> float:
        return sum(lot.cost for lot in self.lots)

    @property
    def cost_ils(self) -> float | None:
        known = [lot.cost_ils for lot in self.lots]
        return None if any(c is None for c in known) else sum(c or 0.0 for c in known)


@dataclass(frozen=True, slots=True)
class Piece:
    """The units of one lot a sell took (XY15): its share of the sale's proceeds after the
    commission, and of the lot's cost (and shekel cost, None without the buy day's rate)."""

    account_id: int
    symbol: str
    currency: Currency
    day: date
    buy_day: date
    units: float
    proceeds: float
    cost: float
    cost_ils: float | None


@dataclass(frozen=True, slots=True)
class Balance:
    day: date
    amount: float
    currency: Currency


@dataclass(slots=True)
class Book:
    holdings: dict[tuple[int, str], Holding] = field(default_factory=dict[tuple[int, str], Holding])
    cash: dict[tuple[int, Currency], float] = field(
        default_factory=dict[tuple[int, Currency], float]
    )
    balances: dict[int, Balance] = field(default_factory=dict[int, Balance])
    #: Every lot's piece each sell took, in the order played (XY15's tax by year).
    sold: list[Piece] = field(default_factory=list[Piece])


def same(t: Txn) -> tuple[object, ...]:
    """What two transactions that are one have in common (UI2): all the book computes with, its
    numbers to ten significant digits. Not the note nor the value date: a row typed by hand and
    the same one in a broker's file differ there."""
    numbers = (t.units, t.amount, t.fee, t.tax, t.ratio, t.to_amount)
    return (
        *(t.account_id, t.day, t.kind, t.currency, t.symbol, t.to_currency),
        *(None if n is None else f"{n:.10g}" for n in numbers),
    )


def ordered(txns: Iterable[Txn]) -> list[Txn]:
    return sorted(txns, key=lambda t: (t.day, _RANK.get(t.kind, 5), t.id))


def sell(holding: Holding, units: float, t: Txn) -> list[Piece]:
    """Take ``units`` first in, first out; the pieces taken, each with its share of the sale's
    proceeds (the gross total less the commission, in proportion to the units)."""
    held = np.array([lot.units for lot in holding.lots])
    total = float(held.sum())
    if units > total * (1 + UNITS_RTOL) + 1e-12:
        raise OversoldError(
            f"Selling {units:g} {t.symbol} on {t.day} is more than the {total:g} held then",
            t.id,
        )
    taken = first_in(held[None, :], np.array([min(units, total)]))[0]
    net = (t.amount or 0.0) - t.fee
    kept: list[Lot] = []
    pieces: list[Piece] = []
    for lot, took in zip(holding.lots, taken.tolist(), strict=True):
        # The last bit an earlier sale's fractions left over is not a unit of this lot.
        dust = took <= min(lot.units, units) * UNITS_RTOL
        take = 0.0 if dust else took
        part = take / lot.units
        if take > 0.0:
            pieces.append(
                Piece(
                    holding.account_id,
                    holding.symbol,
                    holding.currency,
                    t.day,
                    lot.day,
                    take,
                    net * take / units if units > 0 else 0.0,
                    lot.cost * part,
                    None if lot.cost_ils is None else lot.cost_ils * part,
                )
            )
        left = 1.0 - part
        if left > UNITS_RTOL:
            cost_ils = None if lot.cost_ils is None else lot.cost_ils * left
            kept.append(Lot(lot.day, lot.units - take, lot.cost * left, cost_ils, lot.bought))
    holding.lots = kept
    return pieces


def cash_moves(t: Txn) -> list[tuple[Currency, float]]:  # noqa: PLR0911 - one kind a case
    """What ``t`` adds to its account's cash, by currency (module docstring)."""
    amount = t.amount or 0.0
    match t.kind:
        case "deposit":
            return [(t.currency, amount)]
        case "withdrawal" | "fee" | "tax":
            return [(t.currency, -amount)]
        case "buy":
            return [(t.currency, -(amount + t.fee))]
        case "sell":
            return [(t.currency, amount - t.fee)]
        case "dividend" | "interest":
            return [(t.currency, amount - t.tax)]
        case "fx":
            return [
                (t.currency, -(amount + t.fee)),
                (t.to_currency or t.currency, t.to_amount or 0.0),
            ]
        case _:  # an opening lot, a split, a balance
            return []


def _trade(book: Book, t: Txn, rate: Rate) -> None:
    """A buy, a sell, an opening lot or a split on its holding's lots."""
    symbol = t.symbol or ""
    key = (t.account_id, symbol)
    holding = book.holdings.get(key)
    if t.kind == "split" and holding is not None and not holding.lots:
        return  # sold before it: no unit changes, only what the closes before it are worth
    if holding is None or not holding.lots:
        holding = book.holdings[key] = Holding(t.account_id, symbol, t.currency)
    elif holding.currency != t.currency:
        raise LedgerError(
            f"{symbol} is held in {holding.currency} in this account, not {t.currency}", t.id
        )
    if t.kind == "split":
        if not holding.lots:
            raise LedgerError(f"A split of {symbol} on {t.day}, before any is held", t.id)
        for lot in holding.lots:
            lot.units *= t.ratio or 1.0
    elif t.kind == "sell":
        if not holding.lots:
            raise OversoldError(f"Selling {symbol} on {t.day} while none is held", t.id)
        book.sold += sell(holding, t.units or 0.0, t)
    else:
        cost = (t.amount or 0.0) + t.fee
        usd = rate(t.day) if t.currency == "USD" else 1.0
        cost_ils = None if usd is None else cost * usd
        holding.lots.append(Lot(t.day, t.units or 0.0, cost, cost_ils, t))


def replay(txns: Sequence[Txn], rate: Rate) -> Iterator[tuple[date, Book]]:
    """Play ``txns`` (normalized) in order, giving the book at the end of each day that has one
    (the same book each time, changed in place); raises LedgerError (``OversoldError``) naming the
    first one the ledger cannot hold. A holding sold out stays with no lots."""
    book = Book()
    for day, group in groupby(ordered(txns), key=lambda t: t.day):
        for t in group:
            if t.kind in TRADES or t.kind == "split":
                _trade(book, t, rate)
            elif t.kind == "balance":
                book.balances[t.account_id] = Balance(t.day, t.amount or 0.0, t.currency)
            for currency, delta in cash_moves(t):
                key = (t.account_id, currency)
                book.cash[key] = book.cash.get(key, 0.0) + delta
        yield day, book


def run(txns: Sequence[Txn], rate: Rate) -> Book:
    """The book after every transaction (``replay``'s last), without the holdings sold out."""
    book = Book()
    for _, book in replay(txns, rate):  # noqa: B007 - the last day's book is the answer
        pass
    book.holdings = {k: h for k, h in book.holdings.items() if h.lots}
    return book
