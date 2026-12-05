"""``/api/planner/equity-plan`` - the Planner's Equity tab (ES3, ADR 0113): the employer's ESPP
over history, as lots taxed a year over all of them (``app.planner.equity_lots``), on the
stock's daily bars (split-adjusted, no dividends), the Bank of Israel's dollar and an index."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.analysis.transforms import Transform
from app.api.deps import get_bar_service, get_macro_service, get_universe
from app.data.bar_service import BarService
from app.data.universe import Universe
from app.errors import ChartLabError, DataUnavailableError
from app.macro.service import MacroService
from app.models.bars import SECONDS_PER_DAY, FloatArray, IntArray, Interval
from app.planner.data import AssetRequest, FxSeries, PlanError, asset_info, usd_ils
from app.planner.equity_lots import (
    SALES,
    EsppPlan,
    Holding,
    Leftover,
    Lots,
    PeriodStart,
    Salary,
    Sale,
    Settled,
    TaxYearRow,
    Track,
    curve,
    espp_lots,
    index_net,
    sale_bars,
    settle,
    verified,
    years,
)
from app.planner.equity_rules import CAPITAL_RATE
from app.planner.income_tax import DEFAULT_POINTS

router = APIRouter(tags=["planner"])


class EquityPlanError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "equity_plan_unavailable"


class EsppPlanIn(BaseModel):
    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    start: dt.date = Field(
        ge=dt.date(1990, 1, 1), le=dt.date(2100, 1, 1), description="The first offering's start"
    )
    contribution: float = Field(default=15.0, ge=0, le=50, description="% of the gross salary")
    discount: float = Field(default=15.0, ge=0, le=50, description="%")
    lookback_months: int = Field(default=6, ge=1, le=27, description="The offering's length")
    limit: bool = Field(default=True, description="The $25,000 a year of section 423")
    leftover: Leftover = "carry"
    track: Track = "102"
    period_start: PeriodStart = Field(
        default="purchase", description="Where a lot's 24 months start"
    )
    sale: Sale = "capital"
    hold_years: int = Field(default=3, ge=1, le=20)


class EquityPlanRequest(BaseModel):
    espp: EsppPlanIn
    salary: float = Field(ge=0, le=1e10, description="The gross monthly salary of `year`, ₪")
    growth_pct: float = Field(default=0.0, ge=-50, le=100, description="Its yearly growth, %")
    year: int = Field(ge=1990, le=2100, description="The year of `salary`")
    points: float = Field(default=DEFAULT_POINTS, ge=0, le=20, description="Credit points")
    insurance: bool = Field(
        default=True, description="National Insurance and health on the work-income part"
    )
    index_symbol: Annotated[str, Field(min_length=1, max_length=20)] = "SPY"


class EquityLotOut(BaseModel):
    bought: int = Field(description="The purchase bar's time (UTC epoch seconds)")
    offering_start: int = Field(description="The offering's start date (UTC epoch seconds)")
    shares: float
    price_paid: float = Field(description="A share, in the stock's currency")
    reference: float = Field(description="The 102 reference value a share (the purchase price)")
    capital_from: int = Field(description="When its 24 months end (3(i): the purchase)")
    sold: bool
    sale: int = Field(description="The sale bar's time; the last bar when unsold")
    sale_price: float
    rate: float = Field(description="Shekels per unit of the stock's currency on the sale day")
    spent: float = Field(description="Shekels paid")
    proceeds: float
    work: float = Field(description="The work-income part, ₪ (3(i): the discount at purchase)")
    capital: float
    income: float
    surtax: float
    insurance: float
    capital_tax: float
    tax: float
    net: float
    index_net: float = Field(description="The same shekels in the index, sold the same day")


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
    net: float
    tax: float
    gain: float
    effective_rate: float | None


class EquitySummaryOut(BaseModel):
    currency: str
    shares: float
    contributed: float
    refunded: float
    spent: float
    proceeds: float
    tax: float = Field(description="Every lot's tax, the unsold ones' as if sold on the last bar")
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


class EquityPlanResponse(BaseModel):
    symbol: str
    index_symbol: str
    hold_years: int = Field(description="The years of the `hold` rule these results are for")
    last: int = Field(description="The last bar's time")
    lots: list[EquityLotOut]
    years: list[EquityYearOut]
    summary: EquitySummaryOut
    rules: list[EquityRuleOut]
    curve: EquityCurveOut
    skipped: int = Field(
        description="Offerings that started before the stock's first bar with a shekel rate"
    )
    warnings: list[str]
    verified: bool


@dataclass(frozen=True, slots=True)
class _Bars:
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


def _boi_rate(
    service: BarService, macro: MacroService, universe: Universe, warnings: list[str]
) -> FxSeries | None:
    """The Bank of Israel's official dollar (the user's answer), Yahoo's when it is missing."""
    try:
        cached = macro.get("usd_ils_boi")
        warnings.extend(cached.warnings)
        return FxSeries(cached.data.days, cached.data.values, None)
    except DataUnavailableError as exc:
        warnings.append(f"Bank of Israel USD/ILS unavailable, Yahoo's rate is used: {exc.detail}")
    try:
        return usd_ils(service, macro, universe)
    except DataUnavailableError as exc:
        warnings.append(str(exc.detail))
        return None


def _load(symbol: str, service: BarService, universe: Universe, fx: FxSeries | None) -> _Bars:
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
    return _Bars(frame.time[keep], frame.close[keep], rate[keep], info.currency)


def _on(time: IntArray, other: _Bars) -> tuple[FloatArray, FloatArray]:
    """``other``'s close and rate on each of ``time``'s days (its last bar on or before)."""
    j = np.searchsorted(other.time // SECONDS_PER_DAY, time // SECONDS_PER_DAY, side="right") - 1
    ok = j >= 0
    close = np.where(ok, other.close[np.maximum(j, 0)], np.nan)
    rate = np.where(ok, other.rate[np.maximum(j, 0)], np.nan)
    return close, rate


def _year_rows(
    b: _Bars, s: Settled, paid_time: IntArray, paid: FloatArray, refund_bars: IntArray,
    refunds: FloatArray, salary: Salary,
) -> list[EquityYearOut]:  # fmt: skip
    """Every year from the first contribution to the last bar: the money in and out, and the
    tax (each sold lot in its sale year, a 3(i) discount in its purchase year)."""
    by_year = {r.year: r for r in s.years}
    # A month's contribution is dated its last day's end (the next month's first second).
    sale_year, put_year = years(b.time[s.bar]), years(paid_time - 1)
    refund_year = years(b.time[refund_bars])
    last_year = int(years(b.time[-1:])[0])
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


def _rule(sale: Sale, s: Settled, spent: float, refunded: float, put: float) -> EquityRuleOut:
    net, tax = float(s.net.sum()) + refunded, float(s.tax.sum())
    gross = float(s.proceeds.sum()) - spent
    return EquityRuleOut(
        sale=sale, net=net, tax=tax, gain=net - put,
        effective_rate=tax / gross if gross > 0 else None,
    )  # fmt: skip


def _lot(b: _Bars, lots: Lots, s: Settled, idx: FloatArray, start: int, i: int) -> EquityLotOut:
    return EquityLotOut(
        bought=int(b.time[lots.bar[i]]), offering_start=start, shares=float(lots.shares[i]),
        price_paid=float(lots.paid[i]), reference=float(lots.reference[i]),
        capital_from=int(lots.capital_from[i]), sold=bool(s.sold[i]),
        sale=int(b.time[s.bar[i]]), sale_price=float(s.price[i]), rate=float(s.rate[i]),
        spent=float(lots.spent[i]), proceeds=float(s.proceeds[i]), work=float(s.work[i]),
        capital=float(s.capital[i]), income=float(s.income[i]), surtax=float(s.surtax[i]),
        insurance=float(s.insurance[i]), capital_tax=float(s.capital_tax[i]),
        tax=float(s.tax[i]), net=float(s.net[i]), index_net=float(idx[i]),
    )  # fmt: skip


@router.post(
    "/planner/equity-plan",
    response_model=EquityPlanResponse,
    responses={422: {"description": "No bars, no dollar rate, or a currency not planned"}},
)
def equity_plan(
    body: EquityPlanRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
    macro: Annotated[MacroService, Depends(get_macro_service)],
    universe: Annotated[Universe, Depends(get_universe)],
) -> EquityPlanResponse:
    """The ESPP's lots, years, summary, every sale rule side by side, and the value curve."""
    e = body.espp
    warnings = ["Dividends are not modelled: the prices are split-adjusted only"]
    fx = _boi_rate(service, macro, universe, warnings)
    b = _load(e.symbol, service, universe, fx)
    if b.currency != "ILS" and fx is not None and b.time[-1] // SECONDS_PER_DAY > fx.days[-1] + 7:
        end = dt.date(1970, 1, 1) + dt.timedelta(days=int(fx.days[-1]))
        warnings.append(f"The dollar rate ends on {end.isoformat()}: later days use its last value")
    index_close, index_rate = _on(b.time, _load(body.index_symbol, service, universe, fx))
    salary = Salary(body.salary, body.growth_pct / 100, body.year, body.points)
    start = int(dt.datetime.combine(e.start, dt.time(), dt.UTC).timestamp())
    plan = EsppPlan(
        start, e.contribution / 100, e.discount / 100, e.lookback_months, e.limit, e.leftover,
        e.track, e.period_start,
    )  # fmt: skip
    dollars = b.currency == "USD"
    if e.limit and not dollars:
        warnings.append("The $25,000 limit is a US plan's (section 423): not applied in shekels")
    r = espp_lots(b.time, b.close, b.rate, plan, salary, dollars=dollars)
    lots = r.lots
    if r.skipped:
        warnings.append(
            f"{r.skipped} offerings started before {e.symbol}'s first bar with a price and a "
            "shekel rate: left out"
        )
    refunds = np.array([o.refunded for o in r.offerings])
    refund_bars = np.array([o.bar for o in r.offerings], dtype=np.int64)
    refunded, put, spent = float(refunds.sum()), float(r.paid.sum()), float(lots.spent.sum())

    def run(sale: Sale) -> tuple[IntArray, Settled]:
        bars = sale_bars(b.time, lots, sale, e.hold_years)
        return bars, settle(b.time, b.close, b.rate, lots, bars, salary, insurance=body.insurance)

    bars, s = run(e.sale)
    idx = index_net(b.time, index_close, index_rate, lots, s.bar)[1]
    if np.isnan(idx).any():
        warnings.append(f"{body.index_symbol} has no bars before some purchases: left out")
        idx = np.nan_to_num(idx)
    rules = [_rule(x, s if x == e.sale else run(x)[1], spent, refunded, put) for x in SALES]
    chosen = next(x for x in rules if x.sale == e.sale)
    holding = Holding(
        b.time, b.close, b.rate, lots, bars, np.nan_to_num(index_close),
        np.nan_to_num(index_rate),
    )  # fmt: skip
    c = curve([holding], salary, r.paid_time, r.paid, insurance=body.insurance)
    unsold = ~s.sold
    in_index = float(idx.sum()) + refunded
    summary = EquitySummaryOut(
        currency=b.currency, shares=float(lots.shares.sum()), contributed=put,
        refunded=refunded, spent=spent, proceeds=float(s.proceeds[s.sold].sum()), tax=chosen.tax,
        unsold_value=float(s.proceeds[unsold].sum()), unsold_tax=float(s.tax[unsold].sum()),
        net=chosen.net, gain=chosen.gain, effective_rate=chosen.effective_rate,
        index_net=in_index, index_gain=in_index - put,
    )  # fmt: skip
    return EquityPlanResponse(
        symbol=e.symbol.upper(),
        index_symbol=body.index_symbol.upper(),
        hold_years=e.hold_years,
        last=int(b.time[-1]),
        lots=[_lot(b, lots, s, idx, o.start, i) for i, o in enumerate(r.offerings)],
        years=_year_rows(b, s, r.paid_time, r.paid, refund_bars, refunds, salary),
        summary=summary,
        rules=rules,
        curve=EquityCurveOut(
            time=c.time.tolist(),
            contributed=c.contributed.tolist(),
            plan=c.plan.tolist(),
            index=c.index.tolist(),
        ),
        skipped=r.skipped,
        warnings=warnings,
        verified=verified(),
    )
