r"""What the real portfolio costs, by calendar year in shekels (RM8, ADR 0238).

- **Commissions**: every trade's, at its day's rate.
- **Conversions**: a conversion's commission, and what it gave less what it got, both at the Bank of
  Israel's rate of its day (below 0: a better rate than that).
- **Account fees**: the ledger's ``fee`` rows.
- **Funds' fees** are inside their prices, so no row has them. A fund that charges :math:`q` a year
  took, of a value :math:`V_t` seen after it, :math:`V_t\,((1 - q)^{-1/365.25} - 1)` each day: a
  holding's by the yearly fee of today, for every day it was held.
- **Management fees**: the same of an account valued by its balances, by its basket's fee, and the
  basket's share of each deposit (``app.ledger.performance``).

They add up to the year's total, and to its share of the mean daily value of the days the portfolio
held anything. A part of a year is not carried to a whole one. The tax is no part of them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from app.ledger import performance as perf
from app.ledger.book import TRADES, Txn
from app.ledger.performance import Account, FloatArray, Values
from app.planner.xirr import DAYS_PER_YEAR


@dataclass(slots=True)
class Year:
    """A year's costs, from its first day with anything held to its end, or to today."""

    start: date
    end: date
    #: The mean daily value of the days with anything held.
    value: float
    commissions: float = 0.0
    conversions: float = 0.0
    account_fees: float = 0.0
    fund_fees: float = 0.0
    management: float = 0.0

    @property
    def total(self) -> float:
        return (
            self.commissions
            + self.conversions
            + self.account_fees
            + self.fund_fees
            + self.management
        )

    @property
    def share(self) -> float | None:
        """Of the mean value; None when it is not above 0."""
        return self.total / self.value if self.value > perf.EMPTY else None


def daily(yearly: float) -> float:
    """What a fee of ``yearly`` takes a day, as a share of what is left after it."""
    return (1.0 - yearly) ** (-1.0 / DAYS_PER_YEAR) - 1.0


def by_year(
    days: Sequence[date],
    x: FloatArray,
    accounts: Iterable[Account],
    parts: Mapping[int, Values],
    txns: Sequence[Txn],
    funds: Mapping[str, float],
) -> list[Year]:
    """Every calendar year of ``accounts`` (their values ``parts``, by id), oldest first; ``funds``
    the yearly fee of each symbol that is a fund, a fraction."""
    whole = perf.together(parts.values(), len(days))
    value, flow = perf.in_view(whole, x, "ILS")
    first = perf.first_index(value, flow)
    if first is None:
        return []
    inside = np.zeros(len(days))
    for symbol, held in whole.holdings.items():
        if symbol in funds:
            inside += perf.in_view(held, x, "ILS")[0] * daily(funds[symbol])
    # A basket moves only an account of balances.
    baskets = {
        a.id: a.basket
        for a in accounts
        if a.basket is not None and perf.by_balances(a, [t for t in txns if t.account_id == a.id])
    }
    managed = np.zeros(len(days))
    for i, basket in baskets.items():
        managed += perf.in_view(parts[i], x, "ILS")[0] * daily(basket.fee_balance)
    out: list[Year] = []
    at = {d: i for i, d in enumerate(days)}
    for y in range(days[first].year, days[-1].year + 1):
        a = max(first, at.get(date(y, 1, 1), 0))
        end = at.get(date(y, 12, 31), len(days) - 1)
        span = slice(a, end + 1)
        held = value[span][value[span] > perf.EMPTY]
        out.append(
            Year(
                days[a],
                days[end],
                float(held.mean()) if len(held) else 0.0,
                fund_fees=float(inside[span].sum()),
                management=float(managed[span].sum()),
            )
        )
    for t in txns:
        if t.day < days[first]:
            continue
        year = out[t.day.year - days[first].year]
        rate = {"ILS": 1.0, "USD": float(x[at[t.day]])}
        amount = (t.amount or 0.0) * rate[t.currency]
        if t.kind in TRADES:
            year.commissions += t.fee * rate[t.currency]
        elif t.kind == "fx":
            got = (t.to_amount or 0.0) * rate[t.to_currency or t.currency]
            year.conversions += t.fee * rate[t.currency] + amount - got
        elif t.kind == "fee":
            year.account_fees += amount
        elif t.kind == "deposit" and t.account_id in baskets:
            year.management += amount * baskets[t.account_id].fee_deposit
    return out
