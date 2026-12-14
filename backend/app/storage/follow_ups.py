"""The shadow trades' table in ``app.db`` (NT4, ADR 0167): one row per trade, its body the
``ShadowTrade`` as JSON, rewritten as it plays; a closed one is deleted after Settings' days (0:
kept) and every trade of a deleted alert with it."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from app.models.follow_ups import ShadowTrade
from app.storage.documents import connect

_SCHEMA = """
CREATE TABLE IF NOT EXISTS follow_ups (
    id        TEXT PRIMARY KEY,
    alert_id  TEXT NOT NULL,
    state     TEXT NOT NULL,
    closed_at REAL,
    body      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS follow_ups_alert ON follow_ups (alert_id);
CREATE INDEX IF NOT EXISTS follow_ups_state ON follow_ups (state);
"""


class FollowUps:
    """The ``follow_ups`` table (thread-safe: one lock)."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def put(self, trades: list[ShadowTrade]) -> None:
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT INTO follow_ups (id, alert_id, state, closed_at, body) "
                "VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET state = excluded.state, "
                "closed_at = excluded.closed_at, body = excluded.body",
                [
                    (t.id, t.alert_id, t.state, t.closed_at, json.dumps(t.model_dump(mode="json")))
                    for t in trades
                ],
            )

    def all(self, *, live: bool = False) -> list[ShadowTrade]:
        """Every trade (``live``: the waiting and open ones), oldest first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT body FROM follow_ups WHERE ? OR state != 'closed' ORDER BY rowid",
                (not live,),
            ).fetchall()
        return [ShadowTrade.model_validate_json(r[0]) for r in rows]

    def get(self, trade_id: str) -> ShadowTrade | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT body FROM follow_ups WHERE id = ?", (trade_id,)
            ).fetchone()
        return None if row is None else ShadowTrade.model_validate_json(row[0])

    def delete_alert(self, alert_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM follow_ups WHERE alert_id = ?", (alert_id,))

    def prune(self, before: float) -> int:
        """Delete the trades closed before ``before``; how many."""
        with self._lock, self._conn:
            return self._conn.execute(
                "DELETE FROM follow_ups WHERE state = 'closed' AND closed_at < ?", (before,)
            ).rowcount

    def close(self) -> None:
        self._conn.close()
