# ADR 0176 — app.db's schema version, migrations behind a backup, and rollback

- Status: Accepted (2026-12-17)
- Round: AB3 (`docs/AB_PLAN.md`); the user's answers are in "Answers (2026-12-17, before AB3)". Builds on ADR 0091
  (the backups and `restore`).

## Context
`app.db` holds what the user made: 46 tables, 9 indexes and 10 triggers on a fresh start, each created by its store
(`CREATE TABLE IF NOT EXISTS`), several append-only. It had no version (`user_version` 0) and no migration path, so a
change to its schema could only be made by hand, and an older code reading a newer file had no way to know. XY12
puts the real portfolio's records there. Four processes open it: the backend (two of them can start together: the
desktop icon's and the hidden one of the live accounts, both reaching `create_app` before either binds port 8000),
the collector and the backfill CLI (through `settings_live.started`), and the backup CLI (through `live_settings`,
which must keep working on any version to restore one).

## Decision
- **The version** is `PRAGMA user_version`; the code's is `app.storage.schema.VERSION = 1 + len(MIGRATIONS)`, where
  `MIGRATIONS[k]` takes a file from `k + 1` to `k + 2`. Version 1 is the schema as it was, plus `schema_log` (answer
  5), the one table the module owns: a row per stamp or migration (`created`, `stamped`, `migrated`, with the version
  and the commit) and one `opened` row, the last commit that opened the file. It travels with every backup.
- **`ensure(app.db)`** runs before anything opens the file: first in `create_app`, and in `started()` (the collector
  and the backfill CLI, answer 7); never in backup, restore or rollback. All of it in one `BEGIN IMMEDIATE`
  transaction on its own connection, which is the lock: a second process waits (up to 10 minutes), reads the version
  again and finds nothing to do. No lock file to go stale after a crash.
  - A new file: stamped `VERSION`. A file from before AB3 (version 0 with tables): stamped 1 with no backup (answer
    6: no data changes; the daily backup exists).
  - Older: backed up first (`app-v<from>-to-v<to>-<stamp>.db`, `backup.take` through another connection, which
    may read while the lock is held), then the migrations and `user_version`, in the same transaction: a failure
    rolls all of it back and the start stops with the backup's name.
  - Newer: refused in full (answer 2): `SchemaError` names the commit that wrote that version, and the code to
    run or the rollback. No read-only mode: every store writes as it opens.
- **The commit** of the running code is `git rev-parse HEAD`, read once a process; a start without git keeps the
  last known `opened` row rather than writing `unknown`.
- **The backups before an upgrade** (answer 3) sit in `data/backups` apart from the daily tiers: the newest 3 are
  kept (`UPGRADE_KEEP`), each copied to the second folder as a daily one is (`schema.finish`, with the user's
  policy). They never stand for the day's backup (`due`, the stale warning).
- **Rollback** (`scripts/rollback.ps1` / `.sh`, `python -m app.storage.backup rollback`, answer 4) puts the newest of
  them back, the current file moved aside as `restore` does, and checks the code out at the `opened` commit of that
  backup (a detached HEAD). Nothing changes unless both can be done: `app.db` at the version that upgrade made (so a
  second run cannot throw away what was written since), a 40-hex commit present in the checkout, git, and no local
  changes; otherwise the next start would upgrade the restored file again. `update.ps1` / `update.sh` skip the pull
  while HEAD is detached, and say how to go back (`git switch main`).
- **On screen** (answer 8): Settings › About shows the commit (12 characters) and `app.db`'s version; the
  diagnostics carry both as new fields (`commit`, `app_db_version`); the settings document's `schema_version` stays.
- **Old files in CI:** `backend/tests/fixtures/appdb/app-v1.db`, made by `scripts/make_appdb_fixture.py` (the app on
  a throw-away folder, offline, on the test universe: a watchlist, a layout and drawings through the API, one
  synthetic row in every other table; no personal data, no key). `test_appdb_fixture.py` opens every committed
  fixture with the current code (nothing lost, every document through its store's upgrade steps, the main reads at
  200) and fails when a fresh file's tables, columns (`table_xinfo`), indexes or triggers (their SQL) differ from the
  newest fixture's.
- **The rule for every later phase:** a new or changed table, column, index or trigger of `app.db` is a new version:
  its migration in `MIGRATIONS` (never deleting the user's data; an append-only table's triggers respected; a table
  that does not exist yet tolerated, since a file first made by the collector or the backfill CLI holds few), the
  fixture `app-v<N>.db` added beside the old ones, which stay, and a test of the migration on the previous fixture.
  `bars.db` stays a cache with no version (answer 1).

## Consequences
- An upgrade that fails leaves the file as it was and the app does not start; the message names the backup.
- A process still running old code (started before an update) is not stopped by the migration; the desktop icon
  stops the hidden backend before it updates, which covers the usual case.
- The CI's static job runs rollback under Windows PowerShell 5.1 on a throw-away folder, and the update script's
  pinned case.

## Since (AB5, 2026-12-18)
- Rollback moves the code first and puts the file back after: a checkout can fail after the checks above (an
  untracked file where the old commit has a tracked one, a file held open on Windows), and the file put back under
  the newer code would be upgraded again at start. A restore that fails, or a checkout that fails part way, moves the
  code back (forced: no local changes were allowed) and checks HEAD; when git cannot, rollback prints the command
  to finish instead of "Nothing changed". Three tests show it, and failed before (`docs/AB_PLAN.md`, AB5; the phase's review, ADR 0174's round for the CI).
