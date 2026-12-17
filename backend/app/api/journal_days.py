"""``/api/journal/days`` - the journal's daily note (XY4, ADR 0175): a few lines per calendar day.

A note is a document of its own store in ``app.db`` (so the backup holds it), keyed by its day,
apart from the decisions' append-only table: it changes no recorded number. Saving an empty text
deletes the note but keeps its row, empty, so its revision never starts again: a window still
holding an older one gets a 409 rather than writing over a note made since.
"""

from __future__ import annotations

from datetime import date
from http import HTTPStatus
from typing import Annotated, cast

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from app.errors import ChartLabError
from app.storage.documents import DocumentStore

router = APIRouter(tags=["journal"])

MAX_NOTE = 2_000


class JournalDayNotFoundError(ChartLabError):
    status = HTTPStatus.NOT_FOUND
    code = "journal_day_not_found"


class JournalDay(BaseModel):
    day: str = Field(description="'YYYY-MM-DD'")
    text: str = Field(description="Empty: no note")
    revision: int = Field(ge=0, description="0: not saved")
    updated_at: str = Field(description="UTC ISO time of the last save; '' when not saved")


class JournalDays(BaseModel):
    days: list[JournalDay] = Field(
        description="Every day saved, oldest first; a deleted note's has an empty text"
    )


class JournalDayUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=0, description="The revision the client last read; 0 = a new note")
    text: str = Field(max_length=MAX_NOTE, description="Empty (or blank) deletes the note")


def get_journal_days(request: Request) -> DocumentStore:
    return cast("DocumentStore", request.app.state.journal_days)


Store = Annotated[DocumentStore, Depends(get_journal_days)]


@router.get("/journal/days", response_model=JournalDays)
def list_days(store: Store) -> JournalDays:
    """Every day saved, oldest first (a deleted note's empty, with its revision)."""
    return JournalDays(
        days=sorted(
            (
                JournalDay(day=n, text=str(d["text"]), revision=r, updated_at=u)
                for n, r, u, d in store.list()
            ),
            key=lambda d: d.day,
        )
    )


@router.put("/journal/days/{day}", response_model=JournalDay)
def put_day(day: date, body: JournalDayUpdate, store: Store) -> JournalDay:
    """Save the day's note (``revision`` 0: never saved; a stale one is a 409); an empty text
    deletes it (its row kept, empty)."""
    key = day.isoformat()
    text = body.text.strip()
    if not text and body.revision == 0:
        return JournalDay(day=key, text="", revision=0, updated_at="")
    revision, updated_at = store.put(key, body.revision, {"text": text})
    return JournalDay(day=key, text=text, revision=revision, updated_at=updated_at)
