"""Israel's tax rules for an employee's equity, an ESPP and RSUs under section 102 (ES0, ADR 0104).
Defaults to start from, not tax advice.

Israel's rules below come from **secondary sources** only (tax advisers' and lawyers' guides,
calculators and the press; ``docs/ES_PLAN.md``, "Secondary sources read"). They were found in a
search on 2026-12-04, but their pages could not be opened from that session, so each rule is
``verified=False`` until ES7 checks it against the Income Tax Ordinance, the Tax Authority's
circulars and rulings and the National Insurance rulings. A rule's sources are only the links
whose title is about it; a rule no title covers cites the general guides. A US plan's limits
(``us_423``) cite the U.S. Code itself, a primary source, but its page was not opened either.

A rule that rests on one already read from an official source (M4's ``capital_gains.RULES``,
M5's ``vehicles.FACTS``) names it in ``see``; a number it repeats is tested against it. Where
the sources disagree, ``choice`` holds the user's decision, the default of a field on the form.

**The split at a sale** (section 102(b)(3), the capital track with a trustee, a listed company).
A lot bought for :math:`E` (0 for an RSU) with the reference value :math:`W_0` and sold for
:math:`S`, after the holding period:

.. math::
    w = \\min\\big(\\max(W_0 - E, 0),\\ \\max(S - E, 0)\\big), \\qquad k = (S - E) - w

where :math:`w \\ge 0` is work income at the marginal rate and :math:`k` a capital gain at 25 %
(a capital loss when negative). Before the holding period ends, all of :math:`\\max(S - E, 0)`
is work income, and a loss (:math:`S < E`) is a capital loss. The income-tax engine (brackets,
credit points, National Insurance) is ES1's.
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

#: What ``read`` says of a page found in the search but never opened.
SEARCHED = "searched 2026-12-04, page not opened"


@dataclass(frozen=True, slots=True)
class Source:
    name: str
    url: str


@dataclass(frozen=True, slots=True)
class EquityRule:
    id: str
    rule: str
    sources: tuple[Source, ...]
    #: Required, no default: True only once ES7 checks the rule against a primary source.
    verified: bool
    #: The user's decision where the sources disagree (the form's default), with its date.
    choice: str = ""
    #: Rules read from an official source that this one rests on (``module.id``).
    see: tuple[str, ...] = ()
    read: str = SEARCHED


_BIZ_EARLY = Source(
    "Bizportal, options and RSU, an early sale",
    "https://www.bizportal.co.il/guides/news/article/20038375",
)
_BIZ_CALC = Source(
    "Bizportal, the 102 calculator",
    "https://www.bizportal.co.il/additives/324/options-rsu-tax-2026.html",
)
_HOZER = Source("hozer.co.il, section 102", "https://hozer.co.il/section-102")
_ISRAELTAX = Source(
    "israeltax.org, options under 102",
    "https://israeltax.org/he/mas-khavarot/startapim/optsiout-102.php",
)
_VTAX_RSU = Source(
    "vtaxlaw, options and RSU",
    "https://www.vtaxlaw.co.il/practice-areas/income-tax-international/"
    "options-taxation-executive-compensation",
)
_VTAX_BRACKETS = Source(
    "vtaxlaw, the 2026 brackets",
    "https://www.vtaxlaw.co.il/insights/tax-regulation-news/income-tax-brackets",
)
_OVER_VASHAV = Source(
    "over-vashav, RSU: the period from the grant",
    "https://over-vashav.co.il/blog/rsu-optzyot-hightech-mas",
)
_XNES = Source("xnes, 102 tax rulings", "https://www.xnes.co.il/esop/taxdecisions/")
_CAPITAX_TRUSTEE = Source(
    "capitax, the deposit with the trustee", "https://www.capitax.co.il/content/2/827"
)
_CAPITAX_NII = Source(
    "capitax, National Insurance next to 102", "https://www.capitax.co.il/content/2/2622"
)
_RAPOPORT = Source(
    "Rapoport, 102 and National Insurance (Mizrahi-Tefahot v. NII)",
    "http://www.rapoport.co.il/%D7%94%D7%9B%D7%A0%D7%A1%D7%94-%D7%9E%D7%9E%D7%99%D7%9E%D7%95%D7%A9-"
    "%D7%90%D7%95%D7%A4%D7%A6%D7%99%D7%95%D7%AA-%D7%9C%D7%A2%D7%95%D7%91%D7%93%D7%99%D7%9D-"
    "%D7%9E%D7%9B%D7%97-%D7%A1%D7%A2%D7%99%D7%A3-102-%D7%94%D7%99%D7%A9%D7%9F-%D7%90%D7%99%D7%A0"
    "%D7%94-%D7%97%D7%99%D7%99%D7%91%D7%AA-%D7%91%D7%93%D7%9E%D7%99-%D7%91%D7%99%D7%98%D7%95%D7%97"
    "-%D7%9C%D7%90%D7%95%D7%9E%D7%99--%D7%91%D7%A0%D7%A7-%D7%9E%D7%96%D7%A8%D7%97%D7%99-%D7%91%D7%A0"
    "%D7%A7-%D7%98%D7%A4%D7%97%D7%95%D7%AA-%D7%A0-%D7%94%D7%9E%D7%95%D7%A1%D7%93-%D7%9C%D7%91%D7%99"
    "%D7%98%D7%95%D7%97-%D7%9C%D7%90%D7%95%D7%9E%D7%99.htm",
)
_KPMG = Source(
    "KPMG Israel, taxing equity rewards",
    "https://kpmg.co.il/media/jokh1imp/"
    "%D7%9E%D7%99%D7%A1%D7%95%D7%99-%D7%AA%D7%92%D7%9E%D7%95%D7%9C%D7%99%D7%9D-"
    "%D7%94%D7%95%D7%A0%D7%99%D7%99%D7%9D_%D7%9E%D7%A2%D7%95%D7%A6%D7%91.pdf",
)
_NASPP_PITFALLS = Source(
    "NASPP, section 102 pitfalls",
    "https://www.naspp.com/blog/israel-section-102--equity-plan-pitfalls-to-avoid",
)
_NASPP_HIRING = Source(
    "NASPP, hiring in Israel",
    "https://www.naspp.com/blog/hiring-in-israel--how-section-102-shapes-equity-compensation",
)
_RSU_CALC = Source("rsu-calculator.com, the guide", "https://www.rsu-calculator.com/guide")
_CHESHBONAI = Source("cheshbonai, the surtax", "https://cheshbonai.co.il/glossary/surtax")
_DAILY = Source(
    "dailymagazine, the 2026 brackets", "https://dailymagazine.co.il/income-tax-brackets-2026/"
)
_USC_423 = Source("26 U.S.C. section 423", "https://uscode.house.gov/us/usc/t26/s423/")
_FINDLAW = Source(
    "Findlaw, designing a section 423 ESPP",
    "https://corporate.findlaw.com/corporate-governance/"
    "designing-and-implementing-a-section-423-espp.html",
)

#: General guides, cited by a rule no source's title covers.
_GENERAL = (_KPMG, _NASPP_HIRING)

RULES: tuple[EquityRule, ...] = (
    EquityRule(
        "split_work",
        "Section 102(b)(3), a listed company, the capital track with a trustee: the work-income "
        "part of a sale is the average price of the 30 trading days before the grant, less what "
        "was paid; it is taxed at the marginal rate and capped by the actual gain",
        (_BIZ_CALC, _HOZER, _ISRAELTAX, _VTAX_RSU),
        verified=False,
    ),
    EquityRule(
        "split_capital",
        "The rest of the gain is a capital gain at 25 % (30 % for a holder of 10 % or more: "
        "recorded, not modelled)",
        (_BIZ_CALC, _VTAX_RSU),
        verified=False,
        choice="A holder of 10 % or more is out of scope: the model keeps 25 % and says so "
        "(the user, 2026-12-05)",
        see=("capital_gains.rate",),
    ),
    EquityRule(
        "surtax",
        "The surtax: 3 % above 721,560 a year on both parts, and 2 % more on the capital part "
        "only (capital income); the threshold is frozen in 2025 to 2027",
        (_CHESHBONAI,),
        verified=False,
        see=("capital_gains.surtax", "vehicles.study_frozen"),
    ),
    EquityRule(
        "rsu_work",
        "An RSU is not paid for, so its work-income part is the grant's value: the average of "
        "the 30 trading days before the grant",
        (_VTAX_RSU, _OVER_VASHAV, _RSU_CALC),
        verified=False,
    ),
    EquityRule(
        "espp_work",
        "An ESPP's discount is always work income, in the 102 trustee track too",
        _GENERAL,
        verified=False,
        choice="Measured against the price on the purchase day, less the price paid: the whole "
        "discount, the lookback's gain included; the 30-day average before the offering start "
        "is an option on the form (the user, 2026-12-04, ES_PLAN answer 9)",
    ),
    EquityRule(
        "holding_period",
        "The trustee holds the shares 24 months from the grant or the deposit; the sources "
        "disagree on the start (the grant, the deposit, the end of the grant's tax year, and "
        "for an ESPP the offering start or the plan's end)",
        (_CAPITAX_TRUSTEE, _OVER_VASHAV, _HOZER, _NASPP_PITFALLS),
        verified=False,
        choice="An ESPP's 24 months run from the purchase day, when the shares are deposited "
        "with the trustee, the offering start an option (the user, 2026-12-04, ES_PLAN answer "
        "3); an RSU's from the grant",
    ),
    EquityRule(
        "early_sale",
        "A sale or a withdrawal from the trustee before the holding period ends makes the whole "
        "gain work income",
        (_BIZ_EARLY, _NASPP_PITFALLS),
        verified=False,
        choice="The whole gain over the price paid, at the marginal rate; a loss is offset at "
        "the capital rate (the user, 2026-12-05)",
    ),
    EquityRule(
        "tax_event",
        "The tax event is the earlier of the sale and the transfer from the trustee; the "
        "trustee or the employer withholds at the sale, so this track pays no tax at the vest",
        (_CAPITAX_TRUSTEE, _HOZER),
        verified=False,
    ),
    EquityRule(
        "capital_loss",
        "A capital loss offsets only capital income (capital gains, and the same year's "
        "dividends and interest taxed at up to 25 %), never the work-income part",
        _GENERAL,
        verified=False,
        choice="A lot's loss is offset at the capital rate (the user, 2026-12-04)",
        see=("capital_gains.set_off",),
    ),
    EquityRule(
        "ni_health",
        "The capital part pays no National Insurance or health tax (rulings on the old section "
        "102: Mizrahi-Tefahot v. NII, 'Haggai Katz'); on the work-income part and on an early "
        "sale the sources disagree",
        (_CAPITAX_NII, _RAPOPORT),
        verified=False,
        choice="Charged on the work-income part by default, a choice on the form; never on the "
        "capital part (the user, 2026-12-04, ES_PLAN answer 5)",
    ),
    EquityRule(
        "track_3i",
        "An ESPP outside section 102 (section 3(i), or through the payroll): the discount is "
        "salary on the purchase day, and the gain from there is a capital gain",
        _GENERAL,
        verified=False,
        choice="The 102 capital track with a trustee by default, 3(i) an option (the user, "
        "2026-12-04, ES_PLAN answer 2)",
    ),
    EquityRule(
        "foreign_share",
        "A share in a foreign currency: the sources disagree whether the gain is in dollars, "
        "nominal shekels or real shekels",
        _GENERAL,
        verified=False,
        choice="The capital part as M4 taxes a foreign share, a weak currency's loss 0 (the "
        "user, 2026-12-04, ES_PLAN answer 10); the work-income part in shekels at the sale "
        "day's rate, the purchase or grant day's an option (the user, 2026-12-05)",
        see=("capital_gains.currency_index",),
    ),
    EquityRule(
        "brackets_2026",
        "Monthly brackets, 2026: 10 % to 7,010, 14 % to 10,060, 20 % to 19,000, 31 % to "
        "25,100, 35 % to 46,690, 47 % to 60,130, then the surtax (50 %); the 20 % and 31 % "
        "brackets were widened for 2026",
        (_VTAX_BRACKETS, _DAILY),
        verified=False,
    ),
    EquityRule(
        "credit_point",
        "A credit point is worth 242 a month in 2026 (frozen)",
        (_VTAX_BRACKETS, _DAILY),
        verified=False,
    ),
    EquityRule(
        "us_423",
        "A US section 423 plan: a discount of at most 15 %, an offering of at most 27 months, "
        "purchases of at most $25,000 a calendar year valued at the offering start, and a "
        "qualifying disposition more than 24 months after the offering start and 12 after the "
        "purchase (the US tax amounts are not modelled)",
        (_USC_423, _FINDLAW),
        verified=False,
    ),
)
