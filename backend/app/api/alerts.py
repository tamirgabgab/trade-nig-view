"""``/api/alerts`` - price and indicator alerts (G8, ADR 0082), checked on the server while the app
runs (``app.data.alerts``): list them with the log of their firings, create one, change a price
alert in place (QW3), pause or resume it, delete it, clear the log. The page polls the list and
shows each new firing (``seq``). DT7 (ADR 0127): a plan's three alerts in one call, and deleting
the expired dated alerts. WV3 (ADR 0263): one alert each for several symbols in one call.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Response
from pydantic import BaseModel, ConfigDict

from app.api.deps import get_alerts
from app.data.alerts import (
    Alert,
    AlertBatch,
    AlertBatchIn,
    AlertIn,
    Alerts,
    AlertService,
    PlanAlerts,
    PlanAlertsIn,
)

router = APIRouter(tags=["alerts"])

AlertId = Annotated[str, Path(min_length=1, max_length=64)]
_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"description": "No alert with this id (problem+json)"}
}


class ActiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    active: bool


@router.get("/alerts", response_model=Alerts)
def list_alerts(service: Annotated[AlertService, Depends(get_alerts)]) -> Alerts:
    """Every alert (newest first) and the last 200 firings (newest first)."""
    return service.snapshot()


@router.post(
    "/alerts",
    response_model=Alert,
    status_code=HTTPStatus.CREATED,
    responses={404: {"description": "Unknown symbol (problem+json)"}},
)
def create_alert(body: AlertIn, service: Annotated[AlertService, Depends(get_alerts)]) -> Alert:
    """A new alert, armed from the price and the bar of now: history never fires it."""
    return service.create(body)


@router.post(
    "/alerts/batch",
    response_model=AlertBatch,
    status_code=HTTPStatus.CREATED,
    responses={422: {"description": "One of them is refused, or over 100 (problem+json)"}},
)
def create_alerts(
    body: AlertBatchIn, service: Annotated[AlertService, Depends(get_alerts)]
) -> AlertBatch:
    """One alert each for several symbols: all or none."""
    return service.create_batch(body)


@router.post(
    "/alerts/plan",
    response_model=PlanAlerts,
    status_code=HTTPStatus.CREATED,
    responses={422: {"description": "Over the 100 alerts, or no sessions (problem+json)"}},
)
def alert_my_plan(
    body: PlanAlertsIn, service: Annotated[AlertService, Depends(get_alerts)]
) -> PlanAlerts:
    """A plan's stop, target and flat-by time as three alerts dated to its day: all or none."""
    return service.create_plan(body)


class Deleted(BaseModel):
    deleted: int


@router.delete("/alerts/expired", response_model=Deleted)
def delete_expired_alerts(service: Annotated[AlertService, Depends(get_alerts)]) -> Deleted:
    """Delete every dated alert whose day has passed."""
    return Deleted(deleted=service.delete_expired())


@router.delete("/alerts/log", status_code=HTTPStatus.NO_CONTENT, response_class=Response)
def clear_alerts_log(service: Annotated[AlertService, Depends(get_alerts)]) -> None:
    """Forget every firing (the alerts stay)."""
    service.clear_log()


@router.put("/alerts/{alert_id}", response_model=Alert, responses=_NOT_FOUND)
def set_alert_active(
    alert_id: AlertId, body: ActiveIn, service: Annotated[AlertService, Depends(get_alerts)]
) -> Alert:
    """Pause or resume an alert; resumed, it is armed afresh."""
    return service.set_active(alert_id, body.active)


@router.patch(
    "/alerts/{alert_id}",
    response_model=Alert,
    responses=_NOT_FOUND | {422: {"description": "Not an active price alert, or a trade plan's"}},
)
def update_alert(
    alert_id: AlertId, body: AlertIn, service: Annotated[AlertService, Depends(get_alerts)]
) -> Alert:
    """Change a price alert in place: its firings and follow-ups stay, and it is armed afresh."""
    return service.update(alert_id, body)


@router.delete(
    "/alerts/{alert_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=_NOT_FOUND,
)
def delete_alert(alert_id: AlertId, service: Annotated[AlertService, Depends(get_alerts)]) -> None:
    service.delete(alert_id)
