r"""The real portfolio's capital-gains tax (XY14 and XY15, ADR 0193): each sold piece's taxable
shekels, and the tax years. One path for both rounds: a sale the rebalancing plan proposes goes
through the same :func:`app.ledger.book.sell` and :func:`taxable` as a sale the ledger recorded.

**A piece** (the units of one lot a sell took, ``book.Piece``), in shekels. A shekel security:
proceeds :math:`P` and cost :math:`C` as recorded, the cost indexed by the CPI
:math:`\hat C = C \cdot I_{\text{sale}} / I_{\text{buy}}`. A dollar security: :math:`P` at the
sale day's Bank of Israel rate :math:`X_s`, :math:`C` the lot's shekel cost (its buy day's rate),
and the exchange rate as the index, :math:`\hat C = C_\$ X_s` (circular 10/2025's annex). With the
user's base ``nominal`` (Settings > Portfolio), :math:`\hat C = C`. The taxable amount is
``capital_gains.taxable`` (a real gain, a nominal loss, the Moses ruling). A piece whose shekel
cost or sale rate is unknown is left out and counted, never taxed as 0.

**A tax year** closes as ``capital_gains.settle`` does: the year's pieces net; a carried loss
against a positive net; a negative net against the year's dividends taxed at no more than 25%,
returning their Israeli tax; the rest carried forward only. A dividend's Israeli rate is by its
currency (the user's answer 12): in shekels the tax withheld is Israel's (``tax / gross``); in
dollars it was withheld abroad, and Israel's part is what is missing up to the dividend rate,
:math:`\max(0, d - \text{tax}/\text{gross})`. The year's estimated tax is the gains rate times
the taxable amount. A manual carried loss (from before the ledger, answer 11) enters its year.

Not modelled (said on screen): the surtax, the foreign-losses-first rule, a substantial
shareholder's rate, the annual return a carried loss needs, and a bank's own set-off.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np

from app.ledger.book import Piece
from app.planner.capital_gains import settle, taxable
from app.planner.deposits import day_number
from app.planner.inflation import CpiPath

TaxBase = Literal["law", "nominal"]
Rate = Callable[[date], float | None]

#: What the estimate leaves out, as the screen lists it.
NOT_MODELLED = (
    "The surtax (3% above the yearly threshold, 2% more on capital income)",
    "Foreign losses set against foreign gains first",
    "A substantial shareholder's 30%",
    "The annual return a carried loss needs",
    "Your bank's own set-off during the year",
)


@dataclass(frozen=True, slots=True)
class Indexes:
    """What a piece is indexed by: the Bank of Israel's dollar rate of a day, the CPI (None
    without the macro data: a shekel piece is then nominal and the caller warns), the base."""

    rate: Rate
    cpi: CpiPath | None
    base: TaxBase = "law"


def taxable_ils(p: Piece, ix: Indexes) -> float | None:
    """``p``'s taxable shekels (positive a gain, negative a loss); None when its shekel cost or
    its sale day's rate is unknown (module docstring)."""
    if p.currency == "USD":
        x = ix.rate(p.day)
        if x is None or p.cost_ils is None:
            return None
        proceeds, cost, indexed = p.proceeds * x, p.cost_ils, p.cost * x
    else:
        proceeds, cost = p.proceeds, p.cost
        if ix.cpi is None:
            indexed = cost
        else:
            levels = ix.cpi.at(np.array([day_number(p.day), day_number(p.buy_day)]))
            indexed = cost * float(levels[0] / levels[1])
    if ix.base == "nominal":
        indexed = cost
    return float(taxable(np.array([proceeds]), np.array([cost]), np.array([indexed]))[0])


@dataclass(frozen=True, slots=True)
class Dividend:
    """A dividend received, in shekels at its day's rate, with Israel's rate on it."""

    day: date
    gross: float
    withheld: float
    israeli_rate: float


def israeli_rate(currency: str, gross: float, tax: float, dividend_rate: float) -> float:
    """A dividend's Israeli rate by its currency (module docstring)."""
    withheld = tax / gross if gross > 0 else 0.0
    return withheld if currency == "ILS" else max(0.0, dividend_rate - withheld)


@dataclass(frozen=True, slots=True)
class TaxYear:
    """One tax year, all in shekels (estimated)."""

    year: int
    gains: float
    losses: float
    net: float
    carried_in: float
    dividends: float
    withheld: float
    against_dividends: float
    refund: float
    taxable: float
    tax: float
    carried_out: float
    #: The tax transactions the ledger records in the year (paid to or refunded by the bank).
    tax_paid: float
    #: Pieces left out (no shekel cost or no rate).
    unknown: int


def years(
    pieces: Iterable[tuple[date, float | None]],
    dividends: Sequence[Dividend],
    paid: Iterable[tuple[date, float]],
    carried: tuple[float, int] | None,
    gains_rate: float,
    dividend_rate: float,
    last_year: int,
) -> list[TaxYear]:
    """Every tax year from the first with an event (or the carried loss's) to ``last_year``:
    ``pieces`` as (sale day, taxable shekels or None), ``paid`` the ledger's tax rows (day,
    shekels), ``carried`` a loss from before the ledger and the year it enters."""
    taxed: dict[int, list[float]] = {}
    unknown: dict[int, int] = {}
    for day, value in pieces:
        if value is None:
            unknown[day.year] = unknown.get(day.year, 0) + 1
        else:
            taxed.setdefault(day.year, []).append(value)
    paid_by: dict[int, float] = {}
    for day, amount in paid:
        paid_by[day.year] = paid_by.get(day.year, 0.0) + amount
    seen = {*taxed, *unknown, *paid_by, *(d.day.year for d in dividends)}
    if carried is not None and carried[0] > 0:
        seen.add(carried[1])
    if not seen:
        return []
    out: list[TaxYear] = []
    loss = 0.0
    for year in range(min(seen), max(*seen, last_year) + 1):
        if carried is not None and carried[1] == year:
            loss += max(carried[0], 0.0)
        values = taxed.get(year, [])
        net = sum(values)
        mine = [d for d in dividends if d.day.year == year]
        closed = settle(net, loss, [(d.gross, d.israeli_rate) for d in mine], dividend_rate)
        out.append(
            TaxYear(
                year=year,
                gains=sum(v for v in values if v > 0),
                losses=sum(v for v in values if v < 0),
                net=net,
                carried_in=loss,
                dividends=sum(d.gross for d in mine),
                withheld=sum(d.withheld for d in mine),
                against_dividends=closed.against_dividends,
                refund=closed.refund,
                taxable=closed.taxable,
                tax=closed.taxable * gains_rate,
                carried_out=closed.carried,
                tax_paid=paid_by.get(year, 0.0),
                unknown=unknown.get(year, 0),
            )
        )
        loss = closed.carried
    return out
