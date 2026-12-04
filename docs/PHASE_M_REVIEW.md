# Phase M review (M7)

A review of Phase M (M0 to M6) against the principles and risks of `docs/PHASE_M_PLAN.md`: for each, the tests that
enforce it and where it could break. Small findings are fixed in M7, each with a test or a check ("Fixed"); changes of
a number or of the design are written down for the user's decision ("Open"), as the HANDOFF rule asks.

## The principles and what enforces them

| Principle | Enforced by | Where it could break |
|---|---|---|
| Every tax and pension number names its source and the date it was read | `test_capital_gains.py::test_every_rule_names_its_source_and_date`, `test_vehicles.py::test_every_fact_names_its_source_and_date`, the learn pages' "Where it comes from" (`test_learn_pages.py::test_planner_page_has_its_sections_and_a_symbol_table_for_every_formula`) | A rule read from a secondary source or not confirmed: each is `verified=False`, said on screen and listed in HANDOFF (Open 1). |
| No existing number moves without a new choice | `tests/api/test_planner_baseline.py` and `test_planner_baseline_tax.py` (recorded answers), the golden models (`test_tax_years.py::test_the_engine_equals_the_golden_model`, `test_retire.py::test_the_switch_is_the_scalar_model`) | A change made to both an engine and its golden model passes; the baselines catch it only on the plans they record. |
| No lookahead in macro data | `tests/unit/macro/test_derived.py::test_later_prints_never_change_the_value_on_a_day` (hypothesis), `tests/api/test_rates_scenario.py::test_only_the_seam_reads_the_cpi_and_the_rate` (a static scan: only the seam reads the CPI or the rate) | A new reader of the CPI outside the seam: the scan fails until it is listed with its reason (the two phases' `_setup` was added in M6's close). |
| The tax rules of the law | `test_capital_gains.py::test_circular_10_2025_examples`, `::test_circular_22_2002_layers_first_in_first_out_with_the_cpi`, `test_tax_years.py` (property tests and the golden model) | The law's own text (sections 88, 91, 92, 125b) was not read: the hosts that hold it are blocked here (Open 1). |
| No gain taxed twice at the switch (M6) | `test_retire.py::test_liquidating_each_vehicle_on_the_switch_is_m5`, `::test_on_the_switch_the_account_is_the_market_tabs`, `::test_without_tax_and_fees_every_alternative_is_the_same_money`, `::test_no_lookahead` | None found. |
| Drawn months reported as assumptions, never as history | `test_paths.py::test_a_spliced_world_is_history_until_the_splice`, `test_planner_withdraw_retire.py::test_the_starts_of_history_alone_draw_nothing`, `::test_starts_past_the_data_draw_their_later_months`, `frontend/e2e/planner.spec.ts` ("Drawn from here: assumptions only") | `effective` counts both phases' months; a short history over a long plan is still one number on screen (Open 4). |
| A backup can be restored | `tests/unit/test_backup.py::test_a_backup_while_a_writer_is_mid_transaction_holds_the_committed_rows`, `::test_restore_keeps_the_replaced_file_with_its_wal`, `::test_a_failed_restore_puts_the_current_files_back`, `::test_restore_refuses_a_corrupt_backup_and_a_strange_name` | A restore on the user's Windows (OneDrive, an antivirus holding a file) is tested by hand only (HANDOFF demo of M0). |
| E2E on Windows | the CI job "End-to-end (Playwright, Chromium, windows-latest)": a subset on every push, every spec nightly | Nobody is told when the nightly run is red (Open 5). |
| Not advice | the notes on screen and the learn pages say "a model, not tax advice"; no test | A new note can tell the user what to do; only review catches it. |

## Fixed

1. **A numpy deprecation in the CPI's publication day.** `published()` added a bare `1` to a month array, which
   numpy deprecates (it will become an error). It adds `np.timedelta64(1, "M")` now; every value is the same
   (`tests/unit/macro`).
2. **The learn page for the real rate was missing** (M2's charts had none): `real-rate.md`, its worked example pinned
   to `app.macro.derived.real_rate` (`test_learn_examples.py::test_real_rate_example`), a link from Israel over time,
   the guide and the glossary.
3. **The docs against the code** (every number, default, rule and bold control name of the phase's learn pages and
   guide sections was checked against the code). Fixed: the sold fraction is found by Newton steps in a bracket, not
   by halving (`cost-basis.md`); the study fund's gain above its ceiling names the chief economist's reading
   (`savings-vehicles.md`); the first-in first-out rule names Circular 22/2002 as unverified, on screen too
   (`cost-basis.md`, `planner.md`, the Withdraw results); the ₪200,000 proposal is said to be outside `FACTS`; three
   control names in `tax-years.md` and one in `retirement.md` follow the UI. Everything else matched.

## Open (the user's decision)

1. **The unconfirmed rules.** Nine items of M4 and M5 and seven of M6 are listed in HANDOFF ("החלטות ובדיקות
   פתוחות"). Confirming them needs the law's text or a Tax Authority answer; until then each is said on screen.
2. **The provident fund's 2026 ceiling**: 83,641 by default (2016's 70,000 moved by the CPI, secondary sources)
   against 81,711 in an official 2026 document. Changing it moves numbers: an ADR and the user's choice.
3. **The ₪200,000 cap** recommended by the Ministry of Finance's team (July 2026) is not law and not modelled. If it
   is enacted, it is a new rule of the vehicles (a round of its own).
4. **Speed of both phases.** 500 worlds of 20 + 20 years with three alternatives take about 36 s; the bottleneck is
   phase one's `run_market`. Options: a vectorised phase one over worlds, or a lower default.
5. **The nightly Windows E2E.** A red nightly run reaches no one; HANDOFF asks every round to check it. Options: a
   GitHub issue opened by the workflow when it fails, or nothing more.
6. **The real rate's two choices** (ADR 0093): a plain difference, not the Fisher ratio, and one publication day for
   every month (a print released before a holiday counts a day or two late). Both are said on the learn page.

## The user's decisions (2026-12-04)

Asked in Hebrew after M7; the user chose to implement all of them at once (M8, ADR 0102; done 2026-12-04).

| # | Question | Decision |
|---|---|---|
| 1 | First-in first-out (Circular 22/2002) | Keep FIFO; the user's decision, not a confirmed rule |
| 2 | The study fund's gain above its ceiling | Keep taxing the nominal gain |
| 3 | The indexation freeze of 2025-2027, and the first year | Follow the law: the ceilings stay frozen in 2025-2027, and move on 1 January |
| 4 | A loss in a currency that weakened ($G<0$, $A<0$, $\lvert G\rvert<\lvert A\rvert$) | Keep it at 0 |
| 5 | The provident fund's 2026 ceiling | A field on the form, 81,711 by default (the official 2026 document) |
| 6 | The ₪200,000 proposal | Wait until it is law |
| 7 | The study fund before its lock: what the rate applies to | Keep: the whole amount drawn |
| 8 | A partial withdrawal from the provident fund | Keep pro rata |
| 9 | The provident fund from 60 | A choice on the form: a lump sum (25 % of the real gain, the default) or a tax-free annuity |
| 10 | The study fund at retirement age | Add the 3-year rule, with a retirement age field (67 by default) |
| 11 | Speed of both phases | Vectorise over the worlds. The search over arrays was measured bit-identical and no faster at 500 worlds, so it was not kept; phase one is a loop of the market engine per world. The options for the user are in HANDOFF (M8) |
| 12 | A red nightly Windows E2E run | The workflow opens (or comments on) a GitHub issue; a green run closes it |
| 13 | The real rate | The Fisher ratio $100\,((1+i)/(1+\pi)-1)$; the publication day stays the 16th |
| 14 | Long runs (Simulate, Run history, Find sustainable) | Run as a background job with real progress in %, the time left and Cancel |
