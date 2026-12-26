"""Savings vehicles beside the market account (M5, ADR 0096): an employee's study fund (keren
hishtalmut) and an investment provident fund (kupat gemel lehashkaa), on the account's own
deposits, mix and buy prices. Defaults to start from, not advice.

Every number and rule below is from an official Israeli document (``FACTS``, each with its source
and the day it was read; ES7 read the Income Tax Ordinance too, ADR 0275); those no official
source confirmed are ``verified=False`` and are said on screen.

**The ceiling.** A calendar year's deposits fill its ceiling first come, first in, and a deposit
that crosses it is split on its own day. A ceiling moves on 1 January by the CPI of the year
before, :math:`c_y = c_{y-1} \\, I(\\text{1 Jan } y) / I(\\text{1 Jan } y-1)`, from the 2026
preset both ways, except on a frozen 1 January: the law froze the study fund's for 2025-2027
(``FROZEN``), and the model assumes indexation resumes in 2028 from the frozen amount, without
catching up. The index is flat beyond its ends, so a path that starts after 1 January of its first
year (a drawn world has no index before its first day) moves that year from its first day.

**Inside a fund** nothing is taxed on the way: dividends are reinvested whole (less a tax withheld
abroad, which a fund pays too), a rebalance is not a sale, and the management fee :math:`\\mu` a
year is taken monthly as in the account. Every part holds the account's mix, bought at the
account's own prices on the same days, and is rebalanced when the account is. At the end, with
:math:`V` a part's value and :math:`D_j` its deposits on days :math:`t_j`:

- study fund, within the ceiling: exempt (6 years after its first deposit; before that its money
  is locked, said on screen);
- study fund, above it, a separate part: the real gain (section 3(e4)(1)) as the provident fund's
  below; with Settings > Tax's strict choice (``nominal``), as before ES7,
  :math:`\\tau \\max(V - \\sum_j D_j, 0)`;
- provident fund, a lump sum: :math:`\\tau \\max(V - \\sum_j D_j I_{\\text{end}} / I_{t_j}, 0)` (the
  real gain); as an annuity (from 60): no tax;
- provident fund, above its ceiling: the market account's, with its own fees and taxes.

The tax is on what the member takes out less what was put in, so the fees a fund took lower it;
the market account's end tax, which counts the units its fees sold as sales, is not used here.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date
from enum import StrEnum
from typing import TYPE_CHECKING

import numpy as np

from app.models.bars import FloatArray, IntArray
from app.models.planner import GAINS_TAX_PCT
from app.planner.deposits import Deposit, add_months, day_number
from app.planner.fills import FillMode
from app.planner.inflation import CpiPath
from app.planner.market import (
    AssetData,
    Fees,
    FillSpec,
    MarketResult,
    Taxes,
    TaxTiming,
    run_market,
)
from app.planner.xirr import xirr

if TYPE_CHECKING:
    from app.planner.deposit_rules import Glide

AS_OF = "2026-12-03"
#: The presets are 2026's: a ceiling moves with the CPI from this day.
CEILING_DAY = date(2026, 1, 1)
#: A study fund's benefited money is exempt this many years after its first deposit.
LOCK_YEARS = 6


class Kind(StrEnum):
    STUDY_FUND = "study_fund"
    PROVIDENT_FUND = "provident_fund"


#: The 1 January updates the law skipped (the 2026 withholding booklet: "frozen for 2025 to 2027").
FROZEN: dict[Kind, tuple[int, ...]] = {Kind.STUDY_FUND: (2025, 2026, 2027)}


@dataclass(frozen=True, slots=True)
class Vehicle:
    kind: Kind
    #: A calendar year's ceiling, in 2026 shekels.
    ceiling: float
    #: A year, from the balance.
    management: float
    #: From each deposit.
    deposit_fee: float = 0.0
    #: On the taxed gain of a withdrawal.
    gains_tax: float = GAINS_TAX_PCT / 100
    #: A study fund's gain above its ceiling is the nominal one (the strict choice, ES7), not the
    #: real one.
    nominal: bool = False


@dataclass(frozen=True, slots=True)
class Fact:
    id: str
    fact: str
    source: str
    url: str
    read: str = AS_OF
    #: False: no official source confirmed it (a secondary one, or a choice of the model).
    verified: bool = True


_BOOKLET = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/"
    "generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf"
)
_GUIDE = (
    "https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/"
    "Guides_IncomeTax_da-2025.pdf"
)
_MOF_STUDY = (
    "https://www.gov.il/BlobFolder/dynamiccollectorresultitem/review-15102025/he/"
    "reviews-and-publishes_review-15102025.pdf"
)
_MOF_SAVINGS = "https://www.gov.il/BlobFolder/news/press_13022025/he/press_13022025_file.pdf"
_CMA_2016 = (
    "https://www.gov.il/BlobFolder/reports/head-of-the-authority-reports/he/"
    "Home_memone-reports_2016_report2016_chapter1.pdf"
)
_CSC_2026 = (
    "https://www.gov.il/BlobFolder/reports/pension-insurance-2026-csc/he/"
    "pension-insurance-csc-2026.pdf"
)
_CSC_GUIDE = (
    "https://www.gov.il/BlobFolder/generalpage/retirement_guides/he/"
    "retirement_guide_11_edition_january_2026.pdf"
)
_DIRECTIVE_2020 = (
    "https://www.gov.il/BlobFolder/dynamiccollectorresultitem/employers-050820/he/"
    "IncomeTax_IncomeTaxEmployersInfo_employer_info_050820-1.pdf"
)
_CIRCULAR_2013 = (
    "https://www.gov.il/BlobFolder/policy/income-tax-professional-inst-02-2013/he/"
    "Policy_IncomeTaxInst_hoz02-2013.pdf"
)
_LAW = "https://www.btl.gov.il/Laws1/02_0103_000000.pdf"
#: The Ordinance was read on this day (ES7).
LAW_READ = "2026-12-26"
#: The withdrawals' rules (M6) were read on this day.
WITHDRAWALS_READ = "2026-12-04"

FACTS: tuple[Fact, ...] = (
    Fact(
        "study_exempt",
        "An employee's study-fund withdrawal, with the gains of the benefited deposit, is exempt "
        "6 years after the first payment (3 at retirement age or for studies)",
        "Israel Tax Authority, the 2025 annual-return guide, the exemptions table, section 9(16a)",
        _GUIDE,
    ),
    Fact(
        "study_ceiling",
        "18,854 a year: 7.5% (employer) and 2.5% (employee) of the 188,544 salary ceiling",
        "Israel Tax Authority, the 2026 withholding booklet (188,544); the Ministry of Finance's "
        "chief economist, October 2025 (18,854)",
        _MOF_STUDY,
    ),
    Fact(
        "study_frozen",
        "The indexed amounts are frozen for 2025 to 2027: no update on those 1 Januaries",
        "Israel Tax Authority, the 2026 withholding booklet",
        _BOOKLET,
    ),
    Fact(
        "study_above",
        "Gains on deposits above the ceiling are a separate part, interest income taxed at no "
        "more than 25%, and the part of them equal to the deposits' linkage differences is not "
        "interest but linkage differences: the real gain is taxed. A strict choice in Settings > "
        "Tax takes the nominal gain (the user, 2026-12-26)",
        "The Income Tax Ordinance, section 3(e4)(1), the National Insurance Institute's copy; the "
        "25%: Israel Tax Authority, the 2025 annual-return guide, section 15",
        _LAW,
        LAW_READ,
    ),
    Fact(
        "study_fee",
        "Study funds' average fee: 0.55% of the balance a year (2024)",
        "The Ministry of Finance's chief economist, October 2025, from Gemel-Net",
        _MOF_STUDY,
    ),
    Fact(
        "provident_ceiling",
        "81,711 a year in 2026 (about 81,700 in 2025; secondary sources say 83,641, 2016's "
        "70,000 indexed)",
        "The Civil Service Commission, January 2026 (81,711); the Ministry of Finance, February "
        "2025 (2025)",
        _CSC_2026,
    ),
    Fact(
        "provident_lump",
        "A provident fund can be withdrawn at any time, with 25% tax on the real gain",
        "Capital Market Authority, the 2016 report, chapter 1",
        _CMA_2016,
    ),
    Fact(
        "provident_annuity",
        "Taken as an annuity after 60 its gains are exempt (the 2016 report says at retirement "
        "age)",
        "The Ministry of Finance, February 2025",
        _MOF_SAVINGS,
    ),
    Fact(
        "provident_fee",
        "Investment provident funds' average fee: 0.64% of the balance (the cap: 1.05%, and 4% "
        "of deposits)",
        "The Ministry of Finance, February 2025",
        _MOF_SAVINGS,
    ),
    Fact(
        "switching",
        "Switching tracks or funds is not a tax event",
        "The Ministry of Finance, February 2025",
        _MOF_SAVINGS,
    ),
    # The withdrawals (M6).
    Fact(
        "study_early",
        "Before its lock a study fund withholds 47% of a withdrawal, and its gains are income not "
        "from personal exertion (31% to 47% in 2026). Not modelled: the employee's own deposits, "
        "already taxed, are not income. The model takes the rate entered on all that both parts "
        "give, more than the law, chosen by the user (2026-12-04)",
        "Israel Tax Authority, the 2026 withholding booklet, chapter 7 (47%); the 2025 "
        "annual-return guide, section 11",
        _BOOKLET,
        WITHDRAWALS_READ,
        verified=False,
    ),
    Fact(
        "study_above_withheld",
        "A study fund withholds 25% on the gains of deposits above the ceiling",
        "Israel Tax Authority, a directive to the study funds, 5 August 2020",
        _DIRECTIVE_2020,
        WITHDRAWALS_READ,
    ),
    Fact(
        "study_above_real",
        "The Ministry of Finance's chief economist reads the exemption as 25% of the real gains "
        "(the nominal gains less the CPI's rise)",
        "The Ministry of Finance's chief economist, October 2025, a footnote",
        _MOF_STUDY,
        WITHDRAWALS_READ,
    ),
    Fact(
        "provident_partial",
        "A partial lump sum pays 25% of its real gain, taken pro rata, the fund's own share of "
        "gain (the user, 2026-12-04). Section 3(e4)(3) of the Ordinance says so of an investment "
        "provident fund in Wikisource's text; the official copy read is older and says it of "
        "another fund only",
        "The Civil Service Commission, the retirement guide, 11th edition, January 2026",
        _CSC_GUIDE,
        WITHDRAWALS_READ,
        verified=False,
    ),
    Fact(
        "provident_lump_after_60",
        "A lump sum pays 25% at any age, after 60 too; a monthly annuity pays none",
        "The Civil Service Commission, January 2026",
        _CSC_2026,
        WITHDRAWALS_READ,
    ),
    Fact(
        "provident_recognized",
        "The gains are exempt under the conditions of section 22(a1) of the provident-funds law "
        "(the 2025 annual-return guide, section 9(18b)), which were not read: whether the annuity "
        "must be paid by a pension fund or an insurer is not confirmed. As an annuity (the user's "
        "choice on the form; a lump sum by default) the model takes every withdrawal from 60 as "
        "untaxed, without an actuarial factor",
        "Israel Tax Authority, circular 2/2013 (a recognized annuity, before the investment "
        "provident fund existed)",
        _CIRCULAR_2013,
        WITHDRAWALS_READ,
        verified=False,
    ),
)

PRESETS: dict[Kind, Vehicle] = {
    Kind.STUDY_FUND: Vehicle(Kind.STUDY_FUND, ceiling=18_854.0, management=0.0055),
    Kind.PROVIDENT_FUND: Vehicle(Kind.PROVIDENT_FUND, ceiling=81_711.0, management=0.0064),
}


@dataclass(frozen=True, slots=True)
class VehicleResult:
    kind: Kind
    #: Every deposit (a provident fund's above its ceiling is in the market account).
    deposited: float
    #: Deposited above the ceiling: a study fund's taxed part, a provident fund's market account.
    above: float
    value: float
    tax: float
    #: Deposit and management fees (and the market account's, for the money above the ceiling).
    fees: float
    #: Withdrawn at the end, as one sum.
    net_value: float
    xirr_net: float | None
    #: A provident fund taken as an annuity: no tax on the fund (None for a study fund).
    annuity_value: float | None = None
    #: A study fund's exempt money is locked until then (None: free on the end day).
    locked_until: date | None = None


def ceilings(
    vehicle: Vehicle,
    cpi: CpiPath,
    years: Sequence[int],
    day: date = CEILING_DAY,
    moved: int = 0,
) -> dict[int, float]:
    """Each year's ceiling (the module docstring): ``vehicle.ceiling`` holds in ``day``'s year,
    and ``moved`` years shift the frozen ones with a plan moved back or forth in history."""
    frozen = {y + moved for y in FROZEN.get(vehicle.kind, ())}
    span = range(min(*years, day.year), max(*years, day.year) + 1)
    level = cpi.at(np.array([day_number(date(y, 1, 1)) for y in span], dtype=np.int64))
    # Each 1 January's step, 1 on a frozen one; the ceiling is their running product.
    step = [
        1.0,
        *(1.0 if y in frozen else level[i] / level[i - 1] for i, y in enumerate(span) if i),
    ]
    running = dict(zip(span, np.cumprod(step).tolist(), strict=True))
    return {y: vehicle.ceiling * running[y] / running[day.year] for y in years}


def split(
    deposits: Sequence[Deposit], ceiling: dict[int, float]
) -> tuple[list[tuple[int, Deposit]], list[tuple[int, Deposit]]]:
    """The deposits within each year's ceiling and above it, each with its row in ``deposits``;
    a deposit that crosses the ceiling is in both, split on its own day."""
    within: list[tuple[int, Deposit]] = []
    above: list[tuple[int, Deposit]] = []
    room = dict(ceiling)
    for j in sorted(range(len(deposits)), key=lambda j: deposits[j].day):
        deposit = deposits[j]
        year = deposit.day.year
        fits = min(deposit.amount, max(room[year], 0.0))
        room[year] -= fits
        if fits > 0:
            within.append((j, replace(deposit, amount=fits)))
        if deposit.amount - fits > 0:
            above.append((j, replace(deposit, amount=deposit.amount - fits)))
    return within, above


@dataclass(frozen=True, slots=True)
class VehicleParts:
    """A vehicle on a plan's deposits, before anything is withdrawn: the fund within its ceiling,
    and the part above it (a study fund's taxed part, or a provident fund's market account), each
    run on the rows of ``deposits`` it got (None: it got none)."""

    vehicle: Vehicle
    within: MarketResult | None
    above: MarketResult | None
    within_rows: list[tuple[int, Deposit]]
    above_rows: list[tuple[int, Deposit]]


def vehicle_parts(
    assets: Sequence[AssetData],
    deposits: Sequence[Deposit],
    end: date,
    account: MarketResult,
    *,
    vehicles: Sequence[Vehicle],
    fees: Fees,
    taxes: Taxes,
    cpi: CpiPath,
    ceiling_cpi: CpiPath,
    ceiling_day: date = CEILING_DAY,
    moved: int = 0,
    glide: Glide | None = None,
) -> list[VehicleParts]:
    """Each vehicle's parts on ``deposits`` (the rows ``account`` was run on, with the market
    account's ``fees`` and ``taxes``), until ``end``. ``cpi`` is the plan's index;
    ``ceiling_cpi`` the same index reaching ``ceiling_day``, the day the ceilings are given on,
    and 1 January of the first year; ``moved``: ``ceilings``'; ``glide``: the account's glide
    path (TY4)."""
    n, k = len(deposits), len(assets)
    # The account's own fills, row by row: every part buys at its prices on its days.
    price = np.array([lot.price for lot in account.lots]).reshape(k, n).T
    bought: IntArray = np.array([lot.day for lot in account.lots], dtype=np.int64).reshape(k, n).T
    # A fund rebalances when the account does; nothing is taxed inside it.
    inside = Taxes(
        gains=0.0,
        dividend=0.0,
        timing=TaxTiming.YEARLY if taxes.rebalance else TaxTiming.END,
        rebalance=taxes.rebalance,
    )
    fill = FillSpec(FillMode.CLOSE)

    def run(
        rows: list[tuple[int, Deposit]], part_fees: Fees, part_taxes: Taxes
    ) -> MarketResult | None:
        if not rows:
            return None
        index = [j for j, _ in rows]
        return run_market(
            assets,
            [d for _, d in rows],
            end,
            fees=part_fees,
            taxes=part_taxes,
            fill=fill,
            cpi=cpi,
            fill_override=price[index],
            buy_days=bought[index],
            glide=glide,
        )

    years = sorted({d.day.year for d in deposits})
    out: list[VehicleParts] = []
    for vehicle in vehicles:
        within, above = split(deposits, ceilings(vehicle, ceiling_cpi, years, ceiling_day, moved))
        fund = Fees(deposit=vehicle.deposit_fee, management=vehicle.management)
        # A provident fund's money above its ceiling waits in the market account.
        extra = (fund, inside) if vehicle.kind is Kind.STUDY_FUND else (fees, taxes)
        out.append(
            VehicleParts(vehicle, run(within, fund, inside), run(above, *extra), within, above)
        )
    return out


def put_in(rows: Sequence[tuple[int, Deposit]]) -> float:
    return sum(d.amount for _, d in rows)


def real_cost(rows: Sequence[tuple[int, Deposit]], cpi: CpiPath, day: int) -> float:
    """What ``rows`` put in, each moved by the CPI from its day to ``day``."""
    if not rows:
        return 0.0
    days = np.array([day_number(d.day) for _, d in rows], dtype=np.int64)
    amounts = np.array([d.amount for _, d in rows])
    return float((amounts * cpi.at(np.array([day])) / cpi.at(days)).sum())


def study_cost(
    vehicle: Vehicle, rows: Sequence[tuple[int, Deposit]], cpi: CpiPath, day: int
) -> float:
    """What a study fund's gain above its ceiling is measured from on ``day``: a fallen index does
    not enlarge the gain, as at every sale (``capital_gains.taxable``)."""
    paid = put_in(rows)
    return paid if vehicle.nominal else max(paid, real_cost(rows, cpi, day))


def _fees(ran: MarketResult | None) -> float:
    return 0.0 if ran is None else ran.deposit_fees + ran.account_fees + ran.commissions


def _value(ran: MarketResult | None) -> float:
    return 0.0 if ran is None else ran.value


def run_vehicles(
    assets: Sequence[AssetData],
    deposits: Sequence[Deposit],
    end: date,
    account: MarketResult,
    *,
    vehicles: Sequence[Vehicle],
    fees: Fees,
    taxes: Taxes,
    cpi: CpiPath,
    ceiling_cpi: CpiPath,
    glide: Glide | None = None,
) -> list[VehicleResult]:
    """Each vehicle on ``deposits`` (the rows ``account`` was run on, with the market account's
    ``fees`` and ``taxes``), withdrawn as one sum on ``end``. ``cpi`` is the plan's index;
    ``ceiling_cpi`` the same index reaching 2026-01-01 and 1 January of the first year, which
    moves the ceilings."""
    end_day = day_number(end)
    flow_days: FloatArray = np.array([day_number(d.day) for d in deposits] + [end_day], float)
    total = np.array([d.amount for d in deposits])

    def net_xirr(net: float) -> float | None:
        return xirr(flow_days, np.append(-total, net))

    results: list[VehicleResult] = []
    for got in vehicle_parts(
        assets,
        deposits,
        end,
        account,
        vehicles=vehicles,
        fees=fees,
        taxes=taxes,
        cpi=cpi,
        ceiling_cpi=ceiling_cpi,
        glide=glide,
    ):
        vehicle, within, above = got.vehicle, got.within_rows, got.above_rows
        rate = vehicle.gains_tax
        if vehicle.kind is Kind.STUDY_FUND:
            tax = rate * max(_value(got.above) - study_cost(vehicle, above, cpi, end_day), 0.0)
            value = _value(got.within) + _value(got.above)
            first = min(d.day for d in deposits)
            unlocked = add_months(first, 12 * LOCK_YEARS)
            results.append(
                VehicleResult(
                    kind=vehicle.kind,
                    deposited=put_in(within) + put_in(above),
                    above=put_in(above),
                    value=value,
                    tax=tax,
                    fees=_fees(got.within) + _fees(got.above),
                    net_value=value - tax,
                    xirr_net=net_xirr(value - tax),
                    locked_until=unlocked if unlocked > end else None,
                )
            )
            continue
        spilled = got.above
        spill_net = 0.0 if spilled is None else spilled.net_value
        # Israel's tax: what a fund or the account loses abroad is out of their values alike.
        spill_tax = (
            0.0 if spilled is None else spilled.tax + spilled.dividend_tax - spilled.foreign_tax
        )
        fund_value = _value(got.within)
        tax = rate * max(fund_value - real_cost(within, cpi, end_day), 0.0)
        net = fund_value - tax + spill_net
        results.append(
            VehicleResult(
                kind=vehicle.kind,
                deposited=put_in(within) + put_in(above),
                above=put_in(above),
                value=fund_value + _value(spilled),
                tax=tax + spill_tax,
                fees=_fees(got.within) + _fees(spilled),
                net_value=net,
                xirr_net=net_xirr(net),
                annuity_value=fund_value + spill_net,
            )
        )
    return results
