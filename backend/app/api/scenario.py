"""``/api/planner/run`` and ``/api/planner/study``: two to four options on the same money (H3a,
TY7)."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.home import MAX_YEAR, HomeOptionIn, home_spec
from app.api.planner import (
    InflationIn,
    InvalidPlanError,
    MarketOptionIn,
    Percent,
    Used,
    fees_of,
    filled,
    inflation_spec,
    load_mix,
    official_rate_note,
    schedule,
    tax_notes,
    taxes_of,
    used,
)
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.errors import DataUnavailableError
from app.macro.service import MacroService
from app.models.planner import ObjectiveIn, ObjectiveKind
from app.models.settings import Planner
from app.planner import explain, fan, study, waterfall
from app.planner.data import FxSeries, Macro, MacroMemo
from app.planner.deposits import add_months, day_number
from app.planner.home import HomePlan, RentMode, financed
from app.planner.market import FillSpec, PlanError
from app.planner.notes import Assumption, Noted
from app.planner.objective import CONTINUOUS, INCOME, Kind, Objective
from app.planner.scenario import Account, PairResult, Side, SideResult, run_options
from app.planner.scenario_data import (
    Change,
    OptionSpec,
    ScenarioSpec,
    build,
    difference,
    dwelling_correlation,
    first_day,
    mixes_differ,
    run,
    sensitivity,
    spending_gap,
    term_months,
    with_home,
)

router = APIRouter(tags=["planner"])

#: The first start a study ever tries (and the one it tries when the request names none).
EARLIEST_START = dt.date(1900, 1, 1)
MAX_WINDOWS = 2000
#: Where each breakeven reads who leads before it bisects, from the range's low end to its high
#: one (closer where plans usually are), and their tolerance.
APPRECIATION = (-0.2, -0.1, -0.05, 0.0, 0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.35, 0.5)
MARKET_RETURN = (-0.5, -0.3, -0.15, -0.05, 0.0, 0.03, 0.06, 0.09, 0.12, 0.2, 0.4, 0.7, 1.0)
MORTGAGE_SHIFT = (-0.1, -0.05, -0.025, 0.0, 0.025, 0.05, 0.1, 0.2, 0.3)
RENT_SCALE = (0.0, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 20.0)
#: Multiples of the apartment's price, and shares of it that are equity (CR3).
PRICE = (0.1, 0.25, 0.5, 0.75, 0.9, 1.0, 1.1, 1.25, 1.5, 2.0, 3.0)
EQUITY = (0.0, 0.1, 0.25, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0)
TOLERANCE = 1e-7
#: Of an amount in shekels: half an agora.
SHEKELS = 0.005
#: The time-averaged net worth samples about this many exit months.
AVERAGE_POINTS = 60
#: A warning when both options spend this much more than the larger plan alone.
GAP_SHARE = 0.005


class OptionIn(BaseModel):
    """One option: an apartment, a market account, or both. An empty option is a mirror: it
    invests whatever the other option spends, in the other's asset mix."""

    home: HomeOptionIn | None = None
    sold_on: dt.date | None = Field(
        default=None,
        description="Its apartment's own sale, on the last whole month from its purchase up to "
        "this day; null: by the comparison's end. Sold before the end, what it nets is held in "
        "the account until then",
    )
    market: MarketOptionIn | None = Field(
        default=None, description="Its mix and its own deposits (none: only the top-ups)"
    )


class ScenarioRequest(BaseModel):
    x: OptionIn = Field(description="Option A")
    y: OptionIn = Field(description="Option B")
    more: list[OptionIn] = Field(
        default=[], max_length=2, description="Options C and D (TY7): every option, one budget"
    )
    pair: tuple[int, int] = Field(
        default=(0, 1),
        description="The places (0 for A) of the two options the pairwise studies compare: the "
        "response's x and y",
    )
    end: dt.date = Field(
        description="Without an apartment, everything is sold on it. With one, it is the latest "
        "any apartment may be sold (by its own sold_on, or by this day) and the comparison "
        "ends on the last sale"
    )
    inflation: InflationIn = InflationIn()
    forced_discount_pct: Percent = Field(
        default=10.0, description="Off the apartment's value in a forced sale"
    )
    objective: ObjectiveIn = Field(
        default_factory=ObjectiveIn,
        description="What counts as better (TY0); an income objective falls back to the end value",
    )

    @model_validator(mode="after")
    def _pair(self) -> ScenarioRequest:
        count = 2 + len(self.more)
        if len(set(self.pair)) != 2 or not all(0 <= k < count for k in self.pair):  # noqa: PLR2004
            raise ValueError(f"pair names two different options of the {count}")
        return self

    def options(self) -> list[OptionIn]:
        return [self.x, self.y, *self.more]


class StudyRequest(ScenarioRequest):
    first_start: dt.date | None = Field(default=None, description="The first start to try")
    last_start: dt.date | None = None
    step_months: int = Field(default=1, ge=1, le=12)
    follow_rates: bool = Field(
        default=True,
        description="Move the tracks' rates with the Bank of Israel rate at each window's start",
    )
    horizons_years: list[Annotated[int, Field(ge=1, le=50)]] = Field(
        default=[5, 10, 15, 20, 25, 30], min_length=1, max_length=12
    )


class WindowRequest(StudyRequest):
    start: dt.date = Field(description="The window's first day, as the study gave it (TY8)")


class HomeOut(BaseModel):
    value: float
    balance: float
    betterment_tax: float
    net_worth: float = Field(description="After the selling costs, the loan and the tax")


class AccountOut(BaseModel):
    deposited: float = Field(description="Put in from the budget: its own deposits and top-ups")
    from_sale: float = Field(description="What its apartment, sold before the end, put in")
    value: float
    tax: float
    net_value: float


class OptionOut(BaseModel):
    wealth: float = Field(description="What it is worth in cash at the end")
    wealth_real: float = Field(description="In shekels of the first day")
    xirr: float | None
    xirr_real: float | None
    own: float = Field(description="Its own spending before the end")
    topped_up: float = Field(description="Invested to match the other option's spending")
    home: HomeOut | None
    account: AccountOut | None


class LeadRange(BaseModel):
    """A stretch of an input's range and who leads on it."""

    low: float
    high: float
    leader: Literal["x", "y"] | None = Field(description="Null: the two are equal all along it")


Input = Literal["appreciation", "market_return", "mortgage_shift", "rent_scale", "price", "equity"]


class SolvedOut(BaseModel):
    """Every value of one input at which the options end equal (CR1, ADR 0277)."""

    input: Input
    solutions: list[float] = Field(
        description="Where the leader changes, the ends of a stretch of equality among them"
    )
    ranges: list[LeadRange] = Field(description="Who leads on each stretch between them")
    loans: list[float] = Field(
        default=[],
        description="A price's or an equity's: the loan's share of the price at each solution",
    )


class BreakevenOut(BaseModel):
    """The value of one input at which the options end equal (null: none in its range, more than
    one, or the two are equal all along it: ``solved`` says which)."""

    appreciation: float | None = Field(description="Yearly growth of the apartment's value")
    market_return: float | None = Field(description="Yearly return of the market asset")
    mortgage_shift: float | None = Field(description="Added to every track's yearly rate")
    rent_scale: float | None = Field(description="A multiple of the rent")
    price: float | None = Field(
        description="The price of the pair's one apartment, its equity as entered and the loan the "
        "rest, split between the tracks as entered (null too when both options hold one)"
    )
    equity: float | None = Field(description="Of that price as entered; null too with no loan")
    objective: ObjectiveKind = Field(
        description="What they equalize: the objective, or the end value when it is not continuous"
    )
    solved: list[SolvedOut] = Field(description="Every solution of each input the pair has")


class ObjectiveOut(BaseModel):
    """Each option's value under the objective (TY0), real: on its net worth in shekels of the
    first day, ending at its net end value."""

    kind: ObjectiveKind = Field(description="The objective used")
    x: float
    y: float
    difference: float
    all: list[float] = Field(description="Every option's, A to D (TY7)")


class OptionRanking(BaseModel):
    """Every option ranked by the objective over the windows or the worlds, A to D (TY7)."""

    best: list[float] = Field(
        description="The share each scores highest (a tie of k options gives each 1/k)"
    )
    beats: list[list[float]] = Field(
        description="Row i, column j: the share option i scores above option j (a tie: half)"
    )
    medians: list[float]


def ranking_out(scores: np.ndarray) -> OptionRanking:
    found = study.ranking(scores)
    return OptionRanking(best=found.best, beats=found.beats, medians=found.medians)


class AveragePoint(BaseModel):
    months: int
    date: dt.date
    x: float
    y: float
    x_forced: float | None = Field(description="With its apartment sold at the discount")
    y_forced: float | None


class AverageOut(BaseModel):
    x: float
    y: float
    points: list[AveragePoint]


class DecompositionOut(BaseModel):
    """The apartment's yearly return and what each source adds to it (they add up)."""

    appreciation: float
    rent: float
    leverage: float
    costs: float
    total: float


class MoveOut(BaseModel):
    """One input moved by ``step`` each way: the change of x's end value minus y's."""

    input: Literal["appreciation", "mortgage_rates", "rent", "market_return", "taxes"]
    step: float = Field(description="Points of a yearly rate (0.01), or a share of the rent")
    down: float | None = Field(description="Null: the plan cannot run with the move")
    up: float | None


class LeadOut(BaseModel):
    leader: Literal["x", "y"] | None = Field(description="Ahead at the last exit; null: a tie")
    since_months: int | None = Field(description="The exit month it stays ahead from")
    x_share: float = Field(description="The share of exit months x is ahead (a tie: half)")
    step_months: int = Field(description="The exit months checked are this far apart")


class OptionLiquidity(BaseModel):
    cash: float = Field(description="The account, after its tax: available at once")
    apartment: float | None = Field(description="Its net worth in a normal sale")
    forced: float | None = Field(description="Its net worth sold at the discount")
    wealth_forced: float = Field(description="The option's end value with a forced sale")


class LiquidityOut(BaseModel):
    discount: float
    x: OptionLiquidity
    y: OptionLiquidity


class CorrelationOut(BaseModel):
    """Between the yearly returns of the dwelling index and of the mix, in shekels."""

    value: float
    years: int
    low: float
    high: float


class WorthPoint(BaseModel):
    date: dt.date
    worth: float


class PathsOut(BaseModel):
    """Each option's net worth along the plan, before any exit cost or tax: its apartment's value
    less its loan while held, plus its account's market value
    (``app.planner.study.worth_path``); on the apartment's month dates, else the account's month
    ends."""

    x: list[WorthPoint]
    y: list[WorthPoint]


class PathOut(BaseModel):
    """One realization along the plan (TY8): a world of Simulate or a window of Run history."""

    paths: PathsOut
    wealth: list[float] = Field(description="Every option's end value, A to D")


def path_out(result: PairResult) -> PathOut:
    return PathOut(
        paths=PathsOut(x=_worth(result.x), y=_worth(result.y)),
        wealth=[side.wealth for side in result.options],
    )


#: Each waterfall step's label and the group it joins when grouped (TY9).
STEP_NAMES = {
    "own": ("Own money", "Own money"),
    "top_up": ("Top-ups", "Top-ups"),
    "purchase_tax": ("Purchase tax", "Taxes"),
    "purchase_costs": ("Purchase costs", "Costs and fees"),
    "interest": ("Interest", "Interest and indexation"),
    "indexation": ("Loan indexation", "Interest and indexation"),
    "owner_costs": ("Owner costs", "Costs and fees"),
    "rent": ("Rent", "Rent"),
    "appreciation": ("Appreciation", "Growth"),
    "selling": ("Selling costs", "Costs and fees"),
    "early_fee": ("Early repayment fee", "Costs and fees"),
    "betterment": ("Betterment tax", "Taxes"),
    "deposit_fees": ("Deposit fees", "Costs and fees"),
    "commissions": ("Commissions", "Costs and fees"),
    "account_fees": ("Account fees", "Costs and fees"),
    "dividend_tax": ("Dividend tax", "Taxes"),
    "gains_tax": ("Gains tax", "Taxes"),
    "growth": ("Growth with dividends", "Growth"),
    "inflation": ("Inflation", "Inflation"),
}


class WaterfallStep(BaseModel):
    key: str
    label: str
    group: str = Field(description="The step it joins in the grouped view")
    nominal: list[float] = Field(description="Every option's, A to D")
    real: list[float] = Field(description="In shekels of the first day at the step's date")


class WaterfallOut(BaseModel):
    """From the money each option put in to its end value (TY9, ``app.planner.waterfall``): the
    steps add up to each option's ``wealth``, their real values to its ``wealth_real``."""

    steps: list[WaterfallStep] = Field(description="A step zero in every option is left out")


def _waterfall(result: PairResult, sides: Sequence[Side]) -> WaterfallOut:
    found = [
        waterfall.option_steps(result, side, out)
        for side, out in zip(sides, result.options, strict=True)
    ]
    rows: list[WaterfallStep] = []
    for key in waterfall.STEPS:
        nominal = [steps.get(key, (0.0, 0.0))[0] for steps in found]
        real = [steps.get(key, (0.0, 0.0))[1] for steps in found]
        if any(nominal) or any(real):
            label, group = STEP_NAMES[key]
            rows.append(
                WaterfallStep(key=key, label=label, group=group, nominal=nominal, real=real)
            )
    return WaterfallOut(steps=rows)


class RunResponse(Noted):
    start: dt.date
    end: dt.date
    months: int = Field(description="The scenario's term")
    spent: float = Field(description="What each option puts in before the end")
    x: OptionOut = Field(description="The pair's first option")
    y: OptionOut = Field(description="The pair's second option")
    options: list[OptionOut] = Field(description="Every option, A to D (TY7)")
    difference: float = Field(description="The end value of x minus that of y")
    difference_real: float
    objective: ObjectiveOut
    breakeven: BreakevenOut
    average: AverageOut = Field(description="Net worth averaged over the exit months")
    decomposition: DecompositionOut | None = Field(
        description="Of the first apartment; null: none, or its return does not exist"
    )
    sensitivity: list[MoveOut]
    lead: LeadOut
    liquidity: LiquidityOut
    correlation: CorrelationOut | None = Field(
        description="Null: no apartment or account, or no history (reads the dwelling index)"
    )
    paths: PathsOut
    waterfall: WaterfallOut
    used: Used | None = Field(
        default=None, description="The inflation it ran with, from Settings where left out (DEF8)"
    )


class ObjectiveSummaryOut(BaseModel):
    kind: ObjectiveKind
    p_win: float = Field(description="The share of windows x scores above y (a tie counts half)")
    median_difference: float
    x_median: float
    y_median: float


class SummaryOut(BaseModel):
    windows: int
    first: dt.date
    last: dt.date
    effective: float = Field(description="About how many independent terms the windows hold")
    p_win: float = Field(description="The share of windows x ends above y (a tie counts half)")
    median_difference: float
    median_difference_real: float
    x_xirr: float | None
    y_xirr: float | None
    x_xirr_real: float | None
    y_xirr_real: float | None
    objective: ObjectiveSummaryOut


class WindowOut(BaseModel):
    start: dt.date
    x_wealth: float
    y_wealth: float
    x_wealth_real: float = Field(description="In shekels of the window's first day (TY8)")
    y_wealth_real: float
    x_xirr: float | None
    y_xirr: float | None
    x_xirr_real: float | None = Field(description="After the CPI's rise (MG3)")
    y_xirr_real: float | None
    x_objective: float
    y_objective: float
    objectives: list[float] = Field(description="Every option's, A to D (TY7)")
    market_return: float | None = Field(
        description="The first mix's yearly return in shekels, before fees and tax (TY8); null: "
        "no option has a mix"
    )
    inflation: float = Field(description="The CPI's yearly rate over the window (TY8)")


class FanBandOut(BaseModel):
    p10: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p90: list[float]


class FanOut(BaseModel):
    """Each option's real net worth month by month, and the odds month by month (TY8,
    ``app.planner.fan``)."""

    months: list[int] = Field(
        description="Months from each realization's first day; the last is its end day"
    )
    bands: list[FanBandOut] = Field(description="Every option's, A to D")
    lead: list[float] = Field(description="P(x scores above y) on each month, a tie counting half")
    best: list[list[float]] = Field(
        description="Each option's P(it scores highest) on each month, A to D"
    )
    by: ObjectiveKind = Field(
        description="The objective the odds follow: the end value for a goal or a slope"
    )


def fan_out(
    months: list[int],
    worth: list[np.ndarray],
    scores: list[np.ndarray],
    pair: tuple[int, int],
    chosen: Objective,
) -> FanOut:
    """The fan of the realizations' ``fan.realization`` arrays."""
    found = fan.fan(np.array(worth), np.array(scores), pair)
    return FanOut(
        months=months,
        bands=[
            FanBandOut(
                **{
                    f"p{p}": _round(band[o], 2)
                    for p, band in zip(fan.BANDS, found.bands, strict=True)
                }
            )
            for o in range(found.best.shape[0])
        ],
        lead=_round(found.lead, 6),
        best=[_round(row, 6) for row in found.best],
        by=fan.by(chosen).value,
    )


def _round(values: np.ndarray, digits: int) -> list[float]:
    return [float(v) for v in np.round(values, digits)]


class MapCell(BaseModel):
    x_xirr: float | None
    y_xirr: float | None
    difference: float
    objective_difference: float
    best: int | None = Field(description="The option scoring highest (0 for A); null: a tie")


class MapRow(BaseModel):
    start: dt.date
    cells: list[MapCell | None] = Field(description="One per horizon (null: it cannot run)")


class WinMap(BaseModel):
    horizons_years: list[int]
    rows: list[MapRow]


class StudyResponse(Noted):
    months: int
    summary: SummaryOut
    before: str | None = Field(description="Why the start before the first window cannot run")
    after: str | None
    windows: list[WindowOut]
    win_map: WinMap
    ranking: OptionRanking
    fan: FanOut = Field(description="The windows aligned by the month from each start")
    used: Used | None = Field(
        default=None, description="The inflation it ran with, from Settings where left out (DEF8)"
    )


def compare_error(exc: PlanError) -> InvalidPlanError:
    """The error with its input only when that is an option's (``a.`` or ``b.``) or what the
    options contain: the comparison derives its dates, so a market account's ``sell`` is not one."""
    field = exc.field
    keep = field is not None and (field == "contents" or field[1:2] == ".")
    return InvalidPlanError(str(exc), field if keep else None)


def scenario_spec(
    body: ScenarioRequest, service: BarService, macro: Macro, universe: Universe
) -> tuple[ScenarioSpec, list[str], list[FxSeries | None]]:
    """The scenario of a request, its warnings, and the USD/ILS series its accounts use."""
    if body.end.year > MAX_YEAR:
        raise PlanError(f"Dates after {MAX_YEAR} are not supported")
    warnings: list[str] = []
    options: list[OptionSpec] = []
    rates: list[FxSeries | None] = []
    starts = [
        date
        for option in body.options()
        for date in (
            ([] if option.home is None else [option.home.start])
            + ([] if option.market is None else [d.date for d in option.market.deposits])
            + ([] if option.market is None else [r.start for r in option.market.recurring])
        )
    ]
    if not starts:
        raise PlanError(
            "There is nothing to compare: no option has an apartment or a deposit", "contents"
        )
    for letter, option in zip("abcd", body.options(), strict=False):
        if option.sold_on is not None and (option.home is None or option.sold_on > body.end):
            raise PlanError("An option's sold_on needs its apartment, and comes by the end date")
        sale = option.sold_on or body.end
        try:
            home = None if option.home is None else home_spec(option.home, sale)
        except PlanError as exc:  # the input is the option's: "b.home_equity"
            field = None if exc.field is None else f"{letter}.{exc.field}"
            raise PlanError(str(exc), field) from exc
        market = option.market
        if market is None:
            options.append(OptionSpec(home=home))
            continue
        assets, fx, notes = load_mix(market, service, macro, universe, day_number(min(starts)))
        warnings.extend([*notes, *tax_notes(market)])
        rates.append(fx)
        one_off, recurring = schedule(market)
        if any(d.at is not None for d in one_off) or any(r.at is not None for r in recurring):
            warnings.append(
                "A comparison does not use the deposits' times of day: each buys by its day's bar"
            )
        options.append(
            OptionSpec(
                home=home,
                account=Account(
                    [a.data for a in assets],
                    fees_of(market),
                    taxes_of(market),
                    FillSpec(market.fill.mode, market.fill.granularity),
                ),
                one_off=one_off,
                recurring=recurring,
                fill_seed=market.fill.seed,
            )
        )
    spec = ScenarioSpec(
        options[0],
        options[1],
        body.end,
        inflation_spec(body.inflation),
        more=tuple(options[2:]),
        pair=body.pair,
    )
    return spec, warnings, rates


def _worth(side: SideResult) -> list[WorthPoint]:
    days, worth = study.worth_path(side)
    return [
        WorthPoint(date=dt.date(1970, 1, 1) + dt.timedelta(days=int(d)), worth=float(w))
        for d, w in zip(days, worth, strict=True)
    ]


def _option(side: SideResult) -> OptionOut:
    home, market = side.home, side.market
    return OptionOut(
        wealth=side.wealth,
        wealth_real=side.wealth_real,
        xirr=side.xirr,
        xirr_real=side.xirr_real,
        own=float(side.own.sum()),
        topped_up=float(side.top_up.sum()),
        home=None
        if home is None
        else HomeOut(
            value=float(home.value[-1]),
            balance=float(home.balance[-1]),
            betterment_tax=float(home.betterment[-1]),
            net_worth=float(home.net_worth[-1]),
        ),
        account=None
        if market is None
        else AccountOut(
            deposited=market.deposited - side.from_sale,
            from_sale=side.from_sale,
            value=market.value,
            tax=market.tax,
            net_value=market.net_value,
        ),
    )


def compare_objective(chosen: ObjectiveIn, warnings: list[str]) -> Objective:
    """The objective Compare scores with: an income objective needs a plan's withdrawals, which
    Compare has none of, so it falls back to the end value with a warning."""
    found = chosen.objective()
    if found.kind in INCOME:
        warnings.append(
            f"The objective {found.kind.value} needs a plan's withdrawals: Compare has none, so it "
            "scores the end value"
        )
        return Objective()
    return found


def objective_pair(result: PairResult, chosen: Objective) -> tuple[float, float]:
    return (
        study.side_objective(result, result.x, chosen),
        study.side_objective(result, result.y, chosen),
    )


def first_mix_return(sides: Sequence[Side], result: PairResult) -> float | None:
    """The scatter's market return (TY8): of the first option's mix that has one, A to D."""
    mix = next((s.account.assets for s in sides if s.account is not None), None)
    return None if mix is None else fan.mix_return(mix, int(result.days[0]), day_number(result.end))


def objective_all(result: PairResult, chosen: Objective) -> list[float]:
    """Every option's value under the objective, A to D."""
    return [study.side_objective(result, side, chosen) for side in result.options]


def breakeven_value(chosen: Objective) -> Callable[[PairResult, SideResult], float] | None:
    """What a breakeven equalizes: the objective, or None for the end value (that one, and a
    goal, 0 or 1 with no crossing to solve for)."""
    if chosen.kind not in CONTINUOUS or chosen.kind is Kind.END_VALUE:
        return None

    def scored(result: PairResult, side: SideResult) -> float:
        return study.side_objective(result, side, chosen)

    return scored


LEADERS: dict[int, Literal["x", "y"] | None] = {1: "x", -1: "y", 0: None}


def lead_ranges(found: Sequence[study.Lead]) -> list[LeadRange]:
    return [LeadRange(low=s.low, high=s.high, leader=LEADERS[s.leader]) for s in found]


def _breakevens(spec: ScenarioSpec, macro: Macro, chosen: Objective) -> BreakevenOut:
    homes = [o.home for o in spec.chosen if o.home is not None]
    accounts = any(o.account is not None for o in spec.options)
    rented = any(h.plan.rent_mode is not RentMode.NONE and h.plan.rent > 0 for h in homes)
    value = breakeven_value(chosen)
    follows = value is not None

    solved: list[SolvedOut] = []

    def found(
        name: Input,
        grid: Sequence[float],
        at: Callable[[float], float],
        tolerance: float,
        loan: Callable[[float], float] | None = None,
    ) -> float | None:
        leads = study.leads(at, grid, tolerance=tolerance)
        solutions = study.crossings(leads)
        loans = [loan(v) for v in solutions] if loan else []
        ranges = lead_ranges(leads)
        solved.append(SolvedOut(input=name, solutions=solutions, ranges=ranges, loans=loans))
        return solutions[0] if len(solutions) == 1 else None

    def solve(
        applies: bool, name: Input, grid: Sequence[float], change: Callable[[float], Change]
    ) -> float | None:
        if not applies:
            return None
        return found(name, grid, lambda v: difference(spec, macro, change(v), value), TOLERANCE)

    def bought(
        name: Input, shares: Sequence[float], plan: Callable[[HomePlan, float], HomePlan]
    ) -> float | None:
        """Over ``shares`` of the price of the pair's one apartment, which ``plan`` moves. Not a
        ``Change``: that moves every option's apartment, and two of them have two prices."""
        if len(homes) != 1 or (name == "equity" and not homes[0].plan.tracks):
            return None
        (home,), (where,) = homes, [i for i in spec.pair if spec.options[i].home is not None]

        def at(v: float) -> float:
            moved = with_home(spec, where, replace(home, plan=plan(home.plan, v)))
            return difference(moved, macro, Change(), value)

        def loan(v: float) -> float:
            moved = plan(home.plan, v)
            return 1.0 - moved.equity / moved.price

        return found(name, [s * home.plan.price for s in shares], at, SHEKELS, loan)

    return BreakevenOut(
        appreciation=solve(
            bool(homes), "appreciation", APPRECIATION, lambda v: Change(appreciation=v)
        ),
        market_return=solve(
            accounts, "market_return", MARKET_RETURN, lambda v: Change(market_return=v)
        ),
        mortgage_shift=solve(
            any(h.plan.tracks for h in homes),
            "mortgage_shift",
            MORTGAGE_SHIFT,
            lambda v: Change(rate_shift=v),
        ),
        rent_scale=solve(rented, "rent_scale", RENT_SCALE, lambda v: Change(rent_scale=v)),
        price=bought("price", PRICE, lambda plan, v: financed(plan, v, plan.equity)),
        equity=bought("equity", EQUITY, lambda plan, v: financed(plan, plan.price, v)),
        objective=chosen.kind.value if follows else "end_value",
        solved=solved,
    )


def _forced(side: Side, result: SideResult, discount: float) -> OptionLiquidity:
    """What of an option is cash at once, and its end value if the apartment sells low."""
    cash = 0.0 if result.market is None else result.market.net_value
    home = result.home
    # An apartment sold before the end is cash by then: nothing left to sell low.
    if home is None or not result.home_held or side.home is None or side.series is None:
        return OptionLiquidity(cash=cash, apartment=None, forced=None, wealth_forced=result.wealth)
    normal = float(home.net_worth[-1])
    forced = explain.forced_sale(side.home, side.series, home, discount)
    return OptionLiquidity(
        cash=cash, apartment=normal, forced=forced, wealth_forced=result.wealth - (normal - forced)
    )


def _decomposition(x: Side, y: Side) -> DecompositionOut | None:
    for side in (x, y):
        if side.home is not None and side.series is not None:
            parts = explain.decompose(side.home, side.series)
            return None if parts is None else DecompositionOut(**parts)
    return None


def _lead(average: study.Average, step: int) -> LeadOut:
    points = average.points
    found = explain.lead(
        [p.months for p in points],
        np.array([p.x for p in points]),
        np.array([p.y for p in points]),
    )
    return LeadOut(
        leader=found.leader, since_months=found.since, x_share=found.x_share, step_months=step
    )


def _correlation(spec: ScenarioSpec, macro: Macro) -> CorrelationOut | None:
    try:
        found = dwelling_correlation(spec, macro)
    except DataUnavailableError:
        return None  # an extra: its data missing is not the comparison failing
    if found is None:
        return None
    return CorrelationOut(value=found.value, years=found.years, low=found.low, high=found.high)


def _run(
    body: ScenarioRequest, service: BarService, macro: Macro, universe: Universe
) -> RunResponse:
    spec, warnings, _ = scenario_spec(body, service, macro, universe)
    sides, end, cpi, notes = build(spec, macro)
    result = run_options(sides, end, cpi, spec.pair)
    x, y = sides[spec.pair[0]], sides[spec.pair[1]]
    warnings.extend(notes)
    chosen = compare_objective(body.objective, warnings)
    x_score, y_score = objective_pair(result, chosen)
    spent = float(result.budget.sum())
    gap = spending_gap(result)
    if gap > GAP_SHARE * spent:
        warnings.append(
            "The options spend on different dates: each is topped up to the larger spending of "
            f"every date, so both put in {fmt(gap, 'money', currency='₪')} more than the larger "
            "plan alone"
        )
    if mixes_differ(spec):
        warnings.append(
            Assumption(
                "The options hold different mixes: the breakeven market return gives both the same "
                "return, and the market's move in the sensitivity tilts both"
            )
        )
    term = term_months(spec)
    step = max(1, -(-term // AVERAGE_POINTS))
    exits = sorted({*range(step, term + 1, step), term})
    discount = body.forced_discount_pct / 100
    pairs: dict[date, tuple[Side, Side]] = {end: (x, y)}

    def exit_after(months: int) -> PairResult:
        early, sold, path, _ = build(spec, macro, Change(months=months))
        pairs[sold] = (early[spec.pair[0]], early[spec.pair[1]])
        return run_options(early, sold, path, spec.pair)

    average = study.time_average(exit_after, exits)
    if average.skipped:
        warnings.append(
            f"The net worth is averaged over {len(average.points)} of {len(exits)} exit months: "
            "the plan cannot run over the others"
        )
    return RunResponse(
        start=first_day(spec),
        end=end,
        months=term,
        spent=spent,
        x=_option(result.x),
        y=_option(result.y),
        options=[_option(side) for side in result.options],
        difference=result.x.wealth - result.y.wealth,
        difference_real=result.x.wealth_real - result.y.wealth_real,
        objective=ObjectiveOut(
            kind=chosen.kind.value,
            x=x_score,
            y=y_score,
            difference=x_score - y_score,
            all=objective_all(result, chosen),
        ),
        breakeven=_breakevens(spec, macro, chosen),
        average=AverageOut(
            x=average.x,
            y=average.y,
            points=[
                AveragePoint(
                    months=p.months,
                    date=p.end,
                    x=p.x,
                    y=p.y,
                    x_forced=_forced(pairs[p.end][0], p.result.x, discount).wealth_forced
                    if p.result.x.home_held
                    else None,
                    y_forced=_forced(pairs[p.end][1], p.result.y, discount).wealth_forced
                    if p.result.y.home_held
                    else None,
                )
                for p in average.points
            ],
        ),
        decomposition=_decomposition(x, y),
        sensitivity=[
            MoveOut(input=m.input, step=m.step, down=m.down, up=m.up)  # type: ignore[arg-type]
            for m in sensitivity(spec, macro)
        ],
        lead=_lead(average, step),
        liquidity=LiquidityOut(
            discount=discount,
            x=_forced(x, result.x, discount),
            y=_forced(y, result.y, discount),
        ),
        correlation=_correlation(spec, macro),
        paths=PathsOut(x=_worth(result.x), y=_worth(result.y)),
        waterfall=_waterfall(result, sides),
        warnings=list(dict.fromkeys(warnings)),
    )


def month_shifts(base: dt.date, first: dt.date, last: dt.date, step: int) -> list[int]:
    """The month shifts (multiples of ``step``) that start the plan inside ``first .. last``."""
    low = (first.year - base.year) * 12 + first.month - base.month - 1
    high = (last.year - base.year) * 12 + last.month - base.month + 1
    return [
        k
        for k in range(-(-low // step) * step, high + 1, step)
        if first <= add_months(base, k) <= last
    ]


def _study(
    body: StudyRequest, service: BarService, macro: Macro, universe: Universe
) -> StudyResponse:
    spec, warnings, rates = scenario_spec(body, service, macro, universe)
    base = first_day(spec)
    today = dt.datetime.now(dt.UTC).date()
    if body.first_start and body.last_start and body.last_start < body.first_start:
        raise PlanError("The last start must not be before the first start")
    # History is what a study runs on: no start before the data could begin or after today.
    first = max(body.first_start or EARLIEST_START, EARLIEST_START)
    last = min(body.last_start or today, today)

    def shifts(step: int) -> list[int]:
        return [] if last < first else month_shifts(base, first, last, step)

    if len(shifts(body.step_months)) > MAX_WINDOWS:
        raise PlanError(f"At most {MAX_WINDOWS} starts in a study: narrow the range")
    notes: dict[str, None] = {}
    mixes: dict[int, float | None] = {}

    def window(shift: int, months: int | None = None) -> PairResult:
        change = Change(shift=shift, months=months, historical=True, follow_rates=body.follow_rates)
        sides, end, cpi, found = build(spec, macro, change)
        notes.update(dict.fromkeys(found))
        result = run_options(sides, end, cpi, spec.pair)
        if months is None:
            mixes[shift] = first_mix_return(sides, result)
        return result

    windows, skipped = study.rolling(window, shifts(body.step_months))
    term = term_months(spec)
    summary = study.summarize(windows, term)
    chosen = compare_objective(body.objective, warnings)
    every = np.array([objective_all(w.result, chosen) for w in windows])
    scores = every[:, list(spec.pair)]
    homes = [o.home for o in spec.options if o.home is not None]
    if (
        body.follow_rates
        and homes
        and spec.inflation.scenario is None
        and all(h.rates_mode != "historical" for h in homes)
    ):
        warnings.append(
            "The tracks' rates do not follow the Bank of Israel rate: the apartment's rates are "
            "assumed, so every window has the rates as entered"
        )
    if homes and all(h.value_mode != "historical" for h in homes):
        warnings.append(
            Assumption(
                "The apartment's value is assumed: it is the same in every window, so the windows "
                "differ only by the market"
            )
        )
    earliest = day_number(windows[0].start)
    for fx in rates:
        warnings.extend(official_rate_note(fx, earliest))
    reasons = dict(skipped)
    months = fan.drawn_months(int(windows[0].result.days[0]), day_number(windows[0].result.end))
    drawn = [fan.realization(w.result, months, chosen) for w in windows]
    horizons = sorted(set(body.horizons_years))
    cells = study.win_map(
        window,
        shifts(12),
        [12 * years for years in horizons],
    )
    rows: list[MapRow] = []
    for k in range(0, len(cells), len(horizons)):
        row = cells[k : k + len(horizons)]
        if all(cell.result is None for cell in row):
            continue
        rows.append(
            MapRow(
                start=add_months(base, row[0].shift),
                cells=[
                    None
                    if cell.result is None
                    else MapCell(
                        x_xirr=cell.result.x.xirr,
                        y_xirr=cell.result.y.xirr,
                        difference=cell.result.x.wealth - cell.result.y.wealth,
                        objective_difference=float(
                            np.subtract(*objective_pair(cell.result, chosen))
                        ),
                        best=study.best_of(np.array(objective_all(cell.result, chosen))),
                    )
                    for cell in row
                ],
            )
        )
    return StudyResponse(
        months=term,
        summary=SummaryOut(
            **{
                name: getattr(summary, name)
                for name in SummaryOut.model_fields
                if name != "objective"
            },
            objective=ObjectiveSummaryOut(
                kind=chosen.kind.value,
                p_win=study.win_probability(scores[:, 0], scores[:, 1]),
                median_difference=float(np.median(scores[:, 0] - scores[:, 1])),
                x_median=float(np.median(scores[:, 0])),
                y_median=float(np.median(scores[:, 1])),
            ),
        ),
        before=reasons.get(windows[0].shift - body.step_months),
        after=reasons.get(windows[-1].shift + body.step_months),
        windows=[
            WindowOut(
                start=w.start,
                x_wealth=w.result.x.wealth,
                y_wealth=w.result.y.wealth,
                x_wealth_real=w.result.x.wealth_real,
                y_wealth_real=w.result.y.wealth_real,
                x_xirr=w.result.x.xirr,
                y_xirr=w.result.y.xirr,
                x_xirr_real=w.result.x.xirr_real,
                y_xirr_real=w.result.y.xirr_real,
                x_objective=float(score[0]),
                y_objective=float(score[1]),
                objectives=[float(v) for v in all_scores],
                market_return=mixes[w.shift],
                inflation=fan.inflation_rate(w.result),
            )
            for w, score, all_scores in zip(windows, scores, every, strict=True)
        ],
        win_map=WinMap(horizons_years=horizons, rows=rows),
        ranking=ranking_out(every),
        fan=fan_out(months, [d[0] for d in drawn], [d[1] for d in drawn], spec.pair, chosen),
        warnings=list(dict.fromkeys([*warnings, *notes])),
    )


@router.post("/planner/run", response_model=RunResponse)
def run_scenario(
    body: ScenarioRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> RunResponse:
    """Two options on the same money: what each is worth at the end, the breakeven rates and
    the net worth averaged over the exit months."""
    body = filled(body, planner)
    try:
        out = _run(body, service, MacroMemo(macro), universe)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        raise compare_error(exc) from exc


@router.post("/planner/study/window", response_model=PathOut)
def study_window(
    body: WindowRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> PathOut:
    """The study's window that starts on ``start``: each option's net worth along it (TY8)."""
    body = filled(body, planner)
    memo = MacroMemo(macro)
    try:
        spec, _, _ = scenario_spec(body, service, memo, universe)
        base = first_day(spec)
        shift = (body.start.year - base.year) * 12 + body.start.month - base.month
        change = Change(shift=shift, historical=True, follow_rates=body.follow_rates)
        result = run(spec, memo, change)
        if day_number(body.start) != int(result.days[0]):
            raise PlanError(f"No window of this plan starts on {body.start.isoformat()}")
        return path_out(result)
    except PlanError as exc:
        raise compare_error(exc) from exc


@router.post("/planner/study", response_model=StudyResponse)
def study_scenario(
    body: StudyRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> StudyResponse:
    """The same scenario started on every month of history that can run it, and a win map by
    start year and horizon."""
    body = filled(body, planner)
    try:
        out = _study(body, service, MacroMemo(macro), universe)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        raise compare_error(exc) from exc
