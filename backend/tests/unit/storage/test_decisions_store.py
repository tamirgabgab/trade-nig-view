"""The decision journal's table (DT13): append-only, one outcome and one void a decision."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.storage.decisions import Decisions


def test_rows_are_never_updated_or_deleted(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    store = Decisions(path)
    assert store.append("a" * 12, "decision", 1, {"confidence": 60})
    assert store.append("a" * 12, "note", 2, {"text": "x"})
    assert store.append("a" * 12, "note", 3, {"text": "y"})  # notes: as many as wanted
    assert store.append("a" * 12, "outcome", 4, {"code": "target"})
    assert not store.append("a" * 12, "outcome", 5, {"code": "stop"})  # only one
    assert store.append("a" * 12, "void", 6, {"text": "typo"})
    assert not store.append("a" * 12, "void", 7, {"text": "again"})
    raw = sqlite3.connect(path)
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        raw.execute("UPDATE decision_journal SET body = '{}'")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        raw.execute("DELETE FROM decision_journal")
    raw.close()
    rows = store.rows()
    assert [r.kind for r in rows] == ["decision", "note", "note", "outcome", "void"]
    assert rows[0].body == {"confidence": 60}
    store.close()


def test_a_replace_cannot_rewrite_a_row(tmp_path: Path) -> None:
    """DT16's review (ADR 0140): INSERT OR REPLACE deletes the row it collides with, and SQLite
    fires no delete trigger for that, so a decision's frozen row could be rewritten."""
    path = tmp_path / "app.db"
    store = Decisions(path)
    assert store.append("c" * 12, "decision", 1, {"confidence": 60})
    raw = sqlite3.connect(path)
    for sql in (
        "INSERT OR REPLACE INTO decision_journal (id, decision, kind, wall, body) "
        "VALUES (1, 'cccccccccccc', 'decision', 9, '{}')",
        "INSERT OR REPLACE INTO decision_journal (decision, kind, wall, body) "
        "VALUES ('cccccccccccc', 'decision', 9, '{}')",
        "REPLACE INTO decision_journal (id, decision, kind, wall, body) "
        "VALUES (1, 'x', 'note', 9, '{}')",
    ):
        with pytest.raises(sqlite3.DatabaseError, match="append-only"):
            raw.execute(sql)
    raw.close()
    assert [(r.wall, r.body) for r in store.rows()] == [(1, {"confidence": 60})]
    store.close()


def test_a_nan_is_refused(tmp_path: Path) -> None:
    store = Decisions(tmp_path / "app.db")
    with pytest.raises(ValueError, match="JSON compliant"):
        store.append("b" * 12, "decision", 1, {"x": float("nan")})
    store.close()
