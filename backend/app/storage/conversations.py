"""The chat's conversations in ``app.db`` (XY8, ADR 0180).

A conversation is a row: its title, the system prompt it was first sent with (kept, so every later
answer sends the same bytes and the cache and the thinking blocks stay valid), the messages sent to
Claude and received, exactly (thinking blocks with their signatures, tool calls and their results;
append-only), and what the panel shows (each question, each answer's text and tool rows, its cost).
Both lists are JSON, zlib-compressed. At most Settings > Claude's conversations kept (200; DEF12):
a new one past it deletes the oldest (the user's answer 2). A delete only marks the row, so Undo
puts it back; marked rows go for good an hour later, as XY2's saved runs.

The table is created by ``app.storage.schema``'s migration to version 2 and, for a new file, here:
both run :data:`SCHEMA`.
"""

from __future__ import annotations

import json
import threading
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.models.settings import CHAT_KEPT
from app.storage.documents import connect

UNDO_SECONDS = 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_conversations (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    created  INTEGER NOT NULL,
    updated  INTEGER NOT NULL,
    title    TEXT NOT NULL,
    deleted  INTEGER,
    system   TEXT NOT NULL,
    api      BLOB NOT NULL,
    display  BLOB NOT NULL
)
"""

Json = Any


def _pack(value: Json) -> bytes:
    return zlib.compress(json.dumps(value, ensure_ascii=False).encode(), 6)


def _unpack(blob: bytes) -> Json:
    return json.loads(zlib.decompress(blob).decode())


@dataclass(frozen=True, slots=True)
class Row:
    """A conversation in the list."""

    id: int
    created: int
    updated: int
    title: str


@dataclass(frozen=True, slots=True)
class Conversation:
    row: Row
    system: str
    api: list[Json]
    display: list[Json]


class Conversations:
    """Thread-safe (one lock) access to the conversations."""

    def __init__(self, path: Path, clock: Callable[[], float] = time.time) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        self._clock = clock
        with self._lock, self._conn:
            self._conn.execute(SCHEMA)

    def create(self, title: str, system: str, cap: int = CHAT_KEPT) -> int:
        """A new, empty conversation; deletes past Undo go first, the oldest past ``cap`` after."""
        now = int(self._clock())
        with self._lock, self._conn:
            self._conn.execute(
                "DELETE FROM chat_conversations WHERE deleted < ?", (now - UNDO_SECONDS,)
            )
            cur = self._conn.execute(
                "INSERT INTO chat_conversations (created, updated, title, system, api, display) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (now, now, title, system, _pack([]), _pack([])),
            )
            self._conn.execute(
                "DELETE FROM chat_conversations WHERE id IN (SELECT id FROM chat_conversations "
                "WHERE deleted IS NULL ORDER BY updated DESC, id DESC LIMIT -1 OFFSET ?)",
                (cap,),
            )
            return int(cur.lastrowid or 0)

    def get(self, conversation_id: int) -> Conversation | None:
        with self._lock:
            r = self._conn.execute(
                "SELECT id, created, updated, title, system, api, display FROM chat_conversations "
                "WHERE id = ? AND deleted IS NULL",
                (conversation_id,),
            ).fetchone()
        if r is None:
            return None
        return Conversation(Row(*r[:4]), r[4], _unpack(r[5]), _unpack(r[6]))

    def set_display(self, conversation_id: int, display: list[Json]) -> None:
        """What the panel shows, alone (a card's state): the list's order stays as it was."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE chat_conversations SET display = ? WHERE id = ? AND deleted IS NULL",
                (_pack(display), conversation_id),
            )

    def save(self, conversation_id: int, api: list[Json], display: list[Json]) -> None:
        """Both lists as they now are (a deleted conversation stays deleted)."""
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE chat_conversations SET api = ?, display = ?, updated = ? WHERE id = ?",
                (_pack(api), _pack(display), int(self._clock()), conversation_id),
            )

    def list(self) -> list[Row]:
        """Every conversation, the newest answer first (deleted ones left out)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, created, updated, title FROM chat_conversations "
                "WHERE deleted IS NULL ORDER BY updated DESC, id DESC"
            ).fetchall()
        return [Row(*r) for r in rows]

    def rename(self, conversation_id: int, title: str) -> Row | None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE chat_conversations SET title = ? WHERE id = ? AND deleted IS NULL",
                (title, conversation_id),
            )
        return self._one(conversation_id)

    def delete(self, conversation_id: int) -> bool:
        """Mark it deleted (``restore`` puts it back within the hour); False if not there."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "UPDATE chat_conversations SET deleted = ? WHERE id = ? AND deleted IS NULL",
                (int(self._clock()), conversation_id),
            )
        return cur.rowcount > 0

    def restore(self, conversation_id: int) -> Row | None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE chat_conversations SET deleted = NULL WHERE id = ?", (conversation_id,)
            )
        return self._one(conversation_id)

    def _one(self, conversation_id: int) -> Row | None:
        with self._lock:
            r = self._conn.execute(
                "SELECT id, created, updated, title FROM chat_conversations "
                "WHERE id = ? AND deleted IS NULL",
                (conversation_id,),
            ).fetchone()
        return None if r is None else Row(*r)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
