"""``app.db``'s schema version and its ordered migrations (AB3, ADR 0176).

``PRAGMA user_version`` holds the version of the file; ``VERSION`` is the code's:
``1 + len(MIGRATIONS)``, where ``MIGRATIONS[k]`` takes a file from version ``k + 1`` to ``k + 2``.
Version 1 is the schema as it was before AB3 (the stores' ``CREATE TABLE IF NOT EXISTS``), plus
``schema_log``, the one table this module owns.

``ensure`` runs before anything else opens ``app.db`` (the backend's start, and the scripts'
``settings_live.started``), all in one ``BEGIN IMMEDIATE`` transaction, which is the lock: a
second process waits for it, then reads the version again and finds nothing to do.

- **A new file** (no table): stamped ``VERSION``.
- **A file from before AB3** (``user_version`` 0, with tables): stamped 1, with no backup (the
  user's decision: no data changes), then migrated as an older file if ``VERSION`` > 1.
- **The same version**: opened.
- **An older version**: backed up first (ADR 0091's backup, ``app-v<from>-to-v<to>-<stamp>.db``,
  read through another connection while this one holds the lock), then migrated, and
  ``user_version`` set, in the same transaction: a failure rolls all of it back and the file stays
  as it was.
- **A newer version**: refused (``SchemaError``), naming the commit that wrote it.

``schema_log`` keeps one row per stamp or migration (``created``, ``stamped``, ``migrated``: the
version and the commit that wrote it) and one ``opened`` row, the last commit that opened the
file, which is what rollback goes back to. A migration never deletes the user's data, and a
change to any table, column, index or trigger of ``app.db`` is a new version with its migration
and its fixture (``tests/fixtures/appdb``).
"""

from __future__ import annotations

import logging
import sqlite3
import subprocess
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

from app.config import REPO_ROOT
from app.storage.backup import Backup, BackupError, Policy, mirror, prune, take
from app.storage.conversations import SCHEMA as CHAT_SCHEMA
from app.storage.documents import SCHEMA as DOCUMENTS_SCHEMA
from app.storage.inbox import INDEX as INBOX_INDEX
from app.storage.inbox import SCHEMA as INBOX_SCHEMA
from app.storage.ledger import SCHEMA as LEDGER_SCHEMA
from app.storage.ledger import SCHEMA_V7 as LEDGER_SCHEMA_V7
from app.storage.ledger import SCHEMA_V8 as LEDGER_SCHEMA_V8
from app.storage.ledger import SCHEMA_V10 as LEDGER_SCHEMA_V10
from app.storage.ledger import SCHEMA_V12 as LEDGER_SCHEMA_V12
from app.storage.ledger import SCHEMA_V13 as LEDGER_SCHEMA_V13
from app.storage.ledger import SCHEMA_V14 as LEDGER_SCHEMA_V14
from app.storage.ledger import SCHEMA_V15 as LEDGER_SCHEMA_V15
from app.storage.ledger import SCHEMA_V17 as LEDGER_SCHEMA_V17
from app.storage.ledger import SCHEMA_V18 as LEDGER_SCHEMA_V18
from app.storage.ledger import SCHEMA_V19 as LEDGER_SCHEMA_V19
from app.storage.ledger import SCHEMA_V21 as LEDGER_SCHEMA_V21
from app.storage.marks import SCHEMA_V20 as MARKS_SCHEMA

logger = logging.getLogger(__name__)

#: A migration: the statements that take the file from one version to the next, on the open
#: transaction's connection (never ``executescript``, which commits).
Migration = Callable[[sqlite3.Connection], None]


def _v2_chat_conversations(conn: sqlite3.Connection) -> None:
    """XY8 (ADR 0180): the chat's conversations (``app.storage.conversations``)."""
    conn.execute(CHAT_SCHEMA)


def _v3_symbol_notes(conn: sqlite3.Connection) -> None:
    """SA1: a note per symbol (``app.api.symbol_notes``), a document table."""
    conn.execute(DOCUMENTS_SCHEMA.format(table="symbol_notes"))


def _v4_added_symbols(conn: sqlite3.Connection) -> None:
    """XY11b: the Tel Aviv securities added from Yahoo's search (``app.storage.added_symbols``),
    a document table."""
    conn.execute(DOCUMENTS_SCHEMA.format(table="added_symbols"))


def _v5_inbox(conn: sqlite3.Connection) -> None:
    """UT4 (ADR 0189): the notification centre's messages (``app.storage.inbox``)."""
    conn.execute(INBOX_SCHEMA)
    conn.execute(INBOX_INDEX)


def _v6_ledger(conn: sqlite3.Connection) -> None:
    """XY12 (ADR 0190): the real portfolio's ledger (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA:
        conn.execute(statement)


def _v7_ledger_baskets(conn: sqlite3.Connection) -> None:
    """XY13 (ADR 0191): a fund's basket and the user's own prices (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V7:
        conn.execute(statement)


def _v8_ledger_targets(conn: sqlite3.Connection) -> None:
    """XY14 and XY15 (ADR 0194): each account's fee and tax exemption, the target weights and a
    carried loss (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V8:
        conn.execute(statement)


def _v9_tracked_plans(conn: sqlite3.Connection) -> None:
    """TY10 (ADR 0211): the withdrawal plans tracked against the actual balances
    (``app.api.tracked``), a document table."""
    conn.execute(DOCUMENTS_SCHEMA.format(table="tracked_plans"))


def _v10_ledger_securities(conn: sqlite3.Connection) -> None:
    """RM0 (ADR 0216): the ledger's securities as the user classed them (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V10:
        conn.execute(statement)


def _v11_gates_and_hold(conn: sqlite3.Connection) -> None:
    """LK7 (ADR 0217): a watcher's rule and a saved screen may hold an "at least k" or a score
    group, a row's ``until`` and ``hold_bars``. No table changes and no document is rewritten: the
    version keeps code from before LK7, which drops an alert it cannot read, off the file."""


def _v12_ledger_advances(conn: sqlite3.Connection) -> None:
    """RM3 (ADR 0225): whether an account's broker withholds Israel's tax, and the half-years
    reported to the Tax Authority (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V12:
        conn.execute(statement)


def _v13_ledger_guard(conn: sqlite3.Connection) -> None:
    """RM4 (ADR 0228): the accounts a US broker holds, and what the portfolio's guard remembers
    (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V13:
        conn.execute(statement)


def _v14_ledger_stand_ins(conn: sqlite3.Connection) -> None:
    """RM5 (ADR 0232): what the user picked to stand for a holding before it had prices
    (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V14:
        conn.execute(statement)


def _v15_ledger_fund_fees(conn: sqlite3.Connection) -> None:
    """RM8 (ADR 0238): each fund's yearly fee as the user confirmed or typed it
    (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V15:
        conn.execute(statement)


def _v16_state_machines(conn: sqlite3.Connection) -> None:
    """LK14 (ADR 0240): a watcher's rule may be a state machine, and its symbols' states keep the
    machine's. No table changes and no document is rewritten: the version keeps
    code from before LK14, which drops an alert it cannot read, off the file."""


def _v17_ledger_theses(conn: sqlite3.Connection) -> None:
    """RM9 (ADR 0242): a symbol's thesis, the user's own rules and what the user said of a trade
    (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V17:
        conn.execute(statement)


def _v18_ledger_awards(conn: sqlite3.Connection) -> None:
    """RM10 (ADR 0244): the employer's shares and the goals (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V18:
        conn.execute(statement)


def _v19_ledger_edits(conn: sqlite3.Connection) -> None:
    """UI2 (ADR 0256): an edited row of an import as its file gave it (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V19:
        conn.execute(statement)


def _v20_marks(conn: sqlite3.Connection) -> None:
    """DC1 (ADR 0276): what the user marked as checked (``app.storage.marks``)."""
    conn.execute(MARKS_SCHEMA)


def _v21_ledger_worth(conn: sqlite3.Connection) -> None:
    """DH4 (ADR 0294): the assets and the loans outside the accounts, and the bank's balances of
    a mortgage (``app.storage.ledger``)."""
    for statement in LEDGER_SCHEMA_V21:
        conn.execute(statement)


MIGRATIONS: tuple[Migration, ...] = (
    _v2_chat_conversations,
    _v3_symbol_notes,
    _v4_added_symbols,
    _v5_inbox,
    _v6_ledger,
    _v7_ledger_baskets,
    _v8_ledger_targets,
    _v9_tracked_plans,
    _v10_ledger_securities,
    _v11_gates_and_hold,
    _v12_ledger_advances,
    _v13_ledger_guard,
    _v14_ledger_stand_ins,
    _v15_ledger_fund_fees,
    _v16_state_machines,
    _v17_ledger_theses,
    _v18_ledger_awards,
    _v19_ledger_edits,
    _v20_marks,
    _v21_ledger_worth,
)
VERSION = 1 + len(MIGRATIONS)
#: How long a start waits for another process's migration (or write) before it gives up.
LOCK_S = 600.0

_LOG = """
CREATE TABLE IF NOT EXISTS schema_log (
    at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    event      TEXT NOT NULL,
    version    INTEGER NOT NULL,
    commit_sha TEXT NOT NULL
)
"""


class SchemaError(Exception):
    """``app.db`` cannot be opened by this code; the message says why and what to do."""


@dataclass(frozen=True)
class Opened:
    """What ``ensure`` found and did."""

    version: int
    backup: Backup | None  # the backup taken before a migration


@cache
def code_commit() -> str:
    """The commit of the code on disk (``git rev-parse HEAD``), or ``unknown``."""
    try:
        out = subprocess.run(  # noqa: S603 - fixed arguments
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],  # noqa: S607 - git on PATH
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.strip() or "unknown"


def file_version(path: Path) -> int:
    """The version of an ``app.db`` (0: from before AB3, or no file), read only."""
    if not path.is_file():
        return 0
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        return int(conn.execute("PRAGMA user_version").fetchone()[0])


def writer(path: Path) -> str | None:
    """The last commit that opened ``path`` (else the one that last stamped or migrated it);
    None when the file has no ``schema_log``."""
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as conn:
        try:
            row = conn.execute(
                "SELECT commit_sha FROM schema_log ORDER BY event = 'opened' DESC, rowid DESC"
            ).fetchone()
        except sqlite3.OperationalError:
            return None
    return None if row is None else str(row[0])


def ensure(
    path: Path,
    *,
    migrations: Sequence[Migration] = MIGRATIONS,
    commit: str | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Opened:
    """Bring ``app.db`` to the code's version, or refuse it (module docstring)."""
    head = 1 + len(migrations)
    commit = commit or code_commit()
    path.parent.mkdir(parents=True, exist_ok=True)
    made: Backup | None = None
    with closing(sqlite3.connect(path, timeout=LOCK_S, isolation_level=None)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            found = int(conn.execute("PRAGMA user_version").fetchone()[0])
            if found > head:
                raise SchemaError(_newer(conn, found, head, commit))
            if found == 0:
                tables = conn.execute(
                    "SELECT count(*) FROM sqlite_master WHERE type = 'table'"
                ).fetchone()[0]
                found = 1 if tables else head
                conn.execute(_LOG)
                _log(conn, "stamped" if tables else "created", found, commit)
            if found < head:
                try:
                    made = take(path, path.parent / "backups", "app", now(), upgrade=(found, head))
                except BackupError as exc:
                    raise SchemaError(
                        f"The backup before upgrading app.db failed, so it was not upgraded "
                        f"and nothing changed: {exc}"
                    ) from exc
                try:
                    for migrate in migrations[found - 1 :]:
                        migrate(conn)
                except Exception as exc:
                    raise SchemaError(
                        f"Upgrading app.db from version {found} to {head} failed, and nothing "
                        f"changed (its backup is {made.path.name}): {exc}"
                    ) from exc
                _log(conn, "migrated", head, commit)
                logger.info("app.db upgraded from version %d to %d (%s)", found, head, made.path)
            conn.execute(f"PRAGMA user_version = {head}")
            if commit != "unknown":  # a start without git keeps the last known commit
                conn.execute("DELETE FROM schema_log WHERE event = 'opened'")
                _log(conn, "opened", head, commit)
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    return Opened(head, made)


def finish(opened: Opened, policy: Policy) -> None:
    """After an upgrade, with the user's backup settings: trim the backups and copy the new one
    to the second folder, as a daily backup is; a failure here only warns."""
    if opened.backup is None:
        return
    prune(opened.backup.path.parent, "app", policy)  # it skips a file it cannot delete
    if policy.mirror is not None:
        try:
            mirror(opened.backup, policy.mirror, policy)
        except BackupError:
            logger.warning("The second copy of %s failed", opened.backup.path.name, exc_info=True)


def _log(conn: sqlite3.Connection, event: str, version: int, commit: str) -> None:
    conn.execute(
        "INSERT INTO schema_log (event, version, commit_sha) VALUES (?, ?, ?)",
        (event, version, commit),
    )


def _newer(conn: sqlite3.Connection, found: int, head: int, commit: str) -> str:
    row = conn.execute(
        "SELECT commit_sha, at FROM schema_log WHERE event != 'opened' AND version = ? "
        "ORDER BY rowid DESC",
        (found,),
    ).fetchone()
    by = "an unknown commit" if row is None else f"commit {row[0][:12]} on {row[1]}"
    return (
        f"app.db is at schema version {found}, written by {by}; this code (commit "
        f"{commit[:12]}) reads up to version {head}, so it does not open the file. Run the newer "
        f"code (git switch main, then the update script), or put back the backup taken before "
        f"that upgrade (the rollback script)."
    )
