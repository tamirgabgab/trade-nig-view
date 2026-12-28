"""``/api/planner`` - the home-vs-market planner (Phase H). H1: the market account."""

from __future__ import annotations

import datetime as dt
import zoneinfo
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, replace
from http import HTTPStatus
from typing import Annotated, Literal, Self, cast

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.deps import get_bar_service, get_macro_service, get_planner_settings, get_universe
from app.api.equity_plan import EquityPlanRequest
from app.api.equity_worlds import EquityDepositOut, equity_deposits
from app.api.jobs import Tick, no_tick
from app.data.bar_service import BarService
from app.data.issuers import Issuer
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError, DataUnavailableError
from app.macro.service import MacroService
from app.models.planner import (
    BLOCK_MAX,
    DIVIDEND_TAX_PCT,
    GAINS_TAX_PCT,
    WORLDS_MAX,
    WORLDS_MIN,
    InflationMode,
    IssuerIn,
    LossSettings,
)
from app.models.settings import Planner
from app.models.synthetic import LAST_DAY
from app.planner import study
from app.planner.data import (
    AssetRequest,
    FxSeries,
    InflationSpec,
    LoadedAsset,
    Macro,
    asset_info,
    cpi_path,
    first_day,
    last_day,
    load_asset,
    rate_on,
    timed_fills,
    usd_ils,
)
from app.planner.deposit_rules import DepositRule, Rates, Ruled, ruled
from app.planner.deposits import Deposit, Recurring, day_number, expand
from app.planner.fills import FillMode, Granularity
from app.planner.home_data import MONTH_DAYS
from app.planner.inflation import HISTORICAL_FROM, CpiPath, reaching_back
from app.planner.market import (
    Fees,
    FillSpec,
    MarketResult,
    PlanError,
    TaxBase,
    Taxes,
    TaxTiming,
    run_market,
)
from app.planner.notes import Assumption, Noted
from app.planner.rates_path import RateScenario, Step
from app.planner.vehicles import CEILING_DAY, PRESETS, Kind, Vehicle, run_vehicles
from app.planner.xirr import xirr

router = APIRouter(tags=["planner"])

Percent = Annotated[float, Field(ge=0, le=100)]
Currency = Literal["USD", "ILS"]


class InvalidPlanError(ChartLabError):
    """The plan cannot run as asked (unknown ticker, a deposit before the data, ...)."""

    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "invalid_plan"

    def __init__(self, detail: str, field: str | None = None, fix: dt.date | None = None) -> None:
        super().__init__(detail)
        self.field = field
        self.fix = fix

    @classmethod
    def at_field(cls, exc: PlanError) -> InvalidPlanError:
        """The error with the input it is about and its fix, for an endpoint whose form has the
        inputs a ``PlanError`` names (the others drop them: their dates are derived)."""
        return cls(str(exc), exc.field, exc.fix)

    def extra(self) -> dict[str, object]:
        out: dict[str, object] = {}
        if self.field is not None:
            out["field"] = self.field
        if self.fix is not None:
            out["fix"] = self.fix.isoformat()
        return out


class AssetIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=20, description="Any Yahoo ticker")
    weight: float = Field(default=1.0, gt=0, description="Relative weight in the mix")
    currency: Currency = Field(
        default="USD", description="Of a ticker outside the universe (the universe knows its own)"
    )
    dividend_yield_pct: Percent = Field(
        default=0.0, description="Assumed yearly dividend yield, for price-only series"
    )
    withheld_abroad_pct: Percent = Field(
        default=0.0, description="Tax withheld abroad on its dividends, credited against Israel's"
    )
    issuer: IssuerIn | None = Field(
        default=None, description="What it is to the tax, when the user says; null: the suggestion"
    )


MAX_DEPOSITS = 2000


class DepositIn(BaseModel):
    date: dt.date
    amount: float = Field(gt=0, description="Shekels")
    time: dt.time | None = Field(default=None, description="Local time of the purchase, if known")


class RecurringIn(BaseModel):
    start: dt.date = Field(le=LAST_DAY)
    amount: float = Field(gt=0, description="Shekels per deposit")
    every_months: int = Field(default=1, ge=1, le=12)
    count: int = Field(default=12, ge=1, le=1200)
    indexed: bool = Field(default=False, description="Raise the amount yearly with the CPI")
    time: dt.time | None = None


class FeesIn(BaseModel):
    deposit_pct: Percent = 0.0
    buy_pct: Percent = 0.0
    sell_pct: Percent = 0.0
    management_pct: Percent = Field(default=0.0, description="Of the account's value, a year")
    monthly_fee: float = Field(default=0.0, ge=0, description="Shekels a month, from the account")


class FillIn(BaseModel):
    mode: FillMode = FillMode.CLOSE
    granularity: Granularity = Granularity.MEDIUM
    seed: int | None = Field(
        default=None,
        ge=0,
        description="Draw the unknown times (and prices) with this seed; null: expected",
    )


class RateStepIn(BaseModel):
    month: int = Field(ge=0, le=1200, description="From this month of the plan on (0: its first)")
    rate_pct: float = Field(ge=-5, le=50, description="The Bank of Israel rate")
    inflation_pct: float = Field(ge=-20, le=100, description="Yearly")


class RateScenarioIn(BaseModel):
    """A path of the Bank of Israel rate and the CPI (ADR 0093): levels from a month on, or a
    period of history moved to the plan's first day."""

    steps: list[RateStepIn] = Field(default_factory=list[RateStepIn], max_length=24)
    period: dt.date | None = Field(default=None, description="The 1st of the period's first month")

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        if (self.period is None) == (not self.steps):
            raise ValueError("A scenario is either steps or a period of history")
        return self


#: Settings > Planner's defaults, for a value no route filled (each route fills its body first).
PLANNER = Planner()


def _pick[T](given: T | None, default: T) -> T:
    return default if given is None else given


class FromSettings(BaseModel):
    """A part of a request whose values left out (null) Settings > Planner fills (DEF8,
    ADR 0138): the worlds, the seed, the block and the inflation."""

    def with_settings(self, p: Planner) -> Self:
        return self


def filled[T: BaseModel](body: T, p: Planner) -> T:
    """``body`` with every value it left out that Settings > Planner fills, at every depth, a
    list's models too (a comparison's options C and D)."""

    def fill(value: object) -> object:
        if isinstance(value, list):
            return [fill(x) for x in cast("list[object]", value)]
        return filled(value, p) if isinstance(value, BaseModel) else value

    values: dict[str, object] = {name: getattr(body, name) for name in type(body).model_fields}
    update = {name: new for name, v in values.items() if (new := fill(v)) is not v}
    out = body.model_copy(update=update) if update else body
    return out.with_settings(p) if isinstance(out, FromSettings) else out


class TaxesIn(FromSettings):
    gains_pct: Percent = GAINS_TAX_PCT
    dividend_pct: Percent = DIVIDEND_TAX_PCT
    base: TaxBase = TaxBase.NOMINAL
    timing: TaxTiming = Field(
        default=TaxTiming.END, description="Taxed once at the sale, or every year (M4)"
    )
    rebalance: bool = Field(
        default=False, description="Back to the weights at every year's end (needs yearly)"
    )
    shield: bool = Field(
        default=False, description="A loss left at the end counts as worth its tax (simplified)"
    )
    losses: LossSettings | None = Field(
        default=None, description="What a tax year does with its losses; null: Settings > Tax's"
    )

    def with_settings(self, p: Planner) -> Self:
        return self if self.losses else self.model_copy(update={"losses": p.losses})


class InflationIn(FromSettings):
    mode: InflationMode | None = Field(default=None, description="Null: Settings > Planner's")
    mean_pct: float | None = Field(default=None, ge=-20, le=100, description="Null: Settings'")
    sd_pct: float | None = Field(default=None, ge=0, le=100, description="Null: Settings'")
    persistence: float | None = Field(
        default=None, ge=0, lt=1, description="AR(1) coefficient of the years; null: Settings'"
    )
    seed: int | None = Field(default=None, ge=0, description="Draw a path; null: the mean path")
    scenario: RateScenarioIn | None = Field(
        default=None,
        description="Replaces the index chosen here and every Bank of Israel rate of the plan",
    )

    def resolved(self, p: Planner = PLANNER) -> tuple[InflationMode, float, float, float]:
        """The mode, mean %, sd % and persistence: the request's, or Settings' where it left
        one out."""
        return (
            _pick(self.mode, p.inflation_mode),
            _pick(self.mean_pct, p.inflation_mean_pct),
            _pick(self.sd_pct, p.inflation_sd_pct),
            _pick(self.persistence, p.inflation_persistence),
        )

    def with_settings(self, p: Planner) -> Self:
        mode, mean, sd, persistence = self.resolved(p)
        return self.model_copy(
            update={"mode": mode, "mean_pct": mean, "sd_pct": sd, "persistence": persistence}
        )


class WorldsIn(FromSettings):
    """A simulation's worlds, seed and block (DEF8): null, Settings > Planner's."""

    runs: int | None = Field(
        default=None, ge=WORLDS_MIN, le=WORLDS_MAX, description="Simulated worlds; null: Settings'"
    )
    seed: int | None = Field(default=None, ge=0, description="Null: Settings'")
    block_months: int | None = Field(
        default=None, ge=1, le=BLOCK_MAX, description="Null: Settings'"
    )

    def settings_runs(self, p: Planner) -> int:
        return p.worlds

    def worlds(self, p: Planner = PLANNER) -> tuple[int, int, int]:
        """The worlds, the seed and the block: the request's, or Settings' it left out."""
        return (
            _pick(self.runs, self.settings_runs(p)),
            _pick(self.seed, p.seed),
            _pick(self.block_months, p.block_months),
        )

    def with_settings(self, p: Planner) -> Self:
        runs, seed, block = self.worlds(p)
        return self.model_copy(update={"runs": runs, "seed": seed, "block_months": block})


class Used(BaseModel):
    """What a run took, from its request or Settings > Planner (DEF8, ADR 0138): a saved plan
    keeps it, a new one reads Settings."""

    runs: int | None = Field(default=None, description="Null: no worlds ran")
    seed: int | None = None
    block_months: int | None = None
    inflation: InflationIn


def used(body: BaseModel, inflation: InflationIn) -> Used:
    """``body``'s worlds (when it has any) and ``inflation``, both filled first."""
    runs, seed, block = body.worlds() if isinstance(body, WorldsIn) else (None, None, None)
    return Used(
        runs=runs, seed=seed, block_months=block, inflation=inflation.with_settings(PLANNER)
    )


class AssetsRequest(BaseModel):
    assets: list[AssetIn] = Field(min_length=1, max_length=60)


class MixIn(AssetsRequest):
    """The assets of a plan and the dollar rate they are read with."""

    use_fx: bool = Field(default=True, description="Convert dollar assets by the USD/ILS rate")
    fx_source: Literal["boi", "yahoo"] | None = Field(
        default=None,
        description="The dollar rate's source (DEF5): the Bank of Israel's (Yahoo after its last "
        "day) or Yahoo's; null: before DEF5 (Yahoo's), so a saved plan does not move",
    )


class MarketOptionIn(MixIn):
    """A market account: its mix, its deposits and its costs."""

    deposits: list[DepositIn] = Field(default_factory=list[DepositIn], max_length=MAX_DEPOSITS)
    recurring: list[RecurringIn] = Field(default_factory=list[RecurringIn], max_length=20)
    fees: FeesIn = FeesIn()
    taxes: TaxesIn = TaxesIn()
    fill: FillIn = FillIn()


class VehicleIn(BaseModel):
    """A savings vehicle's terms (M5, ADR 0096)."""

    ceiling: float = Field(ge=0, le=10_000_000, description="Shekels a year, in 2026 shekels")
    management_pct: Percent = Field(description="Of the balance, a year")
    deposit_pct: Percent = Field(default=0.0, description="Of each deposit")
    gains_pct: Percent = Field(
        default=GAINS_TAX_PCT, description="The tax on a withdrawal's taxed gain"
    )


def _preset(kind: Kind) -> VehicleIn:
    v = PRESETS[kind]
    return VehicleIn(
        ceiling=v.ceiling,
        management_pct=round(v.management * 100, 10),
        deposit_pct=round(v.deposit_fee * 100, 10),
        gains_pct=round(v.gains_tax * 100, 10),
    )


def vehicle_of(kind: Kind, v: VehicleIn, *, nominal: bool = False) -> Vehicle:
    return Vehicle(
        kind, v.ceiling, v.management_pct / 100, v.deposit_pct / 100, v.gains_pct / 100, nominal
    )


class VehiclesIn(FromSettings):
    """The study fund and the provident fund, beside the market account. The defaults are the
    2026 presets (``app.planner.vehicles``), which the frontend's form starts from."""

    study_fund: VehicleIn = _preset(Kind.STUDY_FUND)
    provident_fund: VehicleIn = _preset(Kind.PROVIDENT_FUND)
    study_nominal: bool | None = Field(
        default=None,
        description="A study fund's gain above its ceiling is the nominal one; null: Settings > "
        "Tax's (off: the real one, ES7)",
    )

    def with_settings(self, p: Planner) -> Self:
        if self.study_nominal is not None:
            return self
        return self.model_copy(update={"study_nominal": p.study_nominal})

    def terms(self) -> list[Vehicle]:
        return [
            vehicle_of(kind, v, nominal=bool(self.study_nominal))
            for kind, v in (
                (Kind.STUDY_FUND, self.study_fund),
                (Kind.PROVIDENT_FUND, self.provident_fund),
            )
        ]


class DepositRuleIn(BaseModel):
    """How the recurring deposits are decided (TY4, ADR 0205); the one-off ones are bought as
    typed (``app.planner.deposit_rules``)."""

    kind: Literal["as_typed", "value_averaging", "dip"] = "as_typed"
    return_pct: float = Field(
        default=5.0, gt=-50, le=50, description="Value averaging: the path's yearly return"
    )
    real: bool = Field(default=True, description="Value averaging: the return is above the CPI")
    most_times: float = Field(
        default=3.0, ge=0, le=100, description="Value averaging: at most this many times the "
        "typed amount (0: no ceiling)"
    )  # fmt: skip
    sell: bool = Field(
        default=False, description="Value averaging: sell above the path (needs the tax by year)"
    )
    fall_pct: float = Field(
        default=10.0, ge=0, lt=100, description="Buy the dip: the fall from the peak that buys"
    )
    share_pct: float = Field(
        default=100.0, gt=0, le=100, description="Buy the dip: the share of the cash it buys with"
    )
    spread_pct: float = Field(
        default=0.5, ge=0, le=20, description="Buy the dip: the cash earns the Bank of Israel's "
        "rate less this"
    )  # fmt: skip
    interest_tax_pct: Percent = Field(
        default=15.0, description="Buy the dip: the tax on the cash's interest, each year"
    )


class GlideIn(BaseModel):
    """The mix's weights moving to a target by the end (TY4): each deposit buys its day's
    weights, a yearly rebalance its year end's."""

    weights: list[Annotated[float, Field(ge=0)]] = Field(
        min_length=1, max_length=60, description="The target weight of each asset, in the "
        "mix's order, on the end day"
    )  # fmt: skip
    steps: bool = Field(default=False, description="By yearly steps instead of linearly")


class MarketRequest(MarketOptionIn):
    end: dt.date
    deposit_rule: DepositRuleIn | None = Field(
        default=None, description="How the recurring deposits are decided (TY4); null: as typed"
    )
    glide: GlideIn | None = Field(
        default=None, description="The weights move to a target by the end (TY4); null: none"
    )
    equity: EquityPlanRequest | None = Field(
        default=None,
        description=(
            "The Equity tab's plans (ES5): each lot's net on its sale day, the lots still held "
            "sold on the last bar before `end`, and the ESPP's refunds, added as deposits"
        ),
    )
    inflation: InflationIn = InflationIn()
    vehicles: VehiclesIn | None = Field(
        default=None, description="Also put the deposits in a study fund and a provident fund"
    )
    timezone: str = Field(default="Asia/Jerusalem", description="Of the deposit times")

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value: str) -> str:
        try:
            zoneinfo.ZoneInfo(value)
        except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError) as exc:  # OSError: too long
            raise ValueError(f"unknown time zone {value!r}") from exc
        return value


class AssetDepth(BaseModel):
    symbol: str
    currency: str | None = None
    first: dt.date | None = Field(default=None, description="The first daily bar")
    last: dt.date | None = None
    bars: int = 0
    has_dividends: bool = Field(default=False, description="The adjusted close differs from it")
    sell_date: dt.date | None = Field(default=None, description="The bar a plan is sold on")
    sell_price: float | None = None
    sell_fx: float | None = Field(default=None, description="Shekels per unit of its currency")
    error: str | None = None


class LotOut(BaseModel):
    symbol: str
    date: dt.date
    price: float
    fx: float
    units: float
    cost: float
    value: float


class TaxYearOut(BaseModel):
    """One tax year of a plan taxed as it goes (M4, ADR 0096)."""

    year: int
    gains: float = Field(description="The taxable gains of its sales")
    losses: float = Field(description="The allowed losses of its sales (negative)")
    dividends: float
    dividend_tax: float = Field(description="Israel's, after the credit for tax withheld abroad")
    foreign_tax: float = Field(description="Withheld abroad on its dividends")
    set_off: float = Field(description="The carried loss used against its gains")
    against_dividends: float = Field(description="Its loss set against its dividends")
    refund: float = Field(description="The dividend tax that set-off returned")
    taxable: float
    tax: float
    carried: float = Field(description="The loss carried to the next year")
    unpaid: float = Field(description="Tax the account could not pay that year")


class DepositOut(BaseModel):
    date: dt.date
    amount: float
    value: float = Field(description="Market value at the end")
    proceeds: float = Field(description="After the sell commission")
    gross_gain: float = Field(description="Proceeds minus the deposit")
    tax: float = Field(description="Its share of the capital-gains tax (negative: it offsets)")
    net_gain: float
    lots: list[LotOut]


class PathPoint(BaseModel):
    date: dt.date
    value: float
    deposited: float
    real: float = Field(description="The value in shekels of the first deposit's day")


class Summary(BaseModel):
    deposited: float
    value: float
    proceeds: float
    gross_gain: float
    taxable_gain: float
    tax: float
    net_value: float
    net_gain: float
    deposit_fees: float
    commissions: float
    account_fees: float
    dividend_tax: float
    foreign_tax: float = Field(default=0.0, description="Withheld abroad on the dividends")
    xirr_gross: float | None
    xirr_net: float | None
    net_value_real: float = Field(description="In shekels of the first deposit's day")
    xirr_net_real: float | None
    inflation_yearly: float = Field(description="The CPI's average yearly rate over the plan")


class VehicleOut(BaseModel):
    """A vehicle on the market account's deposits, mix and prices."""

    kind: Kind
    deposited: float
    above: float = Field(description="Deposited above the ceilings")
    value: float
    tax: float
    fees: float
    net_value: float
    xirr_net: float | None
    annuity_value: float | None = Field(description="A provident fund taken as an annuity")
    locked_until: dt.date | None = Field(description="A study fund not yet 6 years old")


class RuleSideOut(BaseModel):
    deposited: float = Field(description="The money put in (buy the dip: its cash's too)")
    taken: float = Field(default=0.0, description="Sold above the path: what reached the hand")
    largest: float = Field(description="The largest deposit the account got")
    net_value: float = Field(description="After the tax and the sale, with the dip's cash left")
    xirr_net: float | None


class SaleOut(BaseModel):
    date: dt.date
    amount: float = Field(description="What reached the hand, after the sell commission")


class DepositRuleOut(BaseModel):
    """A deposit rule beside plain deposits (TY4, ADR 0205)."""

    kind: Literal["value_averaging", "dip"]
    rule: RuleSideOut
    plain: RuleSideOut = Field(
        description="Value averaging: the same money in equal deposits on its dates; buy the "
        "dip: every deposit as typed"
    )
    decided: int = Field(description="The deposits the rule decided")
    cash: float = Field(default=0.0, description="Buy the dip: the cash left, after its tax")
    interest: float = Field(default=0.0, description="Buy the dip: the cash's interest")
    interest_tax: float = 0.0
    bought: int = Field(default=0, description="Buy the dip: the saving days that bought")
    account_xirr_net: float | None = Field(
        default=None,
        description="Buy the dip: the invested account's own net XIRR, without the cash (the "
        "savings vehicles' row)",
    )
    sales: list[SaleOut] = Field(default=[], description="Value averaging's sales")


class MarketResponse(Noted):
    assets: list[AssetDepth]
    earliest_start: dt.date = Field(description="The first day every asset of the mix has data")
    fx_market_from: dt.date | None = Field(
        description="USD/ILS: Yahoo's rate from this day, the Bank of Israel's before; null when "
        "only the Bank of Israel's rate (or none) is used"
    )
    fx_source: Literal["boi", "yahoo", "official"] | None = Field(
        default=None,
        description="The dollar rate's source this run used (DEF5); null: no rate was used",
    )
    usd_ils_last: float | None = Field(
        default=None, description="The rate on the last day: the totals in dollars (DEF5)"
    )
    summary: Summary
    deposits: list[DepositOut]
    years: list[TaxYearOut] = Field(default=[], description="Taxed every year: a row a year")
    vehicles: list[VehicleOut] = Field(default=[], description="Asked for: the two funds")
    path: list[PathPoint]
    equity_deposits: list[EquityDepositOut] = Field(
        default=[], description="The deposits the Equity tab's plans added (`equity`)"
    )
    deposit_rule: DepositRuleOut | None = Field(
        default=None, description="Asked for: the deposit rule beside plain deposits (TY4)"
    )
    used: Used | None = Field(
        default=None, description="The worlds, seed, block and inflation it ran with (DEF8)"
    )


def _to_date(day: int) -> dt.date:
    return dt.date(1970, 1, 1) + dt.timedelta(days=int(day))


def _depth(asset: LoadedAsset, end: int | None = None) -> AssetDepth:
    """The asset's history; with ``end`` (a day number), also the bar a plan sells on."""
    data = asset.data
    t = None if end is None else int(np.searchsorted(data.days, end, side="right")) - 1
    return AssetDepth(
        symbol=asset.info.symbol,
        currency=asset.info.currency,
        first=first_day(asset),
        last=last_day(asset),
        bars=len(data.days),
        has_dividends=asset.has_dividends,
        sell_date=None if t is None else _to_date(data.days[t]),
        sell_price=None if t is None else float(data.close[t]),
        sell_fx=None if t is None else float(data.fx[t]),
    )


def _request(asset: AssetIn) -> AssetRequest:
    return AssetRequest(
        asset.symbol,
        asset.weight,
        asset.currency,
        asset.dividend_yield_pct / 100,
        asset.withheld_abroad_pct / 100,
        None if asset.issuer is None else Issuer(asset.issuer.kind, asset.issuer.country),
    )


@router.post("/planner/assets", response_model=list[AssetDepth])
def asset_depths(
    body: AssetsRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> list[AssetDepth]:
    """How far back each ticker's daily history goes (a row with ``error`` for one that fails)."""
    out: list[AssetDepth] = []
    for asset in body.assets:
        try:
            out.append(_depth(load_asset(service, universe, _request(asset), None)))
        except (PlanError, DataUnavailableError) as exc:
            detail = exc.detail if isinstance(exc, DataUnavailableError) else str(exc)
            out.append(AssetDepth(symbol=asset.symbol.upper(), error=detail))
    return out


def inflation_spec(spec: InflationIn) -> InflationSpec:
    scenario = spec.scenario
    mode, mean, sd, persistence = spec.resolved()
    return InflationSpec(
        mode,
        mean / 100,
        sd / 100,
        persistence,
        spec.seed,
        None
        if scenario is None
        else RateScenario(
            tuple(Step(s.month, s.rate_pct / 100, s.inflation_pct / 100) for s in scenario.steps),
            scenario.period,
        ),
    )


def schedule(body: MarketOptionIn) -> tuple[list[Deposit], list[Recurring]]:
    """The one-off and the recurring deposits of a request."""
    return (
        [Deposit(d.date, d.amount, d.time) for d in body.deposits],
        [
            Recurring(r.start, r.amount, r.every_months, r.count, r.indexed, r.time)
            for r in body.recurring
        ],
    )


def fees_of(body: MarketOptionIn) -> Fees:
    f = body.fees
    return Fees(
        f.deposit_pct / 100,
        f.buy_pct / 100,
        f.sell_pct / 100,
        f.management_pct / 100,
        f.monthly_fee,
    )


def taxes_of(body: MarketOptionIn) -> Taxes:
    t = body.taxes
    losses = _pick(t.losses, PLANNER.losses).rules()
    return Taxes(
        t.gains_pct / 100, t.dividend_pct / 100, t.base, t.timing, t.rebalance, t.shield, losses
    )


def rule_of(body: MarketRequest) -> DepositRule:
    """A request's deposit rule and glide path, in fractions (TY4)."""
    r, g = body.deposit_rule or DepositRuleIn(), body.glide
    return DepositRule(
        r.kind,
        r.return_pct / 100,
        r.real,
        r.most_times,
        r.sell,
        r.fall_pct / 100,
        r.share_pct / 100,
        r.spread_pct / 100,
        r.interest_tax_pct / 100,
        None if g is None else tuple(g.weights),
        g is not None and g.steps,
    )


def boi_rates(cpi: CpiPath, macro: Macro) -> Rates:
    """The Bank of Israel's rate a dip's cash earns: a rate and inflation scenario's, else
    history's (its last one after it)."""
    if cpi.rate is not None:
        return Rates(cpi.days, cpi.rate)
    series = macro.get("boi_rate").data
    return Rates(series.days, series.values / 100.0)


def rule_notes(rule: DepositRule) -> list[str]:
    """What a deposit rule and a glide path do, said on screen (TY4)."""
    notes: list[str] = []
    if rule.kind == "value_averaging":
        real = " above the CPI" if rule.real else ""
        most = f", at most {fmt(rule.most_times, 'count')} times it" if rule.most_times > 0 else ""
        notes.append(
            "Value averaging: each recurring deposit pays what brings the account, at the last "
            f"close before it, to a path growing {fmt(rule.rate, 'fraction')} a year{real} "
            f"from the typed deposits{most}; one-off deposits are bought as typed"
        )
        if rule.sell:
            notes.append(
                "Selling above the path: that share of the account is sold at the month end "
                "the deposit would have joined, taxed in its year; the money leaves the plan"
            )
    elif rule.kind == "dip":
        notes.append(
            "Buy the dip: the recurring deposits wait in cash, earning the Bank of Israel's rate "
            f"less {fmt(rule.spread, 'fraction')} (its interest taxed "
            f"{fmt(rule.interest_tax, 'fraction')} each year), until the mix is "
            f"{fmt(rule.fall, 'fraction')} below its peak"
        )
    if rule.glide is not None:
        notes.append(
            "A glide path: each deposit buys the weights of its day, moving from the mix's to "
            "the target's on the end day; a yearly rebalance returns to its year end's"
        )
    return [Assumption(n) for n in notes]


def losses_note(x: LossSettings) -> str:
    """What a tax year does with its losses, in words (Settings > Tax)."""
    if not x.set_off:
        return "every gain is taxed whole and no loss is counted (Settings > Tax)"
    said = "its loss is set against its gains"
    if x.foreign_first:
        said += ", one from abroad first against gains and dividends from abroad"
    if x.dividends:
        said += ", then its dividends" + (" and an Israeli fund's payouts" if x.funds else "")
        if x.pro_rata_credit:
            said += ", crediting the tax withheld abroad only on what it left"
    return said + (", then carried on" if x.carry else ", never carried on") + " (Settings > Tax)"


def _issuer_words(x: IssuerIn) -> str:
    where = {"IL": "Israeli", "US": "American", "other": "foreign"}[x.country]
    return f"{'an' if where[0] in 'AI' else 'a'} {where} {x.kind}"


def tax_notes(body: MarketOptionIn) -> list[str]:
    """What a plan's tax choices simplify, said on screen (M4, ADR 0096)."""
    t, notes = body.taxes, list[str]()
    losses = _pick(t.losses, PLANNER.losses)
    if t.timing is TaxTiming.YEARLY:
        notes.append(
            "Taxed every year: a year's tax is sold from the account on its last month end; "
            f"{losses_note(losses)}. Not modelled: the surtax, an earlier year's foreign tax "
            "credited in a later one, the annual return a carried loss needs"
        )
        if losses.set_off and losses.foreign_first:
            notes.append(
                "A dollar asset counts as from abroad, unless the same company is known in Tel "
                "Aviv too (an Israeli company)"
            )
        said = [f"{a.symbol} {_issuer_words(a.issuer)}" for a in body.assets if a.issuer]
        if said and losses.set_off:
            notes.append(f"By your table in Income & tax: {', '.join(said)}")
    if t.base is TaxBase.LAW:
        notes.append(
            "By the law: a shekel asset's cost follows the CPI and a dollar asset's the exchange "
            "rate; an index rise above the gain only cancels it, and a fall is not a loss"
        )
    if t.shield and t.timing is TaxTiming.YEARLY and not (losses.set_off and losses.carry):
        notes.append("The tax shield changes nothing: by Settings > Tax no loss is left at the end")
    elif t.shield:
        notes.append(
            "A loss left at the end counts as worth its tax: a simplification, not the law "
            "(a loss saves tax only against later gains)"
        )
    if any(a.withheld_abroad_pct > 0 for a in body.assets):
        notes.append("Tax withheld abroad on dividends is credited against Israel's, up to it")
    return [Assumption(n) for n in notes]


VEHICLE_NOTE = (
    "Savings vehicles: a ceiling moves on every 1 January by the plan's CPI, from 2026's; the "
    "study fund's stays frozen in 2025-2027, as the law says. A fund is taxed once, on its "
    "payout less its deposits, without the tax shield. The annuity is the provident fund "
    "untaxed (only a pension from 60 is); the pension itself is not modelled"
)
STUDY_GAIN = {
    False: "Above its ceiling a study fund's real gain is taxed, by section 3(e4)(1) of the "
    "Ordinance",
    True: "Above its ceiling a study fund's nominal gain is taxed, by Settings > Tax: stricter "
    "than the law, which taxes the real one",
}


VEHICLES_RULED = Assumption(
    "Savings vehicles under a deposit rule: the funds get the deposits the rule bought; the "
    "account's row leaves out the dip's cash, which would wait beside a fund alike, and counts "
    "the money sold above the path"
)


def ceiling_index(
    inflation: InflationIn, cpi: CpiPath, first: int, last: int, macro: Macro
) -> CpiPath:
    """The index a plan's yearly ceilings move by on every 1 January from 2026's: its own ``cpi``
    (from ``first`` to ``last``), drawn on to 2026 and back to its first 1 January when it does not
    reach them (a scenario holds before its start; a random path keeps its own draws)."""
    ceiling_day = day_number(CEILING_DAY)
    january = day_number(dt.date(_to_date(first).year, 1, 1))
    spec = inflation_spec(inflation)
    own = (
        cpi
        if last >= ceiling_day
        else cpi_path(spec, first, ceiling_day, macro, anchor=first, cover=last)
    )
    before = cpi_path(spec, min(january, ceiling_day), first, macro, anchor=first)
    return reaching_back(own, before)


def vehicles_of(body: MarketRequest, ran: Accumulated, macro: Macro) -> list[VehicleOut]:
    """The two funds on the plan's own deposits and buy prices (M5)."""
    assert body.vehicles is not None  # noqa: S101 - asked only when they are
    ceiling_cpi = ceiling_index(body.inflation, ran.cpi, ran.first, ran.last, macro)
    got = run_vehicles(
        [a.data for a in ran.assets],
        [Deposit(row.day, row.amount) for row in ran.result.deposits],
        body.end,
        ran.result,
        vehicles=body.vehicles.terms(),
        fees=fees_of(body),
        taxes=taxes_of(body),
        cpi=ran.cpi,
        ceiling_cpi=ceiling_cpi,
        glide=ran.ruled.glide,
    )
    return [VehicleOut(**asdict(v)) for v in got]


def official_rate_note(fx: FxSeries | None, first: int) -> list[str]:
    """Where a plan that starts on day ``first`` mixes the two rates: before Yahoo's market rate
    (its source Yahoo), or after the Bank of Israel's last day (its source the Bank of Israel;
    ``first`` does not matter: a plan runs to today)."""
    if fx is None or fx.market_from is None:
        return []
    day = _to_date(fx.market_from)
    if fx.source == "yahoo":
        if first >= fx.market_from:
            return []
        return [f"USD/ILS before {day} is the Bank of Israel's official rate, not Yahoo's"]
    if fx.days[0] >= fx.market_from:  # no Bank of Israel day: its warning says why
        return []
    return [f"USD/ILS from {day} is Yahoo's market rate: the Bank of Israel's is not out yet"]


def load_mix(
    body: MixIn,
    service: BarService,
    macro: Macro,
    universe: Universe,
    first: int,
    tick: Tick = no_tick,
    read: Callable[[AssetRequest, FxSeries | None], LoadedAsset | None] | None = None,
) -> tuple[list[LoadedAsset], FxSeries | None, list[str]]:
    """The assets of a request with their shekel rates, the rate series when a dollar asset
    uses it, and warnings (``first`` is the plan's first day); ``tick`` hears the share loaded.
    ``read`` instead of ``load_asset``: an asset it gives None for is left out."""
    warnings: list[str] = []
    requests = [_request(a) for a in body.assets]
    dollars = any(asset_info(universe, r).currency == "USD" for r in requests)
    source = body.fx_source or "yahoo"
    fx = usd_ils(service, macro, universe, source) if body.use_fx and dollars else None
    assets: list[LoadedAsset] = []
    for k, r in enumerate(requests):
        asset = load_asset(service, universe, r, fx) if read is None else read(r, fx)
        if asset is not None:
            assets.append(asset)
        tick((k + 1) / len(requests))
    if fx is not None:
        warnings.extend(fx.warnings)
        warnings.extend(official_rate_note(fx, first))
    warnings.extend(
        f"{a.info.symbol} has no dividends in its prices: its return leaves them out "
        "(set an assumed dividend yield, or use a fund such as SPY)"
        for a in assets
        if not a.has_dividends and a.info.type == "index" and a.data.dividend_yield == 0
    )
    return assets, fx, warnings


@router.post("/planner/market", response_model=MarketResponse)
def run_market_plan(
    body: MarketRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> MarketResponse:
    """Deposits into a mix of assets, sold on ``end``: a row per deposit and the totals."""
    body = filled(body, planner)
    try:
        out = _run(body, service, macro, universe)
        return out.model_copy(update={"used": used(body, body.inflation)})
    except PlanError as exc:
        raise InvalidPlanError.at_field(exc) from exc


class ReachedRange(BaseModel):
    low: float
    high: float
    reached: bool = Field(description="Reached all along it (or not)")


class Reached(BaseModel):
    """The values of one input at which a plan reaches what was asked of it (CR3, ADR 0278)."""

    solutions: list[float] = Field(description="Where it starts or stops being reached")
    ranges: list[ReachedRange]


def reached_at(found: Sequence[study.Lead]) -> Reached:
    return Reached(
        solutions=study.crossings(found),
        ranges=[ReachedRange(low=r.low, high=r.high, reached=r.leader >= 0) for r in found],
    )


@dataclass(frozen=True, slots=True)
class Accumulated:
    """A market plan that was run: its account at the end, and what it was run on."""

    result: MarketResult
    assets: list[LoadedAsset]
    fx: FxSeries | None
    warnings: list[str]
    cpi: CpiPath
    first: int
    last: int
    #: The deposits under the request's rule (TY4).
    ruled: Ruled


def accumulate(
    body: MarketRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    *,
    last_in: bool = False,
) -> Accumulated:
    """Run the deposits of a request into its mix until its end date; ``last_in``: a dip's cash
    left goes in on the last deposit day (the account is handed on)."""
    one_off, recurring = schedule(body)
    if not one_off and not recurring:
        raise PlanError("A plan needs at least one deposit")
    starts = [d.day for d in one_off] + [r.start for r in recurring]
    if body.end <= min(starts):
        raise PlanError("The end date must be after the first deposit", "sell")
    first, last = day_number(min(starts)), day_number(body.end)
    cpi = cpi_path(inflation_spec(body.inflation), first, last, macro)
    every = expand(one_off, recurring, cpi)

    assets, fx, warnings = load_mix(body, service, macro, universe, first)
    rule = rule_of(body)
    warnings.extend([*tax_notes(body), *rule_notes(rule)])
    mix = [a.data for a in assets]
    plan = ruled(
        rule, one_off, recurring, cpi, body.end, mix, lambda: boi_rates(cpi, macro),
        last_in=last_in,
    )  # fmt: skip
    if len(plan.typed) < len(every):
        warnings.append("Deposits on or after the end date are left out")
    result = run_plan(body, service, assets, plan, plan.deposits, cpi)
    return Accumulated(result, assets, fx, warnings, cpi, first, last, plan)


def run_plan(
    body: MarketRequest,
    service: BarService,
    assets: list[LoadedAsset],
    plan: Ruled,
    deposits: list[Deposit],
    cpi: CpiPath,
) -> MarketResult:
    """The account of ``deposits`` with the request's costs and fills, ``plan``'s value averaging
    when they are its own and its glide path."""
    rng = None if body.fill.seed is None else np.random.default_rng(body.fill.seed)
    fill = FillSpec(body.fill.mode, body.fill.granularity, rng)
    session_t, override, buy_days = timed_fills(service, assets, deposits, body.timezone, fill)
    return run_market(
        [a.data for a in assets],
        deposits,
        body.end,
        fees=fees_of(body),
        taxes=taxes_of(body),
        fill=fill,
        cpi=cpi,
        session_t=session_t,
        fill_override=override,
        buy_days=buy_days,
        averaging=plan.averaging if deposits is plan.deposits else None,
        glide=plan.glide,
    )


def rule_out(body: MarketRequest, service: BarService, ran: Accumulated) -> DepositRuleOut | None:
    """The deposit rule beside plain deposits: value averaging's money in equal deposits on its
    dates, or buy the dip's every deposit as typed (None: no rule)."""
    plan, result = ran.ruled, ran.result
    if plan.averaging is None and plan.dipped is None:
        return None
    decided = sum(plan.decided)
    if plan.dipped is None:
        spent = sum(row.amount for row, k in zip(result.deposits, plan.decided, strict=True) if k)
        each = spent / decided if decided else 0.0
        plain = [
            replace(d, amount=each) if k else d
            for d, k in zip(plan.typed, plan.decided, strict=True)
        ]
        plain = [d for d in plain if d.amount > 0]
    else:
        plain = plan.typed
    other = run_plan(body, service, ran.assets, plan, plain, ran.cpi)
    side = RuleSideOut(
        deposited=other.deposited,
        largest=max(row.amount for row in other.deposits),
        net_value=other.net_value,
        xirr_net=other.xirr_net,
    )
    largest = max(row.amount for row in result.deposits)
    if plan.dipped is None:
        taken = sum(v for _, v in result.sales)
        return DepositRuleOut(
            kind="value_averaging",
            rule=RuleSideOut(
                deposited=result.deposited,
                taken=taken,
                largest=largest,
                net_value=result.net_value,
                xirr_net=result.xirr_net,
            ),
            plain=side,
            decided=decided,
            sales=[SaleOut(date=_to_date(d), amount=v) for d, v in result.sales],
        )
    dipped = plan.dipped
    worth = result.net_value + dipped.cash
    days = [day_number(d.day) for d in plan.typed] + [ran.last]
    flows = [-d.amount for d in plan.typed] + [worth]
    return DepositRuleOut(
        kind="dip",
        rule=RuleSideOut(
            deposited=sum(d.amount for d in plan.typed),
            largest=largest,
            net_value=worth,
            xirr_net=xirr(days, flows),
        ),
        plain=side,
        decided=decided,
        cash=dipped.cash,
        interest=dipped.interest,
        interest_tax=dipped.interest_tax,
        bought=sum(dipped.bought),
        account_xirr_net=result.xirr_net,
    )


def with_rule(summary: Summary, rule: DepositRuleOut | None, ran: Accumulated) -> Summary:
    """The totals with what a deposit rule left outside the account: the money sold above the
    path in the net gain; the dip's cash left in the net value, its savings as deposited and
    the net returns on their flows, its interest in the gross gain. The value at the end, the
    costs and the gross return stay the invested account's."""
    if rule is None:
        return summary
    side = rule.rule
    if rule.kind == "value_averaging":
        return summary.model_copy(update={"net_gain": summary.net_gain + side.taken})
    days = np.array([*(day_number(d.day) for d in ran.ruled.typed), ran.last], dtype=np.int64)
    deflate = float(ran.cpi.at(int(days[0]))) / ran.cpi.at(days)
    flows = np.array([*(-d.amount for d in ran.ruled.typed), side.net_value])
    return summary.model_copy(
        update={
            "deposited": side.deposited,
            "gross_gain": summary.gross_gain + rule.interest,
            "net_value": side.net_value,
            "net_gain": side.net_value - side.deposited,
            "xirr_net": side.xirr_net,
            "net_value_real": side.net_value * float(deflate[-1]),
            "xirr_net_real": xirr(days, flows * deflate),
        }
    )


EQUITY_TAXED = Assumption(
    "The Equity tab's deposits are after section 102's tax, by rules read in official documents "
    "(2026-12-26): an estimate, not tax advice"
)


def with_equity(
    body: MarketRequest, service: BarService, macro: Macro, universe: Universe,
    warnings: list[str],
) -> tuple[MarketRequest, list[EquityDepositOut]]:  # fmt: skip
    """``body`` with the Equity tab's proceeds among its deposits (ES5), and those deposits;
    their notes (the dollar's source, the tax's rules) go to ``warnings``."""
    if body.equity is None:
        return body, []
    got = equity_deposits(body.equity, body.end, service, macro, universe, warnings)
    if got:
        warnings.append(EQUITY_TAXED)
    deposits = [*body.deposits, *(DepositIn(date=d.date, amount=d.amount) for d in got)]
    if len(deposits) > MAX_DEPOSITS:
        raise PlanError(
            f"With the Equity tab's {fmt(len(got), 'count')} sales the plan has "
            f"{fmt(len(deposits), 'count')} deposits: at most {fmt(MAX_DEPOSITS, 'count')}"
        )
    return body.model_copy(update={"deposits": deposits, "equity": None}), got


def _run(
    body: MarketRequest, service: BarService, macro: MacroService, universe: Universe
) -> MarketResponse:
    notes: list[str] = []
    body, equity = with_equity(body, service, macro, universe, notes)
    ran = accumulate(body, service, macro, universe)
    result, assets, fx, cpi = ran.result, ran.assets, ran.fx, ran.cpi
    warnings = [*ran.warnings, *(n for n in notes if n not in ran.warnings)]
    vehicles = [] if body.vehicles is None else vehicles_of(body, ran, macro)
    if vehicles and body.vehicles:
        study = STUDY_GAIN[bool(body.vehicles.study_nominal)]
        warnings.extend((Assumption(VEHICLE_NOTE), Assumption(study)))
    first, last = ran.first, ran.last
    lots: dict[int, list[LotOut]] = {}
    for lot in result.lots:
        lots.setdefault(lot.deposit, []).append(
            LotOut(
                symbol=lot.symbol,
                date=_to_date(lot.day),
                price=lot.price,
                fx=lot.fx,
                units=lot.units,
                cost=lot.cost,
                value=lot.value,
            )
        )
    years = (last - first) / 365.25
    growth = float(cpi.at(last) / cpi.at(first))
    # As the summary's net value, real: a path's value in shekels of the first deposit's day, as
    # typed (a dip's own first purchase may come years later).
    started = day_number(ran.ruled.typed[0].day)
    deflate = cpi.at(started) / cpi.at(np.array(result.path_days))
    rule = rule_out(body, service, ran)
    if vehicles and rule is not None:
        warnings.append(VEHICLES_RULED)
    return MarketResponse(
        assets=[_depth(a, last) for a in assets],
        earliest_start=max(first_day(a) for a in assets),
        fx_market_from=None if fx is None or fx.market_from is None else _to_date(fx.market_from),
        fx_source=None if fx is None else fx.source,
        usd_ils_last=rate_on(fx, last),
        summary=with_rule(
            Summary(
                deposited=result.deposited,
                value=result.value,
                proceeds=result.proceeds,
                gross_gain=result.proceeds - result.deposited,
                taxable_gain=result.taxable_gain,
                tax=result.tax,
                net_value=result.net_value,
                net_gain=result.net_value - result.deposited,
                deposit_fees=result.deposit_fees,
                commissions=result.commissions,
                account_fees=result.account_fees,
                dividend_tax=result.dividend_tax,
                foreign_tax=result.foreign_tax,
                xirr_gross=result.xirr_gross,
                xirr_net=result.xirr_net,
                net_value_real=result.net_value_real,
                xirr_net_real=result.xirr_net_real,
                inflation_yearly=growth ** (1 / years) - 1 if years > 0 else 0.0,
            ),
            rule,
            ran,
        ),
        deposits=[
            DepositOut(
                date=row.day,
                amount=row.amount,
                value=row.value,
                proceeds=row.proceeds,
                gross_gain=row.gross_gain,
                tax=row.tax,
                net_gain=row.net_gain,
                lots=lots.get(j, []),
            )
            for j, row in enumerate(result.deposits)
        ],
        years=[TaxYearOut(**asdict(y)) for y in result.years],
        vehicles=vehicles,
        path=[
            PathPoint(date=_to_date(d), value=v, deposited=p, real=v * float(real))
            for d, v, p, real in zip(
                result.path_days, result.path_value, result.path_deposited, deflate, strict=True
            )
        ],
        warnings=warnings,
        equity_deposits=equity,
        deposit_rule=rule,
    )


class RatesPathRequest(BaseModel):
    start: dt.date
    end: dt.date
    inflation: InflationIn


class RatesPoint(BaseModel):
    """The scenario's Bank of Israel rate and CPI on one of its month dates, and history's."""

    date: dt.date
    rate_pct: float
    cpi: float = Field(description="100 on the first day")
    history_rate_pct: float | None = Field(description="Null: before or after the data")
    history_cpi: float | None = Field(description="100 on the first day; null: not published")


@router.post("/planner/rates-path", response_model=list[RatesPoint])
def rates_path(
    body: RatesPathRequest,
    macro: Annotated[MacroService, Depends(get_macro_service)],
    planner: Annotated[Planner, Depends(get_planner_settings)],
) -> list[RatesPoint]:
    """A rate and inflation scenario's path from ``start`` to ``end``, beside history's
    (ADR 0093)."""
    try:
        return _rates_path(filled(body, planner), macro)
    except PlanError as exc:
        raise InvalidPlanError.at_field(exc) from exc


def _rates_path(body: RatesPathRequest, macro: Macro) -> list[RatesPoint]:
    if body.inflation.scenario is None:
        raise PlanError("There is no rate and inflation scenario to show")
    first, last = day_number(body.start), day_number(body.end)
    if last <= first:
        raise PlanError("The end must be after the start")
    path = cpi_path(inflation_spec(body.inflation), first, last, macro)
    # The month dates before the end, and the end itself: the comparison's last day.
    days = np.append(path.days[path.days < last], last)
    cpi = 100.0 * path.at(days) / path.at(first)
    try:
        boi, actual = macro.get("boi_rate").data, macro.get("cpi").data
    except ChartLabError:  # history is drawn beside the scenario only when it can be read
        return [
            RatesPoint(
                date=_to_date(int(d)), rate_pct=float(r) * 100, cpi=float(c),
                history_rate_pct=None, history_cpi=None,
            )
            for d, r, c in zip(days, path.rate_at(days), cpi, strict=True)
        ]  # fmt: skip
    # History as the Planner reads it: the rate in effect on the day, the CPI from 1994.
    index = np.searchsorted(boi.days, days, side="right") - 1
    rate = [
        float(boi.values[i]) if i >= 0 and d <= boi.days[-1] else None
        for i, d in zip(index, days, strict=True)
    ]
    known = first >= HISTORICAL_FROM and first >= actual.days[0]
    history = CpiPath(actual.days, actual.values)
    base = float(history.at(first))
    return [
        RatesPoint(
            date=_to_date(int(d)),
            rate_pct=float(r) * 100,
            cpi=float(c),
            history_rate_pct=h,
            history_cpi=100.0 * float(history.at(int(d))) / base
            if known and d <= actual.days[-1] + MONTH_DAYS
            else None,
        )
        for d, r, c, h in zip(days, path.rate_at(days), cpi, rate, strict=True)
    ]
