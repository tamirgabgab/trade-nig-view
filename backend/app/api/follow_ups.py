"""``/api/follow-ups`` - the shadow trades of the alerts' firings, each alert's record, and 'I
took it' (NT4, ADR 0167). Paper only: nothing here reaches an account or an order."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request, Response

from app.api.agents import Desk, clock, get_desk
from app.api.deps import get_alerts, get_bar_service, get_earnings, get_live_feed
from app.api.journal import DecisionIn, get_decisions, get_journal_tags, post_decision
from app.api.trade_size import get_day_entries
from app.data.alerts import AlertService
from app.data.bar_service import BarService, LiveMinutes
from app.data.follow_ups import FollowUpService
from app.models.follow_ups import FollowUps, ShadowTrade
from app.storage.decisions import Decisions
from app.storage.documents import DocumentStore
from app.storage.journal_tags import JournalTags

router = APIRouter(tags=["follow-ups"])


def get_follow_ups(request: Request) -> FollowUpService:
    return cast(FollowUpService, request.app.state.follow_ups)


@router.get("/follow-ups", response_model=FollowUps)
def list_follow_ups(
    service: Annotated[FollowUpService, Depends(get_follow_ups)],
    alerts: Annotated[AlertService, Depends(get_alerts)],
) -> FollowUps:
    """The trades (waiting, open, closed), newest first, and each alert's record (against the
    study a watcher came from, NT5)."""
    links = {a.id: a.research for a in alerts.snapshot().alerts if a.research is not None}
    return FollowUps(trades=service.trades(), records=service.records(links))


@router.post(
    "/follow-ups/{trade_id}/decision",
    response_model=ShadowTrade,
    responses={404: {"description": "No such trade (problem+json)"}},
)
def took_it(
    trade_id: str,
    body: DecisionIn,
    service: Annotated[FollowUpService, Depends(get_follow_ups)],
    decisions: Annotated[Decisions, Depends(get_decisions)],
    tags: Annotated[JournalTags, Depends(get_journal_tags)],
    bars: Annotated[BarService, Depends(get_bar_service)],
    live: Annotated[LiveMinutes | None, Depends(get_live_feed)],
    desk: Annotated[Desk, Depends(get_desk)],
    entries: Annotated[DocumentStore, Depends(get_day_entries)],
    earnings: Annotated[DocumentStore, Depends(get_earnings)],
    now_: Annotated[datetime, Depends(clock)],
    response: Response,
) -> ShadowTrade:
    """'I took it': record the DT13 decision (``POST /api/journal``'s own code) and link it to
    this trade."""
    service.trade(trade_id)  # an unknown trade is refused before anything is recorded
    post_decision(body, decisions, tags, bars, live, desk, entries, earnings, now_, response)
    return service.link(trade_id, response.headers["Location"].rsplit("/", 1)[1])
