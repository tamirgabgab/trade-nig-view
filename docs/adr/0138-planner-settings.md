# ADR 0138 — Settings › Planner: a new plan's worlds, inflation, taxes, funds and retirement; the alert timings and the news counts (DEF8)

- Status: Accepted (2026-12-10). Round DEF8 of `docs/DEF_PLAN.md` (sections 13 and 14); the user's answers are in
  "Answers (2026-12-10, before DEF8)". Reserved as 0136 and renumbered when DT15 took 0136 the same day. Builds on
  ADR 0102 (the Planner's background runs), 0119 (the settings document), 0127 and 0128 (the day trade's alerts and
  news) and 0131 (a run records what it used).

## Context
The inventory (2026-12-10) found the worlds (1,000; Retire 500), the seed (1) and the block (12) as literals in each
endpoint, with different maxima (Compare up to 10,000, Withdraw and Retire up to 5,000, a block up to 60 or 120);
Compare's seed a literal with no field; the AR(1) inflation's 2.5 % in three places; the 25 % taxes in several; the
funds' ceilings and fees in the form only; Compare's Simulate and Retire's two phases always a background job; the
alert service's 15 s / 60 s / 60 s timings and 200-row log as module constants; the news marks a localStorage toggle;
and the News tab's 3 earnings headlines and 30 bars as literals.

## Decision
- **One constant per value:** `app/models/planner.py` holds the Planner's defaults (`WORLDS`, `RETIRE_WORLDS`,
  `WORLDS_SEED`, `BLOCK_MONTHS`, `BLOCK_MAX` 120 everywhere, the inflation's, the taxes', the funds', the
  retirement's, `BACKGROUND_FROM_WORLDS`); the endpoints, the engines and Equity's Worlds read them. An AST test
  (`tests/unit/test_calc.py`, DEF8's dictionary) fails on a copy. Each screen keeps its own range of worlds; the
  shared Worlds field is 10–5,000 so Settings never holds a value a screen it fills would refuse.
- **The document gains `planner`** (`Planner`): Worlds, Retire worlds, Seed, Block, Background from worlds, the
  inflation (source Assumed or Actual CPI, mean %, σ %, persistence), the gains and dividend tax %, each fund's
  ceiling and fees, the retirement age, the provident fund taken as a lump sum or an annuity, and the early
  study-fund tax %. `AlertSettings` gains Price check, Indicator check, Cooldown and Screen refresh (fixed choices),
  History size and Delete dated alerts after; `NewsSettings` gains Show news marks, Earnings headlines shown and
  Bars with headlines listed. Nothing moved, so **`SCHEMA_VERSION` stays 3**; `chartlab.news` is read once and
  moved in.
- **A request without worlds, seed, block or inflation takes Settings'**, and every run returns what it used
  (`used: Used`); a run of the starts of history (Retire's study) reports no worlds. Compare's result names the seed
  its worlds were drawn with.
- **The forms follow Settings › Planner until a value is typed** (`store/plannerFollow.ts`): a stored form's value
  equal to the app's default before DEF8 counts as not typed; a saved plan opens with its own values and follows
  nothing, while one saved before the Withdraw tab had settings keeps the tab's own and what of it follows. The
  inflation is one for both options: the Market group's buttons and Reset move it in both.
- **Save as my default / Reset to app default** on Compare's Simulate, Withdraw's Simulate, Retire and the Market
  plan write only their own group's fields into Settings › Planner; a value Settings does not take stays the form's.
- **Below Background from worlds** (0: always, as before) Compare's Simulate and Retire's two phases run in the
  request: the same result, the button's "Simulating…", no progress and no Cancel.
- **The alert service reads its settings once a check** and wakes at the shortest of the price check, the
  indicator check and the clock's 15 s (`CLOCK_S`), so a slower price check never delays the time alerts.

## Not settings
- `SEED` (`store/plannerStore.ts`: the Market plan's drawn inflation path) and `VALUE_SEED`
  (`store/plannerHomeStore.ts`: the apartment's drawn value) draw one path of a plan, not the worlds: fixed constants.
- `GAP_S` (at most a check a second), `MAX_ALERTS` (100) and `LATE_S` (60 s) are the alert service's system limits.
- The funds' CPI indexation and frozen years, the capital surtax's 2 %, betterment tax and Equity's `CAPITAL_RATE`
  are law; the movers' `NEWS_TOP` stays.

## Consequences
- At the defaults no number moves: fixtures recorded before DEF8 (`tests/fixtures/def8_*_before.json`) match
  Compare, Withdraw, Retire and the Market plan; `test_rates_scenario` compares results without their `used`.
- A user who changes a default sees it in every new plan and in a stored form's untyped fields at once; a typed
  value and a saved plan never move.
