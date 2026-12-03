"""An agent's journal: an append-only table of ``app.db`` (AG0, ADR 0086).

One row per event, in the order written: ``start`` (the hash the agent froze, its first run),
``order`` (a decision at a bar's close: open, close or reverse, for the next open), ``fill`` (a
fill: its units in the account and its price) and ``run`` (the cursor a run reached, its equity); a
live account's (AG2) ``pause``, ``resume`` and ``retire``, at the cursor they took effect
(``known_at``). Each row has the wall-clock time it was written, the bar it is about and when that
bar closed (``known_at``), where the bars came from and whether the bar is in the strategy's sample.

SQLite enforces the rest: a row is never updated, and none is deleted while its agent exists;
deleting the agent (its document in ``agents``) deletes its rows in the same statement. A run
writes after the rows it read, or not at all (two runs at once: the second is refused).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Sequence
from http import HTTPStatus
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.errors import ChartLabError
from app.storage.documents import connect

Kind = Literal["start", "order", "fill", "run", "pause", "resume", "retire"]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS agent_journal (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    agent       TEXT NOT NULL,
    wall        TEXT NOT NULL,
    kind        TEXT NOT NULL,
    known_at    INTEGER,
    bar_time    INTEGER,
    strategy    TEXT,
    symbol      TEXT,
    interval    TEXT,
    source      TEXT,
    provisional INTEGER NOT NULL DEFAULT 0,
    in_sample   INTEGER,
    action      TEXT,
    side        INTEGER,
    reason      TEXT,
    units       REAL,
    price       REAL,
    at          TEXT,
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS agent_journal_agent ON agent_journal (agent, id);
CREATE TRIGGER IF NOT EXISTS agent_journal_no_update BEFORE UPDATE ON agent_journal
BEGIN
    SELECT RAISE(ABORT, 'agent_journal is append-only');
END;
CREATE TRIGGER IF NOT EXISTS agent_journal_no_delete BEFORE DELETE ON agent_journal
WHEN EXISTS (SELECT 1 FROM agents WHERE name = OLD.agent)
BEGIN
    SELECT RAISE(ABORT, 'agent_journal rows go with their agent only');
END;
CREATE TRIGGER IF NOT EXISTS agent_journal_with_agent AFTER DELETE ON agents
BEGIN
    DELETE FROM agent_journal WHERE agent = OLD.name;
END;
"""

_COLUMNS = (
    "wall",
    "kind",
    "known_at",
    "bar_time",
    "strategy",
    "symbol",
    "interval",
    "source",
    "provisional",
    "in_sample",
    "action",
    "side",
    "reason",
    "units",
    "price",
    "at",
    "detail",
)


class JournalChangedError(ChartLabError):
    """Another run wrote to the journal since this one read it."""

    status = HTTPStatus.CONFLICT
    code = "journal_changed"


class JournalRow(BaseModel):
    seq: int = Field(default=0, description="Its place in the agent's journal (0: not written)")
    wall: str = Field(default="", description="When it was written (UTC, ISO 8601)")
    kind: Kind
    known_at: int | None = Field(
        default=None, description="When its bar closed (UTC epoch s); a run's: its cursor"
    )
    bar_time: int | None = Field(default=None, description="Its bar's time (UTC epoch s)")
    strategy: str | None = None
    symbol: str | None = None
    interval: str | None = None
    source: str | None = Field(default=None, description="Where its bars came from")
    provisional: bool = Field(default=False, description="Its bar was not final yet (Yahoo's)")
    in_sample: bool | None = Field(
        default=None, description="Its bar's day is in its strategy's data (`data_until`)"
    )
    action: str | None = Field(
        default=None,
        description="order: open, close, reverse, or a priced entry order's cancel or expire; "
        "fill: entry or exit",
    )
    side: int | None = Field(default=None, description="1 long, -1 short, 0 flat (a close)")
    reason: str | None = None
    units: float | None = Field(default=None, description="A fill's, in the account (0: not taken)")
    price: float | None = Field(
        default=None, description="A fill's; a priced order's limit or stop (AG1a)"
    )
    at: str | None = Field(default=None, description="Where in its bar: open, close or inside")
    detail: dict[str, object] | None = Field(
        default=None,
        description="start: the hash; run: the equity, whether it diverged, the rows of the "
        "journal it no longer computes (`gone`, by seq); a priced order: its kind (`order`) and "
        "a stop-limit's `limit`",
    )


class Journal:
    """The ``agent_journal`` table (thread-safe: one lock). Created after the ``agents`` table,
    which its triggers name."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._lock = threading.Lock()
        with self._lock, self._conn:
            self._conn.executescript(_SCHEMA)

    def append(self, agent: str, rows: Sequence[JournalRow], after: int) -> None:
        """Write ``rows`` after the agent's ``after`` rows (the ones its run read), all or none."""
        marks = ", ".join("?" * (len(_COLUMNS) + 1))
        sql = f"INSERT INTO agent_journal (agent, {', '.join(_COLUMNS)}) VALUES ({marks})"  # noqa: S608 - fixed columns
        with self._lock, self._conn:
            count = "SELECT COUNT(*) FROM agent_journal WHERE agent = ?"
            if self._conn.execute(count, (agent,)).fetchone()[0] != after:
                raise JournalChangedError("Another run of this agent wrote meanwhile: run it again")
            self._conn.executemany(sql, [(agent, *_values(r)) for r in rows])

    def rows(self, agent: str) -> list[JournalRow]:
        """The agent's rows, in the order written."""
        with self._lock:
            found = self._conn.execute(
                f"SELECT id, {', '.join(_COLUMNS)} FROM agent_journal WHERE agent = ? ORDER BY id",  # noqa: S608 - fixed columns
                (agent,),
            ).fetchall()
        return [_row(r) for r in found]

    def close(self) -> None:
        self._conn.close()


def _values(r: JournalRow) -> tuple[object, ...]:
    data = r.model_dump(exclude={"seq"})
    data["detail"] = None if r.detail is None else json.dumps(r.detail)
    return tuple(data[c] for c in _COLUMNS)


def _row(found: sqlite3.Row | tuple[object, ...]) -> JournalRow:
    data = dict(zip(("seq", *_COLUMNS), found, strict=True))
    detail = data["detail"]
    data["detail"] = None if detail is None else json.loads(str(detail))
    return JournalRow.model_validate(data)
