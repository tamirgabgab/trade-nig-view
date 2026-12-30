"""The notification centre's table in ``app.db`` (UT4, ADR 0189): every message kept, newest first,
with its kind, its words, where it happened (``link``) and whether it was read.

The backend writes the events it reports (alerts and watchers that fired, the follow-ups, a paper
account's notes, the portfolio's rules, a failed backup, a background service's fault); the page
writes its error toasts and its toasts with Undo or Show (kind ``app``). A message with a ``key`` is
written once (a firing's seq, a note's seq).
Messages older than Settings > Notifications' days are deleted at each write and read.
"""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Callable, Collection, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.storage.documents import connect

Kind = Literal["alert", "watcher", "follow_up", "account", "portfolio", "backup", "service", "app"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS inbox (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    key     TEXT UNIQUE,
    created REAL NOT NULL,
    kind    TEXT NOT NULL,
    title   TEXT NOT NULL,
    body    TEXT NOT NULL DEFAULT '',
    link    TEXT,
    read    INTEGER NOT NULL DEFAULT 0
)"""
INDEX = "CREATE INDEX IF NOT EXISTS inbox_created ON inbox (created)"
DAY = 86400.0


class Link(BaseModel):
    """Where a message happened: a view, a symbol, a side panel tab, a Settings section; each
    optional, read by the page."""

    view: str | None = Field(default=None, max_length=32)
    symbol: str | None = Field(default=None, max_length=64)
    tab: str | None = Field(
        default=None, max_length=32, description="A tab of ``view``, or without one a side panel's"
    )
    settings: str | None = Field(default=None, max_length=32, description="A Settings section id")


class Message(BaseModel):
    id: int
    created: float = Field(description="UTC epoch seconds")
    kind: Kind
    title: str
    body: str = ""
    link: Link | None = None
    read: bool = False


class NewMessage(BaseModel):
    """One message to write (``key``: written once)."""

    kind: Kind
    title: str = Field(min_length=1, max_length=500)
    body: str = Field(default="", max_length=2000)
    link: Link | None = None
    key: str | None = Field(default=None, max_length=128)
    created: float | None = None


class Inbox:
    """The ``inbox`` table (thread-safe: one lock). ``days`` is read at each write."""

    def __init__(
        self,
        path: Path,
        days: Callable[[], int] = lambda: 30,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        self._days, self._clock = days, clock
        with self._lock, self._conn:
            self._conn.execute(SCHEMA)
            self._conn.execute(INDEX)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def add(self, messages: Sequence[NewMessage]) -> None:
        now = self._clock()
        rows = [
            (
                m.key,
                now if m.created is None else m.created,
                m.kind,
                m.title,
                m.body,
                None if m.link is None else m.link.model_dump_json(exclude_none=True),
            )
            for m in messages
        ]
        with self._lock, self._conn:
            self._conn.executemany(
                "INSERT INTO inbox (key, created, kind, title, body, link) "
                "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(key) DO NOTHING",
                rows,
            )
            self._purge(now)

    def _purge(self, now: float) -> None:
        self._conn.execute("DELETE FROM inbox WHERE created < ?", (now - self._days() * DAY,))

    def list(self, kind: Kind | None = None, limit: int = 200) -> tuple[list[Message], int, bool]:
        """The newest ``limit`` messages (of ``kind``), how many of all are unread, and whether
        older ones are kept."""
        with self._lock, self._conn:
            self._purge(self._clock())
            rows = self._conn.execute(
                "SELECT id, created, kind, title, body, link, read FROM inbox "
                "WHERE ? IS NULL OR kind = ? ORDER BY created DESC, id DESC LIMIT ?",
                (kind, kind, limit + 1),
            ).fetchall()
            unread = self._conn.execute("SELECT COUNT(*) FROM inbox WHERE read = 0").fetchone()[0]
        return _messages(rows[:limit]), int(unread), len(rows) > limit

    def since(self, boundary: float, until: float = math.inf) -> list[Message]:
        """Every message created after ``boundary`` and up to ``until``, newest first: no cap
        (Today, UT5; a day's page, WV6)."""
        with self._lock, self._conn:
            self._purge(self._clock())
            rows = self._conn.execute(
                "SELECT id, created, kind, title, body, link, read FROM inbox "
                "WHERE created > ? AND created <= ? ORDER BY created DESC, id DESC",
                (boundary, until),
            ).fetchall()
        return _messages(rows)

    def of_symbol(
        self, symbol: str, kinds: Collection[Kind], limit: int = 200
    ) -> tuple[list[Message], int]:
        """The newest ``limit`` messages of ``kinds`` on ``symbol``, and how many are kept (a
        symbol's page, WV7)."""
        where = (
            "FROM inbox WHERE json_extract(link, '$.symbol') = ? "
            f"AND kind IN ({', '.join('?' * len(kinds))})"
        )
        asked = (symbol, *sorted(kinds))
        with self._lock, self._conn:
            self._purge(self._clock())
            rows = self._conn.execute(
                "SELECT id, created, kind, title, body, link, read "
                f"{where} ORDER BY created DESC, id DESC LIMIT ?",
                (*asked, limit),
            ).fetchall()
            count = self._conn.execute(f"SELECT COUNT(*) {where}", asked).fetchone()[0]
        return _messages(rows), int(count)

    def oldest(self) -> float | None:
        """When the oldest message still here was created: what is before it was not kept."""
        with self._lock:
            return self._conn.execute("SELECT MIN(created) FROM inbox").fetchone()[0]

    def mark_read(self, ids: Sequence[int] | None) -> None:
        """Mark ``ids`` read (None: every message)."""
        with self._lock, self._conn:
            if ids is None:
                self._conn.execute("UPDATE inbox SET read = 1 WHERE read = 0")
            else:
                rows = [(i,) for i in ids]
                self._conn.executemany("UPDATE inbox SET read = 1 WHERE id = ?", rows)

    def clear(self) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM inbox")


def _messages(rows: Sequence[tuple[Any, ...]]) -> list[Message]:
    return [
        Message(
            id=r[0],
            created=r[1],
            kind=r[2],
            title=r[3],
            body=r[4],
            link=None if r[5] is None else Link.model_validate(json.loads(r[5])),
            read=bool(r[6]),
        )
        for r in rows
    ]
