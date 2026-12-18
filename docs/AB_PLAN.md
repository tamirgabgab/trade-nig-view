# Phase AB — A fast and steady CI, a safe app.db, Tel Aviv funds, and the snapshot fix (plan)

- Status: **done 2026-12-18.** Planned 2026-12-17; AB0, AB1 and AB2 (ADR 0174, `docs/FLAKES.md`), AB3 (ADR 0176)
  and AB4 (ADR 0178) done the same day; AB5, the close, done 2026-12-18.
- Asked for by the user on 2026-12-17, after the research of [NEXT_PHASE_RESEARCH.md](NEXT_PHASE_RESEARCH.md): the
  critical list of its proposals (1, 2, 8 and 13) and the defect found on the way. The user named the phase
  "Phase AB". The other proposals of the research stay outside the phase, unless the user adds them.
- Why these and why now: Phase XY is being built. Every XY round waits on CI (57 min on ubuntu, 87 on Windows), and
  half the failed runs read were tests that depend on the machine (AB1, AB2). XY12 puts the real portfolio's records
  in `app.db`, which has no schema version and no migration path (AB3). XY12 to XY15 value holdings from the bars,
  and a Tel Aviv fund is not a symbol today (AB4). So AB3 and AB4 come before XY12; AB1 and AB2 as early as possible.

## The picks, mapped to rounds
| # | The proposal | Rounds |
|---|---|---|
| — | The chart's PNG snapshot holds no drawings | AB0 (done) |
| 1 | A fast gate: a static job apart, pytest in shards, one run per commit | AB1 |
| 2 | Determinism by construction: Hypothesis derandomized in CI, budgets on counted work, a flake register | AB2 |
| 8 | An upgrade safety net: a schema version for `app.db`, migrations, a backup before a new version, rollback | AB3 |
| 13 | Tel Aviv ETFs and bond funds as symbols | AB4 |

## What ChartLab already has (built on, not rebuilt)
- **CI:** `.github/workflows/ci.yml` (quality gates on ubuntu and Windows, E2E on both, every spec on Windows
  nightly), `scripts/test.sh` / `test.ps1` (nine gates in sequence, all run, the failures listed at the end).
- **Hypothesis:** one profile, `chartlab` (`deadline=None`), loaded in `backend/tests/conftest.py`.
- **Backups (ADR 0091):** `app.db` backed up daily by the backend and by `scripts/backup`, put back by
  `scripts/restore` with the replaced file kept.
- **`app.db`:** 31 `CREATE TABLE IF NOT EXISTS` and JSON documents that migrate on read; no `user_version`, no
  ordered migrations. `bars.db` is a cache that can be rebuilt (its only `ALTER TABLE` renames its tables on Clear).
- **Tel Aviv:** the TASE calendar (Monday to Friday since 2026-01-05), Jerusalem time, `^TA125.TA`, `TA35.TA`,
  `TEVA.TA` and `LUMI.TA` in `config/universe.toml`, and Yahoo's agorot read in shekels
  (`app.data.providers.yahoo.in_agorot`).

## Rules for every round
- **Nothing existing changes its numbers:** indicators, backtests, the journal, the Planner, the paper accounts. Ids,
  params and defaults stay; golden models untouched. A test's tolerance changes only with a written reason in the
  test and in the flake register, and never to hide a difference that is a real bug.
- **No test is skipped, deleted or quarantined to get green.** A flake is fixed at its cause or recorded with its
  cause and its fix still owed.
- **CI stays the gate:** every job that runs today still runs on every push to `main` (split or reordered, not
  dropped), unless the user decides otherwise in AB1's questions. The Windows gates stay.
- **The user's data is never lost:** a migration runs only after a backup; a failed migration leaves the old file in
  place and the app says so; a newer `app.db` than the code is refused, not opened.
- **No new dependency** unless the user approves it. None is planned.
- **Numbers on screen** only through `format()` / `app.display.fmt`.
- **The user guide follows the UI:** every control's line in `docs/guide`, its entry in `controls.json`, screenshots.
- An ADR per round whose design is new (the next free number at the push).

## Rounds at a glance
**Model** (as Phases NT and XY): Opus 5.5 for shared code, the user's data and anything whose mistake is hard to see
on the screen; Sonnet 5.5 for work that follows a pattern the project already has.

| Round | Theme | Size | Model | Needs | Join with |
|---|---|---|---|---|---|
| AB0 | The PNG snapshot holds the drawings, without the editing marks | S | Opus 5.5, high | — | done |
| AB1 | A fast gate: static jobs apart, pytest in shards, one CI run per commit | S–M | Sonnet 5.5, high | — | AB2 |
| AB2 | Determinism: Hypothesis derandomized in CI, counted budgets, float snapshots, the flake register | M | Opus 5.5, high | — | AB1 |
| AB3 | `app.db`'s schema version, ordered migrations, a backup before a new version, rollback | M | Opus 5.5, high | — | — |
| AB4 | Tel Aviv ETFs and bond funds as symbols, their unpriced days | M | Opus 5.5, high | — | — |
| AB5 | The close: a review of the phase, the docs, one combined demo | S | Sonnet 5.5, high | all | AB4 |

### Sessions, with the joins (3 instead of 5)
| Session | Rounds | Why together, or why alone | Size |
|---|---|---|---|
| 1 | AB1 + AB2 | Both change CI and the test suite; one push shows the new times and whether the flakes are gone | M–L |
| 2 | AB3 | The user's data: kept alone so its review covers nothing else. Before XY12 | M |
| 3 | AB4 + AB5 | A small data round, and the close that reviews the phase | M |

The order is the table's. AB3 and AB4 must come before XY12; XY2 to XY11 can run between AB sessions or in a
parallel session (no AB round touches their code).

## Rounds

### AB0 — The PNG snapshot holds the drawings (done 2026-12-17)
- **The defect:** `ChartEngine.snapshot()` called `takeScreenshot()` with no argument; the library's `addTopLayer`
  defaults to false, and the drawings, the forecast fan, the equity marks and the replay pick are primitives on the
  top layer. The PNG (Download, Copy, the board's image) had no drawings.
- **The fix:** `takeScreenshot(true)`, with the editing marks left out: the snapshot paints the drawing layer without
  its selection, hover and draft and the replay layer without its pick, then puts both back (the library repaints
  before it copies, as it does to hide the crosshair).
- **Tests:** `e2e/drawings.spec.ts` "the PNG holds the drawings": two PNGs with no change are equal; a horizontal
  line changes the PNG; a selected line and the same line deselected give the same PNG. It failed on both halves
  without the fix.

### AB1 — A fast gate
- **Static apart:** one job per OS for ruff, ruff format, pyright, eslint, prettier, the API types and tsc (about 5
  minutes), so a lint or type failure is known before the tests end. `scripts/test.sh` / `test.ps1` stay as they are
  for local use.
- **pytest in shards:** by folder (`tests/api` is about 70% of the time, split in two or three; `unit`, `golden`,
  `property` and the rest together), each a matrix job on ubuntu and Windows; coverage combined from the shards into
  the one report it is today. vitest a job of its own.
- **One run per commit:** a commit pushed to `main` and to a `claude/*` branch runs CI once (94 of 205 commits ran
  twice).
- **Measured:** the time to the first red and to all green, before and after, in the ADR.
- **Tests:** CI itself; a deliberate lint error in a throwaway branch shows red within the static job's time.
- **Risks:** Windows runners start slowly, so more jobs can cost more total minutes while the wall time drops; the
  coverage combine must keep the same report.

### AB2 — Determinism by construction
- **Hypothesis:** a `ci` profile with `derandomize=True` for every push (the same examples each run), and the random
  exploration (today's behaviour, more examples) in the nightly run. A failure found at night prints its seed and
  becomes a fixed `@example`.
- **Budgets on counted work:** the 29 asserts on elapsed time (24 files) become asserts on work counted by the code
  (requests made, bars read, iterations), or a limit stated with its margin and the machine it was measured on.
- **Float snapshots:** a scan for exact float comparisons against stored numbers (6 of the 12 machine-dependent
  failures were these). Each gets a stated tolerance with its reason, never looser than the numbers' own precision
  needs; golden models are not touched.
- **The flake register:** `docs/FLAKES.md`, one line per known flake: the test, the cause, the fix or why it is
  still open. It starts with the known ones (`test_leaderboard.py`'s resumed run, `test_odds.py`'s calibration,
  the skills' one-second stamp tie, fixed in NT8).
- **Tests:** the suite under three seeds gives the same result; each fixed flake has its cause shown by a test that
  failed before.
- **Risks:** a derandomized profile explores less per push (the nightly run makes up for it); a tolerance chosen to
  pass rather than from the numbers.

### AB3 — `app.db`'s schema version and an upgrade safety net (done 2026-12-17, ADR 0176)
- **A version:** `PRAGMA user_version` on `app.db`, and one module of ordered migrations (each a function from
  version N to N+1). The current schema is version 1; nothing about it changes.
- **Before a new version starts:** the backend compares the code's version with the file's: equal, it opens; older,
  it backs the file up (ADR 0091's backup, named with both versions), then migrates in one transaction; newer, it
  refuses and says which commit wrote it.
- **Old files in CI:** a fixture `app.db` of today's schema with data in every table, committed; a test opens it with
  the current code and reads every table. Each later phase that changes the schema adds its own.
- **Rollback:** `scripts/rollback.ps1` / `.sh` puts back the backup taken before the last upgrade (the replaced file
  kept, as `restore` does) and prints the commit to go back to.
- **On screen:** Settings › About shows the commit and the schema version.
- **Tests:** a migration from 1 to a test-only 2 and its backup; a failed migration leaves the file as it was; a newer
  file is refused; the old fixture opens; rollback on a temporary folder.
- **Risks:** a migration that half runs (one transaction); the backend and the background backend starting together
  (a lock on the migration).

### AB4 — Tel Aviv ETFs and bond funds as symbols (done 2026-12-17, ADR 0178)
- **The symbols:** about 15 funds in `config/universe.toml`, a group of their own: TA-125 (`KSM-F74.TA`,
  `HRL-F2.TA`), TA-35 (`TCH-F1.TA`), the S&P 500 in shekels (`TCH-F76.TA`, `MTF-F23.TA`, `HRL-F25.TA`,
  `IBI-F65.TA`) and hedged (`MTF-F52.TA`), Tel-Bond 60 (`HRL-F4.TA`), Tel-Gov (`MTF-F115.TA`), a Makam fund
  (`TCH-F91.TA`); the final list checked with `scripts/check_universe.py` on the user's machine.
- **The unit:** read in shekels through the existing `in_agorot`, checked against a price on a known day.
- **Unpriced days:** about 18% of days on Yahoo have no price for these funds; a day with no price is no bar (never a
  carried or made-up price), and the gaps are counted on the symbol's data card.
- **Fixtures:** recorded on the user's machine (`make-fixtures.ps1`), as the other Tel Aviv symbols were.
- **Tests:** the unit on a recorded bar, a gap kept as a gap, the TASE calendar on these symbols.
- **Risks:** Yahoo's history starts in 2019-08 for most of them; a fund's name and ticker change.

### AB5 — The close (done 2026-12-18)
- One review of the phase at `high` over its commits; the guide and `controls.json` for About's new line and the
  funds' group; the ADRs; the README and ROADMAP; one combined demo.
- **The review** (`code-review` at `high` over the files AB0 to AB4 touched, `00369e9b..HEAD`): one finding.
  `rollback` put `app.db` back before it moved the code, and a checkout that then failed (an untracked file in the
  way, a file held open on Windows) left the old file under the newer code, which upgrades it again at start. The
  checkout now comes first, and a restore that fails moves the code back (two tests, which failed before). The
  round's own review (`56ae985b..HEAD`) found that move back unchecked: it is now forced and checked, and when git
  cannot, the command to finish is printed instead of "Nothing changed" (a third test).
- **The nightly search of 2026-12-18** (red, three tests outside AB's code) and a fourth case found by the same
  search run here: MFI on a negative price (kept as Pine's, the bound asserted on positive windows), a nearly flat
  CCI window and a trade's pnl (tolerances that follow the numbers' conditioning, with their reasons), `fmt` on a
  fraction whose percent overflows ("—"). Each in `FLAKES.md`; no indicator, backtest or display value changes.
- **The universe check** (answer 2), run from the session on 2026-12-18 against Yahoo: 135 symbols, 0 failed; the
  ten funds pass (`MTF-F115.TA` the shortest, 360 bars from 2023-02; `HRL-F4.TA` 638 bars, 849 dropped). The coins
  first failed with 30 bars: the script asked from 1970-01-01, a UTC symbol's `period1=0`, which yfinance reads as
  no start; it asks from 1970-01-02 now.
- **CI times** on the seven green pushes to `main` before AB5 (`6317920e` to `56ae985b`), from the run's creation
  to each OS's last job: ubuntu 22.0 to 27.6 min (E2E the longest job), Windows 13.7 to 17.5 min; the static gates
  green after 3.6 to 5.5 min on ubuntu and 4.2 to 7.3 on Windows; the slowest pytest shard 5.8 to 6.8 min on
  ubuntu, 13.7 to 17.2 on Windows. Before AB1: 57 min on ubuntu and 87 on Windows, 67 to all green on `110a43e8`.

## Answers (2026-12-17, before AB1 and AB2)
Asked in Hebrew before any code of the two rounds, which run in one session and one push.

| # | Question | Answer |
|---|---|---|
| 1 | One CI run per commit | Only `main` is built on a push; a `claude/*` branch is still pushed but runs no CI |
| 2 | Windows' pytest on a push | Every shard on every push, as today |
| 3 | Coverage | Nightly only, no longer on a push |
| 4 | Hypothesis at night | Ten times the examples, in random order; a failure opens an issue (or comments on the open one), as the nightly Windows E2E does |
| 5 | The asserts on elapsed time | All moved to the nightly run as they are (marked `perf`), not rewritten as counted work |
| 6 | The tolerance of a float snapshot | One rule, `rtol=1e-12, atol=1e-12` (as approved for NT5's snapshot); anything that needs more is collected and asked once, with its reason |
| 7 | The known flakes | Fixed at their cause, each shown by a test that failed before; a fix that would change a number stops and asks |
| 8 | The order | Both rounds in one go, one push at the end |

## Answers (2026-12-17, before AB3)
Asked in Hebrew before any code of the round, after mapping `app.db` (46 tables, 9 indexes, 10 triggers on a fresh
start; `user_version` 0), its openers (the backend, the collector, the backfill CLI, `live_settings` in the backup
CLI) and the two backends on port 8000.

| # | Question | Answer |
|---|---|---|
| 1 | Which files | `app.db` only; `bars.db` stays a cache with no version |
| 2 | A file newer than the code | Refused in full: the backend does not start and says which commit wrote the file (no read-only mode) |
| 3 | The backup before a migration | In `data/backups`, apart from the daily tiers: the newest 3 kept, each also copied to the second folder (`BACKUP_DIR`) as the daily one is |
| 4 | What rollback does with the code | Puts the file back and pins the code: `git checkout` of the earlier commit (only with no local changes), the background backend stopped, and `update.ps1` skips while pinned and says how to go back (`git switch main`) |
| 5 | Where the commit that wrote the file lives | A small new table in `app.db` (`schema_log`: version, commit, time), which travels with every backup; no existing table changes |
| 6 | Today's file (`user_version` 0) | Stamped version 1 at the first start, with no backup (no data changes; the daily backup exists) |
| 7 | The collector and the backfill CLI | The same check as the backend: an older file is upgraded (backup and lock), a newer one refused; backup, restore and rollback never check or upgrade |
| 8 | The API | The commit and `app.db`'s version in the diagnostics only (Settings › About and Copy diagnostics), as new fields; the settings document's `schema_version` stays as it is |

## Answers (2026-12-17, before AB4)
Asked in Hebrew before any code of the round, after mapping what Yahoo gives for the funds (from this session, where
`query1.finance.yahoo.com` answers): every proposed fund answers, in agorot, from 2019-08 (`HRL-F2.TA` from 2019-01,
`MTF-F115.TA` from 2023-02); no NaN rows and no priced day without volume. Three findings changed the round:
- Yahoo's open of a Tel Aviv fund is often outside its high-low range (TASE's base price, not a trade), and
  `validate_bars` drops such a bar: 849 of 1,486 on `HRL-F4.TA`, 585 of 795 on `TCH-F91.TA`. The Tel Aviv shares and
  indices already in the universe have none.
- Yahoo has no Sunday bar of any Tel Aviv symbol before 2026-01-05 (314 days since 2019-08, `TEVA.TA` too): most of
  the "about 18% unpriced days" above. Otherwise its days match XTAE's sessions exactly.
- `sessions("tase")` has no holidays: XTAE does not build in `exchange-calendars` 4.13.3; 4.13.4 builds it (holidays
  and the 2026 switch), with the NYSE calendar identical in both versions. `sessions("tase")` also feeds the calendar
  indicator and the backtest.

| # | Question | Answer |
|---|---|---|
| 1 | The funds | Ten: `KSM-F74.TA`, `HRL-F2.TA`, `TCH-F1.TA`, `TCH-F76.TA`, `MTF-F23.TA`, `HRL-F25.TA`, `IBI-F65.TA`, `MTF-F52.TA`, `HRL-F4.TA`, `MTF-F115.TA`; not `TCH-F91.TA` (the Makam fund, priced on about 45% of days) |
| 2 | Group and watchlist | One group, "Tel Aviv funds", and a watchlist of that name seeded once (as Sectors: deleted, it does not come back) |
| 3 | A bar whose open is outside its high-low range | Dropped, as today: no change to `validate_bars` |
| 4 | The calendar the unpriced days are counted against | `exchange-calendars` upgraded to 4.13.4 (the same dependency); XTAE feeds the count only, `sessions("tase")` stays as it is |
| 5 | How the unpriced days show | One count on the data card (the open days and how many have no bar), no mark on the chart |
| 6 | "Find a Tel Aviv security" by Yahoo's search | Out of the round (a proposal of its own) |
| 7 | Fixtures | Recorded from this session: a slice of Yahoo's raw answer (in agorot) per fund, committed under `backend/tests/fixtures` |
| 8 | The published price for the unit's test | Found on the web by the session, its source written in the test; asked again if none is found |

## Answers (2026-12-18, before AB5)
Asked in Hebrew before any change of the round, after mapping the phase's commits (AB0's three before `110a43e8`,
then the labelled AB1 to AB4 commits between XY's) and the nightly run of 2026-12-18, red in the random Hypothesis
search on three tests outside AB's code.

| # | Question | Answer |
|---|---|---|
| 1 | A bond fund's bar whose open is outside its high-low range (dropped, AB4 answer 3: `HRL-F4.TA` keeps 637 bars since 2019-08, under half its days) | Left as it is; decided before XY12, by whether the real portfolio holds a bond fund. A change is a round of its own |
| 2 | The final list of funds | `scripts/check_universe.py` run from this session now (Yahoo; Alpaca serves no `.TA` symbol), a failing fund dropped in AB5; the demo still runs it on the user's machine |
| 3 | "Find a Tel Aviv security" by Yahoo's search | A new round of Phase XY, XY11b, before XY12 |
| 4 | The demo | One new run of AB0 to AB4 after the last step on `main`; the old AB steps are deleted and their numbers not reused |
| 5 | The nightly failures (MFI below 0 on a window of falling closes, CCI of a flat window scale-dependent, `fmt` on a value that overflows) | All three fixed in AB5 at their cause, each a fixed `@example` and a line in `FLAKES.md`; only the degenerate windows change, and a fix that moves a number on real data stops and asks |
| 6 | What comes after Phase AB | Left open: XY8 or UT1, by UT_PLAN's question 1, asked at the next round's start |

## Questions still open
- A bond fund's open outside its high-low range: decided before XY12 (answer 1 before AB5).
