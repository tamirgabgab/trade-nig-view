"""Saved backtest runs in ``app.db`` (XY2, ADR 0173).

Every finished run is a row: its request, a summary for the list, and the whole response as it was
(JSON, zlib-compressed), so reopening it shows exactly what was seen without running again. A run
is either Recent (the newest ``RECENT_CAP`` within ``RECENT_BYTES``; a new one pushes the oldest
out) or kept under a name (outside the cap). ``key`` is a hash of the request and the response:
the same run again (a reload of the page asks for it again) is not a new row, the same request on
grown bars is. A delete only marks the row, so Undo puts it back; marked rows go for good an hour
later.
"""

from __future__ import annotations

import json
import threading
import time
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app.storage.documents import connect

#: Recent runs kept, and the bytes they may take together (a long intraday run takes MBs); the
#: newest is always kept. A kept run is not counted.
RECENT_CAP = 50
RECENT_BYTES = 100_000_000
#: How long a deleted run can still be put back (seconds).
UNDO_SECONDS = 3600
#: The stored response's format (bump on an incompatible change; old rows are read as they were).
VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS backtest_runs (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    key      TEXT NOT NULL UNIQUE,
    ran_at   INTEGER NOT NULL,
    name     TEXT,
    kept     INTEGER NOT NULL DEFAULT 0,
    deleted  INTEGER,
    summary  TEXT NOT NULL,
    request  TEXT NOT NULL,
    version  INTEGER NOT NULL,
    response BLOB NOT NULL
)
"""
_ROW = "id, ran_at, name, kept, summary, length(response)"

Json = dict[str, object]


@dataclass(frozen=True, slots=True)
class Row:
    """A run in the list (no response)."""

    id: int
    ran_at: int
    name: str | None
    kept: bool
    summary: Json
    size: int


def _row(r: tuple[int, int, str | None, int, str, int]) -> Row:
    return Row(r[0], r[1], r[2], bool(r[3]), json.loads(r[4]), r[5])


class BacktestRuns:
    """Thread-safe (one lock) access to the saved runs."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.execute(_SCHEMA)

    def add(
        self, key: str, request: Mapping[str, object], summary: Mapping[str, object], response: str
    ) -> int:
        """Save a finished run (its response as JSON text); the same ``key`` again is the row
        already there (left as it is, deleted too). The oldest Recent runs past the cap go, and
        deletes older than an hour."""
        now = int(time.time())
        blob = zlib.compress(response.encode(), 6)
        with self._lock, self._conn:
            found = self._conn.execute("SELECT id FROM backtest_runs WHERE key = ?", (key,))
            row = found.fetchone()
            if row is not None:  # a deleted one stays deleted
                return int(row[0])
            cur = self._conn.execute(
                "INSERT INTO backtest_runs (key, ran_at, summary, request, version, response) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (key, now, json.dumps(summary), json.dumps(request), VERSION, blob),
            )
            self._conn.execute(
                "DELETE FROM backtest_runs WHERE id IN (SELECT id FROM (SELECT id, "
                "row_number() OVER w AS n, sum(length(response)) OVER w AS total "
                "FROM backtest_runs WHERE kept = 0 AND deleted IS NULL "
                "WINDOW w AS (ORDER BY ran_at DESC, id DESC)) "
                "WHERE n > 1 AND (n > ? OR total > ?))",
                (RECENT_CAP, RECENT_BYTES),
            )
            self._conn.execute("DELETE FROM backtest_runs WHERE deleted < ?", (now - UNDO_SECONDS,))
            return int(cur.lastrowid or 0)

    def list(self) -> list[Row]:
        """Kept and Recent runs, newest first (deleted ones left out)."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT {_ROW} FROM backtest_runs WHERE deleted IS NULL "  # noqa: S608 - constant
                "ORDER BY ran_at DESC, id DESC"
            ).fetchall()
        return [_row(r) for r in rows]

    def get(self, run_id: int) -> tuple[Row, Json, str] | None:
        """The row, its request and its response's JSON text, as saved; None if gone."""
        with self._lock:
            r = self._conn.execute(
                f"SELECT {_ROW}, request, response FROM backtest_runs "  # noqa: S608 - constant
                "WHERE id = ? AND deleted IS NULL",
                (run_id,),
            ).fetchone()
        if r is None:
            return None
        return _row(r[:6]), json.loads(r[6]), zlib.decompress(r[7]).decode()

    def update(self, run_id: int, name: str | None, kept: bool) -> Row | None:
        """Name a run and keep it outside the cap, or let it go back among the Recent ones."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE backtest_runs SET name = ?, kept = ? WHERE id = ? AND deleted IS NULL",
                (name, int(kept), run_id),
            )
        return self._one(run_id)

    def delete(self, run_id: int) -> bool:
        """Mark a run deleted (``restore`` puts it back within the hour); False if not there."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE backtest_runs SET deleted = ? WHERE id = ? AND deleted IS NULL",
                (int(time.time()), run_id),
            )
        return cur.rowcount > 0

    def restore(self, run_id: int) -> Row | None:
        """Undo a delete."""
        with self._lock, self._conn:
            self._conn.execute("UPDATE backtest_runs SET deleted = NULL WHERE id = ?", (run_id,))
        return self._one(run_id)

    def _one(self, run_id: int) -> Row | None:
        with self._lock:
            r = self._conn.execute(
                f"SELECT {_ROW} FROM backtest_runs "  # noqa: S608 - constant
                "WHERE id = ? AND deleted IS NULL",
                (run_id,),
            ).fetchone()
        return None if r is None else _row(r)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
