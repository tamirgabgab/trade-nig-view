"""``/api/research-universe`` (QB4, ADR 0148): the research universe's load, read from the bars
cache and the backfill queue's stored intent (nothing downloads here, so it answers within the
screen's 200 ms); ``POST /load`` puts its daily bars in the queue, now and on every later run.

Counted: the members of the S&P 500 since Settings > Quant's first year (``app.data.research``),
today's and past ones, each loaded (daily bars cached), missing (no provider has its bars, or
they are not its own: the reason), failing (retried later) or still queued; the ETFs; the
members by sector (today's members only: the past ones have no sector). ``past_missing_share``
is the survivorship limit written beside every universe-wide result: the share of past members
without bars, once none is queued.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.deps import get_backfill, get_bar_service
from app.data.backfill import BackfillQueue
from app.data.bar_service import BarService
from app.data.providers.alpaca import AlpacaProvider
from app.data.research import ResearchUniverse
from app.models.bars import Interval
from app.models.symbols import Sector
from app.settings_live import LiveSettings

router = APIRouter(tags=["research-universe"])


class SectorCount(BaseModel):
    sector: Sector
    members: int = Field(description="Today's members in the sector")
    loaded: int


class MissingMember(BaseModel):
    symbol: str
    name: str
    current: bool = Field(description="In the index today")
    reason: str


class ResearchUniverseOut(BaseModel):
    as_of: date = Field(description="The last day the membership file knows")
    since: date = Field(description="The first day of the daily bars (Settings > Quant)")
    loading: bool = Field(description="Load was pressed: the bars are kept current by the queue")
    members: int = Field(description="Members of the S&P 500 since `since`, today's and past")
    current: int
    past: int
    loaded: int = Field(description="Members with daily bars")
    from_alpaca: int = Field(description="Loaded members whose bars came from Alpaca")
    missing: int
    failing: int = Field(description="Members whose download failed in this run: retried later")
    queued: int = Field(description="Members waiting their turn")
    past_missing_share: float | None = Field(
        description="Past members without bars over all past members, once none is queued"
    )
    etfs: int
    etfs_loaded: int
    sectors: list[SectorCount]
    unknown_sector: int = Field(
        description="Members in no sector's row: the past members (no sector) and any other"
    )
    missing_members: list[MissingMember]


def get_research_universe(request: Request) -> ResearchUniverse:
    return cast("ResearchUniverse", request.app.state.research_universe)


def _since(request: Request) -> date:
    return cast("LiveSettings", request.app.state.live).research_since()


Research = Annotated[ResearchUniverse, Depends(get_research_universe)]
Queue = Annotated[BackfillQueue, Depends(get_backfill)]
Service = Annotated[BarService, Depends(get_bar_service)]


@router.get("/research-universe")
def research_universe(
    research: Research, queue: Queue, service: Service, since: Annotated[date, Depends(_since)]
) -> ResearchUniverseOut:
    daily = Interval.D1.value
    depths = service.depths()  # one read of the cache, not one per symbol
    missing = queue.research_missing()
    failing = queue.research_failing()
    members = [m for m in research.members if (m.stays[-1].last or research.as_of) >= since]
    held = {m.info.symbol: depths.get((m.info.symbol, daily)) for m in members}
    loaded = {s for s, d in held.items() if d is not None and s not in missing}
    past = [m for m in members if not m.current]
    queued = sum(1 for s in held if s not in loaded and s not in missing and s not in failing)
    past_missing = sum(1 for m in past if m.info.symbol not in loaded)
    by_sector: dict[Sector, list[str]] = {}
    for m in members:
        if m.current and m.info.sector is not None:
            by_sector.setdefault(m.info.sector, []).append(m.info.symbol)
    return ResearchUniverseOut(
        as_of=research.as_of,
        since=since,
        loading=queue.research_loading,
        members=len(members),
        current=len(members) - len(past),
        past=len(past),
        loaded=len(loaded),
        from_alpaca=sum(
            1 for s in loaded if (d := held[s]) is not None and d[0].source == AlpacaProvider.id
        ),
        missing=sum(1 for s in held if s in missing),
        failing=sum(1 for s in held if s in failing),
        queued=queued,
        past_missing_share=None if queued or not past else past_missing / len(past),
        etfs=len(research.etfs),
        etfs_loaded=sum(1 for e in research.etfs if (e.symbol, daily) in depths),
        sectors=[
            SectorCount(sector=k, members=len(v), loaded=sum(1 for s in v if s in loaded))
            for k, v in sorted(by_sector.items())
        ],
        unknown_sector=len(members) - sum(len(v) for v in by_sector.values()),
        missing_members=[
            MissingMember(
                symbol=m.info.symbol,
                name=m.info.name,
                current=m.current,
                reason=missing[m.info.symbol],
            )
            for m in members
            if m.info.symbol in missing
        ],
    )


@router.post("/research-universe/load", status_code=204)
def load(queue: Queue) -> None:
    """Put the research universe's daily bars in the backfill queue (kept across restarts)."""
    queue.load_research()
