"""``GET /api/spread`` - the spread pane: the time-weighted bid-ask spread of each bar to the
second (A2b, ADR 0055)."""

from __future__ import annotations

from dataclasses import asdict
from http import HTTPStatus
from typing import Annotated

import numpy as np
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service, get_spread_profiles, get_spread_service
from app.data.bar_service import BarService
from app.data.spread_profile import RECENT, SPAN_S, SpreadProfiles
from app.data.spread_service import SpreadService
from app.errors import ChartLabError
from app.models.bars import Interval
from app.models.symbols import SymbolInfo
from app.models.synthetic import LAST_TIME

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
    start: Annotated[int, Query(ge=0, le=LAST_TIME, description="UTC epoch seconds, inclusive")],
    end: Annotated[int, Query(ge=0, le=LAST_TIME, description="UTC epoch seconds, inclusive")],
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


class SpreadCell(BaseModel):
    n: int = Field(description="Samples with a quote")
    quoted_cents: float | None = Field(
        description="Median time-weighted quoted spread, in cents at the day's own prices"
    )
    quoted_bps: float | None = Field(description="Median quoted spread over the mid, in bps")
    paid_cents: float | None = Field(
        description="Median of what the price-setting trades paid, 2|p - mid|, in cents"
    )
    paid_bps: float | None = Field(description="The same over the mid, in bps")


class SpreadSlot(SpreadCell):
    slot: int = Field(
        description="Seconds from 09:30 New York of a full day; a coin's from 00:00 UTC"
    )


class SpreadYear(SpreadCell):
    year: int


class SpreadProfileResponse(BaseModel):
    symbol: str
    utc: bool = Field(description="A coin's table: hourly marks of the UTC day, not New York's")
    span_s: int = Field(description="Seconds each sample spans from its mark")
    recent_days: int = Field(description="Sessions behind by_slot")
    done: int = Field(description="Marks sampled")
    planned: int = Field(description="Marks to sample (the recent sessions and one a quarter)")
    running: bool
    queued: bool
    error: str | None = Field(description="Why the last run stopped; null when it did not fail")
    by_slot: list[SpreadSlot] = Field(description="Medians over the recent sessions, by mark")
    by_year: list[SpreadYear] = Field(description="Medians over every sample of each year")


def _profile(profiles: SpreadProfiles, info: SymbolInfo) -> SpreadProfileResponse:
    symbol = info.symbol
    running, queued, error = profiles.state(symbol)
    done, planned = profiles.progress(info)
    by_slot, by_year = profiles.table(info)
    return SpreadProfileResponse(
        symbol=symbol,
        utc=info.always_open,
        span_s=SPAN_S,
        recent_days=RECENT,
        done=done,
        planned=planned,
        running=running,
        queued=queued,
        error=error,
        by_slot=[SpreadSlot(slot=slot, **asdict(c)) for slot, c in by_slot],
        by_year=[SpreadYear(year=year, **asdict(c)) for year, c in by_year],
    )


@router.get("/spread/profile", response_model=SpreadProfileResponse)
def get_spread_profile(
    bar_service: Annotated[BarService, Depends(get_bar_service)],
    service: Annotated[SpreadService, Depends(get_spread_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> SpreadProfileResponse:
    """The spread by time of day (ADR 0055): what is sampled so far, and the run's state."""
    info = bar_service.resolve(symbol)
    service.source(info)  # 422 without Alpaca's quotes
    return _profile(profiles, info)


@router.post("/spread/profile", response_model=SpreadProfileResponse)
def post_spread_profile(
    bar_service: Annotated[BarService, Depends(get_bar_service)],
    profiles: Annotated[SpreadProfiles, Depends(get_spread_profiles)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> SpreadProfileResponse:
    """Sample the marks not sampled yet, in the background, before any symbol asked earlier."""
    info = bar_service.resolve(symbol)
    profiles.request(info)
    return _profile(profiles, info)
