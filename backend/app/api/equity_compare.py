"""``/api/planner/equity-compare`` - a regular buyer, an ESPP buyer and an RSU holder from one bar
of a symbol's chart (ES3a, ADR 0109): ``espp_price`` gives :math:`E_0` and :math:`A`, and
``app.planner.equity_compare`` follows the three from there."""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.analysis.transforms import Transform
from app.api.deps import get_bar_service
from app.data.bar_service import BarService
from app.display import fmt
from app.errors import ChartLabError
from app.indicators import espp_price
from app.indicators.catalog import CATALOG
from app.models import equity as eq
from app.models.bars import BarFrame, FloatArray, Interval
from app.models.layouts import EsppSource
from app.planner.equity_compare import Buyer, Comparison, Terms, equity_compare
from app.planner.equity_rules import CAPITAL_RATE, TOP_RATE

router = APIRouter(tags=["planner"])


class EquityCompareError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "equity_compare_unavailable"


class EquityTermsRequest(BaseModel):
    """The symbol and the panel's terms, shared by the comparison and the sweep."""

    symbol: Annotated[str, Field(min_length=1, max_length=20)]
    adjusted: bool = True
    discount: float = Field(default=eq.DISCOUNT_PCT, ge=0, le=50, description="%")
    lookback_months: int = Field(default=eq.OFFERING_MONTHS, ge=1, le=60)
    source: EsppSource = "close"
    rsu_source: EsppSource = "close"
    capital_rate: float = Field(default=CAPITAL_RATE, ge=0, lt=1, description="A fraction")
    marginal_rate: float = Field(default=TOP_RATE, ge=0, lt=1, description="A fraction")
    start: eq.PeriodStart = Field(
        default=eq.PERIOD_START, description="Where the ESPP's 24 months start"
    )
    vesting_months: int | None = Field(
        default=None, ge=0, le=48, description="The RSU lot vests V months after t0; null: none"
    )
    amount: float | None = Field(
        default=None, gt=0, le=1e12, description="The same amount for each; null: per share"
    )
    p: float = Field(default=0.0, ge=-0.5, le=5.0, description="Break-even return, a fraction")
    q: float = Field(default=1.0, ge=0, le=10.0, description="RSU kept share of A, a fraction")

    def terms(self) -> Terms:
        return Terms(
            capital_rate=self.capital_rate,
            marginal_rate=self.marginal_rate,
            start=self.start,
            lookback_months=self.lookback_months,
            vesting_months=self.vesting_months,
            amount=self.amount,
            p=self.p,
            q=self.q,
        )

    def espp_params(self) -> dict[str, object]:
        """``espp_price``'s parameters, the RSU line on."""
        return {
            "discount": self.discount,
            "lookback_months": self.lookback_months,
            "source": self.source,
            "rsu_line": True,
            "rsu_source": self.rsu_source,
        }


class EquityCompareRequest(EquityTermsRequest):
    interval: Interval = Interval.D1
    until: date | None = Field(default=None, description="Replay cursor: no bar after it")
    extended: bool = Field(default=False, description="On the extended-hours bars, like the chart")
    time: int = Field(
        ge=0, description="t0: the first bar at or after it (UTC epoch seconds) is the purchase"
    )


class BuyerResponse(BaseModel):
    shares: float
    cost: float
    value: list[float | None]
    gross: list[float | None]
    net: list[float | None]
    gross_pct: list[float | None] = Field(description="Fractions")
    net_pct: list[float | None] = Field(description="Fractions")
    annual_gross: list[float | None] = Field(description="From 30 days held; null before")
    annual_net: list[float | None]


class BreakEvenResponse(BaseModel):
    gross: float
    net_before: float = Field(description="Before the 24 months' date")
    net_after: float = Field(description="From the 24 months' date")


class EquityCompareResponse(BaseModel):
    time: list[int] = Field(description="The bars from t0 on, UTC epoch seconds")
    t0: int
    days: list[float] = Field(description="Calendar days held at each bar")
    r0: float
    e0: float
    w: float = Field(description="The ESPP's work-income part, S(t0) - E0")
    a: float | None = Field(description="The RSU's grant value; null without 30 earlier days")
    lookback_start: int = Field(description="t0 less the lookback's months")
    min_time: int = Field(description="The bar whose source set E0 (t0 or the lookback's)")
    min_price: float = Field(description="That bar's source: E0 = (1 - d) min_price")
    capital_time: int = Field(description="The ESPP's 24 months' date")
    rsu_capital_time: int
    vest_time: int | None
    regular: BuyerResponse
    espp: BuyerResponse
    rsu: BuyerResponse | None
    regular_breakeven: BreakEvenResponse
    espp_breakeven: BreakEvenResponse
    rsu_breakeven: BreakEvenResponse | None
    verified: bool


def _values(y: FloatArray) -> list[float | None]:
    return [float(v) if np.isfinite(v) else None for v in y.tolist()]


def _buyer(b: Buyer) -> BuyerResponse:
    return BuyerResponse(
        shares=b.shares,
        cost=b.cost,
        value=_values(b.value),
        gross=_values(b.gross),
        net=_values(b.net),
        gross_pct=_values(b.gross_pct),
        net_pct=_values(b.net_pct),
        annual_gross=_values(b.annual_gross),
        annual_net=_values(b.annual_net),
    )


def _response(
    r: Comparison, lookback_start: int, min_time: int, min_price: float
) -> EquityCompareResponse:
    return EquityCompareResponse(
        time=r.time.tolist(),
        t0=int(r.time[0]),
        days=r.days.tolist(),
        r0=r.r0,
        e0=r.e0,
        w=r.w,
        a=r.a,
        lookback_start=lookback_start,
        min_time=min_time,
        min_price=min_price,
        capital_time=r.capital_time,
        rsu_capital_time=r.rsu_capital_time,
        vest_time=r.vest_time,
        regular=_buyer(r.regular),
        espp=_buyer(r.espp),
        rsu=None if r.rsu is None else _buyer(r.rsu),
        regular_breakeven=BreakEvenResponse.model_validate(
            r.regular_breakeven, from_attributes=True
        ),
        espp_breakeven=BreakEvenResponse.model_validate(r.espp_breakeven, from_attributes=True),
        rsu_breakeven=None
        if r.rsu_breakeven is None
        else BreakEvenResponse.model_validate(r.rsu_breakeven, from_attributes=True),
        verified=r.verified,
    )


@router.post(
    "/planner/equity-compare",
    response_model=EquityCompareResponse,
    responses={422: {"description": "No bar at t0, or no lookback's months before it"}},
)
def compare_equity(
    body: EquityCompareRequest,
    service: Annotated[BarService, Depends(get_bar_service)],
) -> EquityCompareResponse:
    """The three buyers from the bar at ``time`` to the last bar."""

    def bars(interval: Interval, extended: bool = False) -> BarFrame:
        return service.get_bars(
            body.symbol,
            interval,
            adjusted=body.adjusted,
            until=body.until,
            limit=1_000_000_000,
            transform=Transform.NONE,
            seconds=True,
            extended=extended,
        ).frame

    frame = bars(body.interval, body.extended)
    daily = None if body.interval == Interval.D1 else bars(Interval.D1)
    out = CATALOG["espp_price"].run(frame, body.espp_params(), daily)
    i0 = int(np.searchsorted(frame.time, body.time, side="left"))
    if i0 >= len(frame):
        raise EquityCompareError("No bar at or after the purchase day")
    e0 = float(out["price"][i0])
    if not np.isfinite(e0):
        raise EquityCompareError(
            "Not enough history: the purchase needs "
            f"{fmt(body.lookback_months, 'count')} months of bars before it (try a longer interval)"
        )
    a = float(out["rsu"][i0])
    source = out["source"]
    lookback_start = int(espp_price.add_months(frame.time[i0 : i0 + 1], -body.lookback_months)[0])
    j = int(np.searchsorted(frame.time, lookback_start, side="right")) - 1
    m = j if source[j] < source[i0] else i0
    result = equity_compare(frame.time, source, i0, e0, a if np.isfinite(a) else None, body.terms())
    return _response(result, lookback_start, int(frame.time[m]), float(source[m]))
