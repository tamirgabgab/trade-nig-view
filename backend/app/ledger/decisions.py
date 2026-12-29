r"""Did the decisions add value (RM7, ADR 0234): where a period's profit came from, the same money
in an index, the portfolio left untouched, and how much of a gap can be told from luck. It stands
on the values, the flows and the profit of ``app.ledger.performance``; nothing here advises or
writes a trade.

**Contributions.** A holding made its change of value less the money put into it (its buys with
their commission, less its sales' net and its dividends after tax), each day at its rate. With the
funds', the cash's (the dollar's move on it, and what a conversion cost against the Bank of
Israel's rate) and the accounts' fees and taxes, they add up to ``performance.Period.profit``.

**A day's causes** (:func:`causes`, WV6). The same lines with the dollar's move taken out of each
and put in one of its own, so nothing is counted twice and they still add up to the profit.

**The way to the value** (:func:`way`, WV5). The same profit by its causes, after the value before
the period and the money put in: the prices, the dollar, the dividends before their tax, the
interest before its tax, the fees (every commission, what the conversions lost against the Bank of
Israel's rate and the accounts' fees, as ``costs`` has them) and the tax paid (withheld from
dividends and interest, and the ledger's ``tax`` rows). A fund's own are inside its price. The
prices are what is left, so the steps add up to the value; the tests hold them against the
contributions' own.

**The same money in an index.** With :math:`f_t` the period's external flows, :math:`V_{s-1}` the
value before it and :math:`I_t` the index with its dividends back in it,

.. math::
    M_t = V_{s-1} \frac{I_t}{I_{s-1}} + \sum_{k \le t} f_k \frac{I_t}{I_k}, \qquad
    \text{ahead} = V_e - M_e

each flow at its day's close, with no commission. For each shekel there, KS-PME: the withdrawals
carried to the end and :math:`V_e`, over the value before and the deposits carried. A year, direct
alpha: ``xirr`` of the same carried flows. Withdrawals can take more than the index had:
:math:`M` is then below 0, and the day it first was is given.

**An index's dividends** (:func:`dividend_yields`) are read off its two closes,
:math:`d_t = \text{adj}_t/\text{adj}_{t-1} - c_t/c_{t-1}`, and go back in after the tax
:math:`\tau`: :math:`c_t/c_{t-1} + (1 - \tau) d_t` (:func:`after_dividend_tax`).

**Left untouched.** The accounts of securities as they were the day before the period, played by
``performance.securities`` as a ledger of their own (:func:`untouched_ledger`): the lots and the
cash, the ledger's later splits, the ledger's dividends in proportion to the units kept of the ones
that earned them (held at the close before the ex day), and the bars' dividends after tax only
while the ledger no longer held the security. Its growth is the index of the formula above: money
put in later buys the same mix. The account fees, the interest on cash and a dividend earned before
the period are the same shekels on both sides: they are in cash, beside the growth
(:attr:`Pool.cash`), and money put in for a fee the cash did not cover pays it there too, and buys
nothing (:func:`_paid`). A ``tax`` row is left out, as the tax of a sale it never made.

**Evidence** (:func:`evidence`), on the differences :math:`d_m` of :math:`n` full calendar months'
time-weighted returns:

.. math::
    a = 12\,\bar d, \quad \tau = \sqrt{12}\,s_d, \quad
    a \pm t_{0.975,\,n-1}\,\frac{\tau}{\sqrt{n/12}}, \quad \text{years} = (2\tau/a)^2

Months, not days: Tel Aviv closes before New York opens. The gap of the returns leaves the timing
of the deposits out, so it can differ in sign from the shekels ahead.

**After tax** (:func:`index_sold`, :func:`owed`): both sides sold today with no commission, less
the estimated tax of every year up to it, never below 0. The index's flows are buys and sells of it
and its dividends after tax are bought back in, as rows ``book.run`` plays and ``app.ledger.tax``
taxes by the user's own rules, carried loss and yearly income. Their units at the last close are
worth :math:`M_e`.
"""

from __future__ import annotations

import calendar
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from statistics import NormalDist
from typing import Literal

import numpy as np

from app.data.issuers import Issuer
from app.ledger import book, tax
from app.ledger import performance as perf
from app.ledger.book import TRADES, Currency, Txn
from app.ledger.performance import (
    EMPTY,
    Account,
    FloatArray,
    PriceOf,
    Prices,
    Values,
    View,
)
from app.planner.xirr import DAYS_PER_YEAR, xirr

#: A dividend below this share of the close is the closes' rounding.
MIN_YIELD = 1e-5
#: Full months from which a yearly gap is given.
MIN_MONTHS = 12
MONTHS = 12
#: A dividend is paid at most this many days after its ex day.
PAID_WITHIN = 60
#: Below 0 by more than this: withdrawals took more than there was.
CENT = 0.01
#: A day's cause below this is the rounding of large values.
ROUNDING = 1e-6


# Contributions


@dataclass(frozen=True, slots=True)
class Contribution:
    """What a holding (``name`` its symbol), a fund (its ``account_id``), the cash or the accounts'
    costs made in the period, in the view's currency; ``price`` and ``dollar`` only in shekels."""

    kind: Literal["holding", "fund", "cash", "costs"]
    name: str
    account_id: int | None
    value: float
    total: float
    price: float | None
    dollar: float | None
    dividends: float
    fees: float


def cash_of(v: Values) -> Values:
    """An account's (or several's) cash: its values and flows less its holdings'."""
    held = perf.together(v.holdings.values(), len(v.ils))
    return Values(
        v.ils - held.ils, v.usd - held.usd, v.flow_ils - held.flow_ils, v.flow_usd - held.flow_usd
    )


def _rate(currency: Currency, view: View, x: float) -> float:
    """What one of ``currency`` is worth in the view's, at ``x`` shekels per dollar."""
    return 1.0 if currency == view else x if view == "ILS" else 1.0 / x


def contributions(
    parts: Mapping[int, Values],
    funds: frozenset[int],
    txns: Iterable[Txn],
    days: Sequence[date],
    x: FloatArray,
    view: View,
    a: int,
) -> list[Contribution]:
    """What made the profit of the days from the index ``a`` (module docstring), the largest first,
    then the cash and the costs; ``parts`` by account id, ``funds`` the accounts of balances."""
    end = len(days) - 1
    securities = perf.together((v for i, v in parts.items() if i not in funds), len(days))
    dividends: dict[str, float] = {}
    fees: dict[str, float] = {}
    costs = 0.0
    for t in txns:
        i = (t.day - days[0]).days
        if t.account_id in funds or not a <= i <= end:
            continue
        at = _rate(t.currency, view, float(x[i]))
        symbol = t.symbol or ""
        if t.kind == "dividend":
            net = ((t.amount or 0.0) - t.tax) * at
            dividends[symbol] = dividends.get(symbol, 0.0) + net
        elif t.kind in TRADES:
            fees[symbol] = fees.get(symbol, 0.0) - t.fee * at
        elif t.kind in ("fee", "tax"):
            costs -= (t.amount or 0.0) * at

    def made(
        kind: Literal["holding", "fund", "cash"],
        v: Values,
        name: str = "",
        account_id: int | None = None,
    ) -> Contribution | None:
        value, flow = perf.in_view(v, x, view)
        seen = slice(max(a - 1, 0), end + 1)
        if not (np.abs(value[seen]) > EMPTY).any() and not flow[a : end + 1].any():
            return None
        total = float(value[end] - (value[a - 1] if a > 0 else 0.0) - flow[a : end + 1].sum())
        # A holding's flows leave its dividends and commissions in `total`; the cash's, the costs.
        got, paid = dividends.get(name, 0.0), fees.get(name, 0.0)
        if kind == "cash":
            total -= costs
        price = dollar = None
        if view == "ILS":
            _, dollar = perf.split(v, x, a, end)
            price = total - dollar - got - paid
        return Contribution(
            kind, name, account_id, float(value[end]), total, price, dollar, got, paid
        )

    lines = [
        *(made("holding", v, s) for s, v in securities.holdings.items()),
        *(made("fund", parts[i], account_id=i) for i in sorted(funds & parts.keys())),
    ]
    out = sorted((c for c in lines if c is not None), key=lambda c: -c.total)
    cash = made("cash", cash_of(securities))
    if cash is not None:
        out.append(cash)
    if costs != 0:
        zero = 0.0 if view == "ILS" else None
        out.append(Contribution("costs", "", None, 0.0, costs, zero, zero, 0.0, costs))
    return out


@dataclass(frozen=True, slots=True)
class Cause:
    """One line of what made a profit, in the view's currency (module docstring): a contribution
    without the dollar's move on it, or that move on all of them."""

    kind: Literal["holding", "fund", "cash", "costs", "dollar"]
    name: str
    account_id: int | None
    amount: float


def causes(lines: Iterable[Contribution]) -> list[Cause]:
    """``lines`` with the dollar apart, the largest first; what made nothing is left out."""
    out: list[Cause] = []
    dollar = 0.0
    for c in lines:
        moved = c.dollar or 0.0
        dollar += moved
        out.append(Cause(c.kind, c.name, c.account_id, c.total - moved))
    out.append(Cause("dollar", "", None, dollar))
    return sorted((c for c in out if abs(c.amount) > ROUNDING), key=lambda c: -abs(c.amount))


@dataclass(frozen=True, slots=True)
class Way:
    """The way to the value (module docstring), in the view's currency: every step but the first
    and the last is a change."""

    #: The value before the period.
    start: float
    put_in: float
    #: In dollars, with the exchange rate's move.
    prices: float
    #: Only in shekels.
    dollar: float | None
    dividends: float
    interest: float
    fees: float
    tax: float
    value: float


def way(
    whole: Values,
    funds: frozenset[int],
    txns: Iterable[Txn],
    days: Sequence[date],
    x: FloatArray,
    view: View,
    a: int,
) -> Way:
    """From the value before the index ``a`` to the last day's; ``funds`` the accounts of
    balances."""
    end = len(days) - 1
    dividends = interest = fees = tax = 0.0
    for t in txns:
        i = (t.day - days[0]).days
        if t.account_id in funds or not a <= i <= end:
            continue
        rate = float(x[i])
        at = _rate(t.currency, view, rate)
        amount = (t.amount or 0.0) * at
        fees -= t.fee * at
        tax -= t.tax * at
        if t.kind == "dividend":
            dividends += amount
        elif t.kind == "interest":
            interest += amount
        elif t.kind == "fee":
            fees -= amount
        elif t.kind == "tax":
            tax -= amount
        elif t.kind == "fx":
            fees += (t.to_amount or 0.0) * _rate(t.to_currency or t.currency, view, rate) - amount
    value, flow = perf.in_view(whole, x, view)
    start = float(value[a - 1]) if a > 0 else 0.0
    put_in = float(flow[a : end + 1].sum())
    now = float(value[end])
    dollar = perf.split(whole, x, a, end)[1] if view == "ILS" else None
    prices = now - start - put_in - (dollar or 0.0) - dividends - interest - fees - tax
    return Way(start, put_in, prices, dollar, dividends, interest, fees, tax, now)


# The same money elsewhere


def dividend_yields(p: Prices) -> FloatArray:
    """Each bar's dividend as a share of the close before it (module docstring), the rounding of
    the closes left out."""
    out = np.zeros(len(p.close))
    out[1:] = p.adj[1:] / p.adj[:-1] - p.close[1:] / p.close[:-1]
    out[out < MIN_YIELD] = 0.0
    return out


def after_dividend_tax(p: Prices, tax: float) -> Prices:
    """``p`` with its dividends back in it after ``tax`` (a fraction), as its adjusted close."""
    step = np.ones(len(p.close))
    step[1:] = p.close[1:] / p.close[:-1]
    return replace(p, adj=p.close[:1] * np.cumprod(step + (1.0 - tax) * dividend_yields(p)))


@dataclass(frozen=True, slots=True)
class Pool:
    """Money that grows by one index: its value before the period, its flows and the index, by day
    (NaN before the index has a price)."""

    before: float
    flow: FloatArray
    growth: FloatArray
    #: What it also had in cash by each day (below 0: paid), beside what grows.
    cash: FloatArray | None = None
    #: The part of ``flow`` that went into that cash and bought nothing.
    paid: FloatArray | None = None


@dataclass(frozen=True, slots=True)
class Same:
    """The same money elsewhere (module docstring), in the view's currency."""

    mine: float
    theirs: float
    #: Held for each one of it there; None: nothing was put in.
    per_one: float | None
    #: Direct alpha; None: a period of a year or less, or no root.
    yearly: float | None
    #: The first day more had been taken out (withdrawals, account fees) than there was.
    ran_out: date | None
    #: Its value each day from the period's first to the last.
    path: FloatArray
    #: Its daily time-weighted returns on the same days, a day's flow as the
    #: portfolio's (NaN: nothing in it, or less than nothing after it): the same money in the
    #: same thing has no gap.
    returns: FloatArray

    @property
    def ahead(self) -> float:
        return self.mine - self.theirs


def same_money(
    days: Sequence[date], mine: float, pools: Sequence[Pool], a: int, end: int
) -> Same | None:
    """``pools`` from the index ``a`` to ``end`` against ``mine``, the value held then; None when
    one needs a price its index does not have yet."""
    n = end - a + 1
    path, flows = np.zeros(n), np.zeros(n)
    start = kept_cash = 0.0
    carried = np.zeros(n)
    for p in pools:
        flow, growth = p.flow[a : end + 1], p.growth[a : end + 1]
        buys = flow if p.paid is None else flow - p.paid[a : end + 1]
        needed = buys != 0
        if not (growth[needed] > 0).all():
            return None
        units = np.zeros(n)
        units[needed] = buys[needed] / growth[needed]
        units = np.cumsum(units)
        if abs(p.before) > EMPTY:
            first = p.growth[a - 1]
            if not np.isfinite(first):
                return None
            units += p.before / first
            start += p.before / first * growth[-1]
        path += np.where(units == 0, 0.0, units * np.where(np.isfinite(growth), growth, 0.0))
        if p.cash is not None:
            path += p.cash[a : end + 1]
            kept_cash += float(p.cash[end])
        flows += flow
        carried[needed] += buys[needed] / growth[needed] * growth[-1]
    put_in = start + kept_cash + carried[carried > 0].sum()
    kept = mine - carried[carried < 0].sum()
    span = (days[end] - days[a]).days + 1
    yearly = None
    if span > DAYS_PER_YEAR:
        when = [days[max(a - 1, 0)].toordinal(), *(d.toordinal() for d in days[a : end + 1])]
        yearly = xirr([*when, when[-1]], [-start, *(-carried), mine - kept_cash])
    # As ``perf.daily_returns``: a day's money in at its start, its money out at its end.
    held = np.concatenate([[sum(p.before for p in pools)], path[:-1]]) + np.maximum(flows, 0.0)
    made = path - np.minimum(flows, 0.0)
    returns = np.full(n, np.nan)
    live = (held > EMPTY) & (made >= 0)
    returns[live] = made[live] / held[live] - 1.0
    below = np.flatnonzero(path < -CENT)
    return Same(
        mine=mine,
        theirs=float(path[-1]),
        per_one=float(kept / put_in) if put_in > EMPTY else None,
        yearly=yearly,
        ran_out=days[a + int(below[0])] if len(below) else None,
        path=path,
        returns=returns,
    )


# Left untouched


def _units(txns: Sequence[Txn], days: Sequence[date]) -> dict[str, FloatArray]:
    """The units of each symbol an account held at the end of each day."""
    out: dict[str, FloatArray] = {}
    moved = {(t.day, t.symbol) for t in txns}
    for day, state in book.replay(txns, lambda _: None):
        for (_, symbol), h in state.holdings.items():
            if (day, symbol) not in moved:
                continue
            row = out.setdefault(symbol, np.zeros(len(days)))
            row[(day - days[0]).days :] = h.units
    return out


def _earned(p: Prices | None, units: FloatArray, i: int, days: Sequence[date]) -> int:
    """The day (its index) whose ``units`` earned the dividend paid on the day ``i``: the one before
    the bars' last ex day near it, else the last before it that held any."""
    if p is not None:
        closes = p.days[dividend_yields(p) > 0] - days[0].toordinal() - 1
        near = closes[(closes >= max(i - PAID_WITHIN, 0)) & (closes < i)]
        near = near[units[near] > 0]
        if len(near):
            return int(near[-1])
    held = np.flatnonzero(units[:i] > 0)
    return int(held[-1]) if len(held) else 0


def _missed_dividends(
    symbol: str,
    p: Prices,
    real: FloatArray,
    kept: FloatArray,
    factor: Callable[[date], float],
    days: Sequence[date],
    span: tuple[int, int],
    tax: float,
) -> list[Txn]:
    """The bars' dividends of the ``kept`` units over ``span`` while the ledger held none
    (``real``: 0): paid to who held at the close before."""
    a, end = span
    out: list[Txn] = []
    yields = dividend_yields(p)
    for k in np.flatnonzero(yields).tolist():
        i = int(p.days[k]) - days[0].toordinal()
        if not a <= i <= end or real[i - 1] > 0:
            continue
        # The closes count splits after the day; the units, the ones up to the day before.
        gross = yields[k] * p.close[k - 1] * kept[i - 1] * factor(days[i - 1])
        out.append(
            Txn(0, 0, days[i], "dividend", p.currency, symbol, amount=gross, tax=gross * tax)
        )
    return out


def untouched_ledger(
    account: Account,
    mine: Sequence[Txn],
    v: Values,
    days: Sequence[date],
    price_of: PriceOf,
    a: int,
    end: int,
    tax: float,
) -> tuple[list[Txn], list[Txn]]:
    """``account`` as it was at the end of the day before the index ``a``, and nothing done since
    (module docstring): its ledger from that day, and the rows that are the same whatever was done.
    ``v`` its values, ``tax`` a dividend's."""
    start = days[a - 1]
    then = book.run([t for t in mine if t.day <= start], lambda _: None)
    cash = cash_of(v)
    rows: list[Txn] = [
        Txn(0, account.id, start, "opening_lot", h.currency, s, units=h.units, amount=h.cost)
        for (_, s), h in then.holdings.items()
    ]
    amounts: tuple[tuple[Currency, FloatArray], ...] = (("ILS", cash.ils), ("USD", cash.usd))
    rows += [
        Txn(0, account.id, start, "deposit", c, amount=float(m[a - 1]))
        for c, m in amounts
        if m[a - 1] > EMPTY
    ]
    real = _units(mine, days)
    later = [t for t in mine if t.day > start]
    # The splits after the period too: the closes before them are in their terms.
    held = {s for _, s in then.holdings}
    splits = [t for t in later if t.kind == "split" and t.symbol in held]
    rows += splits
    alike = [t for t in later if t.kind in ("fee", "interest")]
    kept: dict[str, FloatArray] = {}
    for (_, s), h in then.holdings.items():
        kept[s] = np.full(len(days), h.units)
        for t in (t for t in splits if t.symbol == s):
            kept[s][(t.day - days[0]).days :] *= t.ratio or 1.0
    for t in later:
        if t.kind != "dividend":
            continue
        symbol = t.symbol or ""
        units = real.get(symbol, np.zeros(len(days)))
        i = _earned(price_of(symbol), units, (t.day - days[0]).days, days)
        if i < a:  # earned before the period
            alike.append(t)
        elif symbol in kept:
            share = kept[symbol][i] / units[i]
            rows.append(replace(t, amount=(t.amount or 0.0) * share, tax=t.tax * share))
    for s, units in kept.items():
        p = price_of(s)
        if p is None:
            continue

        def factor(d: date, own: str = s, prices: Prices = p) -> float:
            return perf.split_factor([t for t in splits if t.symbol == own], prices, d)

        missed = _missed_dividends(s, p, real[s], units, factor, days, (a, end), tax)
        rows += [replace(t, account_id=account.id) for t in missed]
    return rows, alike


def _paid(moved: FloatArray, cash: FloatArray, flow: FloatArray) -> FloatArray:
    """The part of each day's money put in (``flow``) that only covers what the rows that are the
    same on both sides took (``moved``, below 0) and the ``cash`` of the day before did not have."""
    lacked = -moved - np.concatenate([[0.0], cash[:-1]])
    return np.clip(lacked, 0.0, np.maximum(flow, 0.0))


def untouched(
    accounts: Iterable[Account],
    txns: Sequence[Txn],
    parts: Mapping[int, Values],
    days: Sequence[date],
    price_of: PriceOf,
    x: FloatArray,
    view: View,
    a: int,
    end: int,
    taxes: Mapping[int, float],
) -> Pool | None:
    """The money of ``accounts`` (of securities) in what they held the day before the index ``a``,
    had nothing been done since; None when they held nothing."""
    if a < 1:
        return None
    window, rate = days[a - 1 : end + 1], x[a - 1 : end + 1]
    played: list[Values] = []
    cash = Values.zeros(len(days))
    accounts = list(accounts)
    for account in accounts:
        mine = [t for t in txns if t.account_id == account.id]
        v = parts[account.id]
        rows, alike = untouched_ledger(account, mine, v, days, price_of, a, end, taxes[account.id])
        played.append(perf.securities(account, rows, window, price_of, rate))
        moved, had = Values.zeros(len(days)), cash_of(v)
        for t in alike:
            for currency, amount in book.cash_moves(t):
                moved.add(currency, (t.day - days[0]).days, amount)
        ils = _paid(moved.ils, had.ils, v.flow_ils)
        usd = _paid(moved.usd, had.usd, v.flow_usd)
        cash.ils += np.cumsum(moved.ils + ils)
        cash.usd += np.cumsum(moved.usd + usd)
        cash.flow_ils += ils
        cash.flow_usd += usd
    value, flow = perf.in_view(perf.together(played, len(window)), rate, view)
    if value[0] <= EMPTY:
        return None
    returns = perf.daily_returns(value, flow)
    returns[0] = 0.0  # the day it is taken at its value
    growth = np.full(len(days), np.nan)
    growth[a - 1 : end + 1] = np.cumprod(1.0 + returns)
    real = perf.together((parts[account.id] for account in accounts), len(days))
    value, flow = perf.in_view(real, x, view)
    return Pool(float(value[a - 1]), flow, growth, *perf.in_view(cash, x, view))


# Evidence


@dataclass(frozen=True, slots=True)
class Evidence:
    """A yearly gap of time-weighted returns over ``months`` full months, its 95% interval and the
    years at which it would be twice its error; None under :data:`MIN_MONTHS`."""

    months: int
    gap: float | None = None
    low: float | None = None
    high: float | None = None
    tracking: float | None = None
    #: None: no gap at all.
    years: float | None = None

    @property
    def told(self) -> bool:
        """Whether the interval leaves 0 out."""
        return self.low is not None and self.high is not None and (self.low > 0 or self.high < 0)


def t_quantile(p: float, df: int) -> float:
    """Student's t quantile: exact at 1 and 2 degrees of freedom, else by its expansion around the
    normal's (Abramowitz and Stegun 26.7.5): at 0.975 within 0.01 from 3 on, and within 0.0002 from
    11 on."""
    if df == 1:
        return math.tan(math.pi * (p - 0.5))
    if df == 2:  # noqa: PLR2004
        return (2 * p - 1) / math.sqrt(2 * p * (1 - p))
    z = NormalDist().inv_cdf(p)
    terms = (
        (z**3 + z) / 4,
        (5 * z**5 + 16 * z**3 + 3 * z) / 96,
        (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / 384,
        (79 * z**9 + 776 * z**7 + 1482 * z**5 - 1920 * z**3 - 945 * z) / 92160,
    )
    return z + sum(g / df ** (k + 1) for k, g in enumerate(terms))


def invested_returns(value: FloatArray, flow: FloatArray) -> FloatArray:
    """Each day's time-weighted return, NaN when nothing was invested."""
    before = np.concatenate([[0.0], value[:-1]]) + np.maximum(flow, 0.0)
    return np.where(before > EMPTY, perf.daily_returns(value, flow), np.nan)


def monthly(
    days: Sequence[date], a: int, mine: FloatArray, theirs: FloatArray
) -> list[tuple[float, float]]:
    """The two returns of each full calendar month from the index ``a``; ``mine`` and ``theirs``
    are daily from it. A month with a day nothing was in either (NaN) is left out."""
    out: list[tuple[float, float]] = []
    k, n = 0, len(mine)
    while k < n:
        d = days[a + k]
        size = calendar.monthrange(d.year, d.month)[1] - d.day + 1
        block = slice(k, k + size)
        if d.day == 1 and k + size <= n:
            both = [float(np.prod(1.0 + r[block])) - 1.0 for r in (mine, theirs)]
            if all(map(math.isfinite, both)):
                out.append((both[0], both[1]))
        k += size
    return out


def evidence(months: Sequence[tuple[float, float]]) -> Evidence:
    n = len(months)
    if n < MIN_MONTHS:
        return Evidence(n)
    gaps = np.array([m - t for m, t in months])
    gap = float(gaps.mean()) * MONTHS
    tracking = float(gaps.std(ddof=1)) * math.sqrt(MONTHS)
    half = t_quantile(0.975, n - 1) * tracking / math.sqrt(n / MONTHS)
    return Evidence(
        months=n,
        gap=gap,
        low=gap - half,
        high=gap + half,
        tracking=tracking,
        years=(2 * tracking / gap) ** 2 if abs(gap) > EMPTY else None,
    )


# After tax


def purchases(
    flow: FloatArray, p: Prices, days: Sequence[date], x: FloatArray, symbol: str, tax: float
) -> list[Txn] | None:
    """The shekels ``flow`` of each day as buys and sells of ``symbol`` at the day's close, and its
    dividends after ``tax`` bought back in; None when a sale is of more than there is."""
    out: list[Txn] = []
    yields = dividend_yields(p)
    units = 0.0
    seen = -1
    for i, d in enumerate(days):
        k = p.at(d.toordinal())
        if k < 0:
            if flow[i] != 0:
                return None
            continue
        close = float(p.close[k])
        rows: list[tuple[book.Kind, float]] = []
        if k != seen and seen >= 0 and units > 0:
            paid = float(yields[seen + 1 : k + 1] @ p.close[seen:k]) * units
            if paid > 0:
                out.append(
                    Txn(len(out), 0, d, "dividend", p.currency, symbol, amount=paid, tax=paid * tax)
                )
                rows.append(("buy", paid * (1.0 - tax)))
        seen = k
        if flow[i] != 0:
            amount = float(flow[i]) / (x[i] if p.currency == "USD" else 1.0)
            rows.append(("buy" if amount > 0 else "sell", abs(amount)))
        for kind, amount in rows:
            n = amount / close
            if kind == "sell" and n > units * (1.0 + book.UNITS_RTOL):
                return None
            units += n if kind == "buy" else -min(n, units)
            out.append(Txn(len(out), 0, d, kind, p.currency, symbol, units=n, amount=amount))
    return out


def owed(base: tax.Taxed, day: date, sold: Sequence[tax.Sold]) -> float:
    """The estimated tax of every year up to ``day``'s, with ``sold`` sold as well."""
    return max(sum(y.due for y in base.years(day.year, sold)), 0.0)


def index_sold(
    rows: Sequence[Txn], price: float, issuer: Issuer, base: tax.Taxed, ix: tax.Indexes, day: date
) -> tuple[float, float]:
    """The shekels of :func:`purchases`' ``rows`` sold on ``day`` at ``price``, and the tax of
    every year up to it with ``base``'s rates, rules, carried loss and yearly income."""
    if not rows:
        return 0.0, 0.0
    state = book.run(rows, ix.rate)
    x = {"ILS": 1.0, "USD": ix.rate(day) or 0.0}[rows[0].currency]
    pieces = [(p, tax.taxable_ils(p, ix)) for p in state.sold]
    gross = 0.0
    for held in state.holdings.values():  # none: the withdrawals took all of it
        gross = held.units * price
        pieces += tax.sold_pieces(held, held.units, gross, 0.0, day, ix)
    dividends: list[tax.Dividend] = []
    for t in rows:
        rate = 1.0 if t.currency == "ILS" else ix.rate(t.day)
        if t.kind != "dividend" or rate is None:
            continue
        paid = t.amount or 0.0
        kept, abroad = tax.dividend_rates(t.currency, paid, t.tax, base.dividend_rate, issuer)
        dividends.append(
            tax.Dividend(t.day, paid * rate, t.tax * rate, kept, issuer, foreign_rate=abroad)
        )
    taxed = replace(
        base,
        pieces=[(p.day, v, issuer.abroad) for p, v in pieces],
        dividends=dividends,
        interest=(),
        paid=(),
    )
    return gross * x, owed(taxed, day, ())
