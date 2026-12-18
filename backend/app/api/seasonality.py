"""``GET /api/seasonality`` - a symbol's daily returns by month of the year, day of the week and
turn of the month, each cell against the rest with Holm over every cell
(``app.analysis.seasonality``), on its daily bars whatever the chart's interval, up to the
replay cursor. A research tool, not advice."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.analysis import seasonality as sn
from app.api.deps import get_bar_service
from app.data.bar_service import BarService
from app.errors import ChartLabError
from app.models.bars import Interval, ts_to_iso_dates

router = APIRouter(tags=["seasonality"])


class NoWholeMonthError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "not_enough_history"


class NonPositivePricesError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "non_positive_prices"


class SeasonCell(BaseModel):
    label: str
    n: int = Field(description="Trading days in the cell")
    mean: float = Field(description="Mean daily return (a fraction)")
    positive: float = Field(description="Share of the days up, 0..1")
    ci_low: float | None = Field(description="95% interval of the mean, from 30 days")
    ci_high: float | None
    p: float | None = Field(description="Welch's two-sided p against the rest of its cut")
    p_holm: float | None = Field(description="Holm-adjusted over every cell of the three cuts")


class SeasonalityResponse(BaseModel):
    symbol: str
    returns: sn.Kind
    first: str = Field(description="First day kept, YYYY-MM-DD")
    last: str
    months: list[SeasonCell]
    weekdays: list[SeasonCell]
    turn: list[SeasonCell] = Field(description="The turn of the month, then the rest")


def _cells(cells: list[sn.Cell]) -> list[SeasonCell]:
    return [
        SeasonCell(
            label=c.label,
            n=c.n,
            mean=c.mean,
            positive=c.positive,
            ci_low=None if c.ci is None else c.ci[0],
            ci_high=None if c.ci is None else c.ci[1],
            p=c.p,
            p_holm=c.p_holm,
        )
        for c in cells
    ]


@router.get("/seasonality", response_model=SeasonalityResponse)
def get_seasonality(
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    returns: sn.Kind = "log",
    adjusted: bool = True,
    origin: Annotated[
        int | None, Query(description="Up to this time (UTC epoch seconds; replay)")
    ] = None,
) -> SeasonalityResponse:
    result = service.get_bars(symbol, Interval.D1, adjusted=adjusted, limit=1_000_000_000)
    frame = result.frame
    if origin is not None:
        frame = frame.take(frame.time <= origin)
    if (frame.close <= 0).any():
        raise NonPositivePricesError(
            f"{result.symbol.display} has closes at or under zero (a spread), which have no "
            "return to cut by season."
        )
    out = sn.seasonality(frame.time, frame.close, returns)
    if out is None:
        raise NoWholeMonthError(
            f"{result.symbol.display} has no whole calendar month of daily bars yet "
            "(the first and the running month are left out)."
        )
    first, last = ts_to_iso_dates(np.array([out.first, out.last]))
    return SeasonalityResponse(
        symbol=result.symbol.symbol,
        returns=returns,
        first=first,
        last=last,
        months=_cells(out.months),
        weekdays=_cells(out.weekdays),
        turn=_cells(out.turn),
    )
