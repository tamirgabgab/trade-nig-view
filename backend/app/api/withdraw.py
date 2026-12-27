"""``/api/planner/withdraw`` - a starting capital, money taken every month by a rule, and what
is left (Phase J, ``docs/WITHDRAWAL_PLAN.md``).

The account is the Market tab's (its mix over history, its fees and its tax settings) or grows
by an assumed yearly return. The plan runs three times: at the cost share asked for and at its
two bounds, 0 (everything sold is gain) and 1 (only growth from the start is).

An apartment owned on the first day (J1) joins the balance: ``app.planner.home.run_home`` gives
its cash each month and what its sale would leave, read as "today" (no purchase costs; what is
left of its mortgage as one track).
"""

from __future__ import annotations

import bisect
import datetime as dt
import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.home import MAX_YEAR
from app.api.planner import (
    Accumulated,
    AssetIn,
    FeesIn,
    InflationIn,
    InvalidPlanError,
    MarketOptionIn,
    MarketRequest,
    Percent,
    Reached,
    TaxesIn,
    Used,
    accumulate,
    fees_of,
    filled,
    inflation_spec,
    load_mix,
    reached_at,
    taxes_of,
    used,
    with_equity,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.macro.service import MacroService
from app.models.bars import FloatArray
from app.models.planner import ObjectiveIn, ObjectiveValue
from app.models.settings import Planner
from app.planner.data import FxSeries, Macro, cpi_path
from app.planner.deposits import EPOCH, add_months, day_number
from app.planner.home import HomePlan, RentMode, run_home
from app.planner.home_data import HomeSpec, home_series
from app.planner.inflation import CpiPath
from app.planner.market import AssetData, Fees, Lot, PlanError, TaxBase, Taxes
from app.planner.mortgage import RateKind, Track
from app.planner.notes import Assumption, Noted
from app.planner.objective import monthly
from app.planner.tax_presets import BETTERMENT
from app.planner.withdraw import (
    MAX_PERCENT,
    Cause,
    Grid,
    Home,
    Needs,
    Plan,
    Result,
    Rule,
    Sale,
    assumed_grid,
    forgotten,
    handover,
    run,
    sample,
)
from app.planner.withdraw_study import needed_return, return_matters, reverse, start_worth

router = APIRouter(tags=["planner"])

MAX_MONTHS = 1200
NO_CURRENCY_BASE = (
    'The assumed return is in shekels: the "currency" tax base has no rate to follow, and the '
    "nominal one is used"
)
#: The capital by the law: its real purchases are not known (a Market plan's lots are, CR4).
LAW_POOLED = Assumption(
    "By the law, the capital is one purchase at its average cost: the caps (an index rise larger "
    "than the gain, a fall of the index) are on that average, not on each purchase behind it"
)
#: The loss rules of Settings > Tax the monthly sales follow (RM0): the two that touch a gain.
NO_LOSSES = Assumption(
    "Withdrawals: a month's sales count as one, so a loss among them lowers that month's gain; it "
    "never lowers a later month's tax (Settings > Tax)"
)
NO_CARRY = Assumption(
    "Withdrawals: a loss lowers the tax of later months of its own year only, by the plan's own "
    "dates, on a window of history too (Settings > Tax)"
)
#: A CPI published until less than this many days before the last month date covers the plan.
MONTH_DAYS = 31


#: The largest month's amount a target rule's fields take, in shekels.
MAX_AMOUNT = 1e9


class RuleIn(BaseModel):
    kind: Rule = Rule.FIXED
    amount: float = Field(
        default=0.0, ge=0, description="A fixed rule: net a month, in shekels of the first day"
    )
    indexed: bool = Field(
        default=True, description="A fixed amount, and a target rule's amounts, rise with the CPI"
    )
    percent: float = Field(
        default=0.0,
        ge=0,
        le=100 * MAX_PERCENT,
        description="A percent rule: the share of the account sold a year, a twelfth each month",
    )
    target: float | None = Field(
        default=None,
        ge=0,
        description="A target rule (TY1): the balance aimed at, in shekels of the first day when "
        "indexed; null: the account's value on the first day",
    )
    least: float = Field(
        default=0.0,
        ge=-MAX_AMOUNT,
        le=MAX_AMOUNT,
        description="A target rule: the least a month; below zero, an injection may be asked for",
    )
    most: float | None = Field(
        default=None, ge=0, le=MAX_AMOUNT, description="A target rule: the most a month; null: none"
    )
    cap: float = Field(
        default=0.0, ge=0, le=MAX_AMOUNT, description="A target rule: the most injected a month"
    )
    floor: float = Field(
        default=0.0, ge=0, description="A target rule: a balance below it fails the month"
    )
    monthly: bool = Field(
        default=False, description="A target rule decides every month instead of once a year"
    )
    rate: float = Field(
        default=5.0,
        gt=0,
        le=100,
        description="Guardrails (TY2): the initial rate, % a year of the first day's value",
    )
    rail: float = Field(
        default=20.0, ge=0, le=1_000, description="Guardrails: the rails, % either side of the rate"
    )
    step: float = Field(
        default=10.0, ge=0, lt=100, description="Guardrails: the cut or the raise, % of the amount"
    )
    skip: bool = Field(
        default=True,
        description="Guardrails: no rise with the CPI after a year that lost, above the rate",
    )
    protect: float = Field(
        default=15.0, ge=0, le=100, description="Guardrails: the last years with no cut"
    )
    real_return: float = Field(
        default=3.0, gt=-100, le=100, description="VPW (TY2): the assumed real return, % a year"
    )
    bequest: float = Field(
        default=0.0, ge=0, le=MAX_AMOUNT, description="VPW: left at the end, first-day shekels"
    )
    rise: float = Field(
        default=5.0,
        ge=0,
        le=1_000,
        description="A percent with a floor and a ceiling (TY2): the most its real amount rises, "
        "% a year",
    )
    fall: float = Field(
        default=5.0, ge=0, le=100, description="... and the most it falls, % a year"
    )


class EventIn(BaseModel):
    """A dated need, or money that comes in (TY3)."""

    kind: Literal["spend", "inflow"]
    amount: float = Field(gt=0, le=MAX_AMOUNT, description="In shekels of the first day")
    on: dt.date
    every_years: int = Field(default=0, ge=0, le=100, description="Again every so many; 0: once")
    label: str = Field(default="", max_length=60)


class NeedsIn(BaseModel):
    """Dated needs, money that comes in, a pension and a personal inflation (TY3)."""

    birth: dt.date | None = Field(default=None, description="The date of birth: the pension's age")
    pension: float = Field(
        default=0.0,
        ge=0,
        le=MAX_AMOUNT,
        description="Net a month in shekels of the first day, from the pension's age; it rises "
        "with the CPI",
    )
    pension_age: float = Field(default=67.0, ge=0, le=120)
    extra_pct: float = Field(
        default=0.0,
        ge=-5,
        le=20,
        description="A personal inflation above the CPI, a year: it raises a rule's amount and "
        "the needs",
    )
    events: list[EventIn] = Field(default_factory=list[EventIn], max_length=100)


class ReturnsIn(BaseModel):
    mode: Literal["mix", "assumed"] = Field(
        default="mix", description="The market's mix over history, or an assumed yearly return"
    )
    yearly_pct: float = Field(
        default=5.0, ge=-50, le=100, description="Effective, in nominal shekels (assumed mode)"
    )


class AccountIn(BaseModel):
    """The account's mix, fees and taxes. The mix may be empty: an assumed return does not use
    it."""

    assets: list[AssetIn] = Field(default_factory=list[AssetIn], max_length=60)
    use_fx: bool = Field(default=True, description="Convert dollar assets by the USD/ILS rate")
    fx_source: Literal["boi", "yahoo"] | None = Field(
        default=None,
        description="The dollar rate's source (DEF5): the Bank of Israel's (Yahoo after its last "
        "day) or Yahoo's; null: before DEF5 (Yahoo's), so a saved plan does not move",
    )
    fees: FeesIn = FeesIn()
    taxes: TaxesIn = TaxesIn()


class HomeIn(BaseModel):
    """An apartment owned on the first day."""

    value: float = Field(gt=0, description="Its value on the first day, in shekels")
    growth: Literal["assumed", "index"] = Field(
        default="assumed", description="An assumed yearly rate, or the national dwelling index"
    )
    growth_pct: float = Field(default=3.0, ge=-20, le=30, description="Yearly, assumed mode")
    use: Literal["live", "rent_out"] = Field(
        default="live", description="Lived in (no cash), or rented out"
    )
    rent: float = Field(default=0.0, ge=0, description="A month, in shekels of the first day")
    vacancy_pct: Percent = 4.0
    rent_tax_pct: Percent = 10.0
    maintenance_pct: float = Field(default=0.5, ge=0, le=10, description="Of the value, a year")
    insurance: float = Field(default=1_500.0, ge=0, description="A year; follows the CPI")
    loan: float = Field(default=0.0, ge=0, description="What is left of its mortgage")
    loan_rate_pct: float = Field(default=4.0, ge=0, le=30, description="Fixed, a year")
    loan_months: int = Field(default=180, ge=1, le=600, description="Payments left")
    loan_linked: bool = Field(default=False, description="Linked to the CPI")
    role: Sale = Sale.KEPT
    sell_after_months: int = Field(default=120, ge=1, le=MAX_MONTHS, description="On a date")
    selling_pct: Percent = 2.4
    early_repayment_pct: Percent = 0.0
    betterment: Literal["single_home", "full"] = Field(
        default="single_home",
        description="A single home, exempt up to the ceiling; or 25% of the real gain",
    )
    cost: float | None = Field(
        default=None, gt=0, description="What it cost, in shekels of the day it was bought"
    )
    bought: dt.date | None = None


class WithdrawRequest(BaseModel):
    start: dt.date
    months: int = Field(ge=1, le=MAX_MONTHS)
    capital: float = Field(
        ge=0, description="The account's value on the first day (zero only with an apartment)"
    )
    cost_share_pct: Percent = Field(
        default=50.0, description="The share of the capital that is cost; the rest is gain"
    )
    bought: dt.date | None = Field(
        default=None,
        description=(
            "The average day the capital was bought: its cost is linked from then (null: from the "
            "first day). Unused on the nominal tax base and with a Market plan's own lots"
        ),
    )
    rule: RuleIn
    returns: ReturnsIn = ReturnsIn()
    market: AccountIn = Field(
        default_factory=AccountIn,
        description="The mix (unused on an assumed return), the fees and the taxes",
    )
    inflation: InflationIn = InflationIn()
    home: HomeIn | None = None
    needs: NeedsIn | None = None
    objective: ObjectiveIn = Field(
        default_factory=ObjectiveIn, description="What counts as better (TY0)"
    )
    plan: MarketRequest | None = Field(
        default=None,
        description=(
            "The Market tab's plan whose end is the first day: its deposits are the account's "
            "lots, sold first in, first out (the capital, the cost share, the purchase date and "
            "`market` are then not read)"
        ),
    )


class AccumulatedOut(BaseModel):
    """What a Market plan handed over on the first day."""

    deposited: float
    value: float
    cost_share: float = Field(description="Its cost over its value, all lots together")
    first: dt.date = Field(description="The first deposit")
    deposits: int


class WithdrawSummary(BaseModel):
    cost_share: float
    taken: float = Field(description="Net, all months")
    taken_real: float = Field(description="In shekels of the first day")
    tax: float
    fees: float = Field(description="Account fees")
    commissions: float
    balance: float = Field(description="The account after the last month")
    balance_real: float
    liquidation: float = Field(
        description="What selling all of it then would leave, the apartment included while held"
    )
    liquidation_real: float
    depleted_month: int | None = Field(
        description="From this month on, no month is paid in full again"
    )
    depleted_on: dt.date | None
    months_paid: int = Field(description="Months paid in full")
    short_months: int = Field(description="Months not paid in full, before the end or not")
    first_short_month: int | None
    first_short_on: dt.date | None
    lowest_net_real: float = Field(description="The lowest month's income, in first-day shekels")
    home_worth: float = Field(description="What the apartment's sale would leave at the end")
    home_cash: float = Field(description="The apartment's cash, all months")
    invested: float = Field(description="Put into the account: rent surplus, the sale, injections")
    injected: float = Field(default=0.0, description="A target rule's money from outside")
    injected_real: float = Field(default=0.0, description="In shekels of the first day")
    injected_pv: float = Field(
        default=0.0, description="Real, discounted at the objective's rate to the first day"
    )
    largest_injection: float = Field(default=0.0, description="The largest month's injection")
    months_injecting: int = 0
    flow_real: float = Field(
        default=0.0, description="Taken less injected, in shekels of the first day"
    )
    spent: float = Field(default=0.0, description="The dated needs paid (TY3)")
    spent_real: float = Field(default=0.0, description="In shekels of the first day")
    home_sold_month: int | None
    home_sold_on: dt.date | None
    home_sale: Cause | None


class WithdrawRow(BaseModel):
    month: int
    date: dt.date
    prices: float = Field(description="The CPI's rise since the first day (1 on it)")
    due: float = Field(description="What a rule of an amount owes the month")
    sold: float
    commission: float
    tax: float
    fee: float
    net: float
    net_real: float
    balance: float
    balance_floor: float = Field(description="At a cost share of 0")
    balance_ceiling: float = Field(description="At a cost share of 1")
    net_floor: float
    net_ceiling: float
    home: float = Field(description="The apartment's worth while it is held")
    home_cash: float
    invested: float
    injected: float = 0.0
    spent: float = 0.0


class WithdrawResponse(Noted):
    start: dt.date
    end: dt.date
    months: int
    summary: WithdrawSummary
    floor: WithdrawSummary | None = Field(description="Null from a plan's lots: the tax is known")
    ceiling: WithdrawSummary | None
    accumulated: AccumulatedOut | None = Field(description="The Market plan behind the lots")
    reversed: WithdrawSummary | None = Field(
        description="The plan with its market months in reverse order (null on an assumed return)"
    )
    rows: list[WithdrawRow] = Field(description="One per month date, the start included")
    objective: ObjectiveValue = Field(description="The plan's value under the objective, real")
    needed_return: Reached | None = Field(
        description="The constant yearly returns with which the withdrawals last to the end, at "
        "this cost share; null: a rule of a share alone, which any return pays"
    )
    used: Used | None = Field(
        default=None, description="The inflation it ran with, from Settings where left out (DEF8)"
    )


def summary_of(
    share: float, result: Result, prices: FloatArray, dates: list[dt.date], discount: float = 0.0
) -> WithdrawSummary:
    """The totals of one run; ``prices`` is the CPI's rise since the first day, ``discount`` the
    real yearly rate the injections are discounted at."""
    months = len(dates) - 1
    depleted = result.depleted
    real = result.net[1:] / prices[1:]
    injected = result.injected / prices
    return WithdrawSummary(
        cost_share=share,
        taken=float(result.net.sum()),
        taken_real=float(real.sum()),
        tax=float(result.tax.sum()),
        fees=float(result.fee.sum()),
        commissions=float(result.commission.sum()),
        balance=float(result.balance[-1]),
        balance_real=float(result.balance[-1] / prices[-1]),
        liquidation=result.liquidation,
        liquidation_real=float(result.liquidation / prices[-1]),
        depleted_month=depleted,
        depleted_on=None if depleted is None else dates[depleted],
        months_paid=months - result.short,
        short_months=result.short,
        first_short_month=result.first_short,
        first_short_on=None if result.first_short is None else dates[result.first_short],
        lowest_net_real=float(real.min()),
        home_worth=float(result.home[-1]),
        home_cash=float(result.home_cash.sum()),
        invested=float(result.invested.sum()),
        injected=float(result.injected.sum()),
        injected_real=float(injected.sum()),
        injected_pv=float((injected / (1.0 + discount) ** (np.arange(months + 1) / 12.0)).sum()),
        largest_injection=float(result.injected.max()),
        months_injecting=int(np.count_nonzero(result.injected > 0)),
        flow_real=float(real.sum() - injected.sum()),
        spent=float(result.spent.sum()),
        spent_real=float((result.spent / prices).sum()),
        home_sold_month=result.home_sold,
        home_sold_on=None if result.home_sold is None else dates[result.home_sold],
        home_sale=result.cause,
    )


def published_rise(bought: dt.date, first: dt.date, macro: Macro) -> tuple[float, bool]:
    """What the published CPI multiplied by from ``bought`` to ``first``, and whether ``first`` is
    past its last value (which is then held)."""
    series = macro.get("cpi").data
    if day_number(bought) < int(series.days[0]):
        starts = dt.date(1970, 1, 1) + dt.timedelta(days=int(series.days[0]))
        raise PlanError(f"The CPI starts on {starts}: the purchase must be after it")
    published = CpiPath(series.days, series.values)
    before, after = published.at(np.array([day_number(bought), day_number(first)]))
    return float(after / before), day_number(first) > int(series.days[-1]) + MONTH_DAYS


def home_cost(start: dt.date, home: HomeIn, macro: Macro) -> tuple[float | None, list[str]]:
    """What the apartment cost in shekels of the first day (None: not given), after checking
    the apartment can be read."""
    if home.loan > home.value:
        raise PlanError("The mortgage left cannot be more than the apartment's value")
    if home.cost is None or home.bought is None:
        if (home.cost is None) != (home.bought is None):
            raise PlanError("What the apartment cost and the day it was bought go together")
        return None, []
    if home.bought > start:
        raise PlanError("The apartment must be bought on or before the first day")
    rise, held = published_rise(home.bought, start, macro)
    notes: list[str] = []
    if held:
        notes.append("The apartment's cost is indexed by the CPI to its last published value")
    return home.cost * rise, notes


def apartment(
    home: HomeIn,
    start: dt.date,
    months: int,
    cpi: CpiPath,
    macro: Macro,
    cost: float | None,
    bought: dt.date | None,
    *,
    strict: bool = False,
    value: FloatArray | None = None,
    linear: bool = True,
) -> tuple[Home, list[str]]:
    """The apartment's cash and worth on the month dates from ``start``, read as "today".
    ``strict`` refuses a series held flat past its data (a window of history); ``value`` is a
    simulated world's dwelling index; ``linear`` off drops the betterment tax's linear rule, which
    depends on the calendar date 2014-01-01 and would tax the windows unevenly."""
    plan = HomePlan(
        start=start,
        months=months,
        price=home.value,
        equity=home.value - home.loan,
        tracks=[
            Track(
                home.loan,
                home.loan_months,
                RateKind.FIXED,
                home.loan_rate_pct / 100,
                home.loan_linked,
            )
        ]
        if home.loan > 0
        else [],
        rent_mode=RentMode.RENT_OUT if home.use == "rent_out" else RentMode.NONE,
        rent=home.rent,
        vacancy=home.vacancy_pct / 100,
        rent_tax=home.rent_tax_pct / 100,
        maintenance=home.maintenance_pct / 100,
        insurance=home.insurance,
        selling=home.selling_pct / 100,
        early_repayment=home.early_repayment_pct / 100,
        betterment=replace(
            BETTERMENT[0 if home.betterment == "single_home" else 1].spec,
            linear=linear,
        ),
        cost=cost,
        bought=bought,
    )
    spec = HomeSpec(
        plan,
        value_mode="historical" if home.growth == "index" else "assumed",
        value_mean=home.growth_pct / 100,
    )
    monthly, warnings = home_series(spec, cpi, macro, strict=strict, value=value)
    result = run_home(plan, monthly)
    cash = result.rent - result.payment - result.costs
    # The engine reads no month after the plan's last: a note on the schedule beyond it is moot.
    beyond = [w for w in warnings if not w.startswith("The schedule after the sale")]
    return Home(cash, result.net_worth, home.role, home.sell_after_months), beyond


@dataclass(frozen=True, slots=True)
class Account:
    """What every run of a request shares: the Market tab's taxes and fees, and its mix (None on
    an assumed return)."""

    taxes: Taxes
    fees: Fees
    mix: list[AssetData] | None
    warnings: list[str]
    #: The shekel rate a dollar asset uses (None: no asset does).
    fx: FxSeries | None = None
    #: What each asset's index multiplied by since the capital was bought (``since_purchase``).
    risen: tuple[float, ...] | None = None


@dataclass(frozen=True, slots=True)
class HandedOver:
    """The Market plan behind a withdrawal plan: its account, its lots as they are handed on
    (taxed as it goes: after the year's tax is paid), their value, their cost over it, and the
    loss it carries."""

    ran: Accumulated
    account: Account
    lots: list[Lot]
    value: float
    cost_share: float
    carried: float = 0.0


def handed_over(
    body: WithdrawRequest,
    plan: MarketRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
) -> HandedOver:
    """Run the Market plan to its end, the withdrawal plan's first day."""
    if body.returns.mode != "mix":
        raise PlanError(
            "A plan's lots are the Market tab's assets: the account cannot grow by an assumed "
            "return"
        )
    if plan.end != body.start:
        raise PlanError("The withdrawals start on the day the Market tab's plan ends")
    notes: list[str] = []
    plan, _ = with_equity(plan, service, macro, universe, notes)
    ran = accumulate(plan, service, macro, universe, last_in=True)
    ran.warnings.extend(n for n in notes if n not in ran.warnings)
    ran.warnings.extend(handover_notes(ran))
    fees, result = fees_of(plan), ran.result
    account = Account(taxes_of(plan), fees, [a.data for a in ran.assets], ran.warnings, ran.fx)
    given = result.handover
    lots, value = (result.lots, result.value) if given is None else (given.lots, given.value)
    # What the Market tab would tax, turned around: the cost of everything it holds.
    # Above 1 when the plan is under water: its loss is carried by the lots.
    cost = (1.0 - fees.sell) * value - sum(lot.gain for lot in lots)
    share = cost / value if value > 0 else 1.0
    return HandedOver(ran, account, lots, value, share, 0.0 if given is None else given.carried)


def tax_assumptions(account: Account, *, capital: bool) -> list[str]:
    """What the monthly sales' tax assumes: loss rules other than the law's, and of a ``capital``
    at a cost share (not a Market plan's own lots) what is not known of its purchases."""
    rules = account.taxes.losses
    notes: list[str] = [LAW_POOLED] if capital and account.taxes.base is TaxBase.LAW else []
    if not rules.set_off:
        notes.append(NO_LOSSES)
    elif not rules.carry:
        notes.append(NO_CARRY)
    return notes


def handover_notes(ran: Accumulated) -> list[str]:
    """What a Market plan's deposit rule and glide path leave to the withdrawals (TY4)."""
    notes: list[str] = []
    if ran.result.sales:
        taken = sum(v for _, v in ran.result.sales)
        notes.append(
            f"Value averaging sold {fmt(taken, 'money', currency='₪')} above its path before "
            "the withdrawals: that money is not in the account handed over"
        )
    if ran.ruled.dipped is not None:
        notes.append("Buy the dip: the cash left went in on the last deposit day")
    if ran.ruled.glide is not None:
        notes.append(
            "The withdrawals keep the mix's weights: the glide path ends on their first day"
        )
    return notes


def check(body: WithdrawRequest) -> None:
    """The rule has what it needs, and the plan ends in a year the calendar reaches."""
    rule = body.rule
    if rule.kind is Rule.FIXED and rule.amount <= 0:
        raise PlanError("A fixed rule needs an amount above zero")
    if rule.kind is Rule.PERCENT and rule.percent <= 0:
        raise PlanError("A percent rule needs a percent above zero")
    if rule.kind is Rule.TARGET and rule.most is not None and rule.least > rule.most:
        raise PlanError("A target rule's least a month cannot be above its most")
    if body.needs is not None and body.needs.pension > 0 and body.needs.birth is None:
        raise PlanError("A pension needs the date of birth: it starts at an age")
    if body.start.year + (body.start.month - 1 + body.months) // 12 > MAX_YEAR:
        raise PlanError(f"Dates after {MAX_YEAR} are not supported")


def account_of(
    body: WithdrawRequest, service: BarService, macro: Macro, universe: Universe, *, mix: bool
) -> Account:
    """The request's account; ``mix`` loads the Market tab's assets with all their history."""
    account = body.market
    # The fee and tax helpers read a market option; a ticker stands in when the mix is empty.
    option = MarketOptionIn(
        assets=account.assets or [AssetIn(symbol="RETURN")],
        use_fx=account.use_fx,
        fx_source=account.fx_source,
        fees=account.fees,
        taxes=account.taxes,
    )
    if not mix:
        return Account(taxes_of(option), fees_of(option), None, [])
    if not account.assets:
        raise PlanError("The mix has no asset: add a ticker, or use an assumed return")
    assets, fx, notes = load_mix(option, service, macro, universe, day_number(body.start))
    return Account(taxes_of(option), fees_of(option), [a.data for a in assets], notes, fx)


def since_purchase(
    body: WithdrawRequest, account: Account, macro: Macro, first: dt.date, *, one: bool = False
) -> Account:
    """The account with what each asset's index multiplied by from the day the capital was bought
    to ``first``, the plan's first day, by what was published: a fact of that day, so it is the same
    on every window and in every world, as the cost share is. ``one``: the market is one modelled
    asset, in shekels (as on an assumed return)."""
    base = account.taxes.base
    if body.bought is None or body.capital <= 0:
        return account
    foreign = [False] if one or account.mix is None else [a.foreign for a in account.mix]
    by_cpi = base is TaxBase.REAL or (base is TaxBase.LAW and not all(foreign))
    by_rate = base in (TaxBase.CURRENCY, TaxBase.LAW) and any(foreign) and account.fx is not None
    if not by_cpi and not by_rate:
        note = "The purchase date changes nothing: on this tax base no index moves the cost"
        return replace(account, warnings=[*account.warnings, note])
    if body.bought > first:
        raise PlanError(f"The capital must be bought on or before the first day, {first}")
    moved: dict[bool, float] = {False: 1.0, True: 1.0}
    said: list[str] = []
    if by_cpi:
        moved[False], held = published_rise(body.bought, first, macro)
        said.append(f"the CPI by {fmt(moved[False] - 1.0, 'fraction')}")
        if held:
            said[-1] += " (to its last published value)"
        if base is TaxBase.REAL:
            moved[True] = moved[False]
    if by_rate and account.fx is not None:
        rates = account.fx.on(np.array([day_number(body.bought), day_number(first)]))
        if not np.all(np.isfinite(rates)):
            starts = dt.date(1970, 1, 1) + dt.timedelta(days=int(account.fx.days[0]))
            raise PlanError(f"The exchange rate starts on {starts}: the purchase must be after it")
        moved[True] = float(rates[1] / rates[0])
        said.append(f"the dollar by {fmt(moved[True] - 1.0, 'fraction')}")
    note = (
        f"The capital's cost is linked from {body.bought}: by the first day, {first}, its "
        "index moved, " + " and ".join(said)
    )
    risen = tuple(moved[abroad] for abroad in foreign)
    return replace(account, warnings=[*account.warnings, note], risen=risen)


def needs_of(body: WithdrawRequest) -> Needs | None:
    """The request's needs on the plan's months (None: none). A date falls on the first month
    date on or after it; one before the first day only repeats into the plan."""
    given = body.needs
    if given is None or not (given.events or given.pension > 0 or given.extra_pct != 0):
        return None
    dates = [add_months(body.start, k) for k in range(body.months + 1)]

    def month(day: dt.date) -> int | None:
        k = bisect.bisect_left(dates, day, lo=1)
        return k if k <= body.months else None

    arrays = {"spend": np.zeros(body.months + 1), "inflow": np.zeros(body.months + 1)}
    for event in given.events:
        times = range(0, MAX_MONTHS + 1, 12 * event.every_years) if event.every_years else [0]
        for shift in times:
            day = add_months(event.on, shift)
            if day > dates[-1]:
                break
            if day >= dates[0]:
                k = month(day)
                if k is not None:
                    arrays[event.kind][k] += event.amount
    pension = np.zeros(body.months + 1)
    if given.pension > 0 and given.birth is not None:
        k = month(add_months(given.birth, round(given.pension_age * 12)))
        if k is not None:
            pension[k:] = given.pension
    return Needs(arrays["spend"], arrays["inflow"], pension, given.extra_pct / 100)


def plan_of(
    body: WithdrawRequest, account: Account, weights: Sequence[float], share: float
) -> Plan:
    """The engine's plan at one cost share."""
    rule, fees = body.rule, account.fees
    return Plan(
        capital=body.capital,
        weights=weights,
        cost_share=share,
        risen=account.risen,
        rule=rule.kind,
        amount=rule.amount,
        indexed=rule.indexed,
        percent=rule.percent / 100,
        target=rule.target,
        low=rule.least,
        high=math.inf if rule.most is None else rule.most,
        cap=rule.cap,
        floor=rule.floor,
        monthly=rule.monthly,
        rate=rule.rate / 100,
        rail=rule.rail / 100,
        step=rule.step / 100,
        skip=rule.skip,
        protect=rule.protect,
        real_return=rule.real_return / 100,
        bequest=rule.bequest,
        rise=rule.rise / 100,
        fall=rule.fall / 100,
        needs=needs_of(body),
        sell=fees.sell,
        management=fees.management,
        monthly_fee=fees.monthly,
        gains_tax=account.taxes.gains,
        forget=forgotten(
            [add_months(body.start, k) for k in range(body.months + 1)], account.taxes.losses
        ),
        buy=fees.buy,
    )


@router.post("/planner/withdraw", response_model=WithdrawResponse)
def withdraw(
    body: WithdrawRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> WithdrawResponse:
    """A withdrawal plan from one account: a row per month, the totals, and the two tax bounds."""
    body = filled(body, planner)
    try:
        out = _run(body, service, macro, universe)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        # Its apartment is the Withdraw tab's own: an Apartment tab input (home_*) is not it.
        field = None if (exc.field or "").startswith("home_") else exc.field
        raise InvalidPlanError(str(exc), field, exc.fix) from exc


def _run(
    body: WithdrawRequest, service: BarService, macro: MacroService, universe: Universe
) -> WithdrawResponse:
    check(body)
    dates = [add_months(body.start, k) for k in range(body.months + 1)]
    first, last = day_number(dates[0]), day_number(dates[-1])
    # A mortgage that ends after the plan still needs its index (its balance at a sale).
    loan_months = body.home.loan_months if body.home is not None and body.home.loan > 0 else 0
    horizon = day_number(add_months(body.start, max(body.months, loan_months)))
    held = None if body.plan is None else handed_over(body, body.plan, service, macro, universe)
    # A scenario runs on from the handed-over plan's first day, not again from the withdrawals'.
    cpi = cpi_path(
        inflation_spec(body.inflation),
        first,
        horizon,
        macro,
        anchor=None if held is None else held.ran.first,
        cover=last,
    )
    account = (
        account_of(body, service, macro, universe, mix=body.returns.mode == "mix")
        if held is None
        else held.account
    )
    if held is None:
        account = since_purchase(body, account, macro, body.start)
    taxes = account.taxes
    warnings = list(account.warnings)
    warnings.extend(tax_assumptions(account, capital=held is None))
    if last > int(cpi.days[-1]) + MONTH_DAYS:
        warnings.append("After the last published CPI it is held flat")
    if account.mix is None:
        if taxes.base is TaxBase.CURRENCY:
            warnings.append(NO_CURRENCY_BASE)
        days = np.array([day_number(d) for d in dates], dtype=np.int64)
        grid = assumed_grid(
            body.months,
            body.returns.yearly_pct / 100,
            cpi.at(days),
            real=taxes.base is TaxBase.REAL,
            law=taxes.base is TaxBase.LAW,
        )
        weights: list[float] = [1.0]
    else:
        # From a plan, the first day reads the bar the plan's account was valued on.
        grid = sample(account.mix, body.start, body.months, taxes, cpi, handed=held is not None)
        weights = [a.weight for a in account.mix]
    home = None
    if body.home is not None:
        cost, notes = home_cost(body.start, body.home, macro)
        home, more = apartment(
            body.home, body.start, body.months, cpi, macro, cost, body.home.bought
        )
        warnings.extend(note for note in [*notes, *more] if note not in warnings)

    # A plan's lots as they stand on the first day; without one, one pooled lot at a cost share.
    lots = None if held is None else handover(held.lots, grid, account.fees.sell)

    def plan_at(share: float) -> Plan:
        # With known lots the cost share is an outcome, not an input: any valid one will do.
        plan = plan_of(body, account, weights, min(max(share, 0.0), 1.0))
        return replace(plan, carried=0.0 if held is None else held.carried)

    def at(share: float, path: Grid = grid) -> Result:
        return run(plan_at(share), path, home, lots)

    share = body.cost_share_pct / 100 if held is None else held.cost_share
    whole = plan_at(share)
    result = at(share)
    # From known lots the tax is known: the plan is its own floor and ceiling.
    floor, ceiling = (at(0.0), at(1.0)) if held is None else (result, result)
    if result.cause is Cause.FORCED and result.home_sold is not None:
        warnings.append(
            f"The apartment is sold on {dates[result.home_sold]}: the account could not pay its "
            "costs (a forced sale)"
        )
    prices = grid.cpi / grid.cpi[0]
    worth = (result.balance + result.home) / prices
    end = result.balance[-1] if home is None else result.liquidation
    chosen = body.objective.objective()
    discount = chosen.discount
    # The goal's default is the start counted as the study counts it (net of the sale with a home).
    start = start_worth(whole, home, 1, law=taxes.base is TaxBase.LAW)[0]
    value = monthly(chosen, worth, np.array(end / prices[-1]), result.net[1:] / prices[1:], start)
    return WithdrawResponse(
        start=dates[0],
        end=dates[-1],
        months=body.months,
        summary=summary_of(share, result, prices, dates, discount),
        floor=summary_of(0.0, floor, prices, dates, discount) if held is None else None,
        ceiling=summary_of(1.0, ceiling, prices, dates, discount) if held is None else None,
        accumulated=None
        if held is None
        else AccumulatedOut(
            deposited=held.ran.result.deposited,
            value=held.value,
            cost_share=held.cost_share,
            first=EPOCH + dt.timedelta(days=held.ran.first),
            deposits=len(held.ran.result.deposits),
        ),
        # The market's months in reverse; the CPI and the apartment as they were.
        reversed=None
        if account.mix is None
        else summary_of(share, at(share, reverse(grid)), prices, dates, discount),
        rows=[
            WithdrawRow(
                month=k,
                date=dates[k],
                prices=float(prices[k]),
                due=float(result.due[k]),
                sold=float(result.sold[k]),
                commission=float(result.commission[k]),
                tax=float(result.tax[k]),
                fee=float(result.fee[k]),
                net=float(result.net[k]),
                net_real=float(result.net[k] / prices[k]),
                balance=float(result.balance[k]),
                balance_floor=float(floor.balance[k]),
                balance_ceiling=float(ceiling.balance[k]),
                net_floor=float(floor.net[k]),
                net_ceiling=float(ceiling.net[k]),
                home=float(result.home[k]),
                home_cash=float(result.home_cash[k]),
                invested=float(result.invested[k]),
                injected=float(result.injected[k]),
                spent=float(result.spent[k]),
            )
            for k in range(body.months + 1)
        ],
        objective=ObjectiveValue(kind=chosen.kind.value, value=float(value)),
        needed_return=reached_at(needed_return(whole, grid, home, lots))
        if return_matters(whole)
        else None,
        warnings=warnings,
    )
