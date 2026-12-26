"""Israel's capital-gains rules for an individual's securities, as the market account applies them
when it taxes as it goes (M4, ADR 0096). Defaults to start from, not tax advice.

Every rule below is quoted from an official document, read from 2026-12-03 to 2026-12-24 (``RULES``
holds each with its source; ``verified`` is False where the text is historical or second-hand). Of
the statute itself, sections 89, 91(d), 92, 125B1, 199, 200, 204(b) and 205A of the Income Tax
Ordinance were read; for the rest the circulars and forms paraphrase and apply it.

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

**A tax year** (:func:`settle`), by :class:`LossRules`, which the user sets (Settings > Tax, RM0,
ADR 0216). By the law: the year's losses are set against its capital gains and its dividends taxed
at no more than 25% (section 92(a)(4), circular 3.3), returning their Israeli tax. **A loss from
an asset abroad goes first against income from abroad**, gains and dividends (92(a)(3), circular
3.8 and 6.1), also a dividend whose tax was all withheld abroad: the set-off comes before the
credit for foreign tax (circular 6.3), so that part of the loss returns nothing. What a mutual
fund paid out is not a dividend a loss is set against (circular 3.7; the Ordinance taxes it in a
section of its own, 125B1). The rest is carried forward to later years' capital gains only (92(b),
circular 4.1), and only after every set-off of its own year was used (4.2). No carry-back (2.2).
Among the set-offs the taxpayer chooses the order (6.1): here gains before dividends, the most
taxed dividend first.

An asset is Israeli when it is a share of an Israeli resident company or fund, wherever it trades
(section 89(b)(3)(c)). A dividend Israel did not tax and that is not from abroad is exempt or was
not recorded: no loss is set against it (circular 6.2). A carried loss is one pool: every gain is
taxed at one rate, so whether its source was abroad changes no number.

**The tax withheld abroad** (ADR 0250) is credited whole against Israel's tax on what the losses
left of the year's dividends from abroad, up to it (sections 200 and 204(b); circular 26/2002,
4.1.2 and the example of 5.2). With :math:`d` the dividend rate, dividends :math:`G_k` with
:math:`f_k \\le d` withheld abroad and :math:`S` the loss set against them, Israel's tax is

.. math::
    T(S) = \\Big(d\\,\\big(\\textstyle\\sum_k G_k - S\\big) - \\sum_k f_k G_k\\Big)^+

So a dividend is two pockets: :math:`G_k (d - f_k)/d`, where a shekel of loss returns :math:`d`,
and the :math:`G_k f_k/d` that the foreign tax covers, where it returns nothing and leaves
:math:`d` of that tax for later years (section 205A). The loss takes the first pockets first. By
the stricter choice (``pro_rata_credit``) the foreign tax of the part a loss took is not counted,
now or later: a shekel returns :math:`d - f_k` anywhere. A tax above :math:`d` is never counted:
beyond a treaty's rate it is no credit (circular 26/2002, 2.3.3), and no treaty is known here.

Not modelled, and said on screen: the surtax (3% above 721,560 a year, and 2% more on capital
income; booklet 2026), an earlier year's foreign tax credited in a later one (section 205A), a
substantial shareholder's 30%, the annual return a carried loss needs (4.3), and a bank's own
in-year set-off (bank practice, not law).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np

from app.models.bars import FloatArray

AS_OF = "2026-12-03"
#: Section 92(a)(4): a current loss offsets dividends taxed at no more than this (an individual).
DIVIDEND_OFFSET_MAX_RATE = 0.25
#: Section 205A(a): foreign tax left uncredited is credited in this many years after its own.
CREDIT_YEARS = 5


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
_LAW = "https://www.btl.gov.il/Laws1/02_0103_000000.pdf"
_REGS = "https://www.btl.gov.il/Laws1/02_0103_100223.pdf"
_I525 = "https://www.gov.il/BlobFolder/policy/inst-05-2025/he/IncomeTax_inst-05-2025.pdf"
_F1325 = (
    "https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-"
    "individuals/he/Service_Pages_Income_tax_annual-report-2026_1325-2025-ACC.pdf"
)
_F1324 = (
    "https://www.gov.il/BlobFolder/service/reporting-and-payment-2025-annual-tax-report-for-"
    "individuals/he/Service_Pages_Income_tax_annual-report-2026_1324-2025.pdf"
)
_CAPITAX = "https://www.capitax.co.il/content/1/print/2497"
_B26 = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/"
    "generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf"
)

RULES: tuple[Rule, ...] = (
    Rule(
        "rate",
        "The real capital gain on securities is taxed at up to 25% (30% for a substantial "
        "shareholder); the inflationary amount accrued after 1993 is exempt",
        "Israel Tax Authority, the 2025 annual-return guide, chapter 4",
        _G25,
    ),
    Rule(
        "dividend",
        "A dividend an individual receives is taxed at 25% (30% for a substantial shareholder)",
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
        "dividends and interest of the same year taxed at no more than 25% (section 92(a)(4))",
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
        "foreign_first",
        "A loss from an asset outside Israel is set first against gains from outside Israel, and "
        "a current securities loss also against dividends and interest from there, before "
        "Israeli income; the set-off comes before the credit for foreign tax",
        "Income Tax Circular 10/2025, 3.8, 6.1 and 6.3 (section 92(a)(3) and (4))",
        _C10,
        "2026-12-21",
    ),
    Rule(
        "use_up",
        "A loss is carried forward only after every set-off of its own year was used, those "
        "against dividends included",
        "Income Tax Circular 10/2025, 4.2",
        _C10,
        "2026-12-21",
    ),
    Rule(
        "fund_payout",
        "A securities loss is not set against profits a mutual fund paid out; the Ordinance "
        "taxes them in a section of their own (125B1), not as a dividend",
        "Income Tax Circular 10/2025, 3.7",
        _C10,
        "2026-12-21",
    ),
    Rule(
        "israeli_share",
        "The gain on a share of an Israeli resident body arises in Israel, wherever it trades",
        "The Income Tax Ordinance, section 89(b)(3)(c), the National Insurance Institute's copy",
        _LAW,
        "2026-12-21",
    ),
    Rule(
        "fifo",
        "Identical securities bought at different dates are sold in the order they were bought, "
        "unless the seller proves to the assessing officer the purchase day and the original "
        "price of a certain one",
        "Income Tax Regulations (the capital gain on the sale of a security traded on an "
        "exchange), 2002, regulation 5, the National Insurance Institute's copy",
        _REGS,
        "2026-12-22",
    ),
    Rule(
        "surtax",
        "3% on taxable income above 721,560 a year, and 2% more on capital income (only "
        "in Compare's constant rates)",
        "Israel Tax Authority, the 2026 withholding booklet (updated April 2026)",
        _B26,
    ),
    Rule(
        "known_index",
        "The index of a day is the consumer price index as last published before it; for an "
        "individual's security in a foreign currency, the exchange rate",
        "Form 1325, 2025, note 4",
        _F1325,
        "2026-12-22",
    ),
    Rule(
        "half_year",
        "When no tax was withheld at the sale of a security and the seller must file a return "
        "(section 131), the gains of January to June are reported on 31 July and those of July "
        "to December on 31 January, and an advance of the tax on them is paid with the report",
        "The Income Tax Ordinance, section 91(d), the National Insurance Institute's copy; the "
        "2025 annual-return guide, chapter 4, has the same dates",
        _LAW,
        "2026-12-22",
    ),
    Rule(
        "advance_surtax",
        "The surtax is not in the advance (section 121B(b))",
        "Israel Tax Authority, instruction 5/2025 (2025-02-25), 4",
        _I525,
        "2026-12-22",
    ),
    Rule(
        "advance_losses",
        "The half-year report is five amounts: the proceeds, the gains, the losses, the net after "
        "set-off and the advance. Set off are losses of the year and of earlier years that nothing "
        "used yet; one of an account whose broker sets losses off itself needs the assessing "
        "officer's approval",
        "The Tax Authority's guidance of 2006-07-02, as Capitax quotes it (2026-01-08)",
        _CAPITAX,
        "2026-12-22",
        verified=False,
    ),
    Rule(
        "interest",
        "Interest on a deposit is taxed at 15% when it is not linked and at 25% when it is; a "
        "deposit in a foreign currency is measured by its exchange rate. A loss on securities is "
        "set against the interest of securities taxed at up to 25%, not against a deposit's",
        "Israel Tax Authority, the 2025 annual-return guide, fields 15 and 21 to 23",
        _G25,
        "2026-12-23",
    ),
    Rule(
        "income_abroad",
        "Income from abroad and the tax paid on it there are reported by kind, rate and country, "
        "after what was set against it; listed securities by the total of their sales. A tax paid "
        "abroad needs a certificate",
        "Form 1324, 2025, and its notes 2 to 4",
        _F1324,
        "2026-12-23",
    ),
    Rule(
        "foreign_credit",
        "Tax paid abroad is credited against Israel's tax on the income from abroad of the same "
        "source, after the losses set against it; on income at a special rate, up to that tax",
        "The Income Tax Ordinance, sections 199, 200 and 204(b), the National Insurance "
        "Institute's copy",
        _LAW,
        "2026-12-24",
    ),
    Rule(
        "foreign_credit_whole",
        "The tax paid abroad on a source's income is credited up to Israel's tax on that income, "
        "one ceiling for all the source's income at a special rate, so what a loss set against "
        "the income leaves of Israel's tax is the ceiling of the whole tax paid. Circular 26/2002 "
        "(2.3.3, 4.1.2 and the example of 5.2, of a company) says the same, read only as Capitax "
        "keeps it. Tax that a treaty does not allow is no credit",
        "The Income Tax Ordinance, sections 200(a) and 204(b), the National Insurance Institute's "
        "copy",
        _LAW,
        "2026-12-26",
    ),
    Rule(
        "credit_years",
        "Tax paid abroad above that ceiling is credited in the five years after, linked to the "
        "CPI, against Israel's tax on income from abroad of the same source",
        "The Income Tax Ordinance, section 205A(a), the National Insurance Institute's copy",
        _LAW,
        "2026-12-24",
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
class LossRules:
    """What a tax year does with its losses (Settings > Tax, RM0): the law's by default."""

    #: Losses are set against gains at all; off, every gain is taxed whole and a loss is nothing.
    set_off: bool = True
    #: A loss from abroad goes first against income from abroad, and every loss uses up the
    #: year's foreign dividends before it is carried; off, the year's losses are one pool.
    foreign_first: bool = True
    #: Against the year's dividends too, not its gains alone. Off, no dividend tax comes back; a
    #: loss from abroad is still spent on the dividends from there, so the tax is never below the
    #: law's.
    dividends: bool = True
    #: Also against what an Israeli fund paid out.
    funds: bool = False
    #: The rest is carried to later years.
    carry: bool = True
    #: Of the tax withheld abroad on a dividend, only the part of what a loss left is credited
    #: (the module docstring). Without ``dividends`` no dividend tax returns, so nothing changes.
    pro_rata_credit: bool = False


LAW = LossRules()
#: The year's own gains only.
STRICT = LossRules(dividends=False, carry=False)
#: Every estimate before RM0.
LENIENT = LossRules(foreign_first=False, funds=True)


@dataclass(slots=True)
class YearResults:
    """A year's sold pieces, summed: the gains and the losses (negative) of Israeli assets, and
    of assets abroad."""

    gains: float = 0.0
    losses: float = 0.0
    gains_abroad: float = 0.0
    losses_abroad: float = 0.0

    def add(self, value: float, abroad: bool) -> None:
        """A sold piece's taxable result, ``abroad`` when its issuer is outside Israel."""
        if abroad and value > 0:
            self.gains_abroad += value
        elif abroad:
            self.losses_abroad += value
        elif value > 0:
            self.gains += value
        else:
            self.losses += value


class Paid(NamedTuple):
    """A dividend of the year: its amount, and the rate Israel kept of it after the credit for
    the tax withheld abroad, before any loss."""

    amount: float
    rate: float
    #: From an issuer abroad.
    abroad: bool = False
    #: Paid out by an Israeli mutual fund (an ETF of Tel Aviv is one).
    fund: bool = False
    #: The rate withheld abroad that Israel credits, at most its own.
    foreign: float = 0.0


@dataclass(frozen=True, slots=True)
class Settled:
    """A tax year closed: what is taxed, what the year's loss returned, what is carried on."""

    taxable: float
    #: The year's loss set against its dividends (section 92(a)(4)).
    against_dividends: float
    #: The Israeli dividend tax that set-off returns.
    refund: float
    carried: float
    #: The loss from earlier years this one used.
    used: float
    #: The year's loss that nothing used, carried on or not: a year closed before its end (a plan
    #: handed to Withdraw) still sets it against the rest of its gains.
    left: float = 0.0
    #: The loss set against each of ``settle``'s dividends, in their order (none: ``()``).
    spared: tuple[float, ...] = ()
    #: The Israeli tax that returned on each of them; ``refund`` is their sum.
    returned: tuple[float, ...] = ()
    #: The tax withheld abroad with no Israeli tax left to credit it against this year.
    foreign_left: float = 0.0


def settle(
    year: YearResults,
    carried: float,
    dividends: Sequence[Paid],
    dividend_rate: float,
    rules: LossRules = LAW,
) -> Settled:
    """Close a year with a loss ``carried`` from earlier years (the module docstring)."""
    if not rules.set_off:
        return Settled(year.gains + year.gains_abroad, 0.0, 0.0, 0.0, 0.0)
    # What a loss is set against: which dividend, the shekels left of it, the Israeli tax that a
    # shekel returns and the foreign tax that it leaves (the module docstring).
    pockets: list[tuple[int, float, float, float]] = []
    for i, d in enumerate(dividends):
        if dividend_rate > DIVIDEND_OFFSET_MAX_RATE or (d.fund and not rules.funds):
            continue
        if d.abroad and d.foreign > 0.0 and not rules.pro_rata_credit:
            whole = d.rate + d.foreign
            covered = d.amount * d.foreign / whole
            pockets += [(i, d.amount - covered, whole, 0.0), (i, covered, 0.0, whole)]
        else:
            pockets.append((i, d.amount, d.rate, 0.0))
    pockets.sort(key=lambda pocket: -pocket[2])
    spared, returned = [0.0] * len(dividends), [0.0] * len(dividends)
    foreign_left = 0.0

    def after(loss: float, *, abroad_only: bool) -> float:
        """What stays of ``loss`` once the year's dividends took theirs."""
        nonlocal foreign_left
        for at, (i, size, rate, leaves) in enumerate(pockets):
            abroad = dividends[i].abroad
            if (abroad_only and not abroad) or not (rate > 0.0 or (abroad and rules.foreign_first)):
                continue
            take = min(size, loss)
            pockets[at] = (i, size - take, rate, leaves)
            loss -= take
            spared[i] += take
            if rules.dividends:
                returned[i] += take * rate
                foreign_left += take * leaves
        return loss

    abroad = year.gains_abroad + year.losses_abroad
    if rules.foreign_first and abroad < 0.0:
        abroad = -after(-abroad, abroad_only=True)
    net = year.gains + year.losses + abroad
    carried = carried if rules.carry else 0.0
    if net >= 0.0:
        used = min(carried, net)
        unused = on = carried - used
    else:
        used = 0.0
        unused = carried + (after(-net, abroad_only=False) if rules.dividends else -net)
        on = unused if rules.carry else 0.0
    return Settled(
        taxable=max(net, 0.0) - used,
        against_dividends=sum(spared),
        refund=sum(returned),
        carried=on,
        used=used,
        left=unused,
        spared=tuple(spared),
        returned=tuple(returned),
        foreign_left=foreign_left,
    )
