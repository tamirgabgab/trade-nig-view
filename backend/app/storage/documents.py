"""Named JSON documents in one SQLite table of ``app.db``, with a revision for optimistic locking.

Used for layouts and watchlists (one ``DocumentStore`` per table). Each document carries its
``schema_version``; ``migrate`` upgrades a stored document to its table's current schema when it is
read (the table's upgrade steps; layouts have one, v1 to v2).
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from app.errors import ChartLabError, RevisionConflictError

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS {table} (
    name       TEXT PRIMARY KEY,
    revision   INTEGER NOT NULL,
    document   TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
)
"""

Document = dict[str, object]
#: Upgrades a document from one schema version to the next.
Step = Callable[[Document], Document]


def migrate(document: Document, steps: Sequence[Step] = ()) -> Document:
    """Bring a stored document to the current schema (pure): ``steps[k]`` upgrades version k + 1,
    so the current version is ``len(steps) + 1`` (``SCHEMA_VERSION`` without steps). Documents from
    a newer app version are refused."""
    current = len(steps) + 1
    version = document.get("schema_version", 1)
    if not isinstance(version, int) or not 1 <= version <= current:
        raise ValueError(f"unsupported document schema version {version!r}")
    for step in steps[version - 1 :]:
        document = step(document)
    return {**document, "schema_version": current}


def connect(path: Path) -> sqlite3.Connection:
    """A connection to ``app.db``, which every store opens its own of: WAL (a reader never waits
    for a writer) and 30 s for another connection's write to end, not 5 (V4), as the bar cache."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False, timeout=30.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.DatabaseError:  # a damaged file left open could not be replaced on Windows
        conn.close()
        raise
    return conn


class DocumentStore:
    """Thread-safe (one lock) access to the named documents of one table.

    ``not_found`` is the (404) error raised when a deleted document does not exist; ``steps``
    upgrade a stored document as it is read (``migrate``).
    """

    def __init__(
        self,
        path: Path,
        table: str,
        not_found: type[ChartLabError],
        steps: Sequence[Step] = (),
    ) -> None:
        if not table.isidentifier():
            raise ValueError(f"invalid table name {table!r}")
        self._table = table
        self._steps = steps
        self._not_found = not_found
        self._conn = connect(path)
        self._lock = threading.Lock()
        try:
            with self._lock, self._conn:
                self._conn.execute(SCHEMA.format(table=table))
        except sqlite3.DatabaseError:  # as in ``connect``
            self._conn.close()
            raise

    def get(self, name: str) -> tuple[int, Document, str] | None:
        """``(revision, document, updated_at)``, or ``None`` when ``name`` is not stored."""
        with self._lock:
            row = self._conn.execute(
                f"SELECT revision, document, updated_at FROM {self._table} WHERE name = ?",  # noqa: S608 - table is an identifier
                (name,),
            ).fetchone()
        if row is None:
            return None
        return int(row[0]), migrate(json.loads(row[1]), self._steps), str(row[2])

    def put(self, name: str, revision: int, document: Document) -> tuple[int, str]:
        """Store ``document`` if ``revision`` is the stored one (0 = not stored yet).

        Returns ``(new_revision, updated_at)``; raises ``RevisionConflictError`` otherwise.
        """
        with self._lock, self._conn:
            current = self._revision(name)
            if revision != current:
                raise RevisionConflictError(
                    f"{name!r} changed elsewhere (revision {current}, this window had "
                    f"{revision}). Reload it, then save again."
                )
            self._conn.execute(
                f"INSERT INTO {self._table} (name, revision, document) VALUES (?, ?, ?) "  # noqa: S608 - table is an identifier
                "ON CONFLICT(name) DO UPDATE SET revision = excluded.revision, "
                "document = excluded.document, updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')",
                (name, current + 1, json.dumps(document)),
            )
            row = self._conn.execute(
                f"SELECT updated_at FROM {self._table} WHERE name = ?",  # noqa: S608 - table is an identifier
                (name,),
            ).fetchone()
        return current + 1, str(row[0])

    def delete(self, name: str, revision: int) -> None:
        """Remove ``name``; ``not_found`` when missing, ``RevisionConflictError`` when stale."""
        with self._lock, self._conn:
            current = self._revision(name)
            if current == 0:
                raise self._not_found(f"Nothing named {name!r} is saved")
            if revision != current:
                raise RevisionConflictError(
                    f"{name!r} changed elsewhere (revision {current}, this window had "
                    f"{revision}). Reload it, then delete again."
                )
            self._conn.execute(f"DELETE FROM {self._table} WHERE name = ?", (name,))  # noqa: S608 - table is an identifier

    def put_all(self, documents: dict[str, Document]) -> None:
        """Store each document over whatever is stored under its name, in one transaction (an
        import merged by name: all of it or none, whatever a save meanwhile did)."""
        with self._lock, self._conn:
            for name, document in documents.items():
                self._conn.execute(
                    f"INSERT INTO {self._table} (name, revision, document) VALUES (?, 1, ?) "  # noqa: S608 - table is an identifier
                    "ON CONFLICT(name) DO UPDATE SET revision = revision + 1, "
                    "document = excluded.document, "
                    "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')",
                    (name, json.dumps(document)),
                )

    def rename(self, name: str, new_name: str, revision: int) -> tuple[int, Document, str]:
        """Give ``name`` another name in one step, bumping its revision: ``(revision, document,
        updated_at)`` as ``get``; ``not_found`` when missing, ``RevisionConflictError`` when stale
        or when ``new_name`` is taken."""
        with self._lock, self._conn:
            current = self._revision(name)
            if current == 0:
                raise self._not_found(f"Nothing named {name!r} is saved")
            if revision != current:
                raise RevisionConflictError(
                    f"{name!r} changed elsewhere (revision {current}, this window had "
                    f"{revision}). Reload it, then rename again."
                )
            if new_name != name and self._revision(new_name) != 0:
                raise RevisionConflictError(f"{new_name!r} already exists")
            self._conn.execute(
                f"UPDATE {self._table} SET name = ?, revision = ?, "  # noqa: S608 - table is an identifier
                "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE name = ?",
                (new_name, current + 1, name),
            )
            row = self._conn.execute(
                f"SELECT document, updated_at FROM {self._table} WHERE name = ?",  # noqa: S608 - table is an identifier
                (new_name,),
            ).fetchone()
        return current + 1, migrate(json.loads(row[0]), self._steps), str(row[1])

    def revision(self, name: str) -> int:
        """The stored revision of ``name`` (0 = not stored): a cheap check before a read."""
        with self._lock:
            return self._revision(name)

    def list(self) -> list[tuple[str, int, str, Document]]:
        """``(name, revision, updated_at, document)`` of every document, newest first."""
        with self._lock:
            rows = self._conn.execute(
                f"SELECT name, revision, updated_at, document FROM {self._table} "  # noqa: S608 - table is an identifier
                "ORDER BY updated_at DESC, name"
            ).fetchall()
        return [
            (str(n), int(r), str(u), migrate(json.loads(d), self._steps)) for n, r, u, d in rows
        ]

    def close(self) -> None:
        self._conn.close()

    def _revision(self, name: str) -> int:
        """Stored revision of ``name`` (0 = not stored); call with the lock held."""
        row = self._conn.execute(
            f"SELECT revision FROM {self._table} WHERE name = ?",  # noqa: S608 - table is an identifier
            (name,),
        ).fetchone()
        return 0 if row is None else int(row[0])
