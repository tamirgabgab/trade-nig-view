# ADR 0093 — Israel's rates and inflation over time, and a rate and inflation scenario in the Planner

- Status: Accepted (2026-12-03)

## Context
Phase M (`docs/PHASE_M_PLAN.md`), rounds M2 and M3, done in one session by the user's decision. M2: Markets → Israel
shows only today's values of the Bank of Israel (BoI) rate, inflation and USD/ILS; the user wants their history and
the real rate. M3: the Planner reads the CPI and the BoI rate in many places (the mortgage tracks, CPI-linked
deposits and withdrawals, the real-gain tax's indexation, the real values, the simulated worlds, the windows of
history); the user wants a path other than history, and a proof that every reader takes it. The user's answers
(PHASE_M_PLAN, questions 3 and 4, and the session's questions) fix the choices below.

## Decision

### M2 — Israel over time
- **Small charts only** (question 3): each series (the BoI rate, inflation over 12 months, the monthly CPI change,
  USD/ILS, the new mortgages' fixed rates, linked and unlinked) on a small chart in Markets → Israel with a range.
  The macro series are not chart symbols: nothing in the data layer, the chart or the rule editor changes.
- **When a CPI is known**: the CBS publishes month m's CPI on the 15th of m + 1 at 18:30; the rule is one date for
  every month, **the 16th** of m + 1 (`app/macro/derived.py`, `KNOWN_DAY`). A value on day t uses only the prints
  known on t.
- **The real rate** on day t is the BoI rate in effect on t minus the inflation over 12 months of the last CPI known
  on t, a plain difference in percentage points (not the Fisher ratio; superseded by ADR 0102: the Fisher ratio). A
  step series on the days either changes. A property test proves no value moves when a later print is changed.
- Only the existing BoI series; no new series code.

### M3 — The scenario
- **Both forms** (question 4): steps (a BoI rate and a yearly inflation from month N on, a level until the next
  step, the first at month 0) or a period of history from a month (1994 on) moved to the plan's first day.
- **The seam.** `cpi_path(spec, first, last, macro, *, anchor, cover)` (`app/planner/data.py`) is the one place
  every reader of the CPI or the BoI rate asks; with `InflationSpec.scenario` it returns the scenario's path
  (`app/planner/rates_path.py`), a `CpiPath` that now carries a `rate` beside the CPI. `home_series` takes the
  apartment's BoI rate from it; a simulated world takes it as `WorldSpec.path` (the same path in every world, said
  in a warning; the panel has neither the CPI nor the rate). A structural test (`tests/api/test_rates_scenario.py`)
  lists every function allowed to read the macro CPI or rate directly, and a discriminating test runs every
  recorded baseline case twice: history plus the flat scenario {0.25%, 0%} must equal the assumed model at 0% and
  0.25%, which fails for any reader that bypasses the path.
- **Anchoring.** The path lives on the month dates of its anchor (the plan's first day, a window's, a world's), so
  the scenario starts again with each window. Withdraw on a plan handed over from the Market tab continues the
  plan's scenario from the plan's first day, in its one run and in its simulated worlds alike; its windows of
  history (Study) start it again on each window's first day, as every window does. The past (an apartment bought before the plan's first day, Withdraw's
  existing mortgage via `home_cost`) stays on history.
- **A period's levels**: the CPI as the period's ratios (100 · I_{p+k} / I_p) and the BoI rate as it was on each of
  its months' first days, so the period's real rate is kept, at the price of a jump from today's rate in its first
  month. It must reach the plan's end (`cover`: the sale, not the longest track; a schedule past the sale holds the
  last values flat with the usual warning), or it is refused with a message ("The period from YYYY-MM covers N
  months, the plan M"): nothing is assumed.
- **The rates entered follow.** The fixed and variable rates typed are today's quotes. With a scenario a track that
  is neither prime nor CPI-linked takes its rate plus the scenario's rate on the purchase day minus the last
  published BoI rate, in every run: the Apartment tab, Compare, and its windows and worlds unless Compare's
  "follow the rates" box is cleared, as without a scenario. Prime follows by itself; a linked track keeps a real
  rate. Withdraw's loan exists already and does not follow. The published rate is read only when a track can
  follow, so a steps scenario with no such track needs no macro data.
- **Replaces** the Inflation choice and every apartment's rate mode (the apartment's select shows "From the
  scenario", disabled). It is kept in the form (local storage, saved plans) and sent by every request builder.
- **The UI**: a checkbox "Use a rate and inflation scenario" under the Inflation section rather than a third
  option of the Index select, because the scenario replaces the rate too, not only the index; its first step is
  filled from today's BoI rate and inflation. Compare runs the plan again without it and shows both side by side,
  with the scenario's rate and CPI against history's on small charts (`POST /api/planner/rates-path`, to the
  comparison's last day; drawn without history when history cannot be read). A run without the scenario that
  fails (e.g. history before 1994) leaves the comparison on screen, with the reason.
- **With no scenario nothing changes**: the baseline test (`test_planner_baseline.py`, recorded before M3 in
  1c98040) compares every Planner answer with the recorded one.

## Consequences
- A new reader of the CPI or the rate must go through `cpi_path` or be added to the structural test's list with a
  reason.
- Mutation checks: the meaningful mutations (a reader on history with a scenario on, a world off the path, a track
  that does not follow) fail the tests. Putting the CPI or the rate back in a world's panel with a scenario on is
  not caught on the E2E data: the world reads the path, not the panel's columns, so the result is the same; the
  panel only stays smaller.
- A period near today is refused for a long plan: the CPI's data ends where it ends.
