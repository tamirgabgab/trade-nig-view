# ADR 0091 — Backups of app.db and bars.db, and E2E on Windows

- Status: Accepted (2026-12-03)

## Context
Phase M, rounds M0 and M1 (`docs/PHASE_M_PLAN.md`). `data\app.db` holds everything the user made (strategies, the
leaderboard, scenarios, agents and the live accounts' journals) and had no backup. `bars.db` can be downloaded
again, except what the sources no longer keep (Yahoo's 1m/5m/1h windows the collector stored, past sessions'
order flow). The user's answers (2026-12-03): the backend backs up once a day; tiers of 7 days, 4 weeks and 12
months; a second folder from `.env`; `bars.db` too, weekly; a line in Settings with a warning; a restore script
with a numbered list and a confirmation. And for M1: the E2E suite on Windows, a subset on every push and every
spec nightly, blocking like every other job.

## Decision
- **A backup is SQLite's online backup** (`sqlite3.Connection.backup`, one step) into a part file, switched to
  `journal_mode=DELETE` (one self-contained file), checked with `PRAGMA integrity_check` and a table count, then
  renamed `<kind>-YYYYMMDDTHHMMSSZ.db` (UTC). A copy killed half-way stays a part file, never a backup, and is
  deleted at the next start once an hour old. Not a file copy: the WAL may hold committed pages a plain copy of
  the main file misses, and a copy taken mid-write is torn.
- **Due is read from the files**: `app.db` when its newest backup is a day old, `bars.db` when a week old. The
  backend is started many times a day (the icon, the hidden backend of the accounts); each start's thread looks
  after a minute and then hourly, so a day has one backup however often the app opens. No new scheduled task.
- **Kept**: `app.db`, the newest of each of the last 7 days, 4 ISO weeks and 12 months that have one (count-based,
  so a long absence never prunes the last good ones); `bars.db`, the newest 2. Pruned only after a new copy is
  checked. Free space is checked first (twice the database).
- **The second folder** (`BACKUP_DIR`): each `app.db` backup is copied there (part file, then rename) and pruned
  the same way. A failure there is reported apart and never fails the backup. `bars.db` is not copied (its size).
  A file copy to a local path, not an outside service: CLAUDE.md §10 is untouched.
- **The warning comes from the backend** (`GET /api/backups`): the last failure, or the newest `app.db` backup two
  days old or more. None before the first backup (a new install, the tests, E2E), and no "old" warning before the
  thread's first look of this start (it backs up a minute later), so no toast on every page load or every Monday.
  The thread survives any failure of a pass (a backup held by OneDrive, a busy folder) and tries again in an hour;
  each kind has its own lock, so Back up now never waits behind a long `bars.db` copy.
  The app shows it once as a toast when it opens, and in Settings › Data, which also has Back up now.
- **Restore is a script, never an endpoint**: it needs the backend stopped. `restore.ps1` refuses while the icon's
  window runs, stops the hidden backend, and refuses while port 8000 answers. The backup is checked, the current
  file and its `-wal` / `-shm` are moved aside as `<kind>-replaced-<time>.db` (never deleted; a stale WAL beside a
  restored file would corrupt it), the backup is copied in (never moved), and on a failure the moved files go
  back. Every connection is closed explicitly: an open handle makes a rename fail on Windows only.
- **E2E on Windows** (M1): the E2E job is a matrix of ubuntu and Windows. On a push, Windows runs the specs closest
  to the platform (start, the shell, saved state, drawings, the backfill, a strategy, the Planner); the nightly
  run (01:17 UTC) and a manual run (`workflow_dispatch`) take every spec. The concurrency group includes the event,
  so a push does not cancel the nightly. A Windows failure blocks like any other job; no retries beyond the one
  CI already allows. CI also runs `backup.ps1` and `restore.ps1` under PowerShell 5.1 on a throw-away folder.

## Consequences
- `data\backups` grows to about 23 copies of `app.db` and 2 of `bars.db`; the second folder to about 23 copies.
- A restore loses what was made after the backup (at most a day of `app.db`), and the replaced file stays on disk
  until the user deletes it.
- The nightly Windows run is read at the start of each round (HANDOFF): nobody is notified of a red nightly.
- New: `app/storage/backup.py` (with its CLI), `app/api/backups.py`, Settings › Data, `scripts/backup` and
  `scripts/restore` (`.ps1` + `.sh`), the settings `BACKUP_DIR` and `BACKUP_THREAD`.
