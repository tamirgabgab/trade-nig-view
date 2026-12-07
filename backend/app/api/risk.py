"""``GET /api/risk`` - Value at Risk and Expected Shortfall of the next bar, week and month by
four methods, both tails, with the 1-bar backtests (``app.analysis.risk``). A research tool, not
advice."""

from __future__ import annotations

import math
from collections.abc import Sequence
from http import HTTPStatus
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from app.analysis import risk as rk
from app.api.deps import get_bar_service
from app.api.realized import UnitVolatility, realized_variance, shortfall, unit_volatility
from app.data.bar_service import BarService
from app.errors import ChartLabError
from app.models.bars import BarFrame, FloatArray, Interval, ts_to_iso_dates
from app.models.calc import VAR_LEVELS, VarLevels

router = APIRouter(tags=["risk"])

Method = Literal["normal", "cornish_fisher", "fhs", "evt"]
Tail = Literal["long", "short"]


class NotEnoughHistoryError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "not_enough_history"


_LEVELS = TypeAdapter(VarLevels)


def var_levels(level: list[float]) -> list[float]:
    """The levels asked for, checked as Settings checks them (a 422 otherwise)."""
    try:
        return _LEVELS.validate_python(level)
    except ValidationError as e:
        raise RequestValidationError(
            [{**err, "loc": ("query", "level", *err["loc"])} for err in e.errors()]
        ) from e


def _num(x: float) -> float | None:
    return x if math.isfinite(x) else None


class RiskEstimate(BaseModel):
    horizon: Literal["bar", "week", "month"]
    bars: int
    method: Method
    level: float
    tail: Tail = Field(description="long: the loss of a fall; short: the loss of a rise")
    var: float = Field(description="Value at Risk as a fraction of the price (a loss)")
    es: float = Field(description="Expected Shortfall: the mean loss beyond the VaR")


class RiskTail(BaseModel):
    tail: Tail
    threshold: float = Field(description="u: the 90th percentile of the standardised losses")
    xi: float = Field(description="GPD shape: > 0 a fat (power-law) tail, < 0 a bounded one")
    beta: float = Field(description="GPD scale (standardised units)")
    exceedances: int


class RiskBacktest(BaseModel):
    method: Method
    level: float
    tail: Tail
    n: int = Field(description="Out-of-sample 1-bar forecasts scored")
    breaches: int
    expected: float = Field(description="n x (1 - level)")
    kupiec: float | None = Field(description="p-value: is the breach rate right?")
    christoffersen: float | None = Field(description="p-value: are the breaches independent?")
    z2: float = Field(description="Acerbi-Szekely Z2: 0 if the ES is right, < 0 if too small")
    z2_p: float = Field(description="P(Z2 <= the observed one) under the model (500 runs)")


class RiskResponse(BaseModel):
    symbol: str
    interval: Interval
    last_time: str | int
    last_close: float
    sigma: float = Field(description="Today's per-bar volatility (Yang-Zhang, a month)")
    estimates: list[RiskEstimate]
    tails: list[RiskTail]
    backtests: list[RiskBacktest]


def risk_response(
    frame: BarFrame,
    interval: Interval,
    symbol: str,
    sigma: FloatArray | None = None,
    short: str | None = None,
    levels: Sequence[float] = VAR_LEVELS,
) -> RiskResponse:
    """``sigma``: the per-bar volatility in place of Yang-Zhang's; ``short``: what its history
    lacks, for the message when there is no report."""
    r = rk.report(frame, sigma, levels)
    if r is None:
        short = short or f"{len(frame)} bars are too few for VaR and ES"
        raise NotEnoughHistoryError(f"{symbol}: {short}")

    last = frame.time[-1:]
    return RiskResponse(
        symbol=symbol,
        interval=interval,
        last_time=int(last[0]) if interval.is_intraday else ts_to_iso_dates(last)[0],
        last_close=float(frame.close[-1]),
        sigma=r.sigma,
        estimates=[
            RiskEstimate(
                horizon=e.horizon,
                bars=e.bars,
                method=e.method,
                level=e.level,
                tail=e.tail,
                var=e.var,
                es=e.es,
            )
            for e in r.estimates
        ],
        tails=[
            RiskTail(tail=t.tail, threshold=t.u, xi=t.xi, beta=t.beta, exceedances=t.exceedances)
            for t in r.tails
        ],
        backtests=[
            RiskBacktest(
                method=b.method,
                level=b.level,
                tail=b.tail,
                n=b.n,
                breaches=b.breaches,
                expected=b.expected,
                kupiec=_num(b.kupiec),
                christoffersen=_num(b.christoffersen),
                z2=b.z2,
                z2_p=b.z2_p,
            )
            for b in r.backtests
        ],
    )


@router.get("/risk", response_model=RiskResponse)
def get_risk(
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    interval: Interval = Interval.D1,
    adjusted: bool = True,
    origin: Annotated[
        int | None, Query(description="At this bar (UTC epoch seconds of its open; replay)")
    ] = None,
    volatility: Annotated[
        UnitVolatility, Query(description="What a bar's volatility is measured by")
    ] = "yang_zhang",
    level: Annotated[
        list[float] | None,
        Query(description="DEF6: up to three VaR levels (Settings); none: 0.9, 0.95 and 0.99"),
    ] = None,
) -> RiskResponse:
    """VaR and ES at the last bar (``origin`` in replay) from the whole history up to it.

    ``volatility``: Yang-Zhang over a month, or (daily bars of a symbol with 5m bars) the realized
    volatility of the last month or the HAR-RV forecast of the next day."""
    levels = VAR_LEVELS if level is None else var_levels(level)
    result = service.get_bars(symbol, interval, adjusted=adjusted, limit=1_000_000_000)
    frame = result.frame
    if origin is not None:
        frame = frame.take(frame.time <= origin)
    sigma, short = None, None
    if volatility != "yang_zhang":
        rv = realized_variance(service, result.symbol, frame, interval, adjusted)
        sigma = unit_volatility(rv, frame, volatility)
        short = shortfall(rv, frame)
    return risk_response(frame, interval, result.symbol.symbol, sigma, short, levels)
