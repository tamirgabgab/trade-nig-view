"""Israel's income tax on an employee's year (ES1, ADR 0106): the brackets less credit points,
the surtax on work and on capital income, and the employee's National Insurance and health
contributions. Defaults to start from, not tax advice.

The numbers of 2022 to 2026 are copied from official tables (``YEARS``, each with its sources):
the Israel Tax Authority's monthly withholding booklets, and the National Insurance Institute's
rates and income limits. ES7 compared every cell with them (ADR 0275), and read what ``RULES`` say
in official documents; the model's own choices are in their ``choice``.

**A year.** With :math:`B` the year's bracket table (annual slices :math:`[l_i, u_i)` at rate
:math:`r_i`), :math:`p` credit points worth :math:`c` a month, work income :math:`W` (the
taxable salary :math:`S` plus a one-time work-income amount :math:`X`, a 102 sale's work part)
and capital income :math:`K`:

.. math::
    T_{\\text{income}} = \\max\\Big(\\sum_i r_i (\\min(W, u_i) - l_i)^+ - 12\\,p\\,c,\\ 0\\Big)

    T_{\\text{surtax}} = s\\,(W + K - H)^+ + s_K\\,(K - H)^+

where :math:`H` is the surtax threshold, :math:`s` = 3% and :math:`s_K` = 2% (from 2025): capital
income counts against :math:`H` by itself, the Tax Authority's wording (the user's decision,
2026-12-22; ADR 0106). ``capital_on_top`` is the other reading, the capital as the top slice of the
year: :math:`s_K\\,\\min(K, (W + K - H)^+)`, never less.
The capital part itself pays ``CAPITAL_RATE`` (25%).

**National Insurance and health** on a month's wage :math:`m`, with the reduced rate :math:`a`
up to :math:`R` and the full rate :math:`b` up to the ceiling :math:`C`:

.. math::
    N(m) = a \\min(m, R) + b\\,\\big(\\min(m, C) - R\\big)^+

By month (the default), eleven months of :math:`S/12` and the sale month of :math:`S/12 + X`;
by year, :math:`N` with :math:`12R` and :math:`12C` on :math:`S + X`. An extra payment of 25% of
the minimum wage or more is spread over the month it is paid in and the 11 before it
(``insurance_month``), so by year is the one for a sale of shares (``equity_lots``; a calendar year
stands for those twelve months), and by month the one for a few shekels more of a wage.

**Years.** Before 2022 the 2022 table; 2027 is 2026's (the law froze the amounts in 2025-2027);
from 2028 every amount moves by the CPI from 1 January 2027, without catching up the frozen years.
National Insurance was not frozen: its amounts move from 2026's. ``index`` gives a year's
1 January CPI; without one, an assumed 2% a year.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

from app.models.equity import ASSUMED_CPI_PCT
from app.planner.equity_rules import (
    CAPITAL_RATE,
    READ,
    EquityRule,
    Source,
    ordinance,
)
from app.planner.home import Bracket, bracket_tax

#: A resident man's credit points (the 2022 booklet, chapter 7: a single man, 2.25).
DEFAULT_POINTS = 2.25
FIRST_YEAR = 2022
#: The last year whose income-tax amounts are known: 2026's, frozen through 2027 by law.
FROZEN_UNTIL = 2027
#: The last year whose National Insurance amounts are known.
INSURANCE_KNOWN = 2026

_BOOKLET = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/"
    "generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-{}.pdf"
)
_NII_LIMITS = Source(
    "National Insurance Institute, minimum and maximum income and the reduced-rate ceiling, "
    "an employee",
    "https://www.btl.gov.il/Mediniyut/GeneralData/rates_1954_2007/Hachnasa/Pages/Sahir_Maasik.aspx",
)
_NII_RATES = Source(
    "National Insurance Institute, rates as a % of income, an employee of insurance age",
    "https://www.btl.gov.il/Mediniyut/GeneralData/rates_1954_2007/"
    "%d7%a9%d7%99%d7%a2%d7%95%d7%a8%20%d7%93%d7%9e%d7%99%20%d7%94%d7%91%d7%99%d7%98%d7%95%d7%97"
    "%20%d7%9b%d7%90%d7%97%d7%95%d7%96%20%d7%9e%d7%94%d7%94%d7%9b%d7%a0%d7%a1%d7%94/Pages/"
    "default.aspx",
)
_NII_2026 = Source(
    "National Insurance Institute, rates for employees (2026)",
    "https://www.btl.gov.il/Insurance/Rates/Pages/"
    "%d7%9c%d7%a2%d7%95%d7%91%d7%93%d7%99%d7%9d%20%d7%a9%d7%9b%d7%99%d7%a8%d7%99%d7%9d.aspx",
)


def _booklet(year: int) -> Source:
    return Source(f"Israel Tax Authority, the {year} withholding booklet", _BOOKLET.format(year))


@dataclass(frozen=True, slots=True)
class TaxYear:
    year: int
    #: Annual slices, rising, the last unbounded.
    brackets: tuple[Bracket, ...]
    #: One credit point, a month.
    credit_point: float
    #: The surtax's annual threshold and rates (section 121B).
    surtax_threshold: float
    surtax_rate: float
    capital_surtax_rate: float
    #: An employee's National Insurance and health, together: monthly limits and rates.
    reduced_up_to: float
    ceiling: float
    reduced_rate: float
    full_rate: float
    sources: tuple[Source, ...]
    #: Required, no default: every cell was compared with its sources.
    verified: bool
    read: str = READ


def _brackets(*bounds: float) -> tuple[Bracket, ...]:
    rates = (0.10, 0.14, 0.20, 0.31, 0.35)
    return (*(Bracket(b, r) for b, r in zip(bounds, rates, strict=True)), Bracket(None, 0.47))


YEARS: dict[int, TaxYear] = {
    2022: TaxYear(
        2022,
        _brackets(77_400, 110_880, 178_080, 247_440, 514_920),
        223.0,
        663_240.0,
        0.03,
        0.0,
        6_331.0,
        45_075.0,
        0.035,
        0.12,
        (_booklet(2022), _NII_LIMITS, _NII_RATES),
        verified=True,
    ),
    2023: TaxYear(
        2023,
        _brackets(81_480, 116_760, 187_440, 260_520, 542_160),
        235.0,
        698_280.0,
        0.03,
        0.0,
        7_122.0,
        47_465.0,
        0.035,
        0.12,
        (_booklet(2023), _NII_LIMITS, _NII_RATES),
        verified=True,
    ),
    2024: TaxYear(
        2024,
        _brackets(84_120, 120_720, 193_800, 269_280, 560_280),
        242.0,
        721_560.0,
        0.03,
        0.0,
        7_522.0,
        49_030.0,
        0.035,
        0.12,
        (_booklet(2024), _NII_LIMITS, _NII_RATES),
        verified=True,
    ),
    # January 2025's full rate was 12.16%; the year takes the 12.17% of February on.
    2025: TaxYear(
        2025,
        _brackets(84_120, 120_720, 193_800, 269_280, 560_280),
        242.0,
        721_560.0,
        0.03,
        0.02,
        7_522.0,
        50_695.0,
        0.0427,
        0.1217,
        (_booklet(2025), _NII_LIMITS, _NII_RATES),
        verified=True,
    ),
    2026: TaxYear(
        2026,
        _brackets(84_120, 120_720, 228_000, 301_200, 560_280),
        242.0,
        721_560.0,
        0.03,
        0.02,
        7_703.0,
        51_910.0,
        0.0427,
        0.1217,
        (_booklet(2026), _NII_2026, _NII_RATES),
        verified=True,
    ),
}

_NII_EXTRA = Source(
    "National Insurance Institute, how an extra payment is counted in the income test",
    "https://www.btl.gov.il/benefits/old_age/Conditions_of_eligibility/Pages/HacnasaZikna.aspx",
)
_POSITION_5 = Source(
    "Israel Tax Authority, reportable position 05/2025, 6",
    "https://www.gov.il/BlobFolder/policy/report-positions-05-2025/he/"
    "IncomeTax_report-positions-05-2025.pdf",
)

#: What the engine applies beside the tables, and its own choices.
RULES: tuple[EquityRule, ...] = (
    EquityRule(
        "taxable_income",
        "The brackets apply to the year's taxable income",
        (_booklet(2026),),
        verified=True,
        choice="The engine is given the taxable work income: pension deposits' credits and "
        "deductions are out of scope (the user, 2026-12-05)",
    ),
    EquityRule(
        "credit_points",
        "A resident single man has 2.25 credit points, a woman 2.75; children, a degree and a "
        "town add more",
        (_booklet(2022),),
        verified=True,
        choice="A field, 2.25 by default (the user, 2026-12-05)",
    ),
    EquityRule(
        "capital_surtax",
        "From 2025, 2% more on taxable income from capital sources above the surtax threshold",
        (_booklet(2025), _POSITION_5, ordinance("section 121B")),
        verified=True,
        choice="Capital income counts against the threshold by itself, the Tax Authority's "
        "wording, not as the top slice of the year (the user, 2026-12-22)",
    ),
    EquityRule(
        "insurance_month",
        "National Insurance and health are charged on a month's wage up to that month's ceiling. "
        "An extra payment under 25% of the minimum wage joins the month it is paid in; a larger "
        "one is divided by 12 and joins that month and the 11 before it",
        (_NII_2026, _NII_LIMITS, _NII_EXTRA),
        verified=True,
        choice="A sale of shares is measured against the calendar year's twelve ceilings, which "
        "stands for the twelve months that end with it",
    ),
    EquityRule(
        "years",
        "The income-tax amounts were frozen on 1 January 2025 to 2027; National Insurance's "
        "ceiling moves each January",
        (_booklet(2026), _NII_2026),
        verified=True,
        choice="2022-2026 from the tables, 2027 as 2026, then the CPI from 1 January 2027 "
        "without catching up (as M8's ceilings); without a CPI path an assumed 2% a year; "
        "before 2022 the 2022 table (the user, 2026-12-05)",
    ),
)


def assumed(pct: float = ASSUMED_CPI_PCT) -> Callable[[int], float]:
    """A 1 January CPI rising ``pct`` % a year (2026 = 1), for the years no index gives
    (Settings > Equity's assumed CPI, DEF9)."""
    rate = pct / 100

    def index(year: int) -> float:
        return (1.0 + rate) ** (year - INSURANCE_KNOWN)

    return index


#: The CPI's yearly rise when no index is given: ``ASSUMED_CPI_PCT``.
assumed_index = assumed()


def tax_year(year: int, index: Callable[[int], float] = assumed_index) -> TaxYear:
    """The table of ``year`` (the module docstring's rule for the years)."""
    if year < FIRST_YEAR:
        return replace(YEARS[FIRST_YEAR], year=year)
    if year in YEARS:
        return YEARS[year]
    base = YEARS[INSURANCE_KNOWN]
    tax = index(year) / index(FROZEN_UNTIL) if year > FROZEN_UNTIL else 1.0
    insurance = index(year) / index(INSURANCE_KNOWN)
    return replace(
        base,
        year=year,
        brackets=tuple(
            Bracket(None if b.up_to is None else b.up_to * tax, b.rate) for b in base.brackets
        ),
        credit_point=base.credit_point * tax,
        surtax_threshold=base.surtax_threshold * tax,
        reduced_up_to=base.reduced_up_to * insurance,
        ceiling=base.ceiling * insurance,
    )


def insurance_month(wage: float, t: TaxYear, months: float = 1.0) -> float:
    """National Insurance and health on ``wage`` earned over ``months`` (limits scaled)."""
    reduced = t.reduced_up_to * months
    return t.reduced_rate * min(wage, reduced) + t.full_rate * max(
        min(wage, t.ceiling * months) - reduced, 0.0
    )


@dataclass(frozen=True, slots=True)
class Tax:
    income: float
    capital: float
    surtax: float
    insurance: float

    @property
    def total(self) -> float:
        return self.income + self.capital + self.surtax + self.insurance


def year_tax(
    salary: float,
    t: TaxYear,
    *,
    one_time: float = 0.0,
    capital: float = 0.0,
    points: float = DEFAULT_POINTS,
    capital_on_top: bool = False,
    by_month: bool = True,
) -> Tax:
    """The year's tax on a taxable ``salary``, a ``one_time`` work-income amount paid in one
    month, and ``capital`` income (all annual, >= 0; a loss is set off before, M4's)."""
    if min(salary, one_time, capital) < 0.0:
        raise ValueError("salary, one_time and capital must be >= 0")
    work = salary + one_time
    above = max(work + capital - t.surtax_threshold, 0.0)
    capital_above = (
        min(capital, above) if capital_on_top else max(capital - t.surtax_threshold, 0.0)
    )
    if by_month:
        month = salary / 12.0
        insurance = 11.0 * insurance_month(month, t) + insurance_month(month + one_time, t)
    else:
        insurance = insurance_month(work, t, 12.0)
    return Tax(
        income=max(bracket_tax(work, t.brackets) - 12.0 * points * t.credit_point, 0.0),
        capital=CAPITAL_RATE * capital,
        surtax=t.surtax_rate * above + t.capital_surtax_rate * capital_above,
        insurance=insurance,
    )


def added_tax(
    salary: float,
    t: TaxYear,
    *,
    one_time: float = 0.0,
    capital: float = 0.0,
    base_capital: float = 0.0,
    points: float = DEFAULT_POINTS,
    capital_on_top: bool = False,
    by_month: bool = True,
) -> Tax:
    """What ``one_time`` work income and ``capital`` income add to the tax of a year with
    ``salary`` and ``base_capital``: each part the difference of the two years."""

    def tax(one: float, cap: float) -> Tax:
        return year_tax(
            salary,
            t,
            one_time=one,
            capital=cap,
            points=points,
            capital_on_top=capital_on_top,
            by_month=by_month,
        )

    before, after = tax(0.0, base_capital), tax(one_time, base_capital + capital)
    return Tax(
        after.income - before.income,
        after.capital - before.capital,
        after.surtax - before.surtax,
        after.insurance - before.insurance,
    )
