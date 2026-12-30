"""Backups of ``app.db`` and ``bars.db``, and their restore (M0, ADR 0091).

``app.db`` holds what the user made (layouts, watchlists, drawings, alerts, strategies, the
leaderboard, Planner scenarios, synthetic symbols, agents and their journals); ``bars.db`` holds
bars that can be downloaded again, and some that cannot (Yahoo's 1m/5m/1h windows the collector
kept, the order flow of past sessions).

- **A backup** is SQLite's online backup (``sqlite3.Connection.backup``, one step) into a part file
  in ``data/backups``, made self-contained (``journal_mode=DELETE``), checked
  (``PRAGMA integrity_check``) and only then renamed ``<kind>-YYYYMMDDTHHMMSSZ.db`` (UTC): a copy
  killed half-way stays a part file, never a backup, and is deleted at the next start.
- **When**: the backend's thread looks every hour; ``app.db`` is due when its newest backup is a
  day old (``APP_EVERY``), or, with a backup hour set, once a local day from that hour; ``bars.db``
  when a week old (``BARS_EVERY``; daily, monthly or never as set). Due is read from the files,
  so a backend started ten times a day backs up once.
- **Kept**: ``app.db``, the newest of each of the last 7 days, 4 weeks and 12 months that have one
  (``keep``); ``bars.db``, the newest 2. Pruned only after a new copy is checked.
- **Before an upgrade** (AB3, ``app.storage.schema``): ``app-v<from>-to-v<to>-<stamp>.db``, apart
  from the tiers: the newest ``UPGRADE_KEEP`` are kept, and copied to the second folder too.
  ``rollback`` puts the newest back and pins the code to the commit that last opened it.
- **Settings > Storage** (DEF5, ADR 0129) sets the hour, the tiers, ``bars.db``'s period and kept
  copies, and the second folder (``Policy``), read before each pass.
- **A second copy** of each ``app.db`` backup goes to ``BACKUP_DIR`` (``.env``; a synced folder,
  e.g. OneDrive), kept the same way. Its failure is reported apart and does not fail the backup.
  ``bars.db`` is not copied there (its size).
- **Encrypted there** (DH1, ADR 0291) when ``.env`` has ``BACKUP_PASSWORD``: ``<name>.db.enc``
  (``app.storage.sealed``), opened again and compared before it counts. Without a password the copy
  is plain, as before; but never beside encrypted ones: a password that is gone stops the second
  copy and says so. ``seal_plain`` encrypts the plain copies made before, each deleted only once its
  encrypted one was opened. The copies in ``data/backups`` stay plain, as ``app.db`` beside them is.
- **Restore** (``restore``, the scripts ``restore.ps1`` / ``restore.sh``, with the backend
  stopped): the backup is checked, the current file and its ``-wal`` / ``-shm`` are moved aside
  (``<kind>-replaced-<stamp>.db``, never deleted), and the backup is copied in; on a failure the
  current files are put back. ``--folder`` restores from another folder (the second one, on a new
  computer too); an encrypted copy is opened with ``.env``'s password, or the one typed.

Every connection is closed explicitly (``contextlib.closing``): an open handle makes a rename fail
on Windows.

CLI: ``python -m app.storage.backup now [--bars] | list | restore [--folder DIR] [--from NAME]
[--yes] | rollback [--yes] | password [--env FILE]``.
"""

from __future__ import annotations

import argparse
import contextlib
import getpass
import logging
import re
import secrets
import shutil
import sqlite3
import subprocess
import threading
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from urllib.parse import quote

from app.config import REPO_ROOT, Settings, get_settings
from app.storage import sealed

logger = logging.getLogger(__name__)

Kind = Literal["app", "bars"]
APP_EVERY = timedelta(days=1)
BARS_EVERY = timedelta(days=7)
BARS_KEEP = 2
#: The backups taken before an upgrade that are kept (the user's choice, AB3).
UPGRADE_KEEP = 3
#: The tiers of ``app.db``'s backups: the newest of each of the last N days, ISO weeks, months.
TIERS = (7, 4, 12)
#: No warning for a backup younger than this (the user's choice: two days).
STALE = timedelta(days=2)
#: A part file this old is a copy that was killed: deleted at start.
PART_AGE = timedelta(hours=1)
POLL_S = 3600.0
FIRST_S = 60.0  # the first look, after the start's own work

_NAME = re.compile(r"^(app|bars)-(?:v(\d+)-to-v(\d+)-)?(\d{8}T\d{6}Z)\.db(\.enc)?$")
#: Why nothing is copied beside encrypted copies (DH1).
NOT_COPIED = (
    "the copies there are encrypted and .env has no BACKUP_PASSWORD, so nothing is copied there: "
    "put their password back (scripts/backup-password)"
)
_STAMP = "%Y%m%dT%H%M%SZ"


class BackupError(Exception):
    """A backup or a restore that could not be made; the message says why."""


@dataclass(frozen=True)
class Backup:
    """One checked backup file."""

    kind: Kind
    path: Path
    at: datetime  # UTC, from the name
    size: int  # bytes
    upgrade: tuple[int, int] | None = None  # (from, to): taken before an upgrade (AB3)
    sealed: bool = False  # encrypted (DH1)


def backups(folder: Path, *, encrypted: bool = False) -> list[Backup]:
    """The backups in ``folder``, newest first (part files and other names are not backups);
    ``encrypted``: the encrypted ones too (the second folder's: one that was put in
    ``data/backups`` by hand is not one of its own)."""
    found: list[Backup] = []
    if folder.is_dir():
        for path in folder.iterdir():
            match = _NAME.match(path.name)
            if match and (encrypted or match[5] is None):
                try:
                    size = path.stat().st_size
                except FileNotFoundError:  # pruned meanwhile by another process
                    continue
                at = datetime.strptime(match[4], _STAMP).replace(tzinfo=UTC)
                kind: Kind = "app" if match[1] == "app" else "bars"
                upgrade = None if match[2] is None else (int(match[2]), int(match[3]))
                found.append(Backup(kind, path, at, size, upgrade, match[5] is not None))
    # Of one moment the encrypted copy first: it is the one the tiers keep.
    return sorted(found, key=lambda b: (b.at, b.sealed), reverse=True)


def check(path: Path) -> None:
    """Raise ``BackupError`` unless ``path`` is a sound SQLite database with tables."""
    try:
        with closing(sqlite3.connect(path)) as conn:
            result = conn.execute("PRAGMA integrity_check").fetchall()
            tables = conn.execute(
                "SELECT count(*) FROM sqlite_master WHERE type='table'"
            ).fetchone()
    except sqlite3.DatabaseError as exc:
        raise BackupError(f"{path.name} is not a sound database: {exc}") from exc
    if result != [("ok",)]:
        raise BackupError(f"{path.name} failed its integrity check: {result[0][0]}")
    if tables is None or tables[0] == 0:
        raise BackupError(f"{path.name} has no tables")


def take(
    source: Path,
    folder: Path,
    kind: Kind,
    now: datetime,
    *,
    upgrade: tuple[int, int] | None = None,
) -> Backup:
    """Back ``source`` up into ``folder`` (module docstring); the checked backup. ``upgrade``:
    the versions of an upgrade it is taken before, in its name."""
    if not source.is_file():
        raise BackupError(f"{source.name} does not exist yet")
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < 2 * source.stat().st_size:
        raise BackupError(f"not enough free space in {folder} for a copy of {source.name}")
    part = folder / f".{kind}-{uuid.uuid4().hex}.part"
    versions = "" if upgrade is None else f"v{upgrade[0]}-to-v{upgrade[1]}-"
    final = folder / f"{kind}-{versions}{now.astimezone(UTC).strftime(_STAMP)}.db"
    try:
        with (
            closing(sqlite3.connect(source, timeout=30.0)) as src,
            closing(sqlite3.connect(part)) as dst,
        ):
            src.backup(dst)
            dst.execute("PRAGMA journal_mode=DELETE")  # one file: no -wal beside the backup
        check(part)
        part.replace(final)
    except (sqlite3.Error, OSError) as exc:
        raise BackupError(f"backing up {source.name} failed: {exc}") from exc
    finally:
        part.unlink(missing_ok=True)
    at = now.astimezone(UTC).replace(microsecond=0)
    return Backup(kind, final, at, final.stat().st_size, upgrade)


#: ``bars.db``'s periods (None: never backed up by the thread).
BARS_PERIODS: dict[str, timedelta | None] = {
    "daily": timedelta(days=1),
    "weekly": BARS_EVERY,
    "monthly": timedelta(days=30),
    "never": None,
}


@dataclass(frozen=True)
class Policy:
    """When backups are made, how many are kept and where the second copy goes."""

    hour: int | None = None  # app.db once a local day from this hour; None: when a day old
    tiers: tuple[int, int, int] = TIERS
    bars_every: timedelta | None = BARS_EVERY
    bars_keep: int = BARS_KEEP
    mirror: Path | None = None
    #: What the second copy is encrypted with (``BACKUP_PASSWORD``); None: it is plain.
    password: str | None = field(default=None, repr=False)


def keep(found: list[Backup], kind: Kind, policy: Policy | None = None) -> set[Path]:
    """The backups of ``kind`` to keep (module docstring); ``found`` newest first."""
    policy = policy or Policy()
    mine = [b for b in found if b.kind == kind and b.upgrade is None]
    if kind == "bars":
        return {b.path for b in mine[: policy.bars_keep]}
    upgrades = [b.path for b in found if b.kind == kind and b.upgrade is not None]
    kept: set[Path] = {b.path for b in mine[:1]} | set(upgrades[:UPGRADE_KEEP])
    periods: list[Callable[[datetime], object]] = [
        lambda t: t.date(),
        lambda t: t.isocalendar()[:2],
        lambda t: (t.year, t.month),
    ]
    for count, period in zip(policy.tiers, periods, strict=True):
        seen: set[object] = set()
        for backup in mine:
            key = period(backup.at)
            if key not in seen and len(seen) < count:
                seen.add(key)
                kept.add(backup.path)
    return kept


def prune(
    folder: Path, kind: Kind, policy: Policy | None = None, *, encrypted: bool = False
) -> None:
    """Delete the backups of ``kind`` that ``keep`` drops (``encrypted`` as in ``backups``)."""
    found = backups(folder, encrypted=encrypted)
    kept = keep(found, kind, policy)
    for backup in found:
        if backup.kind == kind and backup.path not in kept:
            # Gone (another process pruned it) or held (OneDrive, an antivirus): the next prune.
            with contextlib.suppress(OSError):
                backup.path.unlink(missing_ok=True)


def clear_parts(folder: Path, now: datetime) -> None:
    """Delete the part files of copies that were killed (older than ``PART_AGE``)."""
    if folder.is_dir():
        for part in folder.glob(".*.part"):
            with contextlib.suppress(OSError):  # renamed or held meanwhile: the next start
                if now - datetime.fromtimestamp(part.stat().st_mtime, UTC) > PART_AGE:
                    part.unlink()


def mirror(backup: Backup, folder: Path, policy: Policy | None = None) -> None:
    """Copy a checked backup to the second folder, under the same name (``.enc`` after it when it is
    encrypted), and prune it there; ``BackupError`` when it could not be."""
    password = None if policy is None else policy.password
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if password is not None:
            _seal(backup, folder, password)
        elif any(b.sealed for b in backups(folder, encrypted=True)):
            raise BackupError(NOT_COPIED)
        else:
            part = folder / f".{backup.kind}-{uuid.uuid4().hex}.part"
            try:
                shutil.copyfile(backup.path, part)
                part.replace(folder / backup.path.name)
            finally:
                part.unlink(missing_ok=True)
    except (OSError, sealed.SealError) as exc:
        raise BackupError(str(exc)) from exc
    prune(folder, backup.kind, policy, encrypted=True)


def _seal(backup: Backup, folder: Path, password: str) -> None:
    """``backup`` encrypted into ``folder``, opened again and compared before it has its name."""
    part = folder / f".{backup.kind}-{uuid.uuid4().hex}.part"
    try:
        sealed.seal(backup.path, part, password)
        sealed.verify(part, backup.path, password)
        part.replace(folder / (backup.path.name + sealed.SUFFIX))
    finally:
        part.unlink(missing_ok=True)


def seal_plain(folder: Path, password: str) -> int:
    """Encrypt the plain copies in the second folder, deleting each only after its encrypted one
    opened to the same bytes; how many. A failure leaves that copy and the rest as they were."""
    plain = backups(folder)
    for backup in plain:
        try:
            _seal(backup, folder, password)
            backup.path.unlink()
        except (OSError, sealed.SealError) as exc:
            raise BackupError(f"{backup.path.name} was not encrypted: {exc}") from exc
    return len(plain)


def summary(path: Path) -> str:
    """What a backup of ``app.db`` holds, in words ("4 strategies, 2 accounts, 3 watchlists")."""
    counts = {
        "strategies": "SELECT count(*) FROM strategies",
        "accounts": "SELECT count(*) FROM agents"
        " WHERE json_extract(document, '$.definition.account') IS NOT NULL",
        "watchlists": "SELECT count(*) FROM watchlists",
        "layouts": "SELECT count(*) FROM layouts",
    }
    parts: list[str] = []
    with closing(sqlite3.connect(_read_only(path.resolve().as_posix()), uri=True)) as conn:
        for name, sql in counts.items():
            try:
                row = conn.execute(sql).fetchone()
            except sqlite3.OperationalError:  # a table this backup's version did not have
                continue
            parts.append(f"{row[0]} {name}")
    return ", ".join(parts)


def _read_only(path: str) -> str:
    """SQLite's address of a file it may not write. A share (``//nas/backups/...``) keeps an empty
    authority, which ``Path.as_uri`` does not give and SQLite asks for."""
    return f"file://{'' if path.startswith('/') else '/'}{quote(path, safe='/:')}?mode=ro"


def _held(backup: Backup) -> str:
    """What the list says of a backup; one that cannot be read is still listed."""
    if backup.sealed:
        return "  (encrypted)"
    if backup.kind != "app":
        return ""
    try:
        return f"  ({summary(backup.path)})"
    except sqlite3.Error as exc:
        return f"  (not read: {exc})"


def _move_aside(target: Path, stamp: str, moved: list[tuple[Path, Path]]) -> None:
    """Move ``target`` and its ``-wal`` / ``-shm`` aside, adding each (from, to) to ``moved`` as
    it goes (so a failure half-way can put them back)."""
    aside = target.with_name(f"{target.stem}-replaced-{stamp}.db")
    for suffix in ("", "-wal", "-shm"):
        src = target.with_name(target.name + suffix)
        if src.exists():
            dst = aside.with_name(aside.name + suffix)
            src.replace(dst)
            moved.append((src, dst))


def restore(
    backup: Path, data_dir: Path, now: datetime, password: str | None = None
) -> Path | None:
    """Put ``backup`` in place of its database (module docstring), with the backend stopped;
    where the current file was moved (None: there was none). ``password`` opens an encrypted one."""
    match = _NAME.match(backup.name)
    if match is None:
        raise BackupError(f"{backup.name} is not a backup's name (app-... or bars-...)")
    target = data_dir / f"{match[1]}.db"
    moved: list[tuple[Path, Path]] = []
    part = data_dir / f".restore-{uuid.uuid4().hex}.part"
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        if match[5] is None:
            check(backup)
            shutil.copyfile(backup, part)
        else:
            if password is None:
                raise BackupError(f"{backup.name} is encrypted: it needs its password")
            with part.open("wb") as out:
                out.writelines(sealed.opened(backup, password))
            check(part)
        _move_aside(target, now.astimezone(UTC).strftime(_STAMP), moved)
        part.replace(target)
    except (OSError, sealed.SealError) as exc:
        for src, dst in reversed(moved):
            dst.replace(src)
        raise BackupError(f"restoring {backup.name} failed, nothing changed: {exc}") from exc
    finally:
        part.unlink(missing_ok=True)
    return next((dst for src, dst in moved if src == target), None)


@dataclass(frozen=True)
class Status:
    """What the Settings' Data tab shows."""

    folder: Path
    mirror: Path | None
    found: list[Backup]
    warning: str | None  # the last failure, a stale backup, or the second copy's failure
    encrypts: bool = False  # the second copy is encrypted (a password is set)
    plain: int = 0  # the second folder's copies that are not encrypted
    sealed: int = 0  # and those that are
    stale: bool = False  # the warning is that the newest backup is old, not that one failed
    copied: bool = False  # the second folder has the newest copy of app.db


class BackupService:
    """The backend's backups (module docstring); thread-safe."""

    def __init__(
        self,
        data_dir: Path,
        mirror_dir: Path | None,
        *,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
        thread: bool = True,
        policy: Callable[[], Policy] | None = None,
        failed: Callable[[str], None] = lambda _: None,
    ) -> None:
        self.data_dir, self.folder = data_dir, data_dir / "backups"
        self._failed = failed  # a failure's words, for the notification centre (UT4)
        self._clock = clock
        # Settings > Storage (DEF5), read before each pass; the mirror folder falls back to
        # ``mirror_dir`` (BACKUP_DIR).
        self._policy = policy or (lambda: Policy(mirror=mirror_dir))
        # One lock a kind: Back up now never waits behind a long bars.db copy.
        self._locks = {"app": threading.Lock(), "bars": threading.Lock()}
        self._looked = threading.Event()  # the thread's first pass is done
        self._errors: dict[Kind, str | None] = {"app": None, "bars": None}
        self._mirror_error: tuple[Path, str] | None = None  # the folder it was of, and why
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        if thread:
            self._thread = threading.Thread(target=self._loop, name="backups", daemon=True)
            self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        """Stop the thread; a copy in progress is left to die (its part file is cleared later)."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)

    @property
    def mirror_dir(self) -> Path | None:
        return self._policy().mirror

    def due(self, now: datetime) -> list[Kind]:
        """The kinds whose newest backup is older than their period (or that have none); with a
        backup hour, ``app.db`` once a local day from that hour."""
        policy = self._policy()
        found = backups(self.folder)
        out: list[Kind] = []
        for kind in ("app", "bars"):
            newest = next((b.at for b in found if b.kind == kind and b.upgrade is None), None)
            if not (self.data_dir / f"{kind}.db").is_file():
                continue
            if kind == "app" and policy.hour is not None:
                local = now.astimezone()
                if local.hour >= policy.hour and (
                    newest is None or newest.astimezone().date() < local.date()
                ):
                    out.append(kind)
                continue
            every = APP_EVERY if kind == "app" else policy.bars_every
            if every is not None and (newest is None or now - newest >= every):
                out.append(kind)
        return out

    def run(self, kind: Kind) -> Backup:
        """Back ``kind`` up now, prune, and copy an ``app.db`` backup to the second folder."""
        with self._locks[kind]:
            policy = self._policy()
            now = self._clock()
            try:
                made = take(self.data_dir / f"{kind}.db", self.folder, kind, now)
            except BackupError as exc:
                self._errors[kind] = str(exc)
                self._failed(f"The backup of {kind}.db failed: {exc}")
                raise
            self._errors[kind] = None
            prune(self.folder, kind, policy)
            if kind == "app" and policy.mirror is not None:
                error = self._copy(made, policy.mirror, policy)
                if error is not None:
                    self._failed(f"The second copy, to {policy.mirror}, failed: {error}")
            return made

    def _copy(self, made: Backup, folder: Path, policy: Policy) -> str | None:
        """``made`` in the second folder, or why not (kept for ``status``)."""
        try:
            mirror(made, folder, policy)
        except BackupError as exc:
            self._mirror_error = (folder, str(exc))
            return str(exc)
        self._mirror_error = None
        return None

    def catch_up(self) -> None:
        """Copy the newest ``app.db`` backup to the second folder when it is not there: a copy that
        failed, forgotten by a restart or tried again in an hour, or a folder just chosen. A failure
        is in the status, and writes no message: the backup's own did."""
        policy = self._policy()
        if policy.mirror is None:
            return
        with self._locks["app"]:
            newest = _newest(backups(self.folder))
            if newest is None:
                return
            with contextlib.suppress(OSError):  # it cannot be read: the copy below says why
                there = _newest(backups(policy.mirror, encrypted=True))
                if there is not None and there.at >= newest.at:
                    self._mirror_error = None
                    return
            self._copy(newest, policy.mirror, policy)

    def seal_plain(self) -> int:
        """Encrypt the second folder's plain copies (the module's ``seal_plain``); how many."""
        policy = self._policy()
        if policy.mirror is None:
            raise BackupError("There is no second backup folder")
        if policy.password is None:
            raise BackupError("There is no password yet: run scripts/backup-password first")
        with self._locks["app"]:  # not while a copy is written there
            return seal_plain(policy.mirror, policy.password)

    def status(self) -> Status:
        policy = self._policy()
        second: list[Backup] = []
        if policy.mirror is not None:
            with contextlib.suppress(OSError):  # a drive unplugged: the next copy says so
                second = backups(policy.mirror, encrypted=True)
        found = backups(self.folder)
        newest, copied = _newest(found), _newest(second)
        # A copy of bars.db that is asked for no more has nothing to put right.
        error = self._errors["app"] or (self._errors["bars"] if policy.bars_every else None)
        age = None if newest is None else self._clock() - newest.at
        warning, stale = None, False  # none before the first backup: a new install, or the tests
        if error:
            warning = f"The last backup failed: {error}"
        elif age is not None and age >= STALE and (self._thread is None or self._looked.is_set()):
            # Not before the thread's first look (a minute after the start), which backs up.
            warning, stale = f"The last backup of app.db is {age.days} days old", True
        elif self._mirror_error is not None and self._mirror_error[0] == policy.mirror:
            warning = f"The second copy, to {policy.mirror}, failed: {self._mirror_error[1]}"
        elif policy.password is None and any(b.sealed for b in second):
            warning = f"The second copy, to {policy.mirror}, has stopped: {NOT_COPIED}"
        return Status(
            self.folder,
            policy.mirror,
            found,
            warning,
            encrypts=policy.password is not None,
            plain=sum(not b.sealed for b in second),
            sealed=sum(b.sealed for b in second),
            stale=stale,
            copied=newest is not None and copied is not None and copied.at >= newest.at,
        )

    def last_and_next(self) -> tuple[datetime | None, datetime]:
        """When ``app.db`` was last backed up (None: never), and when it is due next."""
        now, hour = self._clock(), self._policy().hour
        found = (b.at for b in backups(self.folder) if b.kind == "app" and b.upgrade is None)
        last = next(found, None)
        if hour is None:
            return last, now if last is None else max(now, last + APP_EVERY)
        local = now.astimezone()
        due = local.replace(hour=hour, minute=0, second=0, microsecond=0)
        if last is not None and last.astimezone().date() == local.date() and local >= due:
            due += APP_EVERY
        return last, max(local, due)

    def _loop(self) -> None:
        for folder in (self.folder, self._policy().mirror):
            if folder is not None:
                clear_parts(folder, self._clock())
        wait = FIRST_S
        while not self._stop.wait(wait):
            wait = POLL_S
            try:
                for kind in self.due(self._clock()):
                    try:
                        self.run(kind)
                    except BackupError:  # in the status, too
                        logger.exception("The backup of %s.db failed", kind)
                self.catch_up()
            except Exception:  # the thread lives on: it tries again in an hour
                logger.exception("The backups' pass failed")
            self._looked.set()


def _newest(found: list[Backup]) -> Backup | None:
    """The newest daily copy of ``app.db`` in ``found``."""
    return next((b for b in found if b.kind == "app" and b.upgrade is None), None)


# ---------------------------------------------------------------------- the scripts' side


def _local(at: datetime) -> str:
    return at.astimezone().strftime("%Y-%m-%d %H:%M")


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.storage.backup")
    sub = parser.add_subparsers(dest="command", required=True)
    now_cmd = sub.add_parser("now", help="back app.db up now")
    now_cmd.add_argument("--bars", action="store_true", help="bars.db too")
    sub.add_parser("list", help="list the backups")
    restore_cmd = sub.add_parser("restore", help="put a backup back (the backend stopped)")
    restore_cmd.add_argument("--folder", type=Path, help="another folder, e.g. the second one")
    restore_cmd.add_argument("--from", dest="name", help="a backup's file name (else a list)")
    restore_cmd.add_argument("--yes", action="store_true", help="do not ask to confirm")
    rollback_cmd = sub.add_parser("rollback", help="put back app.db as before the last upgrade")
    rollback_cmd.add_argument("--yes", action="store_true", help="do not ask to confirm")
    password_cmd = sub.add_parser("password", help="make the second copy's password, or check it")
    password_cmd.add_argument("--env", type=Path, default=REPO_ROOT / ".env", help="the .env file")
    args = parser.parse_args(argv)

    from app.settings_live import live_settings  # noqa: PLC0415 - it imports this module

    settings = get_settings()
    policy = Policy(mirror=settings.backup_dir, password=_secret(settings))
    # A new computer has no app.db yet, and reading its settings would make an empty one: the next
    # start would take it for an old file, back it up and push a real copy out of the second folder.
    if (settings.chartlab_data_dir / "app.db").is_file():
        try:
            # Closed whatever happens: a restore renames app.db, which Windows refuses while open.
            with closing(live_settings(settings)) as live:
                policy = live.backup_policy()
        except sqlite3.DatabaseError as exc:  # what a restore is for: .env's folder and password
            print(f"app.db cannot be read ({exc}): its settings are not used.")
    service = BackupService(
        settings.chartlab_data_dir, settings.backup_dir, thread=False, policy=lambda: policy
    )
    other: Path | None = getattr(args, "folder", None)
    folder = other or service.folder
    found = backups(folder, encrypted=other is not None)
    try:
        if args.command == "password":
            return _password(args.env, _secret(settings), policy.mirror)
        if args.command == "now":
            for kind in ("app", "bars") if args.bars else ("app",):
                made = service.run(kind)
                print(f"Backed up {kind}.db to {made.path}")
            warning = service.status().warning
            if warning:
                print(f"Warning: {warning}")
            return 0
        if args.command == "rollback":
            return rollback(found, args.yes, service.data_dir, REPO_ROOT)
        if not found:
            print(f"No backups in {folder}.")
            return 0 if args.command == "list" else 1
        for index, backup in enumerate(found, 1):
            held = _held(backup)
            if backup.upgrade is not None:
                held += f"  before the upgrade v{backup.upgrade[0]} to v{backup.upgrade[1]}"
            size = backup.size / 1e6
            print(f"{index:>3}. {_local(backup.at)}  {backup.kind}.db  {size:,.1f} MB{held}")
        restoring = args.command == "restore"
        return _restore(found, args.name, args.yes, service, policy.password) if restoring else 0
    except BackupError as exc:
        print(f"Error: {exc}")
        return 1


def _secret(settings: Settings) -> str | None:
    password = settings.backup_password
    return None if password is None else password.get_secret_value()


def _opens(backup: Backup, password: str) -> bool:
    try:
        for _ in sealed.opened(backup.path, password):
            pass
    except sealed.SealError as exc:
        print(f"{exc}.")
        return False
    return True


def _asked(backup: Backup, set_: str | None, yes: bool) -> str | None:
    """The password that opens ``backup``: ``.env``'s, else the one typed (None: it did not)."""
    if set_ is not None and _opens(backup, set_):
        return set_
    if yes:
        print("This copy is encrypted, and .env's BACKUP_PASSWORD does not open it.")
        return None
    typed = getpass.getpass("The password of this copy (it is not shown; empty to stop): ").strip()
    return typed if typed and _opens(backup, typed) else None


def _checked(password: str, there: list[Backup]) -> int:
    """Whether ``.env``'s password opens the newest encrypted copy."""
    print("BACKUP_PASSWORD is set in .env.")
    if there and not _opens(there[0], password):
        return 1
    print(
        f"It opens the newest copy, {there[0].path.name}."
        if there
        else "No encrypted copy yet: the next backup makes one."
    )
    return 0


def _password(env: Path, set_: str | None, second: Path | None) -> int:
    """Make ``BACKUP_PASSWORD``, write it to ``.env`` and show it once; or check the one there. On a
    computer whose second folder holds encrypted copies already, theirs is asked for first: so the
    folder must be known and there, or a second password would be made beside the copies' own."""
    if second is None or not second.is_dir():
        print(
            "There is no second backup folder yet, and its copies may have a password already. Set "
            "it in Settings > Storage, or BACKUP_DIR in .env, then run this again."
            if second is None
            else f"The second backup folder is not there: {second}. Connect it or make it first."
        )
        return 1
    there = [b for b in backups(second, encrypted=True) if b.sealed]
    if set_ is not None:
        return _checked(set_, there)
    password = "-".join("".join(secrets.choice(_LETTERS) for _ in range(5)) for _ in range(6))
    if there:
        print(f"{second} holds encrypted copies already.")
        typed = getpass.getpass("Type their password (empty: make a new one): ").strip()
        if typed and not _opens(there[0], typed):
            print("Nothing changed.")
            return 1
        password = typed or password
    if not _write_password(env, password):
        print(f"{env} cannot hold this password as it is. Nothing changed.")
        return 1
    print(f"Saved in {env}. The second copies' password is:")
    print(f"\n    {password}\n")
    print("Keep it in a password manager now: without it nobody can open the copies, you included.")
    print("Restart ChartLab, then Settings > Storage > Encrypt the old copies.")
    return 0


#: No letter or digit that reads as another (0 and o, 1 and l and i): 31 of them, 30 in a password.
_LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"


def _write_password(env: Path, password: str) -> bool:
    """``BACKUP_PASSWORD`` in ``.env``, its other bytes as they are (its line ends too). False, and
    ``.env`` as it was, when it would be read back as something else (a ``${NAME}`` in it)."""
    from dotenv import dotenv_values  # noqa: PLC0415 - what pydantic-settings reads it with

    value = password
    if not re.fullmatch(r"[\w.-]+", password, re.ASCII):  # typed: a space, a quote, a "#"
        value = "'" + password.replace("\\", "\\\\").replace("'", "\\'") + "'"
    line = f"BACKUP_PASSWORD={value}".encode()
    text = env.read_bytes() if env.is_file() else b""
    changed, n = re.subn(
        rb"(?m)^[ \t]*BACKUP_PASSWORD[ \t]*=[^\r\n]*", lambda _: line, text, count=1
    )
    if n == 0:
        end = b"\r\n" if b"\r\n" in text else b"\n"
        changed = text + (b"" if not text or text.endswith(b"\n") else end) + line + end
    env.write_bytes(changed)
    if dotenv_values(env, encoding="utf-8").get("BACKUP_PASSWORD") == password:
        return True
    if text:
        env.write_bytes(text)
    else:
        env.unlink()
    return False


def _restore(
    found: list[Backup], name: str | None, yes: bool, service: BackupService, set_: str | None
) -> int:
    chosen = _choose(found, name)
    if chosen is None:
        return 1
    password = _asked(chosen, set_, yes) if chosen.sealed else None
    if chosen.sealed and password is None:
        print("Nothing changed.")
        return 1
    question = f"Replace {chosen.kind}.db with the backup of {_local(chosen.at)}? [y/N] "
    if ("y" if yes else input(question)).strip().lower() not in ("y", "yes"):
        print("Nothing changed.")
        return 1
    aside = restore(chosen.path, service.data_dir, datetime.now(UTC), password)
    print(f"Restored {chosen.kind}.db from {chosen.path.name}.")
    if aside is not None:
        print(f"The file it replaced is kept as {aside}.")
    return 0


def rollback(found: list[Backup], yes: bool, data_dir: Path, repo: Path) -> int:
    """Put back the newest backup taken before an upgrade and pin the code to the commit that last
    opened it. Nothing changes (1) unless both can be done: ``app.db`` at the version that upgrade
    made (not rolled back already), a recorded commit in this checkout, git and no local changes
    (else the next start would upgrade the file again)."""
    from app.storage.schema import file_version, writer  # noqa: PLC0415 - it imports this module

    chosen = next((b for b in found if b.kind == "app" and b.upgrade is not None), None)
    if chosen is None or chosen.upgrade is None:
        print("No backup was taken before an upgrade: nothing to roll back.")
        return 1
    old, new = chosen.upgrade
    current = file_version(data_dir / "app.db")
    if current != new:
        print(
            f"app.db is at version {current}, not {new} (the version that upgrade made): it was "
            f"rolled back already, or changed since. Nothing changed."
        )
        return 1
    commit = writer(chosen.path)
    problem = _unpinnable(repo, commit)
    if problem is not None or commit is None:  # None: a problem too (for the type checker)
        print(f"{problem} Nothing changed.")
        return 1
    question = (
        f"Put back app.db as it was before the upgrade from version {old} to {new} "
        f"({_local(chosen.at)}) and move the code to {commit[:12]}? [y/N] "
    )
    if ("y" if yes else input(question)).strip().lower() not in ("y", "yes"):
        print("Nothing changed.")
        return 1
    return _pin_and_restore(chosen.path, old, commit, data_dir, repo)


def _pin_and_restore(backup: Path, old: int, commit: str, data_dir: Path, repo: Path) -> int:
    """Move the code to ``commit`` then put ``backup`` back; nothing changes (1) if either fails."""
    # The code first: a checkout can still fail (an untracked file in its way, a file held open
    # on Windows), and the file put back under the newer code would be upgraded again at start.
    sha = _git(repo, "rev-parse", "HEAD").stdout.strip()
    head = _git(repo, "symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip() or sha
    moved = _git(repo, "checkout", "--quiet", "--detach", commit)
    if moved.returncode != 0:
        print(f"git could not check out {commit[:12]}: {moved.stderr.strip()}")
        return _move_back(repo, head, sha)
    try:
        aside = restore(backup, data_dir, datetime.now(UTC))
    except BackupError as exc:
        print(f"{exc}.")
        return _move_back(repo, head, sha)
    print(f"Restored app.db (version {old}) from {backup.name}.")
    if aside is not None:
        print(f"The file it replaced is kept as {aside}.")
    print(f"The code is pinned at {commit[:12]}, the version that last opened this file.")
    print("The desktop icon does not update while it is pinned. To go back to the newest version:")
    print(f'  git -C "{repo}" switch main')
    return 0


def _move_back(repo: Path, head: str, sha: str) -> int:
    """Put the code back on ``head`` (a branch, or ``sha``) after a step that failed: a checkout
    that failed can leave part of the tree written (the checks before allowed no local changes,
    so forcing loses nothing); 1 either way, and the command to finish if git cannot."""
    back = _git(repo, "checkout", "--quiet", "--force", head)
    if back.returncode == 0 and _git(repo, "rev-parse", "HEAD").stdout.strip() == sha:
        print(f"The code is on {head} as before. Nothing changed.")
    else:
        print(f'git could not move the code back: run git -C "{repo}" checkout --force {head}')
    return 1


_SHA = re.compile(r"^[0-9a-f]{40}$")


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed arguments; a commit only as a checked sha
        ["git", "-C", str(repo), *args],  # noqa: S607 - git on PATH
        capture_output=True,
        text=True,
        check=False,
    )


def _unpinnable(repo: Path, commit: str | None) -> str | None:
    """Why the code cannot be moved to ``commit`` (None: it can)."""
    if commit is None or not _SHA.match(commit):
        return "The commit that last opened that file is not recorded."
    try:
        dirty = _git(repo, "status", "--porcelain", "--untracked-files=no")
        if dirty.returncode != 0 or dirty.stdout.strip():
            return "The code has local changes: commit or undo them, then run this again."
        if _git(repo, "cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            return f"Commit {commit[:12]} is not in this checkout: git fetch, then run this again."
    except OSError as exc:
        return f"git could not run ({exc})."
    return None


def _choose(found: list[Backup], name: str | None) -> Backup | None:
    if name is not None:
        chosen = next((b for b in found if b.path.name == name), None)
        if chosen is None:
            print(f"No backup named {name}.")
        return chosen
    answer = input("Which backup to restore (its number, empty to stop)? ").strip()
    if not answer.isdigit() or not 1 <= int(answer) <= len(found):
        print("Nothing changed.")
        return None
    return found[int(answer) - 1]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(_cli())
