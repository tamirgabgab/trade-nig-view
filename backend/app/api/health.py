"""``GET /api/health`` — liveness and configuration summary; ``GET /api/status`` — the background
services (DH8, ``app.status``)."""

from __future__ import annotations

from typing import Annotated, Literal, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app import __version__
from app.api.deps import get_bar_service
from app.config import Settings, get_settings
from app.data.bar_service import BarService
from app.status import Monitor, ServicesOut

router = APIRouter(tags=["health"])


def get_monitor(request: Request) -> Monitor:
    return cast("Monitor", request.app.state.status)


class ProviderStatus(BaseModel):
    """One market-data provider in the active chain (in priority order)."""

    id: str
    enabled: bool


class HealthResponse(BaseModel):
    """Response body of ``GET /api/health``."""

    status: Literal["ok"]
    version: str
    offline: bool
    providers: list[ProviderStatus]
    attention: int = Field(
        description="Background services that are late or failed, at the last look (DH8)"
    )


@router.get("/health", response_model=HealthResponse)
def health(
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[BarService, Depends(get_bar_service)],
    monitor: Annotated[Monitor, Depends(get_monitor)],
) -> HealthResponse:
    """Report that the API is up, its version, offline mode and the active data providers."""
    return HealthResponse(
        status="ok",
        version=__version__,
        offline=settings.offline,
        providers=[ProviderStatus(id=pid, enabled=True) for pid in service.provider_ids],
        attention=monitor.attention,
    )


@router.get("/status", response_model=ServicesOut)
def status(monitor: Annotated[Monitor, Depends(get_monitor)]) -> ServicesOut:
    """Every background service now (DH8): its state, when it last worked and does next, and what
    to do while it does not."""
    return monitor.look()
