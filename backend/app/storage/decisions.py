"""The decision journal's table in ``app.db`` (DT13, ADR 0133): append-only, never rewritten.

One row per event, in the order written: ``decision`` (the user's decision and every input frozen
at that moment), ``outcome`` (joined once its exit or horizon has closed; never recomputed, so a
later dividend or split that re-adjusts the bars cannot move it), ``note`` (a line added later)
and ``void`` (a mistake marked with its reason: it stays visible and leaves the scores). SQLite
enforces it: a row is never updated or deleted, not even by an ``INSERT OR REPLACE`` (whose delete
fires no trigger: a ``BEFORE INSERT`` one refuses the collision first), and a decision has at most
one outcome and one void. The agents' journal (``app.agent.journal``) is another table, never
read or written here.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from app.storage.documents import connect

Kind = Literal["decision", "outcome", "note", "void"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS decision_journal (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    decision  TEXT NOT NULL,
    kind      TEXT NOT NULL CHECK (kind IN ('decision', 'outcome', 'note', 'void')),
    wall      INTEGER NOT NULL,
    body      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS decision_journal_decision ON decision_journal (decision, id);
CREATE UNIQUE INDEX IF NOT EXISTS decision_journal_once ON decision_journal (decision, kind)
WHERE kind IN ('decision', 'outcome', 'void');
CREATE TRIGGER IF NOT EXISTS decision_journal_no_update BEFORE UPDATE ON decision_journal
BEGIN
    SELECT RAISE(ABORT, 'decision_journal is append-only');
END;
CREATE TRIGGER IF NOT EXISTS decision_journal_no_delete BEFORE DELETE ON decision_journal
BEGIN
    SELECT RAISE(ABORT, 'decision_journal is append-only');
END;
CREATE TRIGGER IF NOT EXISTS decision_journal_no_replace BEFORE INSERT ON decision_journal
WHEN EXISTS (SELECT 1 FROM decision_journal WHERE id = NEW.id)
    OR (NEW.kind IN ('decision', 'outcome', 'void') AND EXISTS (
        SELECT 1 FROM decision_journal WHERE decision = NEW.decision AND kind = NEW.kind))
BEGIN
    SELECT RAISE(ABORT, 'decision_journal is append-only');
END;
"""


@dataclass(frozen=True, slots=True)
class Row:
    seq: int
    decision: str
    kind: Kind
    wall: int
    body: dict[str, Any]


class Decisions:
    """The ``decision_journal`` table (thread-safe: one lock)."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def append(self, decision: str, kind: Kind, wall: int, body: dict[str, Any]) -> bool:
        """Append one row; False when the decision already has its one ``outcome`` or ``void``
        (a request at the same moment wrote it first)."""
        try:
            with self._lock, self._conn:
                self._conn.execute(
                    "INSERT INTO decision_journal (decision, kind, wall, body) VALUES (?, ?, ?, ?)",
                    (decision, kind, wall, json.dumps(body, allow_nan=False)),
                )
        except sqlite3.IntegrityError:
            return False
        return True

    def rows(self) -> list[Row]:
        """Every row, in the order written."""
        with self._lock:
            found = self._conn.execute(
                "SELECT id, decision, kind, wall, body FROM decision_journal ORDER BY id"
            ).fetchall()
        return [Row(int(r[0]), str(r[1]), r[2], int(r[3]), json.loads(str(r[4]))) for r in found]

    def close(self) -> None:
        self._conn.close()
