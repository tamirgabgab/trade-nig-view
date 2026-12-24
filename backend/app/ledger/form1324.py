r"""The year's income from abroad by the lines of Form 1324 (RM11, ADR 0247): what the accounts with
no Israeli tax withheld received from outside Israel, and the tax withheld there. An estimate to
copy from, not the form.

Read in the form for 2025 and in that year's annual-return guide (``docs/RM_PLAN.md``, Sources):

* A line is a kind of income at a rate, and has a field for the income and one for the tax paid
  abroad. A dividend is on the line of 25%; interest on the line of its own rate, or on the one of
  the regular rates when no line has it. Listed securities have the **total of the sales**, as Form
  1322 does, not the gain.
* Income is after what was set against it (note 2): a dividend's gross less the loss of the year
  that :func:`app.ledger.tax.years` set against it, so the lines add up to that year. Nothing is
  set against interest on cash.
* The country is where the income was made: the issuer's for a dividend and a sale. The ledger does
  not know the country of the interest's payer.

No credit is computed. The tax paid abroad needs a certificate (note 4), and what is left of
earlier years' is not in the ledger (note 5).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from app.data.issuers import Country
from app.ledger.tax import Dividend, Interest

#: A line's fields for the income and for the tax paid abroad, in Form 1324 for 2025.
Fields = tuple[int, int]
DIVIDENDS: Fields = (462, 431)
SALES: Fields = (439, 422)
#: Interest by its rate in percent, and at any other one the line of the regular rates.
INTEREST: dict[float, Fields] = {15: (460, 412), 20: (451, 428), 25: (457, 417), 35: (453, 415)}
REGULAR: Fields = (467, 406)


@dataclass(slots=True)
class Line:
    """One line for one country (None: not known), in shekels."""

    fields: Fields
    country: Country | None
    gross: float = 0.0
    set_off: float = 0.0
    #: None: the ledger has none for this kind (a sale's).
    withheld: float | None = 0.0
    symbols: set[str] = field(default_factory=set[str])

    @property
    def income(self) -> float:
        return self.gross - self.set_off


def lines(
    dividends: Iterable[tuple[Dividend, float]],
    interest: Iterable[Interest],
    sales: Iterable[tuple[str, Country, float]],
    rates: dict[str, float],
) -> list[Line]:
    """The lines of a year: its ``dividends`` from abroad with the loss set against each, its
    ``interest``, whose rate (percent) ``rates`` has by currency, and the ``sales`` (symbol,
    country, proceeds) of issuers abroad."""
    out: dict[tuple[Fields, Country | None], Line] = {}

    def line(fields: Fields, country: Country | None) -> Line:
        return out.setdefault((fields, country), Line(fields, country))

    for d, spared in dividends:
        at = line(DIVIDENDS, d.issuer.country)
        at.gross += d.gross
        at.set_off += spared
        at.withheld = (at.withheld or 0.0) + d.withheld
        at.symbols.add(d.symbol)
    for i in interest:
        at = line(INTEREST.get(rates[i.currency], REGULAR), None)
        at.gross += i.gross
        at.withheld = (at.withheld or 0.0) + i.withheld
    for symbol, country, proceeds in sales:
        at = line(SALES, country)
        at.gross += proceeds
        at.withheld = None
        at.symbols.add(symbol)
    return list(out.values())
