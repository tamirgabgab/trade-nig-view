# Flake register

One line per test that has failed without a code change: the cause, and the fix or why it is still open.
A tolerance changes only with its reason written in the test and here (AB2, ADR 0174). No test is
skipped, deleted or quarantined to get green.

How CI keeps them away (AB1, AB2):
- **Hypothesis is derandomized on every push** (profile `chartlab`: the same examples each run, no example
  database). The random search runs nightly (`HYPOTHESIS_PROFILE=nightly`, ten times each test's examples); a
  failure there prints its `@reproduce_failure` blob, and becomes a fixed `@example` with its fix.
- **Time budgets run nightly only** (`pytest -m perf --perf`, the `budget` fixture): on a push a slow runner
  cannot fail a test that checks correctness.
- **Snapshots of computed floats compare to 1e-12** (`tests/snapshots.py`); a scan
  (`tests/unit/test_snapshot_rule.py`) names the snapshots compared exactly, with the reason.

| Test | Seen | Cause | Status |
|---|---|---|---|
| `tests/api/test_leaderboard.py` (a run resumed or deleted right after the last one) | Windows, ubuntu: 409 "busy" | A run's end is saved a moment before its thread ends, so a Delete or a Run in between found the job still alive while the run read "done" | **Fixed (AB2):** a run reads "running" while its thread lives. `test_a_run_reads_as_running_until_its_thread_ends` failed before (409) |
| `tests/unit/test_odds.py::test_calibrating_a_calibrated_model_barely_changes_it` | local, every run of a seed | Isotonic's step error has a heavy tail: 19 of the 10,001 seeds in the test's domain passed 0.06 | **Fixed (AB2):** the bound is 0.075, above the worst of every seed (0.0708, seed 9200); Platt's three bounds hold for every seed (worst 0.062, 0.070, 0.0185). A real miscalibration of more than 7.5 points still fails |
| `tests/unit/test_odds.py::test_coverage_at_least_nominal_on_exchangeable_data` | local, seed 2555 | The bound assumed binomial spread, but the rows share their calibration sets, so the coverage spreads wider: 91 of the domain's 40,004 cases passed 3 standard errors | **Fixed (AB2):** 4.5 standard errors, above the worst of every case (4.22, seed 788). An under-coverage of about 2 points on 4,000 rows now passes; a stronger test would model the shared calibration |
| `tests/unit/test_close_times.py::test_each_bar_closes_where_the_scalar_model_says` | local, Hypothesis database | TASE's weekly bar where Monday's midnight comes twice (Israel's summer time ended at 01:00 on 2001-09-24 and 2002-10-07): `_utc` takes the later midnight, the test's model the earlier, one hour apart | **Fixed (AB2, the user's decision 2026-12-17):** the code is right, the later midnight closes the week; the test's model reads a wall time that comes twice as its later one, as `_utc` does. A fixed `@example` of both weeks failed before; every day of 2000-2030 in every market and interval now agrees |
| `tests/property/test_xy5_properties.py::test_bounded_oscillators_stay_in_their_range` | nightly search, 2026-12-18 | The generator's random walk goes below zero, and a negative typical price makes a negative money flow: MFI -9.09 on a window of falling closes. The formula is Pine's, and real data has it (CL=F on 2020-04-20, hlc3 -20.03) | **Fixed (AB5, the user's decision 2026-12-18):** the MFI stays as Pine computes it (no number changes); the range is asserted where the window's typical prices are positive, the case is a fixed `@example`, and a test by hand gives -100 on a negative price. The docstring and the learn page say so |
| `tests/property/test_xy5_properties.py::test_cci_and_willr_ignore_the_price_level_and_scale` | nightly search, 2026-12-18 | A nearly flat window (one high 6e-8 above five equal bars): the CCI is -40, but a price's rounding reaches it multiplied by the window's mean over its deviation (1.8e10), so the scaled copy differed by 3.3e-6 against a fixed 1e-6 | **Fixed (AB5):** the CCI's tolerance is the larger of 1e-6 and 100 × 2.2e-16 × that ratio, per window, with the reason in the test; the case is a fixed `@example` (failed before). The indicator is unchanged |
| `tests/skills/test_skills.py::test_the_formatter_is_fmt` | nightly search, 2026-12-18 | A fraction of 1.8e306 is a percent of inf, and `fmt` (and the skills' formatter) raised `decimal.InvalidOperation` on it | **Fixed (AB5):** both give "—" when the shown value is not finite, as their docstrings say; the case is a fixed `@example` (failed before) |
| `tests/unit/test_drawing_line.py::test_the_line_on_every_bar_against_the_scalar_model` | Windows, Hypothesis | `math.exp` of a log line too steep for a float raised `OverflowError` in the model | Fixed (`62b3d4a2`): +inf, as numpy gives |
| `tests/unit/test_watchers_timing.py::test_a_watcher_past_its_budget_goes_on_where_it_stopped` | ubuntu: 98 == 100 | The test replaced the alerts module's clock for every thread, and the session app's alerts thread took its ticks | Fixed (`f416bd0c`): only the test's thread counts |
| `tests/api/test_nt5_unchanged.py` (the lab's synthetic walk) | Windows | An exact comparison of floats computed through libm | Fixed (NT8): compared to 1e-12 |
| `.claude/skills` `test_skill_runs::test_scan` | ubuntu | Two saves in the same second tied on their stamp | Fixed (NT8) |
| The beta and portfolio-lab time asserts (`assert elapsed < X`) | Windows | A slow runner | **Moved (AB2):** budgets, checked nightly (`--perf`) |
| `frontend/e2e/workspace.spec.ts:59` | Windows E2E | Open | Watched in the nightly Windows E2E issue |
| `frontend/e2e/multichart.spec.ts` (a small chart: one legend line) and `chart-defaults.spec.ts` | local, full E2E beside a pytest run | Enter was pressed in the Indicators dialog before the typed filter showed, so nothing was picked and the dialog stayed open | Fixed (AB4): wait for the first option to read "Simple Moving Average", as the other specs do |
