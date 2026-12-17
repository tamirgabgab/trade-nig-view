"""``GET /api/data-quality``: what ChartLab holds of a symbol and where it came from (ADR 0045).

The series come from the cache only (nothing is downloaded); the scoreboard compares an Alpaca
series with Yahoo's bars of the same days, downloading Yahoo's on request (``app.data.scoreboard``).
"""

from __future__ import annotations

import math
from datetime import date
from http import HTTPStatus
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field

from app.api.deps import get_backfill, get_bar_service, get_corporate_actions
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.corporate_actions import CorporateActions, Kind, Status
from app.data.providers.alpaca import serves
from app.data.scoreboard import compare
from app.errors import IntervalUnavailableError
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
    open_days: int | None = Field(
        description="Daily only, NYSE or TASE: the days the exchange was open from the first bar "
        "to the last (holidays known); null elsewhere"
    )
    unpriced_days: int | None = Field(
        description="Of those open days, the ones with no bar: no price is carried or made up"
    )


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


class ActionRow(BaseModel):
    kind: Kind
    alpaca_date: date | None = Field(description="Ex date in Alpaca's list")
    alpaca: float | None = Field(
        description="Dividend per share of today (divided by Alpaca's later splits) or split ratio"
    )
    yahoo_date: date | None
    yahoo: float | None
    status: Status


class OtherAction(BaseModel):
    type: str = Field(description="Alpaca's type, e.g. 'spin_offs', 'name_changes'")
    date: date | None
    detail: str


class ActionsResponse(BaseModel):
    symbol: str
    start: date
    end: date = Field(description="Yahoo's last bar: later ex dates are not compared yet")
    rows: list[ActionRow]
    other: list[OtherAction] = Field(description="The symbol's other actions, listed only")
    disagreements: int


class ActionsSummaryRow(BaseModel):
    symbol: str
    display: str
    checked: date | None = Field(description="The day of its stored check; null: not yet")
    dividends: int = Field(description="Dividends compared, since 2016")
    splits: int
    disagreements: int
    error: str | None = Field(description="Why its last check failed")


class ActionsSummaryResponse(BaseModel):
    enabled: bool = Field(description="False without both Alpaca and Yahoo: nothing is checked")
    rows: list[ActionsSummaryRow] = Field(description="Every US stock and ETF")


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
                open_days=s.open_days,
                unpriced_days=s.unpriced_days,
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
    if cached.source != "alpaca":
        raise IntervalUnavailableError(
            f"The comparison needs an Alpaca series ({info.symbol} {base} comes from "
            f"{cached.source})"
        )
    yahoo = service.yahoo_window(info, base)
    score = compare(cached.frame, yahoo)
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


@router.get(
    "/data-quality/actions",
    response_model=ActionsResponse,
    responses={204: {"description": "No check: no Alpaca, or not a US stock or ETF"}},
)
def get_actions(
    service: Annotated[BarService, Depends(get_bar_service)],
    actions: Annotated[CorporateActions | None, Depends(get_corporate_actions)],
    symbol: Annotated[str, Query(min_length=1, max_length=20)],
) -> ActionsResponse | Response:
    """Alpaca's dividends and splits of ``symbol`` since 2016 against Yahoo's (checked once a day;
    a disagreement is shown, never corrected), and its other corporate actions."""
    info = service.resolve(symbol)
    if actions is None or not serves(info):
        return Response(status_code=HTTPStatus.NO_CONTENT)
    check = actions.check(info)
    return ActionsResponse(
        symbol=info.symbol,
        start=check.start,
        end=check.end,
        rows=[ActionRow.model_validate(r, from_attributes=True) for r in check.rows],
        other=[OtherAction.model_validate(o, from_attributes=True) for o in check.other],
        disagreements=check.disagreements,
    )


@router.get("/data-quality/actions/all", response_model=ActionsSummaryResponse)
def get_actions_summary(
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    actions: Annotated[CorporateActions | None, Depends(get_corporate_actions)],
) -> ActionsSummaryResponse:
    """The stored corporate-actions check of every US stock and ETF (E1): the backfill queue
    checks each one once a day, so this reads no provider."""
    return ActionsSummaryResponse(
        enabled=actions is not None and queue.live,
        rows=[
            ActionsSummaryRow(
                symbol=s.info.symbol,
                display=s.info.display,
                checked=s.checked,
                dividends=s.dividends,
                splits=s.splits,
                disagreements=s.disagreements,
                error=s.error,
            )
            for s in queue.actions_summary()
        ],
    )
