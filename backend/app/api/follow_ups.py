"""``/api/follow-ups`` - the shadow trades of the alerts' firings, each alert's record, and 'I
took it' (NT4, ADR 0167). Paper only: nothing here reaches an account or an order."""

from __future__ import annotations

from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request

from app.api.journal import _known, get_decisions  # pyright: ignore[reportPrivateUsage]
from app.data.follow_ups import FollowUpService
from app.models.follow_ups import DecisionLink, FollowUps, ShadowTrade
from app.storage.decisions import Decisions

router = APIRouter(tags=["follow-ups"])


def get_follow_ups(request: Request) -> FollowUpService:
    return cast(FollowUpService, request.app.state.follow_ups)


@router.get("/follow-ups", response_model=FollowUps)
def list_follow_ups(service: Annotated[FollowUpService, Depends(get_follow_ups)]) -> FollowUps:
    """The trades (waiting, open, closed), newest first, and each alert's record."""
    return FollowUps(trades=service.trades(), records=service.records())


@router.put(
    "/follow-ups/{trade_id}/decision",
    response_model=ShadowTrade,
    responses={404: {"description": "No such trade, or no such decision (problem+json)"}},
)
def link_decision(
    trade_id: str,
    body: DecisionLink,
    service: Annotated[FollowUpService, Depends(get_follow_ups)],
    decisions: Annotated[Decisions, Depends(get_decisions)],
) -> ShadowTrade:
    """'I took it': link the DT13 decision opened from this trade's firing (null: unlink)."""
    if body.decision_id is not None:
        _known(decisions, body.decision_id)
    return service.link(trade_id, body.decision_id)
