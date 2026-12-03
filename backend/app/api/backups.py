"""``/api/backups`` - the backups of ``app.db`` and ``bars.db`` (M0, ADR 0091).

``GET`` is what Settings > Data shows: the folders, the backups, the last failure and a warning
(none before the first backup). ``POST`` backs ``app.db`` up now; a failure is in the answer's
``error`` (and its warning), as the thread's would be. A restore is never done here: it needs the
backend stopped (``scripts/restore``).
"""

from __future__ import annotations

import contextlib
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_backups
from app.storage.backup import BackupError, BackupService

router = APIRouter(tags=["backups"])


class BackupOut(BaseModel):
    kind: Literal["app", "bars"]
    name: str
    time: int  # UTC epoch seconds
    size: int  # bytes


class BackupsOut(BaseModel):
    folder: str
    mirror: str | None  # BACKUP_DIR, the second folder for app.db's backups
    backups: list[BackupOut]  # newest first
    error: str | None  # the last backup's failure, until one succeeds
    mirror_error: str | None
    warning: str | None  # what the app warns about when it opens


def _out(service: BackupService) -> BackupsOut:
    status = service.status()
    return BackupsOut(
        folder=str(status.folder),
        mirror=None if status.mirror is None else str(status.mirror),
        backups=[
            BackupOut(kind=b.kind, name=b.path.name, time=int(b.at.timestamp()), size=b.size)
            for b in status.found
        ],
        error=status.error,
        mirror_error=status.mirror_error,
        warning=status.warning,
    )


@router.get("/backups", response_model=BackupsOut)
def list_backups(service: Annotated[BackupService, Depends(get_backups)]) -> BackupsOut:
    """The backups and their state."""
    return _out(service)


@router.post("/backups", response_model=BackupsOut)
def back_up_now(service: Annotated[BackupService, Depends(get_backups)]) -> BackupsOut:
    """Back ``app.db`` up now (the answer carries a failure in ``error``)."""
    with contextlib.suppress(BackupError):  # the failure is in the status
        service.run("app")
    return _out(service)
