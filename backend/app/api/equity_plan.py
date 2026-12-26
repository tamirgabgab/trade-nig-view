"""``/api/planner/equity-plan`` - the Planner's Equity tab (ES3 and ES4, ADRs 0113 and 0114): the
employer's ESPP, its RSUs, or both together over history, as lots taxed a year over all of them
(``app.planner.equity_lots``), each on its stock's daily bars (split-adjusted, no dividends), the
Bank of Israel's dollar and an index."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated, Literal, Self

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, model_validator

from app.analysis.transforms import Transform
from app.api.deps import get_bar_service, get_equity_settings, get_macro_service, get_universe
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.display import fmt
from app.errors import ChartLabError, DataUnavailableError
from app.macro.service import MacroService
from app.models import equity as eq
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray, Interval, date_to_ts
from app.models.settings import Equity
from app.planner.data import (
    AssetRequest,
    FxSeries,
    Macro,
    PlanError,
    asset_info,
    rate_on,
    usd_ils,
)
from app.planner.equity_lots import (
    SALES,
    EsppPlan,
    GrantIn,
    Holding,
    Leftover,
    Lots,
    PeriodStart,
    RsuPlan,
    Salary,
    Sale,
    Settled,
    Split,
    TaxYearRow,
    Track,
    at_vest,
    curve,
    espp_lots,
    index_net,
    join,
    rsu_lots,
    sale_bars,
    split,
    tax_lots,
    verified,
    years,
)
from app.planner.equity_rules import CAPITAL_RATE
from app.planner.income_tax import DEFAULT_POINTS, assumed
from app.planner.inflation import CpiPath, historical_cpi
from app.planner.notes import Assumption, Noted

router = APIRouter(tags=["planner"])


class EquityPlanError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "equity_plan_unavailable"


class EsppPlanIn(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    start: dt.date = Field(
        ge=dt.date(1990, 1, 1), le=dt.date(2100, 1, 1), description="The first offering's start"
    )
    contribution: float = Field(
        default=eq.CONTRIBUTION_PCT, ge=0, le=50, description="% of the gross salary"
    )
    discount: float = Field(default=eq.DISCOUNT_PCT, ge=0, le=50, description="%")
    lookback_months: int = Field(
        default=eq.OFFERING_MONTHS, ge=1, le=27, description="The offering's length"
    )
    limit: bool = Field(default=eq.LIMIT, description="The $25,000 a year of section 423")
    leftover: Leftover = eq.LEFTOVER
    track: Track = eq.TRACK
    period_start: PeriodStart = Field(
        default=eq.PERIOD_START, description="Where a lot's 24 months start"
    )
    sale: Sale = eq.SALE
    hold_years: int = Field(default=eq.HOLD_YEARS, ge=1, le=20)


class RsuPlanIn(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    start: dt.date = Field(
        ge=dt.date(1990, 1, 1), le=dt.date(2100, 1, 1), description="The first grant's day"
    )
    grant: float = Field(
        default=eq.GRANT, gt=0, le=1e9, description="Shares, or a value in the stock's currency"
    )
    grant_in: GrantIn = eq.GRANT_IN
    grants: int = Field(default=eq.GRANTS, ge=1, le=20, description="The same grant every year")
    vest_years: int = Field(default=eq.VEST_YEARS, ge=1, le=10)
    cliff_months: int = Field(default=eq.CLIFF_MONTHS, ge=0, le=24)
    vest_every: eq.VestEvery = Field(default=eq.VEST_EVERY, description="Months between tranches")
    sale: Sale = eq.SALE
    hold_years: int = Field(default=eq.HOLD_YEARS, ge=1, le=20)


class EquityPlanRequest(BaseModel):
    espp: EsppPlanIn | None = None
    rsu: RsuPlanIn | None = None
    salary: float = Field(
        ge=0, le=eq.SALARY_MAX, description="The gross monthly salary of `year`, ₪"
    )
    growth_pct: float = Field(
        default=eq.GROWTH_PCT, ge=-50, le=100, description="Its yearly growth, %"
    )
    year: int = Field(ge=1990, le=2100, description="The year of `salary`")
    points: float = Field(default=DEFAULT_POINTS, ge=0, le=20, description="Credit points")
    insurance: bool = Field(
        default=eq.INSURANCE, description="National Insurance and health on the work-income part"
    )
    linkage: eq.Linkage = Field(
        default=eq.LINKAGE,
        description="What a lot's price paid and reference value are linked to until its sale: "
        "the share's currency (by the company's choice in its plan) or the CPI",
    )
    index_symbol: Annotated[str, Field(min_length=1, max_length=20)] = eq.INDEX_SYMBOL
    fx_source: Literal["boi", "yahoo"] | None = Field(
        default=None,
        description="The dollar rate's source (DEF5); null: before DEF5 (the Bank of Israel's, "
        "Yahoo's only when it is missing), so a saved plan does not move",
    )
    assumed_cpi_pct: float | None = Field(
        default=None,
        ge=0,
        le=10,
        description="The CPI's yearly rise after the known tax years, %; null: Settings > "
        "Equity's (the Equity tab's routes) or 2 (inside a Market plan's request)",
    )

    def with_settings(self, e: Equity) -> Self:
        """The request with what it left out that Settings > Equity fills (DEF9)."""
        if self.assumed_cpi_pct is not None:
            return self
        return self.model_copy(update={"assumed_cpi_pct": e.assumed_cpi_pct})

    @model_validator(mode="after")
    def _a_plan(self) -> Self:
        if self.espp is None and self.rsu is None:
            raise ValueError("Give an ESPP plan, an RSU plan, or both")
        return self


Kind = Literal["espp", "rsu"]


class EquityLotOut(BaseModel):
    kind: Kind
    symbol: str
    currency: str
    bought: int = Field(description="The purchase's or the vest's bar time (UTC epoch seconds)")
    start: int = Field(description="The offering's start or the grant (UTC epoch seconds)")
    shares: float
    price_paid: float = Field(description="A share, in the stock's currency (0 for an RSU)")
    reference: float = Field(
        description="The 102 reference value a share: the purchase day's close (ESPP), the "
        "grant's 30-day mean (RSU)"
    )
    capital_from: int = Field(description="When its 24 months end (no trustee: the purchase)")
    sold: bool
    sale: int = Field(description="The sale bar's time; the last bar when unsold")
    sale_price: float
    rate: float = Field(description="Shekels per unit of the stock's currency on the sale day")
    spent: float = Field(description="Shekels paid")
    proceeds: float
    work: float = Field(
        description="The work-income part, ₪ (no trustee: the discount, at the purchase)"
    )
    capital: float
    income: float
    surtax: float
    insurance: float
    capital_tax: float
    tax: float
    net: float
    index_net: float = Field(
        description="The same shekels in the index, sold the same day (an RSU lot's: its net if "
        "sold at the vest)"
    )


class EquityYearOut(BaseModel):
    year: int
    salary: float
    contributed: float
    refunded: float
    proceeds: float
    work: float
    capital: float
    losses: float
    income: float
    surtax: float
    insurance: float
    capital_tax: float
    tax: float = Field(description="The year's tax, capital losses offset")
    cash: float = Field(description="Proceeds and refunds less contributions and the tax")


class EquityRuleOut(BaseModel):
    sale: Sale
    chosen: bool = Field(description="Every plan's chosen rule")
    net: float
    tax: float
    gain: float
    effective_rate: float | None


class EquitySummaryOut(BaseModel):
    shares: float | None = Field(
        description="Every lot's shares; none when the plans' stocks differ"
    )
    unvested: float = Field(description="Granted RSU shares that vest after the last bar")
    contributed: float
    refunded: float
    spent: float
    proceeds: float
    tax: float = Field(description="Every lot's tax, the unsold ones' as if sold on the last bar")
    apart_tax: float | None = Field(
        description="Both plans: their tax with each plan's lots taxed apart"
    )
    unsold_value: float
    unsold_tax: float
    net: float = Field(description="Every lot's net and the refunds")
    gain: float = Field(description="The net less the contributions")
    effective_rate: float | None = Field(description="The tax over the gross gain")
    index_net: float
    index_gain: float


class EquityCurveOut(BaseModel):
    time: list[int]
    contributed: list[float]
    plan: list[float]
    index: list[float]


class EquityUsed(BaseModel):
    """What a run took, from its request or Settings > Equity (DEF9, ADR 0137)."""

    assumed_cpi_pct: float | None = Field(
        default=None, description="Null: each world's own CPI moved the tax tables (Worlds)"
    )
    runs: int | None = Field(default=None, description="Null: no worlds ran")
    seed: int | None = None
    block_months: int | None = None


class EquityPlanResponse(Noted):
    index_symbol: str
    hold_years: int | None = Field(
        description="The years of the `hold` rule these results are for (None: the plans differ)"
    )
    last: int = Field(description="The last bar's time")
    lots: list[EquityLotOut]
    years: list[EquityYearOut]
    summary: EquitySummaryOut
    rules: list[EquityRuleOut]
    curve: EquityCurveOut
    skipped: int = Field(
        description="Offerings or grants before their stock's first bars with a shekel rate"
    )
    verified: bool
    fx_source: Literal["boi", "yahoo", "official"] | None = Field(
        default=None, description="The dollar rate's source this run used (DEF5)"
    )
    usd_ils_last: float | None = Field(
        default=None, description="The rate on the last bar's day: the totals in dollars (DEF5)"
    )
    used: EquityUsed | None = None


@dataclass(frozen=True, slots=True)
class Stock:
    time: IntArray
    close: FloatArray
    rate: FloatArray
    currency: str


def _rate(time: IntArray, currency: str, fx: FxSeries | None) -> FloatArray:
    """Shekels per unit of ``currency`` on each bar (NaN before the rate's first day)."""
    if currency == "ILS":
        return np.ones(len(time))
    if fx is None:
        raise EquityPlanError(f"No shekel rate for {currency}")
    return fx.on(time // SECONDS_PER_DAY)


def boi_rate(
    body: EquityPlanRequest,
    service: BarService,
    macro: Macro,
    universe: Universe,
    warnings: list[str],
) -> FxSeries | None:
    """The plan's dollar rate (DEF5): its source, or before DEF5 the Bank of Israel's official
    rate, Yahoo's when it is missing (the user's answer)."""
    try:
        fx = usd_ils(service, macro, universe, body.fx_source or "official")
    except DataUnavailableError as exc:
        warnings.append(str(exc.detail))
        return None
    warnings.extend(fx.warnings)
    return fx


def linked_cpi(body: EquityPlanRequest, macro: Macro) -> CpiPath | None:
    """The CPI the lots' cost is linked to; None: the share's currency."""
    return None if body.linkage == "currency" else actual_cpi(macro)


def actual_cpi(macro: Macro) -> CpiPath:
    try:
        return historical_cpi(macro.get("cpi").data)
    except DataUnavailableError as exc:
        raise EquityPlanError(f"The CPI is unavailable: {exc.detail}") from exc


def tax_notes(body: EquityPlanRequest, currencies: Iterable[str]) -> list[str]:
    """What the form's tax choices mean where they differ from the official rule (ES7)."""
    notes: list[str] = []
    e = body.espp
    if not body.insurance:
        notes.append(
            "National Insurance is left out by the form, but section 345A of its law charges it "
            "on the work-income part: the tax here is too low"
        )
    if e is not None and e.track == "102" and e.period_start == "offering":
        notes.append(
            "The ESPP's 24 months run from the offering's start by the form, but the Tax "
            "Authority (form 926) counts them from the purchase: a lot sold in between is taxed "
            "too little here"
        )
    if body.linkage == "cpi":
        notes.append(
            "The price paid and the 102 reference value are linked to the CPI from the purchase "
            "(ESPP) or the grant (RSU) to the sale; a lot without a trustee is not"
        )
    elif "ILS" in currencies:
        notes.append(
            "A share priced in shekels is taxed on its nominal gain here: by the law its cost is "
            "linked to the CPI (Cost linked to)"
        )
    return [Assumption(n) for n in notes]


def load_stock(symbol: str, service: BarService, universe: Universe, fx: FxSeries | None) -> Stock:
    try:
        info = asset_info(universe, AssetRequest(symbol))
    except PlanError as exc:
        raise EquityPlanError(str(exc)) from exc
    if info.currency not in ("USD", "ILS"):
        raise EquityPlanError(f"{info.symbol} is in {info.currency}: only USD and ILS are planned")
    frame = service.get_bars(
        info.symbol, Interval.D1, adjusted=False, limit=1_000_000_000,
        transform=Transform.NONE, seconds=True,
    ).frame  # fmt: skip
    rate = _rate(frame.time, info.currency, fx)
    keep = ~np.isnan(rate)  # the bars before the dollar rate's first day are left out
    if not keep.any():
        raise EquityPlanError(f"No daily bars for {info.symbol} with a shekel rate")
    return Stock(frame.time[keep], frame.close[keep], rate[keep], info.currency)


def _on(time: IntArray, other: Stock) -> tuple[FloatArray, FloatArray]:
    """``other``'s close and rate on each of ``time``'s days (its last bar on or before)."""
    j = np.searchsorted(other.time // SECONDS_PER_DAY, time // SECONDS_PER_DAY, side="right") - 1
    ok = j >= 0
    close = np.where(ok, other.close[np.maximum(j, 0)], np.nan)
    rate = np.where(ok, other.rate[np.maximum(j, 0)], np.nan)
    return close, rate


@dataclass(frozen=True, slots=True)
class _Plan:
    """One plan's lots on its stock's bars, with the index on them and its money in and out."""

    kind: Kind
    symbol: str
    b: Stock
    lots: Lots
    sale: Sale
    hold_years: int
    index_close: FloatArray
    index_rate: FloatArray
    paid_time: IntArray
    paid: FloatArray
    refund_time: IntArray
    refunds: FloatArray
    skipped: int
    unvested: float = 0.0
    #: The CPI on the stock's bars, for lots linked to it.
    cpi: FloatArray | None = None

    def split(self, rule: Sale | None = None) -> tuple[IntArray, Split]:
        """The lots' sale bars by ``rule`` (the plan's own by default) and their split."""
        bars = sale_bars(self.b.time, self.lots, rule or self.sale, self.hold_years)
        return bars, split(self.b.time, self.b.close, self.b.rate, self.lots, bars, self.cpi)


def espp_plan(e: EsppPlanIn) -> EsppPlan:
    return EsppPlan(
        date_to_ts(e.start), e.contribution / 100, e.discount / 100, e.lookback_months, e.limit,
        e.leftover, e.track, e.period_start,
    )  # fmt: skip


def rsu_plan(u: RsuPlanIn) -> RsuPlan:
    return RsuPlan(
        date_to_ts(u.start), u.grant, u.grant_in, u.grants, u.vest_years, u.cliff_months,
        u.vest_every,
    )  # fmt: skip


def cpi_of(body: EquityPlanRequest) -> float:
    """The assumed CPI, %: the request's, or the app's (a Market plan's request left it out)."""
    return eq.ASSUMED_CPI_PCT if body.assumed_cpi_pct is None else body.assumed_cpi_pct


def salary_of(body: EquityPlanRequest) -> Salary:
    return Salary(body.salary, body.growth_pct / 100, body.year, body.points, assumed(cpi_of(body)))


def _cpi_on(b: Stock, cpi: CpiPath | None) -> FloatArray | None:
    return None if cpi is None else cpi.at(b.time // SECONDS_PER_DAY)


def _espp(
    e: EsppPlanIn, b: Stock, salary: Salary, idx: Stock, cpi: CpiPath | None, warnings: list[str]
) -> _Plan:
    plan = espp_plan(e)
    dollars = b.currency == "USD"
    if e.limit and not dollars:
        warnings.append(
            Assumption("The $25,000 limit is a US plan's (section 423): not applied in shekels")
        )
    r = espp_lots(b.time, b.close, b.rate, plan, salary, dollars=dollars)
    if r.skipped:
        warnings.append(
            f"{fmt(r.skipped, 'count')} offerings started before {e.symbol}'s first bar with a "
            "price and a shekel rate: left out"
        )
    return _Plan(
        "espp", e.symbol.upper(), b, r.lots, e.sale, e.hold_years, *_on(b.time, idx),
        r.paid_time, r.paid, b.time[[o.bar for o in r.offerings]],
        np.array([o.refunded for o in r.offerings]), r.skipped, cpi=_cpi_on(b, cpi),
    )  # fmt: skip


def _rsu(
    u: RsuPlanIn, b: Stock, salary: Salary, idx: Stock, cpi: CpiPath | None, insurance: bool,
    warnings: list[str],
) -> _Plan:  # fmt: skip
    plan = rsu_plan(u)
    r = rsu_lots(b.time, b.close, plan)
    if r.skipped:
        warnings.append(
            f"{fmt(r.skipped, 'count')} grants came before {u.symbol} had 30 trading days with a "
            "shekel rate: left out"
        )
    none = np.zeros(0)
    level = _cpi_on(b, cpi)
    lots = at_vest(b.time, b.close, b.rate, r.lots, salary, insurance=insurance, cpi=level)
    return _Plan(
        "rsu", u.symbol.upper(), b, lots, u.sale, u.hold_years,
        *_on(b.time, idx), none.astype(np.int64), none, none.astype(np.int64), none, r.skipped,
        r.unvested, level,
    )  # fmt: skip


def _year_rows(
    s: Settled, plans: list[_Plan], salary: Salary, last_year: int
) -> list[EquityYearOut]:
    """Every year from the first contribution to the last bar: the money in and out, and the
    tax (each sold lot in its sale year, a no-trustee discount in its purchase year)."""
    by_year = {r.year: r for r in s.years}
    paid = np.concatenate([p.paid for p in plans])
    refunds = np.concatenate([p.refunds for p in plans])
    # A month's contribution is dated its last day's end (the next month's first second).
    put_year = years(np.concatenate([p.paid_time for p in plans]) - 1)
    refund_year = years(np.concatenate([p.refund_time for p in plans]))
    sale_year = s.split.sale_year
    first = min([*put_year.tolist(), *by_year, last_year])
    out: list[EquityYearOut] = []
    for y in range(first, last_year + 1):
        r = by_year.get(y) or TaxYearRow(y, 12.0 * float(salary.month(y)), *[0.0] * 7)
        contributed = float(paid[put_year == y].sum())
        refunded = float(refunds[refund_year == y].sum())
        proceeds = float(s.proceeds[s.sold & (sale_year == y)].sum())
        offset = CAPITAL_RATE * r.losses
        tax = r.total + offset
        out.append(
            EquityYearOut(
                year=y, salary=r.salary, contributed=contributed, refunded=refunded,
                proceeds=proceeds, work=r.work, capital=r.capital, losses=r.losses,
                income=r.income, surtax=r.surtax, insurance=r.insurance,
                capital_tax=r.capital_tax + offset, tax=tax,
                cash=proceeds + refunded - contributed - tax,
            )
        )  # fmt: skip
    return out


def _rule(
    sale: Sale, chosen: bool, s: Settled, spent: float, refunded: float, put: float
) -> EquityRuleOut:
    net, tax = float(s.net.sum()) + refunded, float(s.tax.sum())
    gross = float(s.proceeds.sum()) - spent
    return EquityRuleOut(
        sale=sale, chosen=chosen, net=net, tax=tax, gain=net - put,
        effective_rate=tax / gross if gross > 0 else None,
    )  # fmt: skip


def _lots(plans: list[_Plan], s: Settled, idx: FloatArray) -> list[EquityLotOut]:
    out: list[EquityLotOut] = []
    i = 0
    for p in plans:
        lots = p.lots
        for j in range(len(lots)):
            out.append(
                EquityLotOut(
                    kind=p.kind, symbol=p.symbol, currency=p.b.currency,
                    bought=int(p.b.time[lots.bar[j]]), start=int(lots.start[j]),
                    shares=float(lots.shares[j]), price_paid=float(lots.paid[j]),
                    reference=float(lots.reference[j]), capital_from=int(lots.capital_from[j]),
                    sold=bool(s.sold[i]), sale=int(s.split.time[i]),
                    sale_price=float(s.price[i]), rate=float(s.rate[i]),
                    spent=float(lots.spent[j]), proceeds=float(s.proceeds[i]),
                    work=float(s.work[i]), capital=float(s.capital[i]),
                    income=float(s.income[i]), surtax=float(s.surtax[i]),
                    insurance=float(s.insurance[i]), capital_tax=float(s.capital_tax[i]),
                    tax=float(s.tax[i]), net=float(s.net[i]), index_net=float(idx[i]),
                )
            )  # fmt: skip
            i += 1
    return out


@router.post(
    "/planner/equity-plan",
    response_model=EquityPlanResponse,
    responses={422: {"description": "No plan, no bars, no dollar rate, or a currency not planned"}},
)
def equity_plan(
    body: EquityPlanRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
    equity: Annotated[Equity, Depends(get_equity_settings)],
) -> EquityPlanResponse:
    """The plans' lots, years, summary, every sale rule side by side, and the value curve: the
    ESPP's, the RSU's, or both taxed together."""
    body = body.with_settings(equity)
    warnings: list[str] = [
        Assumption("Dividends are not modelled: the prices are split-adjusted only")
    ]
    fx = boi_rate(body, service, macro, universe, warnings)
    salary = salary_of(body)
    idx = load_stock(body.index_symbol, service, universe, fx)
    cpi = linked_cpi(body, macro)
    plans: list[_Plan] = []
    if body.espp is not None:
        b = load_stock(body.espp.symbol, service, universe, fx)
        plans.append(_espp(body.espp, b, salary, idx, cpi, warnings))
    if body.rsu is not None:
        b = load_stock(body.rsu.symbol, service, universe, fx)
        plans.append(_rsu(body.rsu, b, salary, idx, cpi, body.insurance, warnings))
    warnings.extend(tax_notes(body, {p.b.currency for p in plans}))
    last = max(int(p.b.time[-1]) for p in plans)
    dollars = [int(p.b.time[-1]) // SECONDS_PER_DAY for p in plans if p.b.currency != "ILS"]
    if fx is not None and dollars and max(dollars) > fx.days[-1] + 7:
        end = dt.date(1970, 1, 1) + dt.timedelta(days=int(fx.days[-1]))
        warnings.append(f"The dollar rate ends on {end.isoformat()}: later days use its last value")
    refunded = sum(float(p.refunds.sum()) for p in plans)
    put = sum(float(p.paid.sum()) for p in plans)
    spent = sum(float(p.lots.spent.sum()) for p in plans)

    def taxed(rule: Sale | None) -> tuple[list[IntArray], list[Split], Settled]:
        bars, parts = zip(*(p.split(rule) for p in plans), strict=True)
        return list(bars), list(parts), tax_lots(join(*parts), salary, insurance=body.insurance)

    bars, parts, s = taxed(None)
    idx_net = np.concatenate(
        [index_net(p.b.time, p.index_close, p.index_rate, p.lots, part.bar)[1]
         for p, part in zip(plans, parts, strict=True)]
    )  # fmt: skip
    if np.isnan(idx_net).any():
        warnings.append(f"{body.index_symbol} has no bars before some lots: left out")
        idx_net = np.nan_to_num(idx_net)
    rules = [
        _rule(x, all(p.sale == x for p in plans), taxed(x)[2], spent, refunded, put) for x in SALES
    ]
    # The summary's: each plan by its own rule (no row of `rules` when the plans' rules differ).
    chosen = _rule(plans[0].sale, True, s, spent, refunded, put)
    holdings = [
        Holding(
            p.b.time, p.b.close, p.b.rate, p.lots, sale, np.nan_to_num(p.index_close),
            np.nan_to_num(p.index_rate), vest_net=p.kind == "rsu", cpi=p.cpi,
        )
        for p, sale in zip(plans, bars, strict=True)
    ]  # fmt: skip
    c = curve(
        holdings, salary, np.concatenate([p.paid_time for p in plans]),
        np.concatenate([p.paid for p in plans]), insurance=body.insurance,
    )  # fmt: skip
    unsold = ~s.sold
    in_index = float(idx_net.sum()) + refunded
    apart = (
        sum(float(tax_lots(part, salary, insurance=body.insurance).tax.sum()) for part in parts)
        if len(plans) > 1
        else None
    )
    summary = EquitySummaryOut(
        shares=(
            sum(float(p.lots.shares.sum()) for p in plans)
            if len({p.symbol for p in plans}) == 1
            else None
        ),
        unvested=sum(p.unvested for p in plans), contributed=put, refunded=refunded,
        spent=spent, proceeds=float(s.proceeds[s.sold].sum()), tax=chosen.tax, apart_tax=apart,
        unsold_value=float(s.proceeds[unsold].sum()), unsold_tax=float(s.tax[unsold].sum()),
        net=chosen.net, gain=chosen.gain, effective_rate=chosen.effective_rate,
        index_net=in_index, index_gain=in_index - put,
    )  # fmt: skip
    holds = {p.hold_years for p in plans}
    return EquityPlanResponse(
        index_symbol=body.index_symbol.upper(),
        hold_years=holds.pop() if len(holds) == 1 else None,
        last=last,
        lots=_lots(plans, s, idx_net),
        years=_year_rows(s, plans, salary, int(years(np.array([last]))[0])),
        summary=summary,
        rules=rules,
        curve=EquityCurveOut(
            time=c.time.tolist(),
            contributed=c.contributed.tolist(),
            plan=c.plan.tolist(),
            index=c.index.tolist(),
        ),
        skipped=sum(p.skipped for p in plans),
        warnings=warnings,
        verified=verified(),
        fx_source=None if fx is None else fx.source,
        usd_ils_last=rate_on(fx, last // SECONDS_PER_DAY),
        used=EquityUsed(assumed_cpi_pct=cpi_of(body)),
    )
