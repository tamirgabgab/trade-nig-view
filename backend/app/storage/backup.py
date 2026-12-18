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
- **Restore** (``restore``, the scripts ``restore.ps1`` / ``restore.sh``, with the backend
  stopped): the backup is checked, the current file and its ``-wal`` / ``-shm`` are moved aside
  (``<kind>-replaced-<stamp>.db``, never deleted), and the backup is copied in; on a failure the
  current files are put back.

Every connection is closed explicitly (``contextlib.closing``): an open handle makes a rename fail
on Windows.

CLI: ``python -m app.storage.backup now [--bars] | list | restore [--from NAME] [--yes] |
rollback [--yes]``.
"""

from __future__ import annotations

import argparse
import contextlib
import logging
import re
import shutil
import sqlite3
import subprocess
import threading
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from app.config import REPO_ROOT, get_settings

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

_NAME = re.compile(r"^(app|bars)-(?:v(\d+)-to-v(\d+)-)?(\d{8}T\d{6}Z)\.db$")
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


def backups(folder: Path) -> list[Backup]:
    """The backups in ``folder``, newest first (part files and other names are not backups)."""
    found: list[Backup] = []
    if folder.is_dir():
        for path in folder.iterdir():
            match = _NAME.match(path.name)
            if match:
                try:
                    size = path.stat().st_size
                except FileNotFoundError:  # pruned meanwhile by another process
                    continue
                at = datetime.strptime(match[4], _STAMP).replace(tzinfo=UTC)
                kind: Kind = "app" if match[1] == "app" else "bars"
                upgrade = None if match[2] is None else (int(match[2]), int(match[3]))
                found.append(Backup(kind, path, at, size, upgrade))
    return sorted(found, key=lambda b: b.at, reverse=True)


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


def prune(folder: Path, kind: Kind, policy: Policy | None = None) -> None:
    """Delete the backups of ``kind`` that ``keep`` drops."""
    found = backups(folder)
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
    """Copy a checked backup to the second folder, under the same name, and prune it there."""
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / f".{backup.kind}-{uuid.uuid4().hex}.part"
    try:
        shutil.copyfile(backup.path, part)
        part.replace(folder / backup.path.name)
    finally:
        part.unlink(missing_ok=True)
    prune(folder, backup.kind, policy)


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
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        for name, sql in counts.items():
            try:
                row = conn.execute(sql).fetchone()
            except sqlite3.OperationalError:  # a table this backup's version did not have
                continue
            parts.append(f"{row[0]} {name}")
    return ", ".join(parts)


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


def restore(backup: Path, data_dir: Path, now: datetime) -> Path | None:
    """Put ``backup`` in place of its database (module docstring), with the backend stopped;
    where the current file was moved (None: there was none)."""
    match = _NAME.match(backup.name)
    if match is None:
        raise BackupError(f"{backup.name} is not a backup's name (app-... or bars-...)")
    check(backup)
    target = data_dir / f"{match[1]}.db"
    moved: list[tuple[Path, Path]] = []
    part = data_dir / f".restore-{uuid.uuid4().hex}.part"
    try:
        _move_aside(target, now.astimezone(UTC).strftime(_STAMP), moved)
        shutil.copyfile(backup, part)
        part.replace(target)
    except OSError as exc:
        part.unlink(missing_ok=True)
        for src, dst in reversed(moved):
            dst.replace(src)
        raise BackupError(f"restoring {backup.name} failed, nothing changed: {exc}") from exc
    return next((dst for src, dst in moved if src == target), None)


@dataclass(frozen=True)
class Status:
    """What the Settings' Data tab shows."""

    folder: Path
    mirror: Path | None
    found: list[Backup]
    warning: str | None  # the last failure, a stale backup, or the second copy's failure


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
        self._errors: dict[str, str | None] = {"app": None, "bars": None, "mirror": None}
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
                try:
                    mirror(made, policy.mirror, policy)
                    self._errors["mirror"] = None
                except OSError as exc:
                    self._errors["mirror"] = str(exc)
                    self._failed(f"The second copy, to {policy.mirror}, failed: {exc}")
            return made

    def status(self) -> Status:
        found = backups(self.folder)
        error = self._errors["app"] or self._errors["bars"]
        newest = next((b.at for b in found if b.kind == "app" and b.upgrade is None), None)
        age = None if newest is None else self._clock() - newest
        warning = None  # none before the first backup: a new install, or the tests
        if error:
            warning = f"The last backup failed: {error}"
        elif age is not None and age >= STALE and (self._thread is None or self._looked.is_set()):
            # Not before the thread's first look (a minute after the start), which backs up.
            warning = f"The last backup of app.db is {age.days} days old"
        elif self._errors["mirror"]:
            warning = f"The second copy, to {self.mirror_dir}, failed: {self._errors['mirror']}"
        return Status(self.folder, self.mirror_dir, found, warning)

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
            except Exception:  # the thread lives on: it tries again in an hour
                logger.exception("The backups' pass failed")
            self._looked.set()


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
    restore_cmd.add_argument("--from", dest="name", help="a backup's file name (else a list)")
    restore_cmd.add_argument("--yes", action="store_true", help="do not ask to confirm")
    rollback_cmd = sub.add_parser("rollback", help="put back app.db as before the last upgrade")
    rollback_cmd.add_argument("--yes", action="store_true", help="do not ask to confirm")
    args = parser.parse_args(argv)

    from app.settings_live import live_settings  # noqa: PLC0415 - it imports this module

    settings = get_settings()
    live = live_settings(settings)
    policy = live.backup_policy()
    live.close()  # a restore renames app.db, which Windows refuses while it is open
    service = BackupService(
        settings.chartlab_data_dir, settings.backup_dir, thread=False, policy=lambda: policy
    )
    found = backups(service.folder)
    try:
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
            print(f"No backups in {service.folder} yet.")
            return 0 if args.command == "list" else 1
        for index, backup in enumerate(found, 1):
            held = f"  ({summary(backup.path)})" if backup.kind == "app" else ""
            if backup.upgrade is not None:
                held += f"  before the upgrade v{backup.upgrade[0]} to v{backup.upgrade[1]}"
            size = backup.size / 1e6
            print(f"{index:>3}. {_local(backup.at)}  {backup.kind}.db  {size:,.1f} MB{held}")
        return 0 if args.command == "list" else _restore(found, args.name, args.yes, service)
    except BackupError as exc:
        print(f"Error: {exc}")
        return 1


def _restore(found: list[Backup], name: str | None, yes: bool, service: BackupService) -> int:
    chosen = _choose(found, name)
    if chosen is None:
        return 1
    question = f"Replace {chosen.kind}.db with the backup of {_local(chosen.at)}? [y/N] "
    if ("y" if yes else input(question)).strip().lower() not in ("y", "yes"):
        print("Nothing changed.")
        return 1
    aside = restore(chosen.path, service.data_dir, datetime.now(UTC))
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
