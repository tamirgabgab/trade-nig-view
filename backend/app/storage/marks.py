"""What the user marked as checked, in ``app.db`` (DC1, ADR 0276): a demo step (its id, passed or
failed, a note) and the year's bank checks (``bank 2026 fee``, passed). One row each; a mark with
neither a result nor a note is no row. A step that left ``HANDOFF.md`` keeps its mark.

Personal, as the notes may say anything: no Claude tool reads it.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.storage.documents import connect

SCHEMA_V20 = """
CREATE TABLE IF NOT EXISTS marks (
    id     TEXT PRIMARY KEY,
    result TEXT CHECK (result IN ('passed', 'failed')),
    note   TEXT NOT NULL,
    at     REAL NOT NULL
)"""


class NewMark(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    result: Literal["passed", "failed"] | None = None
    note: str = Field(default="", max_length=2000)


class Mark(NewMark):
    at: float = Field(description="UTC epoch seconds")


class Marks:
    """The ``marks`` table (thread-safe: one lock)."""

    def __init__(self, path: Path) -> None:
        self._lock = threading.Lock()
        self._conn = connect(path)
        with self._lock, self._conn:
            self._conn.execute(SCHEMA_V20)

    def list(self) -> list[Mark]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, result, note, at FROM marks ORDER BY at"
            ).fetchall()
        return [Mark(id=r[0], result=r[1], note=r[2], at=r[3]) for r in rows]

    def put(self, mark: NewMark) -> None:
        note = mark.note.strip()
        with self._lock, self._conn:
            if mark.result is None and not note:
                self._conn.execute("DELETE FROM marks WHERE id = ?", (mark.id,))
            else:
                self._conn.execute(
                    "INSERT OR REPLACE INTO marks (id, result, note, at) VALUES (?, ?, ?, ?)",
                    (mark.id, mark.result, note, time.time()),
                )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
