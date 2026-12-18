"""A note per symbol (SA1): one line or a few, kept in ``app.db``, shown on the chart's legend, the
symbol card and the watchlist. Claude does not read them (the user's answer)."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, StringConstraints

NOTE_CHARS = 500


class SymbolNoteUpdate(BaseModel):
    note: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=NOTE_CHARS)
    ]


class SymbolNote(BaseModel):
    symbol: str
    note: str
    updated_at: str  # ISO 8601 UTC, when it was last saved


class SymbolNoteList(BaseModel):
    notes: list[SymbolNote]
