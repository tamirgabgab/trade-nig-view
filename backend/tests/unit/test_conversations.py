"""The chat's conversations in ``app.db`` (XY8, ADR 0180): kept as given, the cap of 200, a delete
that Undo puts back within the hour."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.storage import conversations
from app.storage.conversations import Conversations


class Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


def test_a_conversation_is_kept_exactly(tmp_path: Path) -> None:
    store = Conversations(tmp_path / "app.db")
    cid = store.create("Title", "the system prompt")
    api = [{"role": "user", "content": [{"type": "text", "text": "שלום"}]}]
    display = [{"role": "user", "text": "שלום", "at": 1}]
    store.save(cid, api, display)
    got = store.get(cid)
    assert got is not None
    assert (got.system, got.api, got.display, got.row.title) == (
        "the system prompt",
        api,
        display,
        "Title",
    )
    store.close()


def test_past_the_cap_the_oldest_goes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conversations, "CAP", 3)
    clock = Clock()
    store = Conversations(tmp_path / "app.db", clock)
    ids: list[int] = []
    for i in range(4):
        clock.now += 1
        ids.append(store.create(f"c{i}", "s"))
    assert [r.id for r in store.list()] == ids[:0:-1]  # the newest three
    clock.now += 1
    store.save(ids[1], [], [])  # an answer moves it to the top
    assert store.list()[0].id == ids[1]
    store.close()


def test_a_delete_is_undone_within_the_hour_and_gone_after(tmp_path: Path) -> None:
    clock = Clock()
    store = Conversations(tmp_path / "app.db", clock)
    cid = store.create("A", "s")
    assert store.delete(cid)
    assert not store.delete(cid)
    assert store.get(cid) is None
    assert store.list() == []
    restored = store.restore(cid)
    assert restored is not None
    assert restored.title == "A"
    assert store.delete(cid)
    clock.now += conversations.UNDO_SECONDS + 1
    store.create("B", "s")  # a new one clears deletes past Undo
    assert store.restore(cid) is None
    renamed = store.rename(store.list()[0].id, "B2")
    assert renamed is not None
    assert renamed.title == "B2"
    assert store.rename(999, "x") is None
    store.close()
