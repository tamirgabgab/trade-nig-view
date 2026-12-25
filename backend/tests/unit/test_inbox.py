"""UT4 (ADR 0185): the notification centre's store and the backend events it keeps."""

from __future__ import annotations

from pathlib import Path

from app.agent.service import Note
from app.data.alerts import Alert, Fired
from app.notify import inbox_feed
from app.storage.inbox import DAY, Inbox, Link, NewMessage

PRICE_UP = {"left": {"field": "price"}, "op": "gt", "right": {"value": 0}}


class Clock:
    def __init__(self) -> None:
        self.now = 1_767_571_200.0

    def __call__(self) -> float:
        return self.now


def test_messages_are_listed_newest_first_with_the_unread_count(tmp_path: Path) -> None:
    clock = Clock()
    inbox = Inbox(tmp_path / "app.db", clock=clock)
    try:
        inbox.add([NewMessage(kind="alert", title="AAPL above 200", link=Link(symbol="AAPL"))])
        clock.now += 60
        inbox.add([NewMessage(kind="app", title="Could not save", body="Try again")])
        messages, unread, more = inbox.list()
        assert [m.title for m in messages] == ["Could not save", "AAPL above 200"]
        assert unread == 2
        assert messages[1].link == Link(symbol="AAPL")
        assert messages[0].link is None
        assert messages[0].body == "Try again"
        assert inbox.list(limit=1) == (messages[:1], unread, True)
        assert not more

        inbox.mark_read([messages[1].id])
        assert inbox.list()[1] == 1
        assert inbox.list()[0][1].read
        inbox.mark_read(None)
        assert inbox.list()[1] == 0

        inbox.clear()
        assert inbox.list() == ([], 0, False)
    finally:
        inbox.close()


def test_a_key_is_written_once(tmp_path: Path) -> None:
    inbox = Inbox(tmp_path / "app.db")
    try:
        once = NewMessage(kind="alert", title="Fired", key="alert:7")
        inbox.add([once])
        inbox.add([once, NewMessage(kind="alert", title="Fired", key="alert:8")])
        inbox.add([NewMessage(kind="app", title="No key"), NewMessage(kind="app", title="No key")])
        assert len(inbox.list()[0]) == 4
    finally:
        inbox.close()


def test_messages_older_than_the_setting_are_deleted(tmp_path: Path) -> None:
    clock, days = Clock(), [30]
    inbox = Inbox(tmp_path / "app.db", days=lambda: days[0], clock=clock)
    try:
        inbox.add([NewMessage(kind="app", title="Old")])
        clock.now += 29 * DAY
        inbox.add([NewMessage(kind="app", title="New")])
        assert len(inbox.list()[0]) == 2
        clock.now += 2 * DAY  # "Old" is 31 days old: gone at the next read
        assert [m.title for m in inbox.list()[0]] == ["New"]
        days[0] = 1  # a shorter setting applies at once
        assert inbox.list() == ([], 0, False)
    finally:
        inbox.close()


def _alert(kind: str) -> Alert:
    rule = (
        {"kind": "watcher", "filters": {"groups": [{"op": "and", "rows": [PRICE_UP]}]}}
        if kind == "watcher"
        else {"kind": "price", "direction": "crossing_up", "level": 200}
    )
    return Alert.model_validate(
        {
            "symbol": "AAPL",
            "title": "t",
            "rule": rule,
            "trigger": "every",
            "id": "a1",
            "created_at": 0.0,
        }
    )


def test_firings_become_messages_at_their_bar() -> None:
    fired = Fired(seq=3, alert_id="a1", symbol="AAPL", title="AAPL crossed 200", time=5.0, bar=9)
    late = fired.model_copy(update={"seq": 4, "late": True})
    made = inbox_feed.firings([(fired, _alert("price")), (late, _alert("watcher"))])
    assert [m.key for m in made] == ["alert:3", "alert:4"]
    assert made[0].kind == "alert"
    assert made[0].title == "AAPL crossed 200"
    assert made[0].link == Link(symbol="AAPL")
    assert made[0].created == 5.0
    assert made[0].body == ""
    assert "closed" in made[1].body
    assert made[1].kind == "watcher"
    long = fired.model_copy(update={"title": "x" * 900})
    assert len(inbox_feed.firings([(long, _alert("price"))])[0].title) == 500


def test_follow_ups_notes_and_a_backup_become_messages() -> None:
    (line,) = inbox_feed.follow_ups([("k1", 7.0, "AAPL: day 5\nUp 3%", "AAPL")])
    assert (line.kind, line.title, line.body, line.key) == (
        "follow_up",
        "AAPL: day 5",
        "Up 3%",
        "follow:k1",
    )
    assert line.link == Link(symbol="AAPL", tab="alerts")
    note = Note(
        seq=12, wall="2026-12-18T10:00:00+00:00", kind="account", title="Kill switch", body="b"
    )
    (made,) = inbox_feed.notes([note])
    assert (made.kind, made.title, made.key) == ("account", "Kill switch", "note:12")
    assert made.link == Link(view="agents")
    (failed,) = inbox_feed.backup("The backup of app.db failed: disk full", "2026-12-18")
    assert failed.kind == "backup"
    assert failed.key == "backup:2026-12-18:The backup of app.db failed: disk full"
    assert failed.link == Link(settings="storage")


def test_keeping_never_raises(tmp_path: Path) -> None:
    inbox = Inbox(tmp_path / "app.db")
    inbox.close()
    inbox_feed.keep(
        inbox, inbox_feed.backup("x", "2026-12-18")
    )  # a closed database: logged, not raised
