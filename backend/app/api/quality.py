"""``GET /api/data-quality``: what ChartLab holds of a symbol and where it came from (ADR 0045).

The series come from the cache only (nothing is downloaded); the scoreboard compares an Alpaca
series with Yahoo's bars of the same days, downloading Yahoo's on request (``app.data.scoreboard``).
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import get_bar_service
from app.data.bar_service import BarService
from app.data.providers.base import ProviderError
from app.data.providers.yahoo import INTRADAY_MAX_DAYS
from app.data.scoreboard import compare
from app.data.validate import validate_bars
from app.errors import DataUnavailableError, IntervalUnavailableError
from app.models.bars import Interval

router = APIRouter(tags=["data quality"])


class SeriesQuality(BaseModel):
    series: str = Field(
        description="Base interval of the cached series; '+ext' with extended hours"
    )
    source: str = Field(description="Provider that filled it: 'alpaca' (SIP), 'yahoo', ...")
    bars: int
    first: int | None = Field(description="UTC epoch seconds of the oldest bar")
    last: int | None = Field(description="UTC epoch seconds of the newest bar")
    covered_from: date = Field(description="First date asked from the provider")
    covered_to: date = Field(description="Last date asked from the provider")
    fetched_at: int = Field(description="UTC epoch seconds of the last refresh")
    stale: bool = Field(description="Older than its refresh interval")
    window_days: int | None = Field(description="Days the provider keeps (Yahoo's minutes)")
    more_on_scroll: bool = Field(description="Older bars download as the chart scrolls back")


class QualityResponse(BaseModel):
    symbol: str
    series: list[SeriesQuality]


class ScoreboardResponse(BaseModel):
    symbol: str
    interval: str
    common: int = Field(description="Bars both have on the span they share")
    only_alpaca: int
    only_yahoo: int
    close_bp_median: float | None = Field(description="|close difference| in basis points")
    close_bp_p99: float | None
    close_bp_max: float | None
    volume_ratio_median: float | None = Field(description="Alpaca's volume over Yahoo's")


@router.get("/data-quality", response_model=QualityResponse)
def get_quality(
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> QualityResponse:
    """Every cached series of ``symbol``: source, span, bars, freshness and depth."""
    info = service.resolve(symbol)
    return QualityResponse(
        symbol=info.symbol,
        series=[
            SeriesQuality(
                series=s.key,
                source=s.source,
                bars=s.bars,
                first=s.first,
                last=s.last,
                covered_from=s.covered_from,
                covered_to=s.covered_to,
                fetched_at=int(s.fetched_at),
                stale=s.stale,
                window_days=s.window_days,
                more_on_scroll=s.more_on_scroll,
            )
            for s in service.series_status(info)
        ],
    )


def _finite(x: float) -> float | None:
    return None if math.isnan(x) else x


@router.get("/data-quality/scoreboard", response_model=ScoreboardResponse)
def get_scoreboard(
    service: Annotated[BarService, Depends(get_bar_service)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
    interval: Literal["1m", "5m", "1h"] = "1m",
) -> ScoreboardResponse:
    """The symbol's Alpaca series against Yahoo's bars of the days both have."""
    info = service.resolve(symbol)
    base = Interval(interval)
    cached = service.history(info, base)
    yahoo = service.provider("yahoo")
    if cached.source != "alpaca" or yahoo is None:
        raise IntervalUnavailableError(
            f"The comparison needs an Alpaca series and Yahoo in DATA_PROVIDERS "
            f"({info.symbol} {base} comes from {cached.source})"
        )
    today = datetime.now(UTC).date()
    try:
        raw = yahoo.fetch_intraday(
            info, base, today - timedelta(days=INTRADAY_MAX_DAYS[base]), today
        )
    except ProviderError as exc:
        raise DataUnavailableError(f"Yahoo's {base} bars for {info.symbol}: {exc}") from exc
    score = compare(cached.frame, validate_bars(raw, symbol=info.symbol)[0])
    return ScoreboardResponse(
        symbol=info.symbol,
        interval=interval,
        common=score.common,
        only_alpaca=score.only_alpaca,
        only_yahoo=score.only_yahoo,
        close_bp_median=_finite(score.close_bp_median),
        close_bp_p99=_finite(score.close_bp_p99),
        close_bp_max=_finite(score.close_bp_max),
        volume_ratio_median=_finite(score.volume_ratio_median),
    )
