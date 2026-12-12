"""The decision journal's tags in ``app.db`` (LP3, ADR 0151): labels, never part of a decision.

Tables::

    journal_tags(id, grp, name)
        a tag of one of three fixed groups (``setup``, ``mistake``, ``emotion``); a name is
        unique in its group, ignoring case; renaming keeps the id, and so every link
    decision_tags(decision, tag)
        a decision (``app.storage.decisions``) holding a tag; deleting the tag deletes its links

The journal's own table stays append-only and is never read or written here: a tag added or
removed changes no recorded number. On the tables' first creation each group gets four example
tags, which the user edits or deletes (deleting them all does not bring them back).
"""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from app.storage.documents import connect

Group = Literal["setup", "mistake", "emotion"]
GROUPS: tuple[Group, ...] = get_args(Group)

EXAMPLES: dict[Group, tuple[str, ...]] = {
    "setup": ("Breakout", "Pullback", "Opening range", "Reversal"),
    "mistake": ("Entered early", "Moved the stop", "Too large", "No plan"),
    "emotion": ("FOMO", "Fear", "Confident", "Revenge"),
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_tags (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    grp  TEXT NOT NULL CHECK (grp IN ('setup', 'mistake', 'emotion')),
    name TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS journal_tags_name ON journal_tags (grp, name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS decision_tags (
    decision TEXT NOT NULL,
    tag      INTEGER NOT NULL REFERENCES journal_tags (id) ON DELETE CASCADE,
    PRIMARY KEY (decision, tag)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS decision_tags_tag ON decision_tags (tag);
"""


@dataclass(frozen=True, slots=True)
class Tag:
    id: int
    group: Group
    name: str
    uses: int = 0  # decisions holding it


class TagNameTakenError(ValueError):
    """Another tag of the group has this name."""


class JournalTags:
    """Thread-safe (one lock), one connection to ``app.db`` with foreign keys on."""

    def __init__(self, path: Path) -> None:
        self._conn = connect(path)
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._lock = threading.Lock()
        with self._lock, self._conn:
            new = self._conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'journal_tags'"
            ).fetchone() is None  # fmt: skip
            self._conn.executescript(_SCHEMA)
            if new:
                self._conn.executemany(
                    "INSERT INTO journal_tags (grp, name) VALUES (?, ?)",
                    [(g, n) for g in GROUPS for n in EXAMPLES[g]],
                )

    def tags(self) -> list[Tag]:
        """Every tag by group (in ``GROUPS``' order), then as created, with its uses."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT t.id, t.grp, t.name, count(d.decision) FROM journal_tags t"
                " LEFT JOIN decision_tags d ON d.tag = t.id GROUP BY t.id ORDER BY t.id"
            ).fetchall()
        found = [Tag(int(r[0]), r[1], str(r[2]), int(r[3])) for r in rows]
        return sorted(found, key=lambda t: GROUPS.index(t.group))

    def get(self, tag_id: int) -> Tag | None:
        return next((t for t in self.tags() if t.id == tag_id), None)

    def create(self, group: Group, name: str, decisions: Iterable[str] = ()) -> Tag:
        """A new tag, held by ``decisions`` (an Undo puts a deleted tag back with them)."""
        try:
            with self._lock, self._conn:
                cur = self._conn.execute(
                    "INSERT INTO journal_tags (grp, name) VALUES (?, ?)", (group, name)
                )
                tag_id = int(cur.lastrowid or 0)
                self._conn.executemany(
                    "INSERT OR IGNORE INTO decision_tags VALUES (?, ?)",
                    [(d, tag_id) for d in decisions],
                )
        except sqlite3.IntegrityError as exc:
            raise TagNameTakenError(name) from exc
        return Tag(tag_id, group, name, len(set(decisions)))

    def rename(self, tag_id: int, name: str) -> bool:
        """False when there is no such tag; its links stay."""
        try:
            with self._lock, self._conn:
                cur = self._conn.execute(
                    "UPDATE journal_tags SET name = ? WHERE id = ?", (name, tag_id)
                )
        except sqlite3.IntegrityError as exc:
            raise TagNameTakenError(name) from exc
        return cur.rowcount > 0

    def delete(self, tag_id: int) -> list[str] | None:
        """The decisions that held it (for an Undo), or None when there is no such tag."""
        with self._lock, self._conn:
            held = [
                str(r[0])
                for r in self._conn.execute(
                    "SELECT decision FROM decision_tags WHERE tag = ? ORDER BY decision", (tag_id,)
                )
            ]
            cur = self._conn.execute("DELETE FROM journal_tags WHERE id = ?", (tag_id,))
        return held if cur.rowcount > 0 else None

    def set_for(self, decision: str, tag_ids: Iterable[int]) -> None:
        """``decision``'s tags are now those of ``tag_ids`` that exist (one deleted meanwhile is
        left out, in the same transaction: never a failed write after the decision's)."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM decision_tags WHERE decision = ?", (decision,))
            self._conn.executemany(
                "INSERT OR IGNORE INTO decision_tags SELECT ?, id FROM journal_tags WHERE id = ?",
                [(decision, t) for t in tag_ids],
            )

    def by_decision(self) -> dict[str, list[int]]:
        """Each tagged decision's tag ids, in id order."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT decision, tag FROM decision_tags ORDER BY decision, tag"
            ).fetchall()
        out: dict[str, list[int]] = {}
        for decision, tag in rows:
            out.setdefault(str(decision), []).append(int(tag))
        return out

    def close(self) -> None:
        self._conn.close()
