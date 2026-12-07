"""Backups and restore (M0, ADR 0091): a consistent copy while a writer is mid-transaction, a
corrupt or killed copy never counts, the tiers kept, due from the files, the second folder, the
warning, and a restore that keeps what it replaces and puts it back on a failure."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import threading
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.config import get_settings
from app.storage import backup as bk
from app.storage.backup import Backup, BackupError, BackupService

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _db(path: Path, rows: int = 3, prefix: str = "s") -> Path:
    """An ``app.db``-like file in WAL mode, with a committed table."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE IF NOT EXISTS strategies (name TEXT PRIMARY KEY, document TEXT)")
        with conn:
            conn.executemany(
                "INSERT INTO strategies VALUES (?, '{}')", [(f"{prefix}{i}",) for i in range(rows)]
            )
    return path


def _count(path: Path) -> int:
    with closing(sqlite3.connect(path)) as conn:
        return int(conn.execute("SELECT count(*) FROM strategies").fetchone()[0])


def _touch(folder: Path, kind: str, at: datetime) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{kind}-{at.strftime('%Y%m%dT%H%M%SZ')}.db"
    path.write_bytes(b"")
    return path


def test_a_backup_while_a_writer_is_mid_transaction_holds_the_committed_rows(
    tmp_path: Path,
) -> None:
    source = _db(tmp_path / "app.db")
    with closing(sqlite3.connect(source)) as writer:
        writer.execute("INSERT INTO strategies VALUES ('wal', '{}')")
        writer.commit()  # committed, still in the WAL (no checkpoint)
        writer.execute("BEGIN")
        writer.execute("INSERT INTO strategies VALUES ('open', '{}')")  # not committed
        made = bk.take(source, tmp_path / "backups", "app", NOW)
        writer.rollback()
    assert made.path.name == "app-20261203T120000Z.db"
    assert _count(made.path) == 4  # the 3 rows and the WAL's; not the open one
    assert not made.path.with_name(made.path.name + "-wal").exists()  # one file
    bk.check(made.path)
    assert list((tmp_path / "backups").glob("*.part")) == []


def test_check_refuses_a_corrupt_file_and_an_empty_database(tmp_path: Path) -> None:
    bad = tmp_path / "bad.db"
    bad.write_bytes(b"not a database" * 100)
    with pytest.raises(BackupError, match="not a sound database"):
        bk.check(bad)
    empty = tmp_path / "empty.db"
    with closing(sqlite3.connect(empty)) as conn:
        conn.execute("PRAGMA user_version=1")
    with pytest.raises(BackupError, match="no tables"):
        bk.check(empty)


def test_a_copy_that_fails_its_check_leaves_no_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _db(tmp_path / "app.db")

    def refuse(path: Path) -> None:
        raise BackupError("bad")

    monkeypatch.setattr(bk, "check", refuse)
    with pytest.raises(BackupError):
        bk.take(source, tmp_path / "backups", "app", NOW)
    assert list((tmp_path / "backups").iterdir()) == []


def test_part_files_and_other_names_are_not_backups_and_old_parts_are_cleared(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "backups"
    kept = _touch(folder, "app", NOW)
    (folder / "notes.txt").write_text("x")
    old, fresh = folder / ".app-old.part", folder / ".app-new.part"
    old.write_bytes(b"")
    fresh.write_bytes(b"")
    hour_ago = (NOW - timedelta(hours=2)).timestamp()
    os.utime(old, (hour_ago, hour_ago))
    assert [b.path for b in bk.backups(folder)] == [kept]
    bk.clear_parts(folder, NOW)
    assert not old.exists()
    assert fresh.exists()  # maybe a copy in progress in another process


def test_keep_holds_the_newest_of_7_days_4_weeks_and_12_months(tmp_path: Path) -> None:
    folder = tmp_path / "backups"
    for day in range(500):  # one a day, twice on the newest day
        _touch(folder, "app", NOW - timedelta(days=day))
    newest = _touch(folder, "app", NOW + timedelta(hours=1))
    found = bk.backups(folder)
    kept = bk.keep(found, "app")
    at = {b.path: b.at for b in found}
    assert newest in kept
    days = {at[p].date() for p in kept}
    for back in range(7):  # every one of the last 7 days
        assert (NOW - timedelta(days=back)).date() in days
    months = {(at[p].year, at[p].month) for p in kept}
    assert len(months) == 12
    assert min(at[p] for p in kept) >= NOW - timedelta(days=366)
    assert len(kept) <= 1 + 7 + 4 + 12
    bk.prune(folder, "app")
    assert {b.path for b in bk.backups(folder)} == kept


def test_bars_keeps_two_and_pruning_one_kind_leaves_the_other(tmp_path: Path) -> None:
    folder = tmp_path / "backups"
    bars = [_touch(folder, "bars", NOW - timedelta(weeks=w)) for w in range(4)]
    apps = [_touch(folder, "app", NOW - timedelta(days=d)) for d in range(3)]
    bk.prune(folder, "bars")
    left = {b.path for b in bk.backups(folder)}
    assert left == {*bars[:2], *apps}


def test_due_is_read_from_the_files(tmp_path: Path) -> None:
    data = tmp_path / "data"
    service = BackupService(data, None, clock=lambda: NOW, thread=False)
    assert service.due(NOW) == []  # no database yet: nothing to back up
    _db(data / "app.db")
    _db(data / "bars.db")
    assert service.due(NOW) == ["app", "bars"]
    _touch(data / "backups", "app", NOW - timedelta(hours=23))
    _touch(data / "backups", "bars", NOW - timedelta(days=6))
    assert service.due(NOW) == []
    assert service.due(NOW + timedelta(hours=1)) == ["app"]
    assert service.due(NOW + timedelta(days=1)) == ["app", "bars"]


def test_run_copies_to_the_second_folder_and_its_failure_does_not_fail_the_backup(
    tmp_path: Path,
) -> None:
    data, second = tmp_path / "data", tmp_path / "OneDrive" / "ChartLab"
    _db(data / "app.db")
    service = BackupService(data, second, clock=lambda: NOW, thread=False)
    made = service.run("app")
    assert (second / made.path.name).read_bytes() == made.path.read_bytes()
    assert list(second.glob("*.part")) == []

    blocked = tmp_path / "a-file"
    blocked.write_text("x")  # a folder that cannot be made
    later = NOW + timedelta(days=1)
    service = BackupService(data, blocked / "sub", clock=lambda: later, thread=False)
    made = service.run("app")
    assert made.path.exists()
    warning = service.status().warning
    assert warning is not None
    assert warning.startswith("The second copy")


def test_the_warning_none_before_the_first_backup_then_a_failure_then_stale(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    now = [NOW]
    service = BackupService(data, None, clock=lambda: now[0], thread=False)
    assert service.status().warning is None  # a new install
    with pytest.raises(BackupError):
        service.run("app")  # no app.db yet
    assert service.status().warning == "The last backup failed: app.db does not exist yet"
    _db(data / "app.db")
    service.run("app")
    assert service.status().warning is None
    now[0] = NOW + timedelta(days=3)
    assert service.status().warning == "The last backup of app.db is 3 days old"


def test_restore_keeps_the_replaced_file_with_its_wal(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _db(data / "app.db", rows=2)
    made = bk.take(data / "app.db", data / "backups", "app", NOW)
    with closing(sqlite3.connect(data / "app.db")) as conn:  # later work, left in the WAL
        conn.execute("PRAGMA wal_autocheckpoint=0")
        with conn:
            conn.execute("INSERT INTO strategies VALUES ('later', '{}')")
        shutil.copyfile(data / "app.db-wal", tmp_path / "wal-copy")
    (data / "app.db-wal").write_bytes((tmp_path / "wal-copy").read_bytes())
    aside = bk.restore(made.path, data, NOW + timedelta(hours=1))
    assert aside == data / "app-replaced-20261203T130000Z.db"
    assert (data / "app-replaced-20261203T130000Z.db-wal").exists()
    assert not (data / "app.db-wal").exists()
    assert _count(data / "app.db") == 2
    assert aside is not None
    assert _count(aside) == 3  # the replaced file, with its WAL, still whole
    assert made.path.exists()  # copied, not moved


def test_a_failed_restore_puts_the_current_files_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _db(data / "app.db", rows=2)
    made = bk.take(data / "app.db", data / "backups", "app", NOW)
    _db(data / "app.db", rows=0)
    before = (data / "app.db").read_bytes()

    def broken(src: Path, dst: Path) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(bk.shutil, "copyfile", broken)
    with pytest.raises(BackupError, match="nothing changed"):
        bk.restore(made.path, data, NOW)
    assert (data / "app.db").read_bytes() == before
    assert list(data.glob("app-replaced-*")) == []


def test_restore_refuses_a_corrupt_backup_and_a_strange_name(tmp_path: Path) -> None:
    data = tmp_path / "data"
    _db(data / "app.db")
    bad = _touch(data / "backups", "app", NOW)
    bad.write_bytes(b"garbage" * 100)
    with pytest.raises(BackupError):
        bk.restore(bad, data, NOW)
    with pytest.raises(BackupError, match="not a backup's name"):
        bk.restore(data / "app.db", data, NOW)
    assert _count(data / "app.db") == 3


def test_summary_counts_what_a_backup_holds(tmp_path: Path) -> None:
    path = _db(tmp_path / "app.db", rows=4)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE agents (name TEXT, document TEXT)")
        conn.executemany(
            "INSERT INTO agents VALUES (?, ?)",
            [
                ("a", json.dumps({"definition": {"account": {"shekels": 1}}})),
                ("b", json.dumps({"definition": {"account": None}})),
            ],
        )
    assert bk.summary(path) == "4 strategies, 1 accounts"


def _no(_prompt: str) -> str:
    return "n"


def test_the_cli_backs_up_lists_and_restores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    data = tmp_path / "data"
    _db(data / "app.db", rows=2)
    monkeypatch.setenv("CHARTLAB_DATA_DIR", str(data))
    monkeypatch.setenv("BACKUP_DIR", "")
    get_settings.cache_clear()
    opened: list[sqlite3.Connection] = []
    real = sqlite3.connect

    def connect(*args: Any, **kwargs: Any) -> sqlite3.Connection:
        opened.append(real(*args, **kwargs))
        return opened[-1]

    monkeypatch.setattr(sqlite3, "connect", connect)
    try:
        assert bk._cli(["now"]) == 0  # pyright: ignore[reportPrivateUsage]
        name = bk.backups(data / "backups")[0].path.name
        assert bk._cli(["list"]) == 0  # pyright: ignore[reportPrivateUsage]
        assert "2 strategies" in capsys.readouterr().out
        _db(data / "app.db", rows=5, prefix="t")
        monkeypatch.setattr("builtins.input", _no)
        assert bk._cli(["restore", "--from", name]) == 1  # pyright: ignore[reportPrivateUsage]
        assert _count(data / "app.db") == 7
        assert bk._cli(["restore", "--from", name, "--yes"]) == 0  # pyright: ignore[reportPrivateUsage]
        assert _count(data / "app.db") == 2
        assert len(list(data.glob("app-replaced-*.db"))) == 1
        # Windows cannot rename app.db while a connection holds it: the CLI leaves none open.
        for connection in opened:
            with pytest.raises(sqlite3.ProgrammingError, match="closed"):
                connection.execute("SELECT 1")
    finally:
        get_settings.cache_clear()


def test_backup_carries_its_time(tmp_path: Path) -> None:
    made = bk.take(_db(tmp_path / "bars.db"), tmp_path / "backups", "bars", NOW)
    path = tmp_path / "backups" / "bars-20261203T120000Z.db"
    assert made == Backup("bars", path, NOW, path.stat().st_size)
    assert bk.backups(tmp_path / "backups") == [made]


def test_a_held_old_backup_does_not_fail_the_backup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _db(data / "bars.db")
    for weeks in (3, 2):
        _touch(data / "backups", "bars", NOW - timedelta(weeks=weeks))
    real = Path.unlink

    def held(self: Path, missing_ok: bool = False) -> None:
        if self.name.startswith("bars-"):
            raise PermissionError("held by OneDrive")
        real(self, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", held)
    service = BackupService(data, None, clock=lambda: NOW, thread=False)
    made = service.run("bars")  # the old one stays until a prune can delete it
    assert made.path.exists()
    assert len(bk.backups(data / "backups")) == 3
    assert service.status().warning is None


def test_a_restore_that_cannot_move_the_wal_puts_the_database_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _db(data / "app.db", rows=2)
    made = bk.take(data / "app.db", data / "backups", "app", NOW)
    (data / "app.db-wal").write_bytes(b"")  # a WAL beside it (a backend just killed)
    before = (data / "app.db").read_bytes()
    real = Path.replace

    def held(self: Path, target: Path) -> Path:
        if self.name == "app.db-wal":
            raise PermissionError("still open")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", held)
    with pytest.raises(BackupError, match="nothing changed"):
        bk.restore(made.path, data, NOW)
    assert (data / "app.db").read_bytes() == before
    assert (data / "app.db-wal").exists()
    assert list(data.glob("app-replaced-*")) == []


def test_no_stale_warning_before_the_threads_first_look_and_it_survives_a_failed_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    _db(data / "app.db")
    _touch(data / "backups", "app", NOW - timedelta(days=3)).write_bytes(
        (data / "app.db").read_bytes()
    )
    monkeypatch.setattr(bk, "FIRST_S", 3600.0)
    waiting = BackupService(data, None, clock=lambda: NOW, thread=True)
    try:
        assert waiting.status().warning is None  # a backup is a minute away
    finally:
        waiting.stop()

    monkeypatch.setattr(bk, "FIRST_S", 0.0)
    monkeypatch.setattr(bk, "POLL_S", 0.01)
    calls = [0]
    real = BackupService.due

    def flaky(self: BackupService, now: datetime) -> list[bk.Kind]:
        calls[0] += 1
        if calls[0] == 1:
            raise OSError("the folder is busy")
        return real(self, now)

    monkeypatch.setattr(BackupService, "due", flaky)
    service = BackupService(data, None, clock=lambda: NOW, thread=True)
    try:
        for _ in range(500):
            if len(bk.backups(data / "backups")) == 2:
                break
            threading.Event().wait(0.01)
        assert len(bk.backups(data / "backups")) == 2  # the second pass backed up
    finally:
        service.stop()


def test_summary_reads_a_path_with_a_hash_and_a_space(tmp_path: Path) -> None:
    path = _db(tmp_path / "a #b c" / "app.db", rows=1)
    assert bk.summary(path) == "1 strategies"


def test_settings_policy_sets_the_hour_the_tiers_the_bars_and_the_folder(tmp_path: Path) -> None:
    """DEF5 (ADR 0129): Settings > Storage, read before each pass."""
    data, second = tmp_path / "data", tmp_path / "usb"
    _db(data / "app.db")
    _db(data / "bars.db")
    policy = bk.Policy(hour=21, tiers=(2, 0, 0), bars_every=None, mirror=second)
    nine, ten_pm = (datetime(2026, 12, 3, h, 0).astimezone() for h in (9, 22))
    service = BackupService(data, None, clock=lambda: ten_pm, thread=False, policy=lambda: policy)
    assert service.due(nine) == []  # before the hour; bars never
    assert service.due(ten_pm) == ["app"]
    for day in range(1, 5):
        _touch(data / "backups", "app", ten_pm - timedelta(days=day))
    service.run("app")
    assert service.due(ten_pm) == []  # once a local day
    assert list(second.glob("app-*.db"))  # the second folder from Settings
    assert len([b for b in bk.backups(data / "backups") if b.kind == "app"]) == 2  # two days
    assert service.mirror_dir == second


def test_the_default_policy_is_the_backups_before_def5() -> None:
    policy = bk.Policy()
    assert (policy.hour, policy.tiers, policy.bars_every, policy.bars_keep) == (
        None, bk.TIERS, bk.BARS_EVERY, bk.BARS_KEEP,
    )  # fmt: skip
