# ADR 0174 — A fast and steady CI: shards, nightly search and budgets, the float snapshot rule

- Status: Accepted (2026-12-17); amended by ADR [0209](0209-a-ci-that-skips-docs-only-pushes.md) (a push of
  documents only runs `docs.yml`, not this CI)
- Round: AB1 + AB2 (`docs/AB_PLAN.md`); the user's answers are in "Answers (2026-12-17, before AB1 and AB2)".
  Builds on ADR 0091 (M1: every E2E spec on Windows nightly) and M8 (the nightly issue).

## Context
Every round waited on CI: the last run before this round (`110a43e8`) went green after 67 minutes, the Windows
quality gates being the long pole (66 of them in one step: setup, the 9 gates, pytest the most of it; ubuntu 32
with coverage; E2E 21.5 on ubuntu and 7 to 10 on Windows). A commit pushed to `main` and to a `claude/*` branch
ran twice. Some failures came from the machine, not the code: random Hypothesis examples, elapsed-time asserts
on a slow runner, exact comparisons of floats computed through libm, and a race in the leaderboard's run state.

## Decision
- **One run per commit (answer 1):** a push builds `main` only; `pull_request`, the nightly and the manual run
  stay.
- **The jobs of a push** (every one on ubuntu and Windows, answer 2):
  - `static`: `setup` then `test.ps1 -Static` / `test.sh --static` (ruff, ruff format, pyright, eslint,
    prettier, the API types, tsc), and every script check as before (update, parse, move to main, retry,
    collector log, backup/restore). Windows still runs the user's PowerShell scripts under 5.1.
  - `frontend`: vitest and the production build.
  - `pytest`: 6 shards (`--shard K/6`), 12 jobs. `tests/shards.py` assigns whole test files, heaviest first to
    the lightest shard (longest processing time first), from `tests/durations.json`; a file not measured yet
    weighs 0.5 s a test. `scripts/test_durations.py` rebuilds the file from the shards' JUnit reports
    (artifacts `junit-1` ... `junit-6`, ubuntu). Every shard of a run computes the same split, so each file
    runs exactly once (`test_shards.py`).
  - `e2e` as before.
- **Nightly and by hand:** `coverage` (ubuntu, the whole suite with `--cov`; the indicator scoreboard's
  artifact moves here, answer 3), `hypothesis` (ubuntu, `HYPOTHESIS_PROFILE=nightly pytest -m hypothesis`),
  `perf` (ubuntu and Windows, `pytest -m perf --perf`) and E2E on Windows. A failed nightly opens or comments
  on an issue, `nightly-e2e` or `nightly-backend`; a green one closes it.
- **Hypothesis (AB2):** the `chartlab` profile, loaded by `tests/conftest.py`, is derandomized with no example
  database, so a push runs the same examples every time. The `nightly` profile searches at random, ten times
  each test's own `max_examples` (answer 4), and prints the blob that replays a failure.
- **Time budgets (answer 5):** each `assert elapsed < X` became `budget(elapsed, X)`, the `budget` fixture,
  which checks only under `--perf`; a test that uses it is marked `perf`. The polling deadlines (a loop that
  waits for a job) stay: they bound a wait, they do not measure speed.
- **Float snapshots (answer 6):** a snapshot of computed floats compares through `tests/snapshots.near`
  (`rtol = atol = 1e-12`, one copy instead of four). `tests/unit/test_snapshot_rule.py` scans every
  `== _before(name, ...)` and fails on a name not listed as exact with its reason: stored documents (typed
  values, specs, settings, text) and bars read from fixtures. NT3's screen (an RSI, a change) moved to `near`.
- **Flakes fixed at their cause (answer 7), registered in `docs/FLAKES.md`:**
  - the leaderboard's run reads "running" while its thread lives (a Delete or a Run right after its end was
    refused as busy); a test failed before (409);
  - `test_odds`: both statistical bounds are now above the worst case of every seed in the test's finite
    domain, scanned exhaustively (isotonic 0.075 against 0.0708; coverage 4.5 standard errors against 4.22),
    with the reason in the test;
  - `test_close_times` (TASE's weekly bar on the two Mondays whose midnight came twice): the code takes the
    later midnight, the test's model took the earlier. The user decided the code is right (2026-12-17), so the
    model now reads a wall time that comes twice as its later one, with both weeks as a fixed `@example`; no
    number of the code changed.

## Consequences
- More jobs a push (2 static + 2 frontend + 12 pytest + 2 E2E = 18), fewer minutes to the first red and to all
  green; Windows runners start slowly, so the total minutes can grow while the wall time drops.
- The push explores fewer Hypothesis examples than before (the same ones each time); the nightly search makes
  up for it, and a failure it finds becomes a fixed `@example`.
- A budget missed on a push is no longer seen until the night.
- The times, before (`110a43e8`) and after (`94cb6a58`, this round's push, every job green):

  | | Before | After |
  |---|---|---|
  | All green | 67 min | 26 min (E2E on ubuntu is now the longest job) |
  | Static gates, the first red a lint or type error can give | inside the gates' one step | 4 min ubuntu, 7.5 min Windows |
  | pytest | inside the gates: 32 min ubuntu (with coverage), 66 min Windows | slowest shard 6.8 min ubuntu, 15.8 min Windows |
  | Frontend tests + build | inside the gates | 3 min ubuntu, 7.3 min Windows |

  Locally, `HYPOTHESIS_PROFILE=nightly pytest -m hypothesis` ran 263 tests in 22 minutes, all passed; the whole
  suite in four local shards passed 11,892 tests.

## Since (AB5, 2026-12-18)
- On the seven green pushes before AB5, all green on ubuntu after 22.0 to 27.6 min and on Windows after 13.7 to
  17.5; the static gates after 3.6 to 7.3 (`docs/AB_PLAN.md`, AB5).
- The nightly search's first red run (2026-12-18) and one more case found by a local nightly run were fixed as
  this ADR says, each with its line in `FLAKES.md`: two tolerances that follow the numbers' conditioning (a nearly
  flat CCI window, a trade's pnl as a difference of equities), MFI's bound on positive prices (the user kept Pine's
  formula for a negative price), and `fmt` on an overflowing fraction. ADR 0176's rollback and ADR 0178's universe
  check were changed in the same round.
