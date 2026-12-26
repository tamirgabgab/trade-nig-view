"""``GET /api/quotes`` - last price, daily change, sparkline and ranges for the watchlist."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import get_backfill, get_bar_service
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.models.bars import ts_to_date
from app.models.watchlists import MAX_SYMBOLS as WATCHLIST_MAX

router = APIRouter(tags=["quotes"])

MAX_SYMBOLS = WATCHLIST_MAX + 1  # a full watchlist and the chart's symbol (E0)


class QuoteOut(BaseModel):
    symbol: str
    time: str | None
    last: float | None
    previous: float | None = Field(description="The close before it, which `change` is from")
    previous_time: str | None
    source: str | None = Field(description="The provider of its daily bars")
    change: float | None
    change_pct: float | None
    stale: bool
    error: str | None
    pending: bool = Field(
        description="Its download is queued (no values yet) or its refresh is: ask again soon"
    )
    spark: list[float] = Field(description="The last 20 daily closes, oldest first")
    day_low: float | None
    day_high: float | None
    low_52w: float | None = Field(description="Lowest low of the last 365 days of daily bars")
    high_52w: float | None = Field(description="Highest high of the last 365 days of daily bars")


@router.get("/quotes", response_model=list[QuoteOut])
def get_quotes(
    service: Annotated[BarService, Depends(get_bar_service)],
    queue: Annotated[BackfillQueue, Depends(get_backfill)],
    symbols: Annotated[str, Query(description="Comma-separated, e.g. 'AAPL,^GSPC'")],
) -> list[QuoteOut]:
    """Unadjusted last close vs previous close. Per-symbol failures are reported in ``error``.

    Read from the cache: nothing downloads here (E1). A symbol with no daily bars yet, or with
    bars past their refresh interval (served meanwhile), is asked of the backfill queue and is
    ``pending`` until its bars are in."""
    requested = [s.strip() for s in symbols.split(",") if s.strip()][:MAX_SYMBOLS]
    return [
        QuoteOut(
            symbol=q.symbol.symbol,
            time=None if q.time is None else ts_to_date(q.time).isoformat(),
            last=q.last,
            previous=q.previous,
            previous_time=(
                None if q.previous_time is None else ts_to_date(q.previous_time).isoformat()
            ),
            source=q.source,
            change=q.change,
            change_pct=q.change_pct,
            stale=q.stale,
            error=q.error,
            pending=q.pending,
            spark=list(q.spark),
            day_low=q.day_low,
            day_high=q.day_high,
            low_52w=q.low_52w,
            high_52w=q.high_52w,
        )
        for q in service.quotes(requested, queue.daily if queue.live else None)
    ]
