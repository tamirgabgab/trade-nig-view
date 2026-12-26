"""Israel's tax rules for an employee's equity, an ESPP and RSUs under section 102 (ES0, ADR 0104),
checked against the official sources in ES7 (ADR 0275). Defaults to start from, not tax advice.

**What** ``verified`` **says:** a document of the Tax Authority, the National Insurance Institute
(its copies of the Income Tax Ordinance and of its own law included) or the U.S. Code was read on
``read`` and states what ``rule`` says. It says nothing of ``choice``: what the user or the model
decided where the source leaves room, or against it.

A rule that rests on one read elsewhere (M4's ``capital_gains.RULES``, M5's ``vehicles.FACTS``)
names it in ``see``; a number it repeats is tested against it.

**The split at a sale** (section 102(b)(3), the capital track with a trustee, a listed company).
A lot bought for :math:`E` (0 for an RSU) with the reference value :math:`W_0` and sold for
:math:`S`, after the holding period:

.. math::
    w = \\min\\big(\\max(W_0 - E, 0),\\ \\max(S - E, 0)\\big), \\qquad k = (S - E) - w

where :math:`w \\ge 0` is work income at the marginal rate and :math:`k` a capital gain at 25%
(a capital loss when negative). Before the holding period ends, all of :math:`\\max(S - E, 0)`
is work income, and a loss (:math:`S < E`) is a capital loss. :math:`E` and :math:`W_0` are moved to
the sale by the plan's index, the dollar or the CPI (``foreign_share``). The income-tax engine
(brackets, credit points, National Insurance) is ES1's.
"""

from __future__ import annotations

from dataclasses import dataclass

#: The capital part's rate (``capital_gains.rate``).
CAPITAL_RATE = 0.25
#: The top bracket before the surtax, 2026: the default marginal rate of a work-income part.
TOP_RATE = 0.47
#: The trustee's holding period, in months.
HOLDING_MONTHS = 24
#: The trading days before the grant that average to the 102 reference value.
REFERENCE_DAYS = 30
#: The surtax (``capital_gains.surtax``): its rate above the threshold, and the extra on capital.
SURTAX_THRESHOLD = 721_560.0
SURTAX_RATE = 0.03
SURTAX_CAPITAL_RATE = 0.02

#: The day the official sources were read (ES7).
READ = "2026-12-26"


@dataclass(frozen=True, slots=True)
class Source:
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class EquityRule:
    id: str
    rule: str
    sources: tuple[Source, ...]
    #: Required, no default: an official document states the rule (the module docstring).
    verified: bool
    #: The user's or the model's decision where the source leaves room, with its date.
    choice: str = ""
    #: Rules read from an official source that this one rests on (``module.id``).
    see: tuple[str, ...] = ()
    read: str = READ


_GOV = "https://www.gov.il/BlobFolder/"
_LAW = "https://www.btl.gov.il/Laws1/02_0103_000000.pdf"


def ordinance(sections: str) -> Source:
    return Source(
        f"The Income Tax Ordinance, {sections}, the National Insurance Institute's copy", _LAW
    )


_F926 = Source(
    "Israel Tax Authority, form 926 (the green track for an ESPP with a trustee)",
    _GOV + "service/pre-ruling-green-lane-tax/he/GreenLane_itc926yarok.pdf",
)
_F927 = Source(
    "Israel Tax Authority, form 927 (the green track for an ESPP without a trustee)",
    _GOV + "service/pre-ruling-green-lane-tax/he/GreenLane_itc927yarok.pdf",
)
_C1_2024 = Source(
    "Income Tax Circular 1/2024, 4.3.3.8",
    _GOV + "policy/procedures-091224/he/IncomeTax_procedures-091224.pdf",
)
_C9_2025 = Source(
    "Income Tax Circular 9/2025, 3.4 (ruling 139/06)",
    _GOV + "policy/professional-directives-111125-1/he/"
    "IncomeTax_professional-directives-111125-1.pdf",
)
_C10_2025 = Source(
    "Income Tax Circular 10/2025, 3.3 and 6.6",
    _GOV + "policy/professional-directives-271125-1/he/"
    "IncomeTax_professional-directives-271125-1.pdf",
)
_C18_2018 = Source(
    "Income Tax Circular 18/2018, 3",
    _GOV + "policy/income-tax-professional-inst-18-2018/he/"
    "Policy_IncomeTaxProfessionalInst_hoz-18-2018-acc.pdf",
)
_POSITION_5 = Source(
    "Israel Tax Authority, reportable position 05/2025, 6 and 7",
    _GOV + "policy/report-positions-05-2025/he/IncomeTax_report-positions-05-2025.pdf",
)
_B26 = Source(
    "Israel Tax Authority, the 2026 withholding booklet",
    _GOV + "generalpage/income-tax-monthly-deductions-booklet/he/"
    "generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf",
)
_NI_LAW = Source(
    "The National Insurance Law, section 345A, the National Insurance Institute's copy",
    "https://www.btl.gov.il/Laws1/00_0001_000000.pdf",
)
_USC_423 = Source("26 U.S.C. section 423", "https://uscode.house.gov/us/usc/t26/s423/")

RULES: tuple[EquityRule, ...] = (
    EquityRule(
        "split_work",
        "Section 102(b)(3), a listed company, the capital track with a trustee: the work-income "
        "part of a sale is the average price of the 30 trading days before the grant, less what "
        "was paid; it is taxed at the marginal rate and capped by the actual gain",
        (ordinance("section 102(b)(3)"),),
        verified=True,
    ),
    EquityRule(
        "split_capital",
        "The rest of the gain is a capital gain at 25%; a controlling holder is no employee to "
        "section 102, so its track is not theirs",
        (ordinance("section 102(a) and (b)(3)"),),
        verified=True,
        choice="A controlling holder is out of scope: the model keeps 25% (the user, 2026-12-05)",
        see=("capital_gains.rate",),
    ),
    EquityRule(
        "surtax",
        "The surtax: 3% above 721,560 a year on both parts, and 2% more on the capital part "
        "only (capital income); the threshold is frozen in 2025 to 2027",
        (_POSITION_5, _B26, ordinance("section 121B")),
        verified=True,
        see=("capital_gains.surtax", "vehicles.study_frozen"),
    ),
    EquityRule(
        "rsu_work",
        "Section 102 treats an RSU as an option; it is not paid for, so its work-income part is "
        "the grant's value: the average of the 30 trading days before the grant",
        (_C9_2025, ordinance("section 102(b)(3)")),
        verified=True,
    ),
    EquityRule(
        "espp_work",
        "The work-income part of an ESPP with a trustee is the close of the purchase day less the "
        "price paid, for each savings period apart: the whole discount, the lookback's gain "
        "included",
        (_F926,),
        verified=True,
    ),
    EquityRule(
        "holding_period",
        "The trustee holds the shares 24 months from the day they were granted and deposited; an "
        "ESPP's start at the purchase, the end of its savings period",
        (_F926, _C18_2018, ordinance("section 102(a)")),
        verified=True,
        choice="An RSU's 24 months run from the grant. An ESPP's can be counted from the offering "
        "start on the form, against form 926, and the plan then says so (the user, 2026-12-26)",
    ),
    EquityRule(
        "early_sale",
        "A sale or a withdrawal from the trustee before the holding period ends makes the whole "
        "gain work income",
        (ordinance("section 102(b)(4)"),),
        verified=True,
        choice="Section 102 does not speak of a loss then: the model offsets it at the capital "
        "rate (the user, 2026-12-05)",
    ),
    EquityRule(
        "tax_event",
        "The tax event is the earlier of the sale and the transfer from the trustee; the "
        "trustee or the employer withholds at the sale, so this track pays no tax at the vest",
        (ordinance("section 102(a) and (b)"), _F926),
        verified=True,
    ),
    EquityRule(
        "capital_loss",
        "A capital loss offsets only capital income (capital gains, and the same year's "
        "dividends and interest taxed at up to 25%), never the work-income part",
        (_C10_2025,),
        verified=True,
        choice="A lot's loss is offset at the capital rate (the user, 2026-12-04)",
        see=("capital_gains.set_off",),
    ),
    EquityRule(
        "ni_health",
        "Income that section 102 makes work income pays National Insurance and health tax at the "
        "tax event, added to the month's wage; the capital part pays none",
        (
            _NI_LAW,
            Source(
                "National Insurance Institute, circular 1460/1479 (2019-02-21), item 6",
                "https://www.btl.gov.il/Insurance/HozrimBituah/Hozrim/"
                "%D7%94%D7%9B%D7%A0%D7%A1%D7%95%D7%AA%20%D7%A2%D7%95%D7%91%D7%93%20"
                "%D7%A9%D7%9B%D7%99%D7%A8%20%D7%A4%D7%98%D7%95%D7%A8%D7%95%D7%AA%20"
                "%D7%9E%D7%AA%D7%A9%D7%9C%D7%95%D7%9D%20%D7%93%D7%9E%D7%99%20"
                "%D7%91%D7%99%D7%98%D7%95%D7%97.pdf",
            ),
        ),
        verified=True,
        choice="Charged by default; it can be left out on the form, against section 345A, and the "
        "plan then says so (the user, 2026-12-26)",
    ),
    EquityRule(
        "track_3i",
        "An ESPP without a trustee, section 102(c): the discount is salary on the purchase day, "
        "and the gain from there is a capital gain. Section 3(i) does not apply to an employee "
        "(section 102(e))",
        (_F927, ordinance("section 102(c) and (e)")),
        verified=True,
        choice="The 102 capital track with a trustee by default, this one an option (the user, "
        "2026-12-04)",
    ),
    EquityRule(
        "foreign_share",
        "The price paid and the reference value are moved to the sale by the CPI, in shekels of "
        "the day they were set. For a share listed abroad and priced in its currency the company "
        "may choose, with the plan's filing, the exchange rate instead: everything is then in "
        "that currency, at the sale day's rate",
        (_F926, _C1_2024, ordinance("section 102(a) and (b)(3)")),
        verified=True,
        choice="The share's currency by default, the CPI a choice on the form (the user, "
        "2026-12-26)",
        see=("capital_gains.currency_index",),
    ),
    EquityRule(
        "brackets_2026",
        "Monthly brackets, 2026: 10% to 7,010, 14% to 10,060, 20% to 19,000, 31% to "
        "25,100, 35% to 46,690, 47% to 60,130, then the surtax (50%); the 20% and 31% "
        "brackets were widened for 2026",
        (_B26,),
        verified=True,
    ),
    EquityRule(
        "credit_point",
        "A credit point is worth 242 a month in 2026 (frozen)",
        (_B26,),
        verified=True,
    ),
    EquityRule(
        "us_423",
        "A US section 423 plan: a discount of at most 15%, an offering of at most 27 months, "
        "purchases of at most $25,000 a calendar year valued at the offering start, and a "
        "qualifying disposition more than 24 months after the offering start and 12 after the "
        "purchase (the US tax amounts are not modelled)",
        (_USC_423,),
        verified=True,
    ),
)
