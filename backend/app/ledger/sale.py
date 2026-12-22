r"""A sale of a real holding tried out (RM1, ADR 0218): its lots, its fee, its tax and what stays.
It is computed and returned; nothing is written and nothing is sent.

**Proceeds.** :math:`n` units at a price :math:`p` give :math:`np` less the account's fee
(``allocation.Terms``), in shekels at today's Bank of Israel rate.

**Tax.** The lots' pieces, first in, first out, each with its taxable shekels, are added to their
tax year (``tax.Taxed.added``); an exempt account pays none.

**Net** is the proceeds less the fee and the tax, :math:`N(n) = np - f(n) - \max(\text{tax}(n), 0)`.
A loss that saves tax is shown apart: it comes back with the year's return or against another sale,
not with this one's money.

**Units for a net amount.** :math:`N` does not fall as :math:`n` grows (a unit's tax and percent fee
are less than its price), so the fewest units with :math:`N(n) \ge` the amount are found by
bisection: whole units, or ten-thousandths of a coin and of a holding that is not whole itself.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.ledger import tax
from app.ledger.allocation import Terms
from app.ledger.book import Currency, Holding, Piece

#: The step of a coin, and of a holding that is not whole (a broker that sells fractions).
FRACTION = 1e-4


@dataclass(frozen=True, slots=True)
class Sale:
    """``units`` sold at ``price``; amounts in the holding's currency but the ``_ils`` ones."""

    units: float
    price: float
    gross: float
    fee: float
    gross_ils: float
    fee_ils: float
    #: Each lot's piece with its taxable shekels (None: no shekel cost, left out of the tax).
    pieces: list[tuple[Piece, float | None]]

    @property
    def unknown(self) -> int:
        return sum(1 for _, taxable in self.pieces if taxable is None)

    def sold(self, day: date, abroad: bool) -> list[tax.Sold]:
        """The pieces as ``tax.Taxed.added`` takes them, sold on ``day``."""
        return [(day, taxable, abroad) for _, taxable in self.pieces]

    def net(self, owed: float) -> float:
        """What stays in shekels once the tax ``owed`` is paid (a saving is not in it)."""
        return self.gross_ils - self.fee_ils - max(owed, 0.0)


@dataclass(frozen=True, slots=True)
class Seller:
    """What a holding is sold with: its lots, the account's terms, today, the dollar's rate."""

    held: Holding
    terms: Terms
    indexes: tax.Indexes
    day: date
    rate: float
    #: Sold in whole units (False: a coin).
    whole: bool = True

    @property
    def currency(self) -> Currency:
        return self.held.currency

    @property
    def step(self) -> float:
        n = self.held.units
        return 1.0 if self.whole and math.isclose(n, round(n), rel_tol=1e-9) else FRACTION

    def sell(self, units: float, price: float) -> Sale:
        gross = units * price
        fee = self.terms.fee(gross, self.currency, self.rate)
        x = self.rate if self.currency == "USD" else 1.0
        pieces = tax.sold_pieces(self.held, units, gross, fee, self.day, self.indexes)
        return Sale(units, price, gross, fee, gross * x, fee * x, pieces)


def units_for(
    wanted: float, held: float, step: float, net: Callable[[float], float]
) -> float | None:
    """The fewest units, in steps of ``step``, whose ``net`` reaches ``wanted`` (module
    docstring); None when selling all ``held`` does not."""
    low, high = 0, math.ceil(held / step)

    def units(k: int) -> float:
        return min(k * step, held)

    if net(held) < wanted:
        return None
    while high - low > 1:  # net(low) < wanted <= net(high)
        middle = (low + high) // 2
        if net(units(middle)) >= wanted:
            high = middle
        else:
            low = middle
    return units(high)
