r"""The year-end list (RM2, ADR 0222): what a sale of a holding at a loss takes off this year's tax.
A list to read: nothing is written and nothing is sent.

**A sale's saving** is minus what it adds to its year (``tax.Taxed.added``), alone or with others:
two losses that each fit under the year's gains do not always fit together. Of the loss
:math:`L = -\sum \text{taxable}`, the year uses :math:`L - \Delta\text{left}`, with
:math:`\Delta\text{left}` what the sale adds to the loss nothing uses by the year's end; that is
carried on, or not counted, by Settings > Tax.

**The lots at a loss.** A sale of a part takes the oldest lots first. When the lots at a loss are
not the oldest, selling them alone needs a proof to the assessing officer of which lot was sold
(regulation 5 of 2002): their saving is said as a note, never in a total.

**The year's last days.** No official text was found on whether the trade's day or the settlement's
decides a sale's year. The ledger goes by the trade's; the last day that is safe by both is
:math:`n` weekdays before the year's last one, with a settlement of :math:`n` business days: one in
New York and Tel Aviv, and two in London, the EU and Switzerland for a trade before 2027-10-11, when
they move to one (the FCA's "About T+1 settlement", read 2026-12-30).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.ledger.sale import Sale, Seller
from app.ledger.tax import Sold, Taxed

#: The first day that is not a weekday (``date.weekday``).
_SATURDAY = 5


#: London, the EU and Switzerland settle in one business day from this trade day, in two before it.
EUROPE_ONE_DAY = date(2027, 10, 11)
#: Yahoo's suffixes of their exchanges.
_EUROPE = frozenset(
    ["L", "IR", "DE", "PA", "AS", "BR", "LS", "MI", "MC", "VI", "HE", "ST", "CO", "SW"]
)


def settle_days(symbol: str, year: int) -> int:
    """The business days a sale of ``symbol`` at the end of ``year`` takes to settle."""
    suffix = symbol.upper().rpartition(".")[2] if "." in symbol else ""
    return 2 if suffix in _EUROPE and date(year, 12, 31) < EUROPE_ONE_DAY else 1


def safe_day(year: int, settle: int = 1) -> date:
    """The last day whose sale also settles inside ``year``, ``settle`` business days after it
    (module docstring)."""
    weekdays = [d for n in range(9) if (d := date(year, 12, 31 - n)).weekday() < _SATURDAY]
    return weekdays[settle]


def days_left(day: date) -> int:
    """The days until 31 December of ``day``'s year (0 on it)."""
    return (date(day.year, 12, 31) - day) // timedelta(days=1)


@dataclass(frozen=True, slots=True)
class Saved:
    """What a sale's loss does to its year, in shekels."""

    loss: float
    saving: float
    used: float
    #: What nothing uses by the year's end.
    left: float


def saved(base: Taxed, year: int, sold: Sequence[Sold]) -> Saved:
    got = base.added(year, sold)
    loss = -sum(v for _, v, _ in sold if v is not None)
    return Saved(loss, -got.tax, loss - got.left, got.left)


@dataclass(frozen=True, slots=True)
class LosingLots:
    """The lots at a loss of a holding that has others too, as a sale of their own."""

    seller: Seller
    sale: Sale
    #: They are the oldest: a sale of a part takes them first.
    oldest: bool


def losing_lots(seller: Seller, whole: Sale) -> LosingLots | None:
    """The lots of ``seller``'s holding at a loss when ``whole`` of it is sold; None when none or
    all of them are."""
    down = [(taxable or 0.0) < 0.0 for _, taxable in whole.pieces]
    lots = [lot for lot, losing in zip(seller.held.lots, down, strict=True) if losing]
    if not lots or len(lots) == len(down):
        return None
    alone = replace(seller, held=replace(seller.held, lots=lots))
    return LosingLots(alone, alone.sell(alone.held.units, whole.price), all(down[: len(lots)]))
