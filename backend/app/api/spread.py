"""``GET /api/spread`` - the spread pane: the time-weighted bid-ask spread of each bar to the
second (A2b, ADR 0054)."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_spread_service
from app.data.bar_service import BarService
from app.data.spread_service import SpreadService
from app.errors import ChartLabError
from app.models.bars import Interval

router = APIRouter(tags=["spread"])

MAX_RANGE_S = 3600
"""An hour a request: the chart asks one five-minute chunk at a time."""


class SpreadRangeError(ChartLabError):
    status = HTTPStatus.UNPROCESSABLE_ENTITY
    code = "spread_range"


class SpreadBar(BaseModel):
    time: int = Field(description="UTC epoch seconds of the bar start, as in /api/bars")
    cents: float = Field(description="Time-weighted quoted spread, in cents at the chart's prices")
    bps: float = Field(description="Time-weighted quoted spread over the mid, in basis points")


class SpreadResponse(BaseModel):
    symbol: str
    interval: Interval
    bars: list[SpreadBar] = Field(
        description="The bars inside regular sessions that had a two-sided quote"
    )


@router.get("/spread", response_model=SpreadResponse)
def get_spread(
    bar_service: Annotated[BarService, Depends(get_bar_service)],
    service: Annotated[SpreadService, Depends(get_spread_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    interval: Interval,
    start: Annotated[int, Query(ge=0, description="UTC epoch seconds, inclusive")],
    end: Annotated[int, Query(ge=0, description="UTC epoch seconds, inclusive")],
) -> SpreadResponse:
    """The spread of each ``interval`` bar (1s to 30s) from ``start`` to ``end``, from the SIP
    quotes (Alpaca); the parts not cached yet are downloaded first."""
    if not 0 <= end - start < MAX_RANGE_S:
        raise SpreadRangeError(f"start..end must be under {MAX_RANGE_S} s, start first")
    info = bar_service.resolve(symbol)
    time, cents, bps = service.bars(info, interval, start, end)
    keep = np.isfinite(cents)  # NaN: no quote counted in the bar
    bars = [
        SpreadBar(time=int(t), cents=float(c), bps=float(b))
        for t, c, b in zip(time[keep], cents[keep], bps[keep], strict=True)
    ]
    return SpreadResponse(symbol=info.symbol, interval=interval, bars=bars)
