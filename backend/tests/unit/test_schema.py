"""``app.db``'s schema version, its migrations, the backup before one and rollback (AB3)."""

from __future__ import annotations

import multiprocessing
import sqlite3
import subprocess
from contextlib import closing
from dataclasses import replace
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path

import pytest

from app.storage import backup as bk
from app.storage import schema
from app.storage.backup import BackupError, Policy, backups, keep
from app.storage.schema import SchemaError, file_version, writer

#: The mechanism's tests run on a code with no migration of its own (version 1), whatever
#: ``schema.MIGRATIONS`` holds now; each test passes the migrations it upgrades with.
ensure = partial(schema.ensure, migrations=())

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def _now() -> datetime:
    return NOW


def add_notes(conn: sqlite3.Connection) -> None:
    """A test-only migration from version 1 to 2: a new table and a new column."""
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, text TEXT NOT NULL)")
    conn.execute("ALTER TABLE things ADD COLUMN colour TEXT NOT NULL DEFAULT 'red'")


def half_then_fail(conn: sqlite3.Connection) -> None:
    """A migration that changes the file, then fails."""
    conn.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY)")
    conn.execute("UPDATE things SET name = 'changed'")
    raise RuntimeError("boom")


def _legacy(path: Path) -> None:
    """A file as before AB3: tables, rows, ``user_version`` 0, WAL."""
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE things (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        conn.executemany("INSERT INTO things (name) VALUES (?)", [("a",), ("b",)])


def _dump(path: Path) -> tuple[int, list[str]]:
    with closing(sqlite3.connect(path)) as conn:
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        return version, list(conn.iterdump())


def _log(path: Path) -> list[tuple[str, int, str]]:
    with closing(sqlite3.connect(path)) as conn:
        rows = conn.execute("SELECT event, version, commit_sha FROM schema_log ORDER BY rowid")
        return [(str(e), int(v), str(c)) for e, v, c in rows]


def test_a_new_file_is_stamped_the_codes_version_with_no_backup(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    opened = schema.ensure(path, commit="c1")
    assert opened == schema.Opened(schema.VERSION, None)
    assert file_version(path) == schema.VERSION
    assert _log(path) == [("created", schema.VERSION, "c1"), ("opened", schema.VERSION, "c1")]
    assert not (tmp_path / "backups").exists()


def test_a_file_from_before_ab3_is_stamped_1_with_no_backup_and_its_rows_kept(
    tmp_path: Path,
) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    _, rows = _dump(path)
    opened = ensure(path, commit="c1")
    assert opened.version == 1
    assert opened.backup is None
    assert file_version(path) == 1
    assert [r for r in _dump(path)[1] if "things" in r] == [r for r in rows if "things" in r]
    assert _log(path) == [("stamped", 1, "c1"), ("opened", 1, "c1")]


def test_the_same_version_opens_and_keeps_one_opened_row(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    ensure(path, commit="c1")
    ensure(path, commit="c2")
    assert _log(path) == [("created", 1, "c1"), ("opened", 1, "c2")]
    assert writer(path) == "c2"


def test_an_older_file_is_backed_up_then_migrated(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    before = _dump(path)
    opened = ensure(path, migrations=(add_notes,), commit="c2", now=_now)
    assert opened.version == 2
    assert opened.backup is not None
    assert opened.backup.path.name == "app-v1-to-v2-20261217T120000Z.db"
    assert opened.backup.upgrade == (1, 2)
    assert _dump(opened.backup.path) == before  # the file as it was, version 1
    assert writer(opened.backup.path) == "c1"  # the commit rollback goes back to
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("SELECT name, colour FROM things").fetchall() == [
            ("a", "red"),
            ("b", "red"),
        ]
        assert conn.execute("SELECT count(*) FROM notes").fetchone() == (0,)
    assert file_version(path) == 2
    assert _log(path)[-2:] == [("migrated", 2, "c2"), ("opened", 2, "c2")]
    assert [b.path for b in backups(tmp_path / "backups")] == [opened.backup.path]


def test_a_migration_that_fails_half_way_leaves_the_file_as_it_was(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    before = _dump(path)
    with pytest.raises(SchemaError, match=r"nothing changed .*app-v1-to-v2-.*boom"):
        ensure(path, migrations=(half_then_fail,), commit="c2", now=_now)
    assert _dump(path) == before


def test_a_failed_backup_upgrades_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    before = _dump(path)

    def fail(*_args: object, **_kwargs: object) -> None:
        raise BackupError("disk full")

    monkeypatch.setattr(schema, "take", fail)
    with pytest.raises(SchemaError, match=r"backup .* failed.*disk full"):
        ensure(path, migrations=(add_notes,), commit="c2")
    assert _dump(path) == before


def test_a_newer_file_is_refused_naming_its_commit(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, migrations=(add_notes,), commit="abcdef1234567890", now=_now)
    before = _dump(path)
    refused = r"version 2, written by commit abcdef123456 .*up to version 1"
    with pytest.raises(SchemaError, match=refused):
        ensure(path, commit="c0")
    assert _dump(path) == before


def test_the_upgrade_backups_are_kept_apart_from_the_tiers(tmp_path: Path) -> None:
    folder = tmp_path / "backups"
    folder.mkdir()
    names = [f"app-2026121{d}T000000Z.db" for d in range(5)] + [
        f"app-v{v}-to-v{v + 1}-2026121{v}T010000Z.db" for v in range(1, 6)
    ]
    for name in names:
        (folder / name).write_bytes(b"")
    kept = {p.name for p in keep(backups(folder), "app", Policy(tiers=(2, 0, 0)))}
    assert kept == {
        "app-20261214T000000Z.db",
        "app-20261213T000000Z.db",
        "app-v5-to-v6-20261215T010000Z.db",
        "app-v4-to-v5-20261214T010000Z.db",
        "app-v3-to-v4-20261213T010000Z.db",
    }


# ------------------------------------------------------------------ two processes at once


def _start(path: str, barrier: object, migrated: object) -> None:
    """One process's start: both pass the barrier, then race to ``ensure``."""
    barrier.wait()  # type: ignore[attr-defined]
    ensure(Path(path), migrations=(_slow_notes,), commit="c2")
    migrated.put(file_version(Path(path)))  # type: ignore[attr-defined]


def _slow_notes(conn: sqlite3.Connection) -> None:
    """``add_notes``, holding the lock a while so the other process meets it."""
    add_notes(conn)
    conn.execute(  # busy work under the lock; no sleep
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 300000) "
        "SELECT sum(i) FROM n"
    ).fetchone()


def test_two_processes_starting_together_migrate_once(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    ctx = multiprocessing.get_context("spawn")
    barrier, results = ctx.Barrier(2), ctx.Queue()
    procs = [ctx.Process(target=_start, args=(str(path), barrier, results)) for _ in range(2)]
    for proc in procs:
        proc.start()
    for proc in procs:
        proc.join(120)
        assert proc.exitcode == 0
    assert sorted(results.get(timeout=5) for _ in procs) == [2, 2]
    assert len(backups(tmp_path / "backups")) == 1
    assert [e for e in _log(path) if e[0] == "migrated"] == [("migrated", 2, "c2")]


# ------------------------------------------------------------------ rollback


def _git(repo: Path, *args: str) -> str:
    out = subprocess.run(  # noqa: S603 - fixed arguments
        ["git", "-C", str(repo), *args],  # noqa: S607 - git on PATH
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def _repo(tmp_path: Path) -> tuple[Path, str, str]:
    """A throw-away checkout with two commits on ``main``: (folder, the first, the second)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "--quiet", "--initial-branch", "main")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "test")
    shas: list[str] = []
    for text in ("one", "two"):
        (repo / "code.txt").write_text(text)
        _git(repo, "add", "code.txt")
        _git(repo, "commit", "--quiet", "-m", text)
        shas.append(_git(repo, "rev-parse", "HEAD"))
    return repo, shas[0], shas[1]


def _upgraded(tmp_path: Path, old: str, new: str) -> tuple[Path, tuple[int, list[str]]]:
    data = tmp_path / "data"
    data.mkdir()
    path = data / "app.db"
    _legacy(path)
    ensure(path, commit=old)
    before = _dump(path)
    ensure(path, migrations=(add_notes,), commit=new, now=_now)
    return data, before


def test_rollback_puts_the_file_back_keeps_the_replaced_one_and_pins_the_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, first, second = _repo(tmp_path)
    data, before = _upgraded(tmp_path, first, second)
    upgraded = _dump(data / "app.db")
    found = backups(data / "backups")
    assert bk.rollback(found, True, data, repo) == 0  # the CLI's step
    assert _dump(data / "app.db") == before
    replaced = list(data.glob("app-replaced-*.db"))
    assert len(replaced) == 1
    assert _dump(replaced[0]) == upgraded
    assert _git(repo, "rev-parse", "HEAD") == first
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD"  # detached: pinned
    out = capsys.readouterr().out
    assert f"pinned at {first[:12]}" in out
    assert "switch main" in out


def test_rollback_with_local_changes_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The file is not put back unless the code can follow it: the next start would upgrade it."""
    repo, first, second = _repo(tmp_path)
    data, _ = _upgraded(tmp_path, first, second)
    upgraded = _dump(data / "app.db")
    (repo / "code.txt").write_text("edited")
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    assert _dump(data / "app.db") == upgraded
    assert not list(data.glob("app-replaced-*.db"))
    assert _git(repo, "rev-parse", "HEAD") == second
    assert "local changes" in capsys.readouterr().out


def test_rollback_whose_checkout_fails_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An untracked file where the old commit has a tracked one passes the local-changes check
    but stops the checkout: the file is not put back under the newer code (the AB5 review)."""
    repo, first, _ = _repo(tmp_path)
    _git(repo, "rm", "--quiet", "code.txt")
    _git(repo, "commit", "--quiet", "-m", "three")
    third = _git(repo, "rev-parse", "HEAD")
    (repo / "code.txt").write_text("untracked, in the way")
    data, _ = _upgraded(tmp_path, first, third)
    upgraded = _dump(data / "app.db")
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    assert _dump(data / "app.db") == upgraded
    assert not list(data.glob("app-replaced-*.db"))
    assert _git(repo, "rev-parse", "HEAD") == third
    assert "Nothing changed" in capsys.readouterr().out


def test_rollback_whose_restore_fails_moves_the_code_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, first, second = _repo(tmp_path)
    data, _ = _upgraded(tmp_path, first, second)
    upgraded = _dump(data / "app.db")

    def fails(*_: object) -> None:
        raise bk.BackupError("restoring the backup failed, nothing changed: locked")

    monkeypatch.setattr(bk, "restore", fails)
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    assert _dump(data / "app.db") == upgraded
    assert _git(repo, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert _git(repo, "rev-parse", "HEAD") == second
    assert "on main as before" in capsys.readouterr().out


def test_rollback_that_cannot_move_the_code_back_says_how(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The restore fails and so does the checkout back: no "Nothing changed", the command instead
    (the AB5 review)."""
    repo, first, second = _repo(tmp_path)
    data, _ = _upgraded(tmp_path, first, second)
    real = bk._git  # pyright: ignore[reportPrivateUsage]

    def fails(*_: object) -> None:
        raise bk.BackupError("restoring the backup failed, nothing changed: locked")

    def git(path: Path, *args: str) -> subprocess.CompletedProcess[str]:
        if args[:3] == ("checkout", "--quiet", "--force"):
            return subprocess.CompletedProcess(args, 1, "", "a file is held open")
        return real(path, *args)

    monkeypatch.setattr(bk, "restore", fails)
    monkeypatch.setattr(bk, "_git", git)
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    out = capsys.readouterr().out
    assert "Nothing changed" not in out
    assert "checkout --force main" in out


@pytest.mark.parametrize("commit", ["unknown", "--orphan=x", "0" * 40])
def test_rollback_to_an_unusable_commit_changes_nothing(tmp_path: Path, commit: str) -> None:
    """Not recorded, not a sha (never passed to git as an option), or not in the checkout."""
    repo, _, second = _repo(tmp_path)
    data, _ = _upgraded(tmp_path, commit, second)
    upgraded = _dump(data / "app.db")
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    assert _dump(data / "app.db") == upgraded
    assert _git(repo, "rev-parse", "HEAD") == second


def test_a_second_rollback_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Run again on the pinned code, it would throw away what was written since the first."""
    repo, first, second = _repo(tmp_path)
    data, _ = _upgraded(tmp_path, first, second)
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 0
    with closing(sqlite3.connect(data / "app.db")) as conn, conn:
        conn.execute("INSERT INTO things (name) VALUES ('since')")
    since = _dump(data / "app.db")
    assert bk.rollback(backups(data / "backups"), True, data, repo) == 1
    assert _dump(data / "app.db") == since
    assert "rolled back already" in capsys.readouterr().out


def test_a_start_without_git_keeps_the_last_known_commit(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    ensure(path, commit="c1")
    ensure(path, commit="unknown")
    assert writer(path) == "c1"


def test_an_upgrade_backup_does_not_stand_for_the_daily_one(tmp_path: Path) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    ensure(path, migrations=(add_notes,), commit="c2", now=_now)
    service = bk.BackupService(tmp_path, None, clock=_now, thread=False)
    assert service.due(NOW) == ["app"]


def test_rollback_with_no_upgrade_backup_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "app.db"
    _legacy(path)
    ensure(path, commit="c1")
    bk.take(path, tmp_path / "backups", "app", NOW)  # a daily backup is not an upgrade's
    before = _dump(path)
    assert bk.rollback(backups(tmp_path / "backups"), True, tmp_path, tmp_path) == 1
    assert _dump(path) == before
    assert "nothing to roll back" in capsys.readouterr().out


def _sql(path: Path, name: str) -> str | None:
    with closing(sqlite3.connect(path)) as conn:
        row = conn.execute("SELECT sql FROM sqlite_master WHERE name = ?", (name,)).fetchone()
    return None if row is None else str(row[0])


def test_version_2_adds_the_chat_conversations_to_the_version_1_fixture(tmp_path: Path) -> None:
    """XY8's migration (ADR 0180) on the committed version 1 file: backed up, the table added
    with the store's own schema, every row of version 1 kept."""
    from app.storage.conversations import Conversations  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v1.db").read_bytes())
    assert file_version(path) == 1
    assert _sql(path, "chat_conversations") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:1], commit="c0ffee", now=_now)
    assert opened.version == 2
    assert opened.backup is not None
    assert file_version(opened.backup.path) == 1
    fresh = tmp_path / "fresh.db"
    Conversations(fresh).close()
    assert _sql(path, "chat_conversations") == _sql(fresh, "chat_conversations")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = Conversations(path)
    try:
        cid = store.create("After the upgrade", "system")
        assert store.get(cid) is not None
    finally:
        store.close()


def test_version_3_adds_the_symbol_notes_to_the_version_2_fixture(tmp_path: Path) -> None:
    """SA1's migration on the committed version 2 file: backed up, the notes' table added with
    the document store's own schema, every row of version 2 kept, and a note saved after."""
    from app.errors import ChartLabError  # noqa: PLC0415
    from app.storage.documents import DocumentStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v2.db").read_bytes())
    assert file_version(path) == 2
    assert _sql(path, "symbol_notes") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:2], commit="c0ffee", now=_now)
    assert opened.version == 3
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v2-to-v3-")
    assert file_version(opened.backup.path) == 2
    fresh = tmp_path / "fresh.db"
    DocumentStore(fresh, "symbol_notes", ChartLabError).close()
    assert _sql(path, "symbol_notes") == _sql(fresh, "symbol_notes")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = DocumentStore(path, "symbol_notes", ChartLabError)
    try:
        store.put("AAPL", 0, {"note": "After the upgrade"})
        assert store.get("AAPL") is not None
    finally:
        store.close()


def test_version_4_adds_the_added_symbols_to_the_version_3_fixture(tmp_path: Path) -> None:
    """XY11b's migration on the committed version 3 file: backed up, the added symbols' table
    added with the document store's own schema, every row of version 3 kept, and a symbol added
    after."""
    from app.errors import ChartLabError  # noqa: PLC0415
    from app.models.symbols import SymbolInfo  # noqa: PLC0415
    from app.storage.added_symbols import AddedSymbols  # noqa: PLC0415
    from app.storage.documents import DocumentStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v3.db").read_bytes())
    assert file_version(path) == 3
    assert _sql(path, "added_symbols") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:3], commit="c0ffee", now=_now)
    assert opened.version == 4
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v3-to-v4-")
    assert file_version(opened.backup.path) == 3
    fresh = tmp_path / "fresh.db"
    DocumentStore(fresh, "added_symbols", ChartLabError).close()
    assert _sql(path, "added_symbols") == _sql(fresh, "added_symbols")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = AddedSymbols(path)
    try:
        info = SymbolInfo(
            symbol="ESLT.TA",
            display="ESLT.TA",
            name="Elbit",
            type="stock",
            group="Added",
            exchange="TASE",
        )
        store.add(info)
        assert store.info("eslt.ta") == info
    finally:
        store.close()


def test_version_5_adds_the_inbox_to_the_version_4_fixture(tmp_path: Path) -> None:
    """UT4's migration on the committed version 4 file: backed up, the notification centre's
    table added with the store's own schema, every row of version 4 kept, and a message after."""
    from app.storage.inbox import Inbox, NewMessage  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v4.db").read_bytes())
    assert file_version(path) == 4
    assert _sql(path, "inbox") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:4], commit="c0ffee", now=_now)
    assert opened.version == 5
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v4-to-v5-")
    fresh = tmp_path / "fresh.db"
    Inbox(fresh).close()
    assert _sql(path, "inbox") == _sql(fresh, "inbox")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    inbox = Inbox(path)
    try:
        inbox.add([NewMessage(kind="app", title="After the upgrade")])
        assert [m.title for m in inbox.list()[0]] == ["After the upgrade"]
    finally:
        inbox.close()


def test_version_6_adds_the_ledger_to_the_version_5_fixture(tmp_path: Path) -> None:
    """XY12's migration on the committed version 5 file: backed up, the ledger's tables and index
    added with the store's own schema, every row of version 5 kept, and an account after."""
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v5.db").read_bytes())
    assert file_version(path) == 5
    names = ("ledger_accounts", "ledger_transactions", "ledger_imports", "ledger_mappings")
    assert all(_sql(path, n) is None for n in names)
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:5], commit="c0ffee", now=_now)
    assert opened.version == 6
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v5-to-v6-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    for name in (*names, "ledger_transactions_account"):
        assert _sql(path, name) == _sql(fresh, name), name
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert store.add_account("After the upgrade", "ILS", "cash").id == 1
    finally:
        store.close()


def test_version_7_adds_the_baskets_and_prices_to_the_version_6_fixture(tmp_path: Path) -> None:
    """XY13's migration on the committed version 6 file: backed up, the two tables added with the
    store's own schema, every row of version 6 kept, and a basket and a price after."""
    from app.storage.ledger import BasketRow, LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v6.db").read_bytes())
    assert file_version(path) == 6
    names = ("ledger_baskets", "ledger_prices")
    assert all(_sql(path, n) is None for n in names)
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:6], commit="c0ffee", now=_now)
    assert opened.version == 7
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v6-to-v7-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    for name in names:
        assert _sql(path, name) == _sql(fresh, name), name
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        store.save_basket(BasketRow(1, [("AAA", 100.0)], 0.0, 0.5, 0.0, 0.0))
        store.set_price("SYN.TA", date(2026, 1, 5), 12.5)
        assert store.baskets()[1].members == [("AAA", 100.0)]
        assert store.prices() == {"SYN.TA": [(date(2026, 1, 5), 12.5)]}
    finally:
        store.close()


def test_version_8_adds_the_terms_targets_and_carried_loss_to_the_version_7_fixture(
    tmp_path: Path,
) -> None:
    """XY14's and XY15's migration on the committed version 7 file: backed up, the three tables
    added with the store's own schema, every row of version 7 kept, and each written after."""
    from app.storage.ledger import LedgerStore, TermsRow  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v7.db").read_bytes())
    assert file_version(path) == 7
    names = ("ledger_account_terms", "ledger_targets", "ledger_carried_loss")
    assert all(_sql(path, n) is None for n in names)
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:7], commit="c0ffee", now=_now)
    assert opened.version == 8
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v7-to-v8-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    for name in names:
        assert _sql(path, name) == _sql(fresh, name), name
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        store.save_terms(1, TermsRow(5.0, 0.1, None))
        store.save_targets("asset_type", {"Stocks": 90.0, "Cash": 10.0}, active=True)
        store.save_targets("holding", {"AAA": 100.0}, active=True)
        store.set_carried_loss(1000.0, 2025)
        assert store.terms()[1] == TermsRow(5.0, 0.1, None)
        targets = store.targets()
        assert not targets["asset_type"].active
        assert targets["holding"].active
        assert store.carried_loss() == (1000.0, 2025)
    finally:
        store.close()


def test_version_9_adds_the_tracked_plans_to_the_version_8_fixture(tmp_path: Path) -> None:
    """TY10's migration on the committed version 8 file: backed up, the tracked plans' table added
    with the document store's own schema, every row of version 8 kept, and a plan saved after;
    the version 9 fixture's tracked plan reads as the API's model."""
    from app.api.tracked import _tracked  # pyright: ignore[reportPrivateUsage]  # noqa: PLC0415
    from app.errors import ChartLabError  # noqa: PLC0415
    from app.storage.documents import DocumentStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v8.db").read_bytes())
    assert file_version(path) == 8
    assert _sql(path, "tracked_plans") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:8], commit="c0ffee", now=_now)
    assert opened.version == 9
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v8-to-v9-")
    fresh = tmp_path / "fresh.db"
    DocumentStore(fresh, "tracked_plans", ChartLabError).close()
    assert _sql(path, "tracked_plans") == _sql(fresh, "tracked_plans")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = DocumentStore(path, "tracked_plans", ChartLabError)
    try:
        store.put("After", 0, {"balances": {}})
        assert store.get("After") is not None
    finally:
        store.close()
    copy = tmp_path / "v9.db"
    copy.write_bytes((FIXTURES_DIR / "appdb" / "app-v9.db").read_bytes())
    kept = DocumentStore(copy, "tracked_plans", ChartLabError)
    try:
        found = kept.get("Synthetic")
        assert found is not None
        plan = _tracked("Synthetic", found[0], found[1])
        assert [(b.month, b.balance) for b in plan.balances] == [(3, 990_000.0)]
        assert plan.months == 24
    finally:
        kept.close()


def test_rm0s_migration_on_the_version_9_fixture(tmp_path: Path) -> None:
    """RM0's migration on the committed version 9 file: backed up, the securities' table added as
    the ledger makes it for a new file, every row of version 9 kept, and a security saved after."""
    from app.data.issuers import Issuer  # noqa: PLC0415
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v9.db").read_bytes())
    assert file_version(path) == 9
    assert _sql(path, "ledger_securities") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:9], commit="c0ffee", now=_now)
    assert opened.version == 10
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v9-to-v10-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert _sql(path, "ledger_securities") == _sql(fresh, "ledger_securities")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert store.issuers() == {}
        store.save_issuers({"CHKP": Issuer("share", "US")})
        store.save_issuers({"CHKP": Issuer("share", "IL")})
        assert store.issuers() == {"CHKP": Issuer("share", "IL")}
    finally:
        store.close()


def test_rm3s_migration_on_the_version_11_fixture(tmp_path: Path) -> None:
    """RM3's migration on the committed version 11 file: backed up, the two tables added as the
    ledger makes them for a new file, every row of version 11 kept, and an account's withholding
    and a reported half-year saved after."""
    from dataclasses import replace  # noqa: PLC0415

    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v11.db").read_bytes())
    assert file_version(path) == 11
    tables = ("ledger_withholding", "ledger_advances")
    assert [_sql(path, t) for t in tables] == [None, None]
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:11], commit="c0ffee", now=_now)
    assert opened.version == 12
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v11-to-v12-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert [_sql(path, t) for t in tables] == [_sql(fresh, t) for t in tables]
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        ((account, terms),) = store.terms().items()
        assert terms.tax_withheld is None
        store.save_terms(account, replace(terms, tax_withheld=False))
        assert store.terms() == {account: replace(terms, tax_withheld=False)}
        store.save_advance(2026, 1, None)
        store.save_advance(2026, 1, 250.0)
        assert store.advances() == {(2026, 1): 250.0}
        assert store.delete_account(account)
        assert store.terms() == {}
        assert store.advances() == {(2026, 1): 250.0}
    finally:
        store.close()


def test_rm4_version_12_gains_the_guard(tmp_path: Path) -> None:
    """RM4's migration on the committed version 12 file: backed up, the two tables added as the
    ledger makes them for a new file, every row of version 12 kept, and an account's US broker and
    the guard's state saved after."""
    from dataclasses import replace  # noqa: PLC0415

    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v12.db").read_bytes())
    assert file_version(path) == 12
    tables = ("ledger_us_brokers", "ledger_guard")
    assert [_sql(path, t) for t in tables] == [None, None]
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:12], commit="c0ffee", now=_now)
    assert opened.version == 13
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v12-to-v13-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert [_sql(path, t) for t in tables] == [_sql(fresh, t) for t in tables]
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        ((account, terms),) = store.terms().items()
        assert terms.us_broker is False
        store.save_terms(account, replace(terms, us_broker=True))
        assert store.terms() == {account: replace(terms, us_broker=True)}
        store.save_terms(account, terms)
        assert store.terms() == {account: terms}
        assert store.guard_state() is None
        store.save_guard_state("{}")
        store.save_guard_state('{"checked": "2026-12-21"}')
        assert store.guard_state() == '{"checked": "2026-12-21"}'
        store.save_terms(account, replace(terms, us_broker=True))
        assert store.delete_account(account)
        assert store.terms() == {}
    finally:
        store.close()


def test_rm5_version_13_gains_the_stand_ins(tmp_path: Path) -> None:
    """RM5's migration on the committed version 13 file: backed up, the table added as the ledger
    makes it for a new file, every row of version 13 kept, and a stand-in saved, replaced and
    deleted after."""
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v13.db").read_bytes())
    assert file_version(path) == 13
    assert _sql(path, "ledger_stand_ins") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:13], commit="c0ffee", now=_now)
    assert opened.version == 14
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v13-to-v14-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert _sql(path, "ledger_stand_ins") == _sql(fresh, "ledger_stand_ins")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert store.stand_ins() == {}
        store.save_stand_in("AAA", "SPY", "beta")
        store.save_stand_in("AAA", "QQQ", "hedged")
        assert store.stand_ins() == {"AAA": ("QQQ", "hedged")}
        assert store.delete_stand_in("AAA")
        assert not store.delete_stand_in("AAA")
        assert store.stand_ins() == {}
    finally:
        store.close()


def test_rm8_version_14_gains_the_funds_fees(tmp_path: Path) -> None:
    """RM8's migration on the committed version 14 file: backed up, the table added as the ledger
    makes it for a new file, every row of version 14 kept, and a fee saved, replaced and forgotten
    after."""
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v14.db").read_bytes())
    assert file_version(path) == 14
    assert _sql(path, "ledger_fund_fees") is None
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:14], commit="c0ffee", now=_now)
    assert opened.version == 15
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v14-to-v15-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert _sql(path, "ledger_fund_fees") == _sql(fresh, "ledger_fund_fees")
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert store.fund_fees() == {}
        store.save_fund_fees({"VOO": 0.03, "SPY": 0.09})
        store.save_fund_fees({"SPY": 0.0945, "QQQ": None})
        assert store.fund_fees() == {"VOO": 0.03, "SPY": 0.0945}
        store.save_fund_fees({"VOO": None})
        assert store.fund_fees() == {"SPY": 0.0945}
    finally:
        store.close()


def test_rm9_version_16_gains_the_theses_the_rules_and_the_answers(tmp_path: Path) -> None:
    """RM9's migration on the committed version 16 file: backed up, the three tables added as the
    ledger makes them for a new file, every row of version 16 kept, and each written after."""
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v16.db").read_bytes())
    assert file_version(path) == 16
    tables = ("ledger_theses", "ledger_rules", "ledger_answers")
    assert [_sql(path, t) for t in tables] == [None] * 3
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:16], commit="c0ffee", now=_now)
    assert opened.version == 17
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v16-to-v17-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert [_sql(path, t) for t in tables] == [_sql(fresh, t) for t in tables]
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path, clock=lambda: 5.0)
    try:
        assert (store.theses(), store.rules(), store.answers()) == ({}, {}, {})
        store.add_thesis("AAA", "Cheap", "", date(2027, 1, 1))
        store.add_thesis("AAA", "Still cheap", "Dear", date(2028, 1, 1))
        assert [(v.written, v.why, v.sell_when, v.review) for v in store.theses()["AAA"]] == [
            (5.0, "Cheap", "", date(2027, 1, 1)),
            (5.0, "Still cheap", "Dear", date(2028, 1, 1)),
        ]
        store.save_rule("fee", None)  # off already: no version
        for value in (0.5, 0.5, None, None, 1.0):
            store.save_rule("fee", value)
        assert store.rules() == {"fee": [(5.0, 0.5), (5.0, None), (5.0, 1.0)]}
        trade = (1, date(2026, 1, 5), "AAA", "sell")
        store.save_answer(trade, {"as_written": False})
        store.save_answer(trade, {"reason": "Needed it"})
        assert store.answers() == {trade: ("Needed it", False)}
        store.save_answer(trade, {"as_written": None})
        assert store.answers() == {trade: ("Needed it", None)}
        assert store.delete_thesis("AAA")
        assert not store.delete_thesis("AAA")
    finally:
        store.close()


def test_rm10_version_17_gains_the_awards_and_the_goals(tmp_path: Path) -> None:
    """RM10's migration on the committed version 17 file: backed up, the two tables added as the
    ledger makes them for a new file, every row of version 17 kept, and each written after."""
    from app.ledger.employer import Award  # noqa: PLC0415
    from app.ledger.goals import Goal  # noqa: PLC0415
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v17.db").read_bytes())
    assert file_version(path) == 17
    tables = ("ledger_awards", "ledger_goals")
    assert [_sql(path, t) for t in tables] == [None] * 2
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:17], commit="c0ffee", now=_now)
    assert opened.version == 18
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v17-to-v18-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert [_sql(path, t) for t in tables] == [_sql(fresh, t) for t in tables]
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert store.awards() == []
        late = Award(0, "espp", "AAA", date(2025, 5, 30), 20, 8.5)
        early = Award(0, "rsu", "AAA", date(2024, 5, 15), 160, 0.0, 3, 6, 1, 10)
        store.add_awards([late, early])
        assert store.awards() == [replace(early, id=2), replace(late, id=1)]
        assert store.save_award(replace(late, id=2, units=30))
        assert not store.save_award(replace(late, id=3))
        assert store.delete_award(1)
        assert not store.delete_award(1)
        assert store.awards() == [replace(late, id=2, units=30)]
        assert store.goals() == []
        home = Goal(0, "Home", date(2030, 1, 1), 5e5, deposit=1500, accounts=(1, 2))
        near = Goal(0, "Car", date(2027, 1, 1), 1e5, linked=False, employer=True)
        store.add_goal(home)
        store.add_goal(near)
        assert store.goals() == [replace(near, id=2), replace(home, id=1)]
        assert store.save_goal(replace(home, id=1, amount=6e5))
        assert not store.save_goal(replace(home, id=3))
        assert store.delete_goal(2)
        assert store.goals() == [replace(home, id=1, amount=6e5)]
        assert store.delete_account(1)
        assert (store.goals()[0].accounts, store.goals()[0].deposit) == ((2,), 1500)
        assert store.delete_account(2)
        assert (store.goals()[0].accounts, store.goals()[0].deposit) == ((), 0)
    finally:
        store.close()


def test_dh4_version_20_gains_the_assets_and_the_loans(tmp_path: Path) -> None:
    """DH4's migration on the committed version 20 file: backed up, the three tables added as the
    ledger makes them for a new file, every row of version 20 kept, and each written after."""
    from app.ledger.worth import Asset, Loan  # noqa: PLC0415
    from app.planner.mortgage import RateKind, Repayment, Track  # noqa: PLC0415
    from app.storage.ledger import LedgerStore  # noqa: PLC0415
    from tests.conftest import FIXTURES_DIR  # noqa: PLC0415

    path = tmp_path / "app.db"
    path.write_bytes((FIXTURES_DIR / "appdb" / "app-v20.db").read_bytes())
    assert file_version(path) == 20
    tables = ("ledger_assets", "ledger_loans", "ledger_mortgages")
    assert [_sql(path, t) for t in tables] == [None] * 3
    before = _dump(path)[1]
    opened = schema.ensure(path, migrations=schema.MIGRATIONS[:20], commit="c0ffee", now=_now)
    assert opened.version == 21
    assert opened.backup is not None
    assert opened.backup.path.name.startswith("app-v20-to-v21-")
    fresh = tmp_path / "fresh.db"
    LedgerStore(fresh).close()
    assert [_sql(path, t) for t in tables] == [_sql(fresh, t) for t in tables]
    rows = {line for line in before if line.startswith("INSERT") and "schema_log" not in line}
    assert rows
    assert rows <= set(_dump(path)[1])
    store = LedgerStore(path)
    try:
        assert (store.assets(), store.loans(), store.mortgage_balances("Mine")) == ([], [], {})
        steps = ((date(2026, 1, 1), 10.5), (date(2026, 2, 1), 9.0))
        car = Asset(0, "Car", "vehicle", "ILS", -0.12, steps)
        track = Track(
            1000.0, 60, RateKind.VARIABLE, 0.05, True, 12, Repayment.EQUAL_PRINCIPAL
        )  # every field, none its default
        loan = Loan(0, "Loan", date(2025, 1, 1), track, steps)
        assert store.save_worth(car)
        assert store.save_worth(loan)
        assert store.assets() == [replace(car, id=1)]
        assert store.loans() == [replace(loan, id=1)]
        assert store.save_worth(replace(car, id=1, name="Van", values=()))
        assert store.assets()[0].name == "Van"
        assert not store.save_worth(replace(loan, id=2))
        assert store.delete_worth("ledger_loans", 1)
        assert not store.delete_worth("ledger_loans", 1)
        one, two = (date(2025, 1, 1), 6e5), (date(2025, 1, 1), 9e5)
        store.save_mortgage_balances("Mine", one, steps)
        store.save_mortgage_balances("Mine", one, steps[:1])
        store.save_mortgage_balances("Mine", two, steps)
        assert store.mortgage_balances("Mine") == {one: steps[:1], two: steps}
        store.save_mortgage_balances("Mine", two, ())
        assert store.mortgage_balances("Mine") == {one: steps[:1]}
        assert store.mortgage_balances("Other") == {}
    finally:
        store.close()
