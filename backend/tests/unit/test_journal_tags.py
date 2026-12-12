"""The decision journal's tags (LP3): the example lists once, create, rename keeping the links,
delete returning them for an Undo, a decision's set, and a backup that carries them."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.storage import backup
from app.storage.decisions import Decisions
from app.storage.journal_tags import EXAMPLES, GROUPS, JournalTags, TagNameTakenError


def test_each_group_starts_with_its_examples_once(tmp_path: Path) -> None:
    tags = JournalTags(tmp_path / "app.db")
    assert [t.group for t in tags.tags()] == [g for g in GROUPS for _ in EXAMPLES[g]]
    for t in tags.tags():
        assert tags.delete(t.id) == []
    tags.close()
    assert JournalTags(tmp_path / "app.db").tags() == []  # deleted ones do not come back


def test_create_rename_and_the_links_stay(tmp_path: Path) -> None:
    tags = JournalTags(tmp_path / "app.db")
    late = tags.create("mistake", "Chased")
    tags.set_for("d1", [late.id])
    tags.set_for("d2", [late.id, tags.tags()[0].id])
    assert tags.rename(late.id, "Chased the move")
    assert tags.get(late.id) == type(late)(late.id, "mistake", "Chased the move", 2)
    assert tags.by_decision()["d1"] == [late.id]
    assert not tags.rename(999, "Nothing")


def test_a_name_is_taken_in_its_group_ignoring_case(tmp_path: Path) -> None:
    tags = JournalTags(tmp_path / "app.db")
    with pytest.raises(TagNameTakenError):
        tags.create("emotion", "fomo")
    tags.create("setup", "FOMO")  # another group: allowed
    with pytest.raises(TagNameTakenError):
        tags.rename(tags.tags()[1].id, "breakout")


def test_delete_returns_its_decisions_and_an_undo_puts_them_back(tmp_path: Path) -> None:
    tags = JournalTags(tmp_path / "app.db")
    fear = next(t for t in tags.tags() if t.name == "Fear")
    tags.set_for("d1", [fear.id])
    tags.set_for("d2", [fear.id])
    held = tags.delete(fear.id)
    assert held is not None
    assert held == ["d1", "d2"]
    assert tags.by_decision() == {}
    back = tags.create("emotion", "Fear", held)
    assert back.uses == 2
    assert tags.by_decision() == {"d1": [back.id], "d2": [back.id]}
    assert tags.delete(12345) is None


def test_a_decisions_set_replaces_its_tags(tmp_path: Path) -> None:
    tags = JournalTags(tmp_path / "app.db")
    a, b, c = (t.id for t in tags.tags()[:3])
    tags.set_for("d1", [a, b])
    tags.set_for("d1", [c])
    assert tags.by_decision() == {"d1": [c]}
    tags.set_for("d1", [])
    assert tags.by_decision() == {}
    tags.delete(a)
    tags.set_for("d1", [a, b])  # a deleted meanwhile: left out, no error
    assert tags.by_decision() == {"d1": [b]}


def test_tags_leave_the_journal_untouched_and_ride_in_the_backup(tmp_path: Path) -> None:
    db = tmp_path / "app.db"
    journal = Decisions(db)
    journal.append("d1", "decision", 1, {"x": 1})
    tags = JournalTags(db)
    tags.set_for("d1", [tags.tags()[0].id])
    taken = backup.take(db, tmp_path / "backups", "app", datetime(2026, 12, 12, tzinfo=UTC))
    copy = JournalTags(taken.path)
    assert copy.by_decision() == tags.by_decision()
    assert [t.name for t in copy.tags()] == [t.name for t in tags.tags()]
    assert [r.body for r in journal.rows()] == [{"x": 1}]
