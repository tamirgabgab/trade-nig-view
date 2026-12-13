"""``/api/notify`` - Telegram's state for Settings > Notifications and a test message (NT1, ADR
0161). Never a token or a chat id: only whether they are set."""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_notifier
from app.notify.service import Notifier, NotifyStatus

router = APIRouter(tags=["notify"])


@router.get("/notify", response_model=NotifyStatus)
def notify_status(notifier: Annotated[Notifier, Depends(get_notifier)]) -> NotifyStatus:
    """Telegram's state: set up, on, the last message and error, the outbox's counts."""
    return notifier.status()


@router.post(
    "/notify/test",
    status_code=HTTPStatus.NO_CONTENT,
    responses={
        422: {"description": "Telegram is not set up, or OFFLINE=1 (problem+json)"},
        502: {"description": "Telegram refused it; the reason, redacted (problem+json)"},
    },
)
def send_test(notifier: Annotated[Notifier, Depends(get_notifier)]) -> Response:
    """Send a test message to Telegram now (not queued: no quiet hours, no cap)."""
    notifier.test()
    return Response(status_code=HTTPStatus.NO_CONTENT)
