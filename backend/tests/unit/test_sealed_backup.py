"""DH1 (ADR 0291): the second folder's encrypted copies: sealed, opened, refused, restored, and the
password's own command."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.config import get_settings
from app.settings_live import LiveSettings
from app.storage import backup as bk
from app.storage import sealed
from app.storage.backup import Backup, BackupError, BackupService, Policy

NOW = datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
PASSWORD = "not-a-real-password"  # noqa: S105


REAL_N = sealed._N  # pyright: ignore[reportPrivateUsage]


@pytest.fixture(autouse=True)
def quick_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sealed, "_N", 1 << 4)


def _db(path: Path, rows: int = 3) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE strategies (name TEXT, document TEXT)")
        conn.executemany(
            "INSERT INTO strategies VALUES (?, '{}')", [(f"s{i}",) for i in range(rows)]
        )
    return path


def _rows(path: Path) -> int:
    with closing(sqlite3.connect(path)) as conn:
        return int(conn.execute("SELECT count(*) FROM strategies").fetchone()[0])


def _taken(tmp: Path, at: datetime = NOW) -> Backup:
    source = tmp / "data" / "app.db"
    if not source.exists():
        _db(source)
    return bk.take(source, tmp / "data" / "backups", "app", at)


def _open(path: Path, password: str = PASSWORD) -> bytes:
    return b"".join(sealed.opened(path, password))


@pytest.mark.parametrize("size", [0, 1, 15, 16, sealed._BLOCK, 2 * sealed._BLOCK + 7])  # pyright: ignore[reportPrivateUsage]
def test_a_sealed_file_opens_to_its_bytes(tmp_path: Path, size: int) -> None:
    source, target = tmp_path / "a", tmp_path / "a.enc"
    source.write_bytes(bytes(i % 251 for i in range(size)))
    sealed.seal(source, target, PASSWORD)
    assert _open(target) == source.read_bytes()
    assert target.stat().st_size == size + len(sealed.MAGIC) + 16 + 12 + 16
    again = tmp_path / "b.enc"
    sealed.seal(source, again, PASSWORD)
    assert again.read_bytes()[: len(sealed.MAGIC)] == target.read_bytes()[: len(sealed.MAGIC)]
    assert again.read_bytes()[len(sealed.MAGIC) :] != target.read_bytes()[len(sealed.MAGIC) :]


def test_nothing_of_the_database_is_readable_in_it(tmp_path: Path) -> None:
    made = _taken(tmp_path)
    sealed.seal(made.path, tmp_path / "x.enc", PASSWORD)
    raw = (tmp_path / "x.enc").read_bytes()
    assert b"SQLite format" in made.path.read_bytes()
    assert b"SQLite" not in raw
    assert b"strategies" not in raw


def test_a_wrong_password_and_any_changed_byte_do_not_open(tmp_path: Path) -> None:
    source, target = tmp_path / "a", tmp_path / "a.enc"
    source.write_bytes(b"holdings" * 10)
    sealed.seal(source, target, PASSWORD)
    with pytest.raises(sealed.SealError, match="did not open") as told:
        _open(target, "another")
    assert PASSWORD not in str(told.value)
    good = target.read_bytes()
    for at in (len(sealed.MAGIC), len(sealed.MAGIC) + 20, len(good) - 30, len(good) - 1):
        target.write_bytes(good[:at] + bytes([good[at] ^ 1]) + good[at + 1 :])
        with pytest.raises(sealed.SealError, match="did not open"):
            _open(target)
    for cut in (good[:-1], good[:60]):
        target.write_bytes(cut)
        with pytest.raises(sealed.SealError):
            _open(target)
    for other in (b"", good[:20], b"SQLite format 3\0" + good):
        target.write_bytes(other)
        with pytest.raises(sealed.SealError, match="not a ChartLab encrypted backup"):
            _open(target)


def test_the_key_is_scrypt_with_its_full_cost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The format's numbers: a change of them is a new MAGIC, or old copies would not open."""
    assert (sealed.MAGIC, REAL_N, sealed._R, sealed._P) == (  # pyright: ignore[reportPrivateUsage]
        b"ChartLab sealed backup 1\n",
        1 << 17,
        8,
        1,
    )
    monkeypatch.setattr(sealed, "_N", REAL_N)
    (tmp_path / "a").write_bytes(b"x")
    sealed.seal(tmp_path / "a", tmp_path / "a.enc", PASSWORD)
    assert _open(tmp_path / "a.enc") == b"x"


def test_the_second_copy_is_encrypted_with_a_password_and_plain_without(tmp_path: Path) -> None:
    made, second = _taken(tmp_path), tmp_path / "second"
    bk.mirror(made, second, Policy())
    assert [p.name for p in second.iterdir()] == [made.path.name]
    bk.mirror(made, second, Policy(password=PASSWORD))
    assert [p.name for p in second.iterdir()] == [f"{made.path.name}.enc"]  # of one moment: this
    assert _open(second / f"{made.path.name}.enc") == made.path.read_bytes()
    assert PASSWORD not in repr(Policy(password=PASSWORD))


def test_a_password_that_is_gone_stops_the_second_copy_and_says_so(tmp_path: Path) -> None:
    _db(tmp_path / "data" / "app.db")
    second, told = tmp_path / "second", list[str]()
    password: list[str | None] = [PASSWORD]
    at = [NOW]
    service = BackupService(
        tmp_path / "data",
        None,
        thread=False,
        clock=lambda: at[0],
        policy=lambda: Policy(mirror=second, password=password[0]),
        failed=told.append,
    )
    service.run("app")
    assert (service.status().encrypts, service.status().plain) == (True, 0)
    assert service.status().warning is None
    password[0], at[0] = None, NOW + timedelta(days=1)
    assert "has stopped" in (service.status().warning or "")  # said before the next backup too
    made = service.run("app")  # the backup itself is made
    assert made.path.is_file()
    assert [p.suffix for p in second.iterdir()] == [".enc"]
    assert "BACKUP_PASSWORD" in told[0]
    assert "BACKUP_PASSWORD" in (service.status().warning or "")


def test_a_second_copy_that_failed_is_still_said_after_a_restart(tmp_path: Path) -> None:
    """DH9: read from the files, since each hand-over between two backends forgets the error."""
    _db(tmp_path / "data" / "app.db")
    second, at = tmp_path / "second", [NOW]
    second.mkdir()
    mirror: list[Path | None] = [second]

    def started() -> BackupService:
        return BackupService(
            tmp_path / "data",
            None,
            thread=False,
            clock=lambda: at[0],
            policy=lambda: Policy(mirror=mirror[0]),
        )

    assert (started().status().warning, started().status().copied) == (None, False)
    service = started()
    service.run("app")
    assert (service.status().warning, service.status().copied) == (None, True)
    at[0] = NOW + timedelta(days=1)
    second.rename(tmp_path / "unplugged")
    second.write_text("")  # else the copy would make the folder again
    service.run("app")
    assert "failed" in (service.status().warning or "")
    again = started()
    assert again.status().copied is False  # nothing says that it is there, before the first look
    again.catch_up()
    assert "failed" in (again.status().warning or "")
    # No second folder any more: nothing of it is left to put right.
    mirror[0] = None
    assert (again.status().warning, service.status().warning) == (None, None)
    # The drive is back: copied at the next look, not at the next backup.
    mirror[0] = second
    second.unlink()
    (tmp_path / "unplugged").rename(second)
    again.catch_up()
    assert (again.status().warning, again.status().copied) == (None, True)
    assert len(bk.backups(second)) == 2


def test_a_failed_bars_copy_is_forgotten_once_none_is_asked_for(tmp_path: Path) -> None:
    _db(tmp_path / "data" / "app.db")
    every: list[timedelta | None] = [timedelta(days=7)]
    service = BackupService(
        tmp_path / "data",
        None,
        thread=False,
        clock=lambda: NOW,
        policy=lambda: Policy(bars_every=every[0]),
    )
    with pytest.raises(BackupError):
        service.run("bars")  # there is no bars.db
    assert "The last backup failed" in (service.status().warning or "")
    every[0] = None
    assert service.status().warning is None


class _Recorded(sqlite3.Connection):
    """Knows that it was closed: Windows refuses to replace a file that is still open, Linux not."""

    closed = False

    def close(self) -> None:
        super().close()
        self.closed = True


def _recorded(patch: pytest.MonkeyPatch) -> list[_Recorded]:
    """The connections ``app.storage.documents`` opens from now on."""
    opened = list[_Recorded]()

    def connect(path: Path, **options: Any) -> sqlite3.Connection:
        conn = sqlite3.connect(path, factory=_Recorded, **options)
        opened.append(conn)
        return conn

    fake = SimpleNamespace(connect=connect, DatabaseError=sqlite3.DatabaseError)
    patch.setattr("app.storage.documents.sqlite3", fake)
    return opened


def test_a_damaged_app_db_can_be_restored_over(
    scripts: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    made = _taken(scripts)
    app = scripts / "data" / "app.db"
    sound = app.read_bytes()
    # Not a database at all, and one that opens and fails at its first table.
    for damaged in (b"not a database" * 100, sound[:100] + bytes(len(sound) - 100)):
        app.write_bytes(damaged)
        with monkeypatch.context() as patch:
            opened = _recorded(patch)
            assert _cli("restore", "--from", made.path.name, "--yes") == 0
        assert opened
        assert all(conn.closed for conn in opened)
    assert _rows(app) == 3
    assert "app.db cannot be read" in capsys.readouterr().out
    # It opens, and its settings do not read: closed all the same, or Windows would not rename it.
    closed = list[bool]()
    real = LiveSettings.close

    def close(live: LiveSettings) -> None:
        closed.append(True)
        real(live)

    def torn(_: LiveSettings) -> Policy:
        raise sqlite3.DatabaseError("database disk image is malformed")

    monkeypatch.setattr(LiveSettings, "close", close)
    monkeypatch.setattr(LiveSettings, "backup_policy", torn)
    assert _cli("restore", "--from", made.path.name, "--yes") == 0
    assert closed == [True]


def test_a_copy_that_does_not_open_again_is_no_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made, second = _taken(tmp_path), tmp_path / "second"
    real = sealed.seal

    def torn(source: Path, target: Path, password: str) -> None:
        real(source, target, password)
        target.write_bytes(target.read_bytes()[:-5])

    monkeypatch.setattr(sealed, "seal", torn)
    with pytest.raises(BackupError):
        bk.mirror(made, second, Policy(password=PASSWORD))
    assert list(second.iterdir()) == []


def test_a_blocked_library_fails_the_copy_not_the_app(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(__import__("sys").modules, "cryptography.exceptions", None)
    with pytest.raises(BackupError, match="encryption library did not load"):
        bk.mirror(_taken(tmp_path), tmp_path / "second", Policy(password=PASSWORD))


def test_the_plain_copies_are_encrypted_and_deleted_only_once_they_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    second = tmp_path / "second"
    copies = [_taken(tmp_path, NOW - timedelta(days=d)) for d in (0, 1)]
    for made in copies:
        bk.mirror(made, second, Policy())
    (second / "notes.txt").write_text("mine")
    real, calls = sealed.verify, list[Path]()

    def second_fails(part: Path, source: Path, password: str) -> None:
        calls.append(source)
        if len(calls) == 2:
            raise sealed.SealError("the disk")
        real(part, source, password)

    monkeypatch.setattr(sealed, "verify", second_fails)
    with pytest.raises(BackupError, match="was not encrypted: the disk"):
        bk.seal_plain(second, PASSWORD)
    newest, older = (c.path.name for c in copies)
    names = {f"{newest}.enc", older, "notes.txt"}
    assert {p.name for p in second.iterdir()} == names
    assert bk.seal_plain(second, PASSWORD) == 1
    assert {p.name for p in second.iterdir()} == {f"{newest}.enc", f"{older}.enc", "notes.txt"}
    assert _open(second / f"{older}.enc") == copies[1].path.read_bytes()
    assert bk.seal_plain(second, PASSWORD) == 0


def test_the_tiers_hold_over_encrypted_and_plain_copies_together(tmp_path: Path) -> None:
    second = tmp_path / "second"
    for d in range(10, 0, -1):
        policy = Policy(tiers=(3, 0, 0), password=PASSWORD if d < 5 else None)
        bk.mirror(_taken(tmp_path, NOW - timedelta(days=d)), second, policy)
    found = bk.backups(second, encrypted=True)
    assert [(b.at, b.sealed) for b in found] == [(NOW - timedelta(days=d), True) for d in (1, 2, 3)]


def test_a_restore_opens_an_encrypted_copy_and_a_wrong_password_changes_nothing(
    tmp_path: Path,
) -> None:
    made, second = _taken(tmp_path), tmp_path / "second"
    bk.mirror(made, second, Policy(password=PASSWORD))
    copy = second / f"{made.path.name}.enc"
    new = tmp_path / "new computer"
    for password in (None, "another"):
        with pytest.raises(BackupError):
            bk.restore(copy, new, NOW, password)
        assert list(new.iterdir()) == []
    assert bk.restore(copy, new, NOW, PASSWORD) is None
    assert _rows(new / "app.db") == 3
    _db(tmp_path / "mine" / "app.db", rows=8)
    with pytest.raises(BackupError, match="nothing changed"):
        bk.restore(copy, tmp_path / "mine", NOW, "another")
    assert [p.name for p in (tmp_path / "mine").iterdir()] == ["app.db"]
    assert _rows(tmp_path / "mine" / "app.db") == 8


def test_an_encrypted_copy_in_the_backups_folder_is_not_the_days_backup(tmp_path: Path) -> None:
    made = _taken(tmp_path)
    sealed.seal(made.path, made.path.with_name(f"{made.path.name}.enc"), PASSWORD)
    made.path.unlink()
    service = BackupService(tmp_path / "data", None, thread=False, clock=lambda: NOW)
    assert service.due(NOW) == ["app"]
    assert service.status().found == []


def test_an_encrypted_twin_in_the_backups_folder_pushes_no_backup_out(tmp_path: Path) -> None:
    made = _taken(tmp_path)
    twin = made.path.with_name(f"{made.path.name}.enc")
    sealed.seal(made.path, twin, PASSWORD)
    BackupService(tmp_path / "data", None, thread=False, clock=lambda: NOW + timedelta(days=1)).run(
        "app"
    )
    assert made.path.is_file()
    assert twin.is_file()


def test_a_share_is_read_and_a_copy_that_is_not_is_still_listed(tmp_path: Path) -> None:
    read_only, held = bk._read_only, bk._held  # pyright: ignore[reportPrivateUsage]
    assert read_only("//nas/a b/app.db") == "file:////nas/a%20b/app.db?mode=ro"
    assert read_only("C:/x#1/app.db") == "file:///C:/x%231/app.db?mode=ro"
    assert read_only("/x/app.db") == "file:///x/app.db?mode=ro"
    (tmp_path / "app-20261229T120000Z.db").write_bytes(b"not a database" * 99)
    [found] = bk.backups(tmp_path)
    assert "not read" in held(found)


# ------------------------------------------------------------------ the scripts' side


@pytest.fixture
def scripts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A data folder and a second one, as the scripts' process reads them; no password yet."""
    monkeypatch.setenv("CHARTLAB_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "second"))
    monkeypatch.setenv("BACKUP_PASSWORD", "")
    _db(tmp_path / "data" / "app.db")
    (tmp_path / "second").mkdir()
    get_settings.cache_clear()
    return tmp_path


def _set(monkeypatch: pytest.MonkeyPatch, password: str) -> None:
    monkeypatch.setenv("BACKUP_PASSWORD", password)
    get_settings.cache_clear()


def _typed(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    def answer(_: str) -> str:
        return text

    monkeypatch.setattr("getpass.getpass", answer)


def _cli(*args: str) -> int:
    try:
        return bk._cli(list(args))  # pyright: ignore[reportPrivateUsage]
    finally:
        get_settings.cache_clear()


def _saved(env: Path) -> str:
    from dotenv import dotenv_values  # noqa: PLC0415 - as pydantic-settings reads it

    return dotenv_values(env, encoding="utf-8")["BACKUP_PASSWORD"] or ""


def test_the_command_makes_a_password_and_keeps_the_rest_of_env(
    scripts: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = scripts / ".env"
    env.write_bytes("# שלום\r\nBACKUP_PASSWORD=\r\nLOG_LEVEL=INFO\r\n".encode())
    assert _cli("password", "--env", str(env)) == 0
    password = _saved(env)
    assert len(password.replace("-", "")) == 30
    assert password in capsys.readouterr().out
    assert env.read_bytes() == (
        f"# שלום\r\nBACKUP_PASSWORD={password}\r\nLOG_LEVEL=INFO\r\n".encode()
    )
    fresh = scripts / "fresh.env"
    assert _cli("password", "--env", str(fresh)) == 0
    assert _saved(fresh) != password


def test_the_command_checks_the_one_there_and_never_shows_it(
    scripts: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env = scripts / ".env"
    _set(monkeypatch, PASSWORD)
    assert _cli("password", "--env", str(env)) == 0
    assert "No encrypted copy yet" in capsys.readouterr().out
    assert _cli("now") == 0
    assert _cli("password", "--env", str(env)) == 0
    assert "opens the newest copy" in capsys.readouterr().out
    _set(monkeypatch, "another")
    assert _cli("password", "--env", str(env)) == 1
    said = capsys.readouterr().out
    assert "did not open" in said
    assert "another" not in said
    assert not env.exists()


@pytest.mark.parametrize("password", [PASSWORD, "a b#c'd\\e\"ü"])
def test_a_new_computer_takes_the_copies_own_password(
    scripts: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    password: str,
) -> None:
    env = scripts / ".env"
    bk.mirror(_taken(scripts), scripts / "second", Policy(password=password))
    _typed(monkeypatch, "another")
    assert _cli("password", "--env", str(env)) == 1
    assert not env.exists()
    _typed(monkeypatch, password)
    assert _cli("password", "--env", str(env)) == 0
    assert _saved(env) == password
    capsys.readouterr()


def test_restore_from_the_second_folder_asks_for_a_password_that_env_does_not_have(
    scripts: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    made, second = _taken(scripts), scripts / "second"
    bk.mirror(made, second, Policy(password=PASSWORD))
    name = f"{made.path.name}.enc"
    app = scripts / "data" / "app.db"
    app.unlink()
    _db(app, rows=9)
    here = ("restore", "--folder", str(second), "--from", name)
    assert _cli(*here, "--yes") == 1  # nobody to ask

    def yes(_: str) -> str:
        return "y"

    monkeypatch.setattr("builtins.input", yes)
    _typed(monkeypatch, "another")
    assert _cli(*here) == 1
    assert _rows(app) == 9
    _typed(monkeypatch, PASSWORD)
    assert _cli(*here) == 0
    assert _rows(app) == 3
    _set(monkeypatch, PASSWORD)
    assert _cli(*here, "--yes") == 0  # .env's own: not asked
    assert "(encrypted)" in capsys.readouterr().out


def test_no_password_is_made_while_the_second_folder_is_not_known_or_not_there(
    scripts: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its copies may have a password already: a second one would take the first one's place."""
    env = scripts / ".env"
    (scripts / "second").rmdir()
    assert _cli("password", "--env", str(env)) == 1
    assert "is not there" in capsys.readouterr().out
    monkeypatch.setenv("BACKUP_DIR", "")
    get_settings.cache_clear()
    assert _cli("password", "--env", str(env)) == 1
    assert "no second backup folder yet" in capsys.readouterr().out
    assert not env.exists()


def test_the_scripts_make_no_empty_database_on_a_new_computer(
    scripts: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The next start would back it up as an old file, over a real copy in the second folder."""
    made = _taken(scripts)
    bk.mirror(made, scripts / "second", Policy(password=PASSWORD))
    monkeypatch.setenv("CHARTLAB_DATA_DIR", str(scripts / "new"))
    _set(monkeypatch, PASSWORD)
    assert _cli("password", "--env", str(scripts / ".env")) == 0
    assert not (scripts / "new" / "app.db").exists()
    here = ("restore", "--folder", str(scripts / "second"), "--from", f"{made.path.name}.enc")
    assert _cli(*here, "--yes") == 0
    assert [p.name for p in (scripts / "new").iterdir()] == ["app.db"]


def test_a_password_that_env_would_read_back_as_another_is_not_saved(
    scripts: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    env, password = scripts / ".env", "pa${HOME}ss-and-more"
    env.write_bytes(b"LOG_LEVEL=INFO\r\n")
    bk.mirror(_taken(scripts), scripts / "second", Policy(password=password))
    _typed(monkeypatch, password)
    assert _cli("password", "--env", str(env)) == 1
    assert "cannot hold this password" in capsys.readouterr().out
    assert env.read_bytes() == b"LOG_LEVEL=INFO\r\n"
