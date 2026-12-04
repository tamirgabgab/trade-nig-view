"""Israel's capital-gains rules for an individual's securities, as the market account applies them
when it taxes as it goes (M4, ADR 0096). Defaults to start from, not tax advice.

Every rule below is quoted from an official Israel Tax Authority document, read on 2026-12-03
(``RULES`` holds each with its source; ``verified`` is False where the text is historical or the
statute itself was not read). The statute's own text (the Income Tax Ordinance's sections 88,
91, 92 and 125B) was not reachable from the session that read them: the circulars and forms
paraphrase and apply it.

**One sale** (a piece: the units of one lot sold on one day). Proceeds :math:`P` after the sell
commission, the original cost :math:`C` with its buy commission (form 1325, notes 3 and 5), the
cost indexed to the sale :math:`\\hat C = C\\,I_{\\text{sale}}/I_{\\text{buy}}`. The nominal result
is :math:`G = P - C` and the inflationary amount :math:`A = \\hat C - C`. By the law (circular
10/2025, its annex's four examples; form 1399, note 18):

.. math::
    \\text{taxable} = \\begin{cases}
        G - \\min(\\max(A, 0), G) & G \\ge 0 \\\\
        \\min(G - \\min(A, 0), 0) & G < 0
    \\end{cases}

so a nominal gain is taxed on its real part and never becomes a loss, a loss is the nominal one,
and a fall of the index (a foreign currency that weakened) is not a loss (the Moses ruling, as
the circular's annex states it). The index :math:`I` is the CPI, or the exchange rate for a
security in a foreign currency (section 88's "index", circular 10/2025's annex). The case
:math:`G < 0`, :math:`A < 0`, :math:`|G| < |A|` is not in the examples: this model makes it 0.

**A tax year.** Its pieces sum to a net :math:`R`. A carried loss :math:`L` (nominal, not
indexed; circular 10/2025 2.1) is set against a positive net; a negative net is first set
against the same year's dividends taxed at no more than 25 % (section 92(a)(4), circular 3.3),
returning their Israeli tax, and the rest is carried forward to later years' capital gains only
(section 92(b), circular 4.1). No carry-back (2.2). The order of set-off is the taxpayer's choice
(6.1); this model fixes the one above.

Not modelled, and said on screen: the surtax (3 % above 721,560 a year, and 2 % more on capital
income; booklet 2026), the foreign-losses-first rule (circular 3.8: the year's losses here are
one pool), a substantial shareholder's 30 %, the annual return a carried loss needs (4.3), and a
bank's own in-year set-off (bank practice, not law).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from app.models.bars import FloatArray

AS_OF = "2026-12-03"
#: Section 92(a)(4): a current loss offsets dividends taxed at no more than this (an individual).
DIVIDEND_OFFSET_MAX_RATE = 0.25


@dataclass(frozen=True, slots=True)
class Rule:
    id: str
    rule: str
    source: str
    url: str
    read: str = AS_OF
    #: False: a historical text, or one the statute itself was not checked against.
    verified: bool = True


_C10 = (
    "https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/"
    "IncomeTax_professional-directives-271125-1.pdf"
)
_G25 = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/"
    "Guides_IncomeTax_da-2025.pdf"
)
_F1399 = (
    "https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-"
    "individuals/he/Service_Pages_Income_tax_annual-report-2026_itc1399y-acc.pdf"
)
_C22 = (
    "https://www.gov.il/BlobFolder/policy/income-tax-professional-inst-22-2002/he/"
    "Policy_IncomeTaxInst_hoz22-2002.pdf"
)
_B26 = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/"
    "generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf"
)

RULES: tuple[Rule, ...] = (
    Rule(
        "rate",
        "The real capital gain on securities is taxed at up to 25 % (30 % for a substantial "
        "shareholder); the inflationary amount accrued after 1993 is exempt",
        "Israel Tax Authority, the 2025 annual-return guide, chapter 4",
        _G25,
    ),
    Rule(
        "dividend",
        "A dividend an individual receives is taxed at 25 % (30 % for a substantial shareholder)",
        "Israel Tax Authority, the 2025 annual-return guide, 'Dividend'",
        _G25,
    ),
    Rule(
        "nominal_loss",
        "A capital loss is measured in nominal values only, and a carried loss is not indexed",
        "Income Tax Circular 10/2025 (2025-11-27), 1.1 and 2.1",
        _C10,
    ),
    Rule(
        "inflation_cap",
        "An inflationary amount larger than the gain is entered only up to the gain",
        "Form 1399, 2025, note 18",
        _F1399,
    ),
    Rule(
        "currency_index",
        "For an individual's security in a foreign currency the exchange rate is the index; a "
        "negative inflationary amount is ignored on a gain and taken off a loss",
        "Income Tax Circular 10/2025, the annex (the Moses ruling) and examples 1 to 4",
        _C10,
    ),
    Rule(
        "set_off",
        "A current securities loss is set against the same year's capital gains and against the "
        "dividends and interest of the same year taxed at no more than 25 % (section 92(a)(4))",
        "Income Tax Circular 10/2025, 3.3",
        _C10,
    ),
    Rule(
        "carry_forward",
        "A loss not set off is carried to the following years, one after another, against "
        "capital gains only, never against dividends; no carry-back; it needs annual returns",
        "Income Tax Circular 10/2025, 2.2, 4.1 and 4.3",
        _C10,
    ),
    Rule(
        "order",
        "No regulations fix the order of set-off: the taxpayer chooses it",
        "Income Tax Circular 10/2025, 6.1",
        _C10,
    ),
    Rule(
        "fifo",
        "Identical securities are sold first in, first out, each purchase a layer of its own",
        "Income Tax Circular 22/2002, 1.5.1 (written for the 2003 reform; no current text found)",
        _C22,
        verified=False,
    ),
    Rule(
        "surtax",
        "3 % on taxable income above 721,560 a year, and 2 % more on capital income (not modelled)",
        "Israel Tax Authority, the 2026 withholding booklet (updated April 2026)",
        _B26,
    ),
)


def taxable(proceeds: FloatArray, cost: FloatArray, indexed: FloatArray) -> FloatArray:
    """The taxable result of each sold piece by the law (the module docstring): positive a real
    gain, negative an allowed loss. ``indexed`` is the cost moved by the index to the sale."""
    gain = proceeds - cost
    inflation = indexed - cost
    return np.where(
        gain >= 0.0,
        gain - np.clip(inflation, 0.0, np.maximum(gain, 0.0)),
        np.minimum(gain - np.minimum(inflation, 0.0), 0.0),
    )


def first_in(units: FloatArray, sold: FloatArray) -> FloatArray:
    """The units each lot gives up when ``sold[a]`` units of asset ``a`` are sold first in,
    first out: ``units`` is ``(assets, lots)``, oldest lot first."""
    # The units of the older lots, summed without a subtraction (a tiny lot stays seen).
    before = np.zeros_like(units)
    before[:, 1:] = np.cumsum(units[:, :-1], axis=1)
    return np.clip(sold[:, None] - before, 0.0, units)


@dataclass(frozen=True, slots=True)
class Settled:
    """A tax year closed: what is taxed, what the year's loss returned, what is carried on."""

    taxable: float
    #: The year's loss set against its dividends (section 92(a)(4)).
    against_dividends: float
    #: The Israeli dividend tax that set-off returns.
    refund: float
    carried: float


def settle(
    net: float,
    carried: float,
    dividends: Sequence[tuple[float, float]],
    dividend_rate: float,
) -> Settled:
    """Close a year with net result ``net`` and a loss ``carried`` from earlier years.

    ``dividends`` are the year's ``(amount, Israeli rate)`` pairs, the rate what Israel kept
    after the credit for the tax withheld abroad. Order (fixed here; the law lets the taxpayer
    choose): the year's gains and losses net first; a carried loss against a positive net; a
    negative net against the year's dividends when ``dividend_rate`` is at most 25 %, those
    Israel taxed most first; the rest carried on."""
    if net >= 0.0:
        used = min(carried, net)
        return Settled(net - used, 0.0, 0.0, carried - used)
    loss = -net
    offset = refund = 0.0
    if dividend_rate <= DIVIDEND_OFFSET_MAX_RATE:
        for amount, rate in sorted(dividends, key=lambda d: -d[1]):
            if rate <= 0.0 or offset >= loss:
                continue
            take = min(amount, loss - offset)
            offset += take
            refund += take * rate
    return Settled(0.0, offset, refund, carried + loss - offset)
