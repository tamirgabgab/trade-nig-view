"""The real portfolio's value by day and its returns (XY13, ADR 0191).

Every calendar day from the ledger's first transaction to ``end`` has a value per account, kept in
its two currencies (a shekel part and a dollar part), and the external flows of the day.

**An account with securities** (any trade): each holding's units at the end of the day (the ledger
played by ``book.replay``) times its close, plus its cash per currency. The bars' close is
split-adjusted (``app.data.providers.yahoo``) for the splits up to the day they were read, so units
held before a split the account recorded are worth :math:`u \\cdot c_t \\cdot \\prod r_j` over the
account's splits :math:`r_j` between the two days (:func:`split_factor`); a price the user typed is
put in the same terms (:func:`typed_prices`). A holding with no bar on or before a day counts at
its cost (flagged); a close older than :data:`STALE_DAYS` is carried (flagged). A manual balance
there is a check, not a value: it is shown beside the computed value (the user's answer 13).

**An account of balances** (a fund, or a Model portfolio): each balance re-anchors the value (end of
its day, after the day's deposits); between balances a basket moves it (``Basket``, the answers 1
to 7) or, without one, it stays (a step). Each day, in this order:

.. math::
    V_t = (V_{t-1} + D_t (1 - \\phi) - W_t)\\,(1 + \\textstyle\\sum_i w_i r_{i,t})
          \\,(1 - \\mu)^{1/365.25} - \\text{fees}_t

with fixed weights :math:`w_i` rebalanced daily, each member's return :math:`r_{i,t}` from its
dividend-adjusted close (a fund reinvests), in the account's currency with a hedged share :math:`h`
of a foreign member's currency move removed, the yearly management fee :math:`\\mu` taken by
calendar day (the Planner takes it as :math:`1 - (1-\\mu)^{1/12}` a month), and the deposit fee
:math:`\\phi` off each deposit. Both flows are at the day's start: money moved from one fund to
another earns the day once, and a fund whose whole value is taken out is 0. A balance replaces the
estimate; its gap is the return of the anchor's day.

**Flows** (external): a deposit, a withdrawal, an opening lot at its cost, and the first balance of
an account that held nothing. Buys, sells, dividends, fees, taxes and conversions are inside.

**Time-weighted return** with a day's money in (net) at its start and its money out at its end:

.. math::
    r_t = \\frac{V_t - \\min(F_t, 0)}{V_{t-1} + \\max(F_t, 0)} - 1, \\qquad
    1 + R = \\prod_t (1 + r_t)

(0 when the denominator is 0: nothing was invested). Money out at the start too (RM10 and before)
left almost nothing to divide by on a day that took almost everything out: the day's few shekels
of a fall read as a loss of nearly all (RM11, ADR 0247). **Money-weighted**: ``xirr`` of the
value before the period (in), the flows (deposits in, withdrawals out) and the value at its end.

**What the prices made and what the dollar's move made** (in shekels, as ``agent.accounts.parts``
on each day's dollar part): with :math:`X_t` shekels per dollar,

.. math::
    \\text{prices}_t = \\Delta S_t - F^S_t + (U_t - U_{t-1} - F^U_t) X_t, \\qquad
    \\text{dollar}_t = U_{t-1} (X_t - X_{t-1})

for the shekel part :math:`S` and the dollar part :math:`U`; the two add up to
:math:`V_t - V_{t-1} - F_t` exactly.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import wraps
from typing import Literal

import numpy as np
from numpy.typing import NDArray

from app.ledger import book
from app.ledger.book import TRADES, Currency, Txn
from app.ledger.kept import Kept
from app.planner.xirr import DAYS_PER_YEAR, xirr

FloatArray = NDArray[np.float64]
#: A close older than this many days is carried and flagged.
STALE_DAYS = 7
#: Two rows of one ratio this near each other are one split: brokers book it on their own days.
SPLIT_DAYS = 7
#: A hole of more days than this in a history: what is before it is not used, and a history that
#: ended longer ago is not measured. Tel Aviv's autumn holidays take 8.
MAX_GAP = 14
#: The value below which nothing is invested (a day's return is then 0).
EMPTY = 1e-9
View = Literal["ILS", "USD"]


@dataclass(frozen=True, slots=True)
class Prices:
    """A symbol's daily closes: ordinal days (ascending), the close and the close with dividends,
    split-adjusted for the splits up to the day they were ``read`` (None: every one); ``typed``:
    by the user, and not bars, in the terms of ``splits``."""

    days: NDArray[np.int64]
    close: FloatArray
    adj: FloatArray
    currency: Currency
    read: date | None = None
    typed: bool = False
    splits: tuple[Txn, ...] = ()
    #: The provider of the bars, and the symbol they are charted by ("": not bars).
    source: str = ""
    symbol: str = ""

    def at(self, day: int) -> int:
        """The index of the last close on or before ``day`` (-1: none)."""
        return int(np.searchsorted(self.days, day, side="right")) - 1


PriceOf = Callable[[str], "Prices | None"]


@dataclass(frozen=True, slots=True)
class Basket:
    """What a fund's (or a Model portfolio's) value follows between its balances (fractions)."""

    members: tuple[tuple[str, float], ...]
    cash: float = 0.0
    fee_balance: float = 0.0
    fee_deposit: float = 0.0
    hedged: float = 0.0


@dataclass(frozen=True, slots=True)
class Account:
    id: int
    kind: str
    currency: Currency
    basket: Basket | None = None

    @property
    def model(self) -> bool:
        return self.kind == "model"


@dataclass(frozen=True, slots=True)
class Anchor:
    """A balance against the value just before it (a basket's estimate, or the securities')."""

    account_id: int
    day: date
    balance: float
    estimate: float
    currency: Currency
    #: True: the account's value was replaced (a balance account); False: a check only.
    anchored: bool


@dataclass(slots=True)
class Path:
    """How a fund's last value was reached, in the account's currency: its last balance (None: none
    typed), what each row since added, and what its basket made less its yearly fee."""

    balance: tuple[Txn, float] | None = None
    rows: list[tuple[Txn, float]] = field(default_factory=list[tuple[Txn, float]])
    grown: float = 0.0

    def moved(self, t: Txn, amount: float) -> float:
        self.rows.append((t, amount))
        return amount


@dataclass(slots=True)
class Values:
    """An account's (or several accounts') value and flows by day, per currency part."""

    ils: FloatArray
    usd: FloatArray
    flow_ils: FloatArray
    flow_usd: FloatArray
    anchors: list[Anchor] = field(default_factory=list[Anchor])
    warnings: list[str] = field(default_factory=list[str])
    #: Of an account of securities, each symbol ever held: its value, and as its flows the money
    #: put into it (a buy or an opening lot with its commission; less a sale's net and a
    #: dividend's). The rest of the account's is its cash's.
    holdings: dict[str, Values] = field(
        default_factory=lambda: dict[str, Values]()  # noqa: PLW0108 - not a name yet
    )
    #: Of an account of securities: the cash its trades lacked, by currency, counted as put in.
    put_in: dict[Currency, float] = field(default_factory=dict[Currency, float])
    #: Of an account of balances.
    path: Path | None = None

    @classmethod
    def zeros(cls, n: int) -> Values:
        return cls(np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n))

    def add(self, currency: Currency, i: int, value: float) -> None:
        (self.ils if currency == "ILS" else self.usd)[i] += value

    def flow(self, currency: Currency, i: int, value: float) -> None:
        (self.flow_ils if currency == "ILS" else self.flow_usd)[i] += value

    def of(self, symbol: str) -> Values:
        """The holding of ``symbol``."""
        return self.holdings.setdefault(symbol, Values.zeros(len(self.ils)))


def calendar(first: date, end: date) -> list[date]:
    return [first + timedelta(days=k) for k in range((end - first).days + 1)]


def rates(days: Sequence[date], rate: Callable[[date], float | None]) -> tuple[FloatArray, bool]:
    """Shekels per dollar each day, carried forward (and back before the first known); False when
    no day has one (every rate is then 1, and the warning says so)."""
    known = [rate(d) for d in days]
    first = next((x for x in known if x is not None), None)
    if first is None:
        return np.ones(len(days)), False
    out = np.empty(len(days))
    last = first
    for i, x in enumerate(known):
        last = x if x is not None else last
        out[i] = last
    return out, True


def _flows_of(t: Txn) -> list[tuple[Currency, float]]:
    match t.kind:
        case "deposit":
            return [(t.currency, t.amount or 0.0)]
        case "withdrawal":
            return [(t.currency, -(t.amount or 0.0))]
        case "opening_lot":
            return [(t.currency, (t.amount or 0.0) + t.fee)]
        case _:
            return []


def put_into_holding(t: Txn) -> list[tuple[Currency, float]]:
    """What ``t`` takes from the cash for its symbol (below 0: gives it), or an opening lot's
    cost, which no cash paid."""
    if t.symbol is None:
        return []
    return [*_flows_of(t), *((c, -amount) for c, amount in book.cash_moves(t))]


def _booked_on(split: Txn, own: Sequence[Txn]) -> date:
    """The day an account with the rows ``own`` booked another's ``split``: its own row of it,
    else the split's."""
    return next(
        (
            t.day
            for t in own
            if abs((t.day - split.day).days) <= SPLIT_DAYS
            and math.isclose(t.ratio or 1.0, split.ratio or 1.0, rel_tol=0.01)
        ),
        split.day,
    )


def split_factor(splits: Iterable[Txn], prices: Prices, day: date) -> float:
    """What a close of ``prices`` is multiplied by to be a unit's of ``day``: the ``splits`` after
    it that the prices count, and one over those by then that they do not yet. Typed prices count
    their own, each on the day this account booked it: one that sold before a split has no row."""
    read = prices.read or date.max
    own = list(splits)
    if prices.typed:
        each = [(_booked_on(t, own), t.ratio or 1.0) for t in prices.splits]
    else:
        each = [(t.day, t.ratio or 1.0) for t in own]
    counted = math.prod(r for d, r in each if day < d <= read)
    return counted / math.prod(r for d, r in each if read < d <= day)


def typed_prices(
    rows: Sequence[tuple[date, float]], splits: Sequence[Txn], currency: Currency
) -> Prices:
    """Prices as the user typed them, a unit's on its day, in the terms of every one of
    ``splits``."""
    closes = [p / math.prod(t.ratio or 1.0 for t in splits if t.day > d) for d, p in rows]
    days = np.array([d.toordinal() for d, _ in rows], dtype=np.int64)
    c = np.array(closes)
    return Prices(days, c, c, currency, typed=True, splits=tuple(splits))


def _frozen(h: book.Holding) -> book.Holding:
    """A copy of ``h`` whose lots later plays cannot change."""
    return book.Holding(h.account_id, h.symbol, h.currency, [replace(lot) for lot in h.lots])


@dataclass(slots=True)
class Flags:
    """The holdings valued at cost or at a carried close (each symbol's first such day)."""

    unpriced: set[str] = field(default_factory=set[str])
    before: dict[str, date] = field(default_factory=dict[str, date])
    stale: dict[str, date] = field(default_factory=dict[str, date])

    def lines(self) -> list[str]:
        return (
            [f"{s}: no price, counted at its cost" for s in sorted(self.unpriced)]
            + [
                f"{s}: at its cost before its first bar ({d})"
                for s, d in sorted(self.before.items())
            ]
            + [f"{s}: price carried from {d}" for s, d in sorted(self.stale.items())]
        )


@dataclass(frozen=True, slots=True)
class UnitPrice:
    """What a unit is worth in its holding's currency: ``close`` times ``factor`` (the splits
    between the close's day and the one asked for), times ``rate`` when the bars are in dollars and
    the holding in shekels, over it the other way (None: one currency)."""

    day: date
    close: float
    factor: float
    rate: float | None = None
    over: bool = False

    @property
    def value(self) -> float:
        close = self.close * self.factor
        if self.rate is None:
            return close
        return close / self.rate if self.over else close * self.rate


def unit_price(
    prices: Prices | None, d: date, splits: Iterable[Txn], currency: Currency, rate: float
) -> UnitPrice | None:
    """A unit's price on ``d``, of a holding in ``currency`` (``splits``: its account's of the
    symbol); None before any close."""
    at = -1 if prices is None else prices.at(d.toordinal())
    if prices is None or at < 0:
        return None
    same = prices.currency == currency
    return UnitPrice(
        date.fromordinal(int(prices.days[at])),
        float(prices.close[at]),
        split_factor(splits, prices, d),
        None if same else rate,
        currency == "USD",
    )


def holding_value(
    h: book.Holding,
    prices: Prices | None,
    d: date,
    splits: Iterable[Txn],
    rate: float,
    flags: Flags,
) -> float:
    """A holding's value on ``d`` in its currency: its units at ``unit_price``, or its cost before
    any close (flagged)."""
    if prices is None:
        flags.unpriced.add(h.symbol)
        return h.cost
    price = unit_price(prices, d, splits, h.currency, rate)
    if price is None:
        flags.before.setdefault(h.symbol, date.fromordinal(int(prices.days[0])))
        return h.cost
    if (d - price.day).days > STALE_DAYS:
        flags.stale.setdefault(h.symbol, price.day)
    return h.units * price.value


Valued = Callable[[Account, Sequence[Txn], Sequence[date], PriceOf, FloatArray], Values]
#: The daily values of ten years of thirty holdings are 3.6 MB; the most here are a year's.
_KEPT = Kept[Values](64)


def _kept(by: Valued) -> Valued:
    """``by``, whose result is kept until something it is computed from changes, and is shared:
    its arrays cannot be written (DH2)."""

    @wraps(by)
    def values_of(
        account: Account,
        txns: Sequence[Txn],
        days: Sequence[date],
        price_of: PriceOf,
        x: FloatArray,
    ) -> Values:
        symbols = {t.symbol for t in txns if t.symbol is not None and t.kind in TRADES}
        if account.basket is not None:
            symbols |= {s for s, _ in account.basket.members}
        prices = [(s, price_of(s)) for s in sorted(symbols)]
        ordinals = np.array([d.toordinal() for d in days])

        def make() -> Values:
            v = by(account, txns, days, price_of, x)
            for part in (v, *v.holdings.values()):
                for a in (part.ils, part.usd, part.flow_ils, part.flow_usd):
                    a.flags.writeable = False
            return v

        return _KEPT.get((by.__name__, account, list(txns), ordinals, prices, x), make)

    return values_of


@_kept
def securities(
    account: Account,
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
) -> Values:
    """An account with trades (module docstring)."""
    out = Values.zeros(len(days))
    by_day = defaultdict[date, list[Txn]](list)
    splits = defaultdict[str, list[Txn]](list)
    for t in txns:
        by_day[t.day].append(t)
        if t.kind == "split" and t.symbol is not None:
            splits[t.symbol].append(t)
    # Each day's holdings and cash copied as it is played: the replayed book changes in place.
    snapshots = [
        (day, [_frozen(h) for h in state.holdings.values() if h.lots], dict(state.cash))
        for day, state in book.replay(txns, lambda _: None)
    ]
    held: list[book.Holding] = []
    cash: dict[tuple[int, Currency], float] = {}
    k = 0
    flags = Flags()
    put_in = defaultdict[Currency, float](float)
    for i, d in enumerate(days):
        while k < len(snapshots) and snapshots[k][0] <= d:
            _, held, cash = snapshots[k]
            k += 1
        today = by_day.get(d, [])
        for currency, amount in (f for t in today for f in _flows_of(t)):
            out.flow(currency, i, amount)
        for t in today:
            for currency, amount in put_into_holding(t):
                out.of(t.symbol or "").flow(currency, i, amount)
        for h in held:
            worth = holding_value(h, price_of(h.symbol), d, splits[h.symbol], x[i], flags)
            out.add(h.currency, i, worth)
            out.of(h.symbol).add(h.currency, i, worth)
        for (_, currency), amount in cash.items():
            # A deposit typed after the trades it paid for is the money their shortfall already
            # counted: it fills what the book's cash lacked before it, not twice.
            deposited = sum(
                t.amount or 0.0 for t in today if t.kind == "deposit" and t.currency == currency
            )
            back = min(put_in[currency], deposited, max(0.0, deposited - amount))
            if back > EMPTY:
                put_in[currency] -= back
                out.flow(currency, i, -back)
            # Cash below 0 (trades with no deposit typed): the shortfall came from outside.
            short = -(amount + put_in[currency])
            if short > EMPTY:
                put_in[currency] += short
                out.flow(currency, i, short)
            out.add(currency, i, amount + put_in[currency])
        for t in (t for t in today if t.kind == "balance"):
            ils, usd = float(out.ils[i]), float(out.usd[i])
            computed = ils + usd * x[i] if t.currency == "ILS" else ils / x[i] + usd
            out.anchors.append(Anchor(account.id, d, t.amount or 0.0, computed, t.currency, False))
    out.put_in = dict(put_in)
    out.warnings += flags.lines()
    out.warnings += [
        f"{c} cash below 0 (no deposit typed): the shortfall counted as money put in"
        for c in sorted(put_in)
        if put_in[c] > EMPTY
    ]
    return out


def _member_return(
    prices: Prices, n: int, fund: Currency, x: FloatArray, i: int, hedged: float
) -> float | None:
    """A basket member's return on day ``n`` in the fund's currency (None: no bar yet)."""
    now, then = prices.at(n), prices.at(n - 1)
    if now < 0:
        return None
    local = 0.0 if then < 0 else float(prices.adj[now] / prices.adj[then]) - 1.0
    if prices.currency == fund or i == 0:
        return local
    move = x[i] / x[i - 1] if prices.currency == "USD" else x[i - 1] / x[i]
    return (1.0 + local) * (1.0 + (1.0 - hedged) * (move - 1.0)) - 1.0


def _basket_return(
    members: Sequence[tuple[str, float, Prices | None]],
    n: int,
    fund: Currency,
    x: FloatArray,
    i: int,
    hedged: float,
    late: dict[str, date],
    d: date,
) -> float:
    """The basket's return on day ``n``: its members' weighted mean (a member with no bar yet
    adds 0, its first such day kept in ``late``)."""
    r = 0.0
    for s, w, p in members:
        if p is None:
            continue
        got = _member_return(p, n, fund, x, i, hedged)
        if got is None:
            late.setdefault(s, d)
        r += w * (got or 0.0)
    return r


@_kept
def balances(
    account: Account,
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
) -> Values:
    """An account of balances (module docstring), in its own currency."""
    out = Values.zeros(len(days))
    c = account.currency
    basket = account.basket
    daily_fee = 1.0 if basket is None else (1.0 - basket.fee_balance) ** (1.0 / DAYS_PER_YEAR)
    deposit_kept = 1.0 if basket is None else 1.0 - basket.fee_deposit
    members = [] if basket is None else [(s, w, price_of(s)) for s, w in basket.members]
    missing = {s for s, _, p in members if p is None}
    late: dict[str, date] = {}
    by_day = defaultdict[date, list[Txn]](list)
    for t in book.ordered(txns):
        by_day[t.day].append(t)

    def own(t: Txn, amount: float, i: int) -> float:
        """``amount`` of ``t``'s currency in the account's."""
        if t.currency == c:
            return amount
        return amount * x[i] if t.currency == "USD" else amount / x[i]

    def theirs(t: Txn, value: float, i: int) -> float:
        """``value`` of the account's currency in ``t``'s."""
        if t.currency == c:
            return value
        return value / x[i] if t.currency == "USD" else value * x[i]

    v, path = 0.0, Path()
    for i, d in enumerate(days):
        n = d.toordinal()
        today = by_day.get(d, [])
        held = v > EMPTY  # before the day's flows: an empty account's first balance is money in
        for t in today:  # the flows at the day's start (module docstring)
            amount = t.amount or 0.0
            if t.kind == "deposit":
                v += path.moved(t, own(t, amount, i) * deposit_kept)
                out.flow(t.currency, i, amount)
            elif t.kind == "withdrawal":
                v += path.moved(t, -own(t, amount, i))
                out.flow(t.currency, i, -amount)
        if v > EMPTY and basket is not None:
            r = (1.0 + _basket_return(members, n, c, x, i, basket.hedged, late, d)) * daily_fee
            path.grown += v * (r - 1.0)
            v *= r
        for t in today:
            amount = t.amount or 0.0
            if t.kind in ("fee", "tax"):
                v += path.moved(t, -own(t, amount, i))
            elif t.kind in ("dividend", "interest"):
                v += path.moved(t, own(t, amount - t.tax, i))
        for t in (t for t in today if t.kind == "balance"):  # the end of its day
            amount = t.amount or 0.0
            if held:
                out.anchors.append(Anchor(account.id, d, amount, theirs(t, v, i), t.currency, True))
            else:  # the first balance: what it holds beyond the day's deposits came in
                out.flow(t.currency, i, amount - theirs(t, v, i))
            held = True
            v = own(t, amount, i)
            path = Path((t, v))
        out.add(c, i, v)
    out.path = path
    out.warnings += [f"{s}: no price, left out of the basket" for s in sorted(missing)]
    out.warnings += [f"{s}: no bar before {d}, 0 in the basket until then" for s, d in late.items()]
    return out


def values(
    account: Account,
    txns: Sequence[Txn],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
) -> Values:
    """One account's values: by its balances when it has no trade and a balance or a basket (a
    fund), else by its securities and its cash per currency."""
    mine = [t for t in txns if t.account_id == account.id]
    if by_balances(account, mine):
        return balances(account, mine, days, price_of, x)
    return securities(account, mine, days, price_of, x)


def by_balances(account: Account, mine: Sequence[Txn]) -> bool:
    """True: an account valued by its balances (a fund: no trade, and a balance or a basket)."""
    fund = account.basket is not None or any(t.kind == "balance" for t in mine)
    return fund and not any(t.kind in TRADES for t in mine)


def together(parts: Iterable[Values], n: int) -> Values:
    out = Values.zeros(n)
    each = defaultdict[str, list[Values]](list)
    for p in parts:
        out.ils += p.ils
        out.usd += p.usd
        out.flow_ils += p.flow_ils
        out.flow_usd += p.flow_usd
        out.anchors += p.anchors
        out.warnings += p.warnings
        for symbol, v in p.holdings.items():
            each[symbol].append(v)
    out.holdings = {symbol: together(v, n) for symbol, v in each.items()}
    return out


def in_view(v: Values, x: FloatArray, view: View) -> tuple[FloatArray, FloatArray]:
    """The value and the flows in one currency (each day at its rate)."""
    if view == "ILS":
        return v.ils + v.usd * x, v.flow_ils + v.flow_usd * x
    return v.ils / x + v.usd, v.flow_ils / x + v.flow_usd


def daily_returns(value: FloatArray, flow: FloatArray) -> FloatArray:
    """Each day's time-weighted return (module docstring)."""
    before = np.concatenate([[0.0], value[:-1]]) + np.maximum(flow, 0.0)
    after = value - np.minimum(flow, 0.0)
    out = np.zeros(len(value))
    invested = before > EMPTY
    out[invested] = after[invested] / before[invested] - 1.0
    return out


def mwr(
    days: Sequence[date], value: FloatArray, flow: FloatArray, start: int, end: int
) -> float | None:
    """The money-weighted yearly return of the days ``start`` to ``end`` (indices, inclusive)."""
    when: list[float] = []
    cash: list[float] = []
    if start > 0 and value[start - 1] > EMPTY:
        when.append(float(days[start - 1].toordinal()))
        cash.append(-float(value[start - 1]))
    for k in range(start, end + 1):
        if flow[k] != 0:
            when.append(float(days[k].toordinal()))
            cash.append(-float(flow[k]))
    when.append(float(days[end].toordinal()))
    cash.append(float(value[end]))
    return xirr(when, cash)


def yearly(total: float, span_days: int) -> float | None:
    """A cumulative return as a yearly one, for a span of more than a year (None otherwise)."""
    if span_days <= DAYS_PER_YEAR or total <= -1.0:
        return None
    return (1.0 + total) ** (DAYS_PER_YEAR / span_days) - 1.0


def split(v: Values, x: FloatArray, start: int, end: int) -> tuple[float, float]:
    """(What the prices made, what the dollar's move made) in shekels over ``start``..``end``."""
    now, before = slice(start, end + 1), np.arange(start, end + 1) - 1
    s0, u0 = (np.where(before < 0, 0.0, a[before]) for a in (v.ils, v.usd))
    x0 = np.where(before < 0, x[now], x[before])
    prices = v.ils[now] - s0 - v.flow_ils[now] + (v.usd[now] - u0 - v.flow_usd[now]) * x[now]
    return float(prices.sum()), float((u0 * (x[now] - x0)).sum())


def benchmark_growth(prices: Prices, days: Sequence[date], x: FloatArray, view: View) -> FloatArray:
    """The benchmark's dividend-adjusted close each day in the view's currency (NaN before its
    first bar), carried over days without one."""
    out = np.full(len(days), np.nan)
    for i, d in enumerate(days):
        at = prices.at(d.toordinal())
        if at < 0:
            continue
        p = float(prices.adj[at])
        if prices.currency != view:
            p = p * x[i] if prices.currency == "USD" else p / x[i]
        out[i] = p
    return out


def first_index(value: FloatArray, flow: FloatArray) -> int | None:
    """The first day anything is in the account (or comes in)."""
    found = np.flatnonzero((np.abs(value) > EMPTY) | (flow != 0))
    return int(found[0]) if len(found) else None


def accounts_of(items: Mapping[int, Account], account_id: int | None) -> list[Account]:
    """One account, or every real one (a Model portfolio is never in the real total)."""
    if account_id is not None:
        return [items[account_id]] if account_id in items else []
    return [a for a in items.values() if not a.model]


@dataclass(frozen=True, slots=True)
class Period:
    """A period's returns (fractions) and profit in the view's currency; the profit's split into
    the prices and the dollar's move only in shekels."""

    name: str
    start: date
    end: date
    twr: float
    twr_yearly: float | None
    mwr: float | None
    benchmark: float | None
    benchmark_yearly: float | None
    profit: float
    prices: float | None
    dollar: float | None


def period(
    name: str,
    days: Sequence[date],
    parts: Values,
    x: FloatArray,
    view: View,
    bench: FloatArray | None,
    a: int,
) -> Period:
    """The days from the index ``a`` to the last one."""
    value, flow = in_view(parts, x, view)
    r = daily_returns(value, flow)
    end = len(days) - 1
    last = days[end]
    twr = float(np.prod(1.0 + r[a : end + 1])) - 1.0
    span = (last - days[a]).days + 1
    b = None
    if bench is not None:
        # The day before the period, but not before the portfolio's own first (its money buys at
        # that day's close), else the benchmark's first close in it (listed later).
        since = max(a - 1, first_index(value, flow) or 0)
        known = np.flatnonzero(np.isfinite(bench[since : end + 1]))
        base = since + int(known[0]) if len(known) else end
        if np.isfinite(bench[base]) and np.isfinite(bench[end]) and bench[base] > 0:
            b = float(bench[end] / bench[base]) - 1.0
    before = value[a - 1] if a > 0 else 0.0
    profit = float(value[end] - before - flow[a : end + 1].sum())
    prices, dollar = split(parts, x, a, end) if view == "ILS" else (None, None)
    return Period(
        name=name,
        start=days[a],
        end=last,
        twr=twr,
        twr_yearly=yearly(twr, span),
        mwr=mwr(days, value, flow, a, end),
        benchmark=b,
        benchmark_yearly=None if b is None else yearly(b, span),
        profit=profit,
        prices=prices,
        dollar=dollar,
    )


def starts(days: Sequence[date], first: int, today: date | None = None) -> dict[str, int]:
    """Where each named period starts: its own first day, or the portfolio's (``first``) when
    that is later; none that starts after the last day. The year is ``today``'s (None: the last
    day's), whatever is typed ahead of it."""
    last = min(days[-1], today or days[-1])
    wanted = {
        "Since start": days[first],
        "Year to date": date(last.year, 1, 1),
        "1 year": last - timedelta(days=364),
    }
    found = {name: max(first, (d - days[0]).days) for name, d in wanted.items()}
    return {name: a for name, a in found.items() if a < len(days)}


def periods(
    days: Sequence[date],
    parts: Values,
    x: FloatArray,
    view: View,
    bench: FloatArray | None,
    today: date | None = None,
) -> list[Period]:
    """Since the start, the year to date and the last year, up to the last day."""
    first = first_index(*in_view(parts, x, view))
    if first is None:
        return []
    return [
        period(name, days, parts, x, view, bench, a)
        for name, a in starts(days, first, today).items()
    ]
