"""``/api/backfill``: the background download of every symbol's history (E1, ADR 0066).

``GET`` is the table of the Data quality tab (each symbol's depth, state and last error, read
from the cache and the stored intent: nothing downloads); ``start`` and ``pause`` run and stop
the intraday backfill; ``POST /minute`` marks a symbol whose ``1m`` bars go back to 2016 too.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_backfill, get_bar_service
from app.data.backfill import BackfillQueue, Depth, NotBackfillableError, RowState
from app.data.bar_service import BarService
from app.data.flow_service import SESSIONS

router = APIRouter(tags=["backfill"])


class DepthOut(BaseModel):
    covered_from: date = Field(description="First date asked of the provider")
    first: date | None = Field(description="The oldest bar there is; later for a newer listing")
    source: str
    complete: bool = Field(description="Nothing older is left to download")


class BackfillRow(BaseModel):
    symbol: str
    display: str
    daily: DepthOut | None
    intraday: dict[str, DepthOut | None] = Field(
        description="By series ('1h', '5m', '1m'): the ones a provider serves back to 2016; "
        "null while nothing of it is cached"
    )
    marked: bool = Field(description="Its 1m bars are backfilled to 2016")
    minute_bytes: int | None = Field(description="Disk the rest of its 1m series would take")
    flow_marked: bool = Field(description="Its order flow is downloaded (E10)")
    flow_done: int | None = Field(
        description="Recent sessions of its order flow stored whole, of `flow_sessions`; null: "
        "no provider has its trades and quotes"
    )
    flow_bytes: int | None = Field(description="Disk the rest of its order flow would take")
    auctions: DepthOut | None = Field(
        description="Its official opening and closing auctions (E7), back to 2016: null for a "
        "symbol without them (not a US stock or ETF) and while none are asked"
    )
    news: DepthOut | None = Field(
        description="Its news headlines (E9), back to 2015: null for a symbol without them (not a "
        "US stock or ETF) and while none are asked"
    )
    state: RowState
    error: str | None = Field(description="The last failure of one of its downloads")
    error_series: str | None


class CurrentJob(BaseModel):
    symbol: str
    series: str = Field(
        description="'1D', '1h', '5m', '1m', 'actions' for a check, 'auctions' for a year of "
        "auctions, 'news' for a year of headlines, or 'flow' for a chunk of order flow"
    )


class BackfillStatus(BaseModel):
    enabled: bool = Field(description="False with OFFLINE=1: fixtures only, nothing downloads")
    available: bool = Field(description="A provider serves intraday bars back to 2016 (Alpaca)")
    running: bool = Field(description="The intraday backfill is on (kept across restarts)")
    blocked: bool = Field(description="Another process (scripts/backfill) is downloading")
    current: CurrentJob | None
    done_days: int = Field(description="Days of intraday history reached, over every series")
    total_days: int
    free_bytes: int = Field(description="Free disk where the cache is")
    flow_sessions: int = Field(
        description="The recent sessions a marked symbol's order flow covers"
    )
    rows: list[BackfillRow]


class MinuteRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    marked: bool = Field(description="Whether its 1m bars are backfilled to 2016 too")


def _depth(depth: Depth | None) -> DepthOut | None:
    return None if depth is None else DepthOut.model_validate(depth, from_attributes=True)


def _status(queue: BackfillQueue) -> BackfillStatus:
    status = queue.status()
    job = status.current
    return BackfillStatus(
        enabled=queue.live,
        available=status.available,
        running=status.running,
        blocked=status.blocked,
        current=None if job is None else CurrentJob(symbol=job.symbol, series=job.series),
        done_days=status.done_days,
        total_days=status.total_days,
        free_bytes=status.free_bytes,
        flow_sessions=SESSIONS,
        rows=[
            BackfillRow(
                symbol=r.info.symbol,
                display=r.info.display,
                daily=_depth(r.daily),
                intraday={base.value: _depth(d) for base, d in r.intraday.items()},
                marked=r.marked,
                minute_bytes=r.minute_bytes,
                flow_marked=r.flow_marked,
                flow_done=r.flow_done,
                flow_bytes=r.flow_bytes,
                auctions=_depth(r.auctions),
                news=_depth(r.news),
                state=r.state,
                error=r.error,
                error_series=r.error_series,
            )
            for r in status.rows
        ],
    )


Queue = Annotated[BackfillQueue, Depends(get_backfill)]


@router.get("/backfill", response_model=BackfillStatus)
def get_backfill_status(queue: Queue) -> BackfillStatus:
    """Every symbol's depth and state, and what the queue is doing."""
    return _status(queue)


@router.post("/backfill/start", response_model=BackfillStatus)
def start_backfill(queue: Queue) -> BackfillStatus:
    """Download 1h and 5m bars back to 2016 (and 1m for the symbols marked), in the background."""
    if not queue.live or not queue.available:
        raise NotBackfillableError(
            "No intraday backfill: it needs alpaca in DATA_PROVIDERS with its keys, not OFFLINE=1"
        )
    queue.start()
    return _status(queue)


@router.post("/backfill/pause", response_model=BackfillStatus)
def pause_backfill(queue: Queue) -> BackfillStatus:
    """Stop after the chunk that is downloading; Start continues from there."""
    queue.pause()
    return _status(queue)


@router.post("/backfill/minute", response_model=BackfillStatus)
def mark_minute(
    queue: Queue,
    service: Annotated[BarService, Depends(get_bar_service)],
    body: MinuteRequest,
) -> BackfillStatus:
    """Mark or unmark one symbol for 1m bars back to 2016 (one a call: two changes both hold)."""
    queue.mark(service.resolve(body.symbol).symbol, body.marked)
    return _status(queue)


class FlowRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    marked: bool = Field(description="Whether its order flow is downloaded")


@router.post("/backfill/flow", response_model=BackfillStatus)
def mark_flow(
    queue: Queue,
    service: Annotated[BarService, Depends(get_bar_service)],
    body: FlowRequest,
) -> BackfillStatus:
    """Mark or unmark one symbol for its order flow: the trades and quotes of its recent
    sessions, classified and stored as sums a minute (E10). What is stored stays."""
    queue.mark_flow(service.resolve(body.symbol).symbol, body.marked)
    return _status(queue)
