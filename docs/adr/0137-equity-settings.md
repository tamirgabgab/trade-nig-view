# ADR 0137 — Settings › Equity: a new Equity plan's, the chart panel's and the display's defaults (DEF9)

- Status: Accepted (2026-12-10). Round DEF9 of `docs/DEF_PLAN.md` (section 17); the user's answers are in "Answers
  (2026-12-10, before DEF9)". Builds on ADR 0107 (the Equity tab), 0109 to 0111 (the chart's Equity compare and its
  Sweep), 0113, 0114 and 0116 (the ESPP, the RSU and the Worlds), 0119 (the settings document), 0129 (a plan's
  dollar source), 0131 (a run records what it used) and 0138 (Settings › Planner, whose follow pattern this reuses).

## Context
The inventory (2026-12-10, on `741cc833`) found the ESPP's and the RSU's defaults in three places each (the API,
the lot engine as fractions, the store), the base's in two, the chart panel's 25 % and 47 % as literals beside
`CAPITAL_RATE` and `TOP_RATE`, the Sweep's 60 months back in the API only, the Worlds' runs, seed and block on DEF8's
constants with no setting, the income tax engine's assumed 2 % CPI as one module constant, the concentration line,
Real/Nominal and the opening view as component literals, and the salary's maximum 10,000,000 on the screen against
10¹⁰ in the API.

## Decision
- **One constant per value:** `app/models/equity.py` holds every Equity default once; the models, the lot engine,
  the endpoints and the layouts read it (`SWEEP_METRIC` lives with the layouts). An AST test
  (`tests/unit/test_calc.py`, DEF9's dictionary) fails on a copy of a gathered name, on a removed name
  (`ASSUMED_INFLATION`, `DEFAULT_MONTHS_BACK`) or on a literal default of the gathered fields. On the screen,
  `store/equitySettings.ts` is the one copy, checked against `openapi.json`; the Equity store's, the chart panel's
  and the Sweep's defaults and the forms' bounds are derived from it.
- **The document gains `equity`** (`Equity`: the base, the start, `espp`, `rsu`, `worlds`, `assumed_cpi_pct`,
  `add_to_market`, `compare`, `sweep`, `concentration_pct`, `values`, `open_view`), every field with today's value
  and the API's range (a 422 outside it). Nothing moved, so **`SCHEMA_VERSION` stays 3**; a version-3 document
  from before DEF9 reads with today's values (a test). Settings › Planner's fields do not change.
- **A request without worlds, seed, block or CPI takes Settings'**, and every run returns what it used
  (`used: EquityUsed`); the year's tax returns its `assumed_cpi_pct`. The screen sends them all from the form and
  from Settings, so a result on screen keeps what it was computed with and a change applies to the next run.
- **The Equity tab follows Settings › Equity** as the Planner's forms follow Settings › Planner (DEF8): a field
  holds Settings' value until one is typed (`follows`, stored with the plan); a plan stored before DEF9 follows with
  the fields at the app's default. The start year is kept as years back and the panel's rates as %, so a value goes
  through `toForm` / `toSettings` (a round-trip test). A stored plan's start is its own once the plan is read
  back: a start that followed years back would move a year every January. The stocks, the salary and the savings
  are never settings.
  **Reset inputs** (with Undo) puts every field back on Settings; one pair of **Save as my default** / **Reset to
  app default** a screen: the tab (base, start, ESPP, RSU, Worlds) and the chart panel (Compare and Sweep). Both
  plans' starts share one setting, so the tab saves one: the ESPP's, or the RSU's when only the RSU has a stock; the
  other plan's typed start stays its own. A value
  Settings does not take is not saved and says so.
- **The chart panel** takes Settings only when it first opens on a chart; a chart that opened one and a saved
  layout keep their own. A panel stored before DEF9 has no `months_back` and reads the app's 60, not Settings'.
- **The assumed CPI** is a setting (0–10 %, 2): `assumed(pct)` replaces `ASSUMED_INFLATION`, and `assumed_index`
  is `assumed(2)`. A known year never moves with it. The Worlds keep each world's own CPI: their request sends
  none and their `used` names none, so a Worlds result from before DEF9 is not stale.
- **Display:** the concentration line (1–50 %, or Off), Real or Nominal first, and the view the tab opens on (or the
  last one shown, kept in this browser under `chartlab.equity-view`, which Forget local layout state forgets).
- **A new Market plan** adds the Equity sales when `add_to_market` is on (a fresh plan, or Reset inputs); a saved
  plan keeps its own.
- **The dollar rate inside a Market run:** a Market plan with its own source sends it with the Equity deposits too
  (one source a run); a plan saved without one (before DEF5) keeps the Equity tab's, so its numbers stay.
- **The salary's maximum** is one constant, 1,000,000 ₪ a month, in the API and on the screen (checked against
  `openapi.json`); a stored larger salary is kept at the maximum, not thrown away.

## Defaults that can move a number, and what keeps old results
| Default | Moves | Keeps old results |
|---|---|---|
| ESPP's and RSU's terms, start, base (growth, points, insurance, index) | a new Equity plan | a field already typed; Settings' defaults are the values before DEF9 |
| Worlds' runs, seed, block, years, mode, method, mean, σ | a new Worlds run | the request names them; the defaults are DEF8's `WORLDS`, `WORLDS_SEED`, `BLOCK_MONTHS` |
| Assumed CPI | the tax table and a plan's years after the known ones | 2 % is the index before DEF9; a run returns the CPI it used |
| The panel's Compare and Sweep (discount, lookback, rates, amount, unit, net, months back, step, holding, metric) | a chart's first panel | a chart's panel and a saved layout keep their own; a stored panel reads 60 months |
| Add the Equity sales to Market | a new Market plan | a saved plan keeps its own |
| The Market plan's dollar source with the Equity deposits | a Market run that adds them | a plan saved before DEF5 keeps the Equity tab's |
| Salary's maximum | what a field and the API take | a larger stored salary is kept at the maximum |

The "before" fixtures (`tests/fixtures/def9_*_before.json`: a plan, the ESPP alone, the Worlds sent, from history and
by a model, Compare, Sweep, the tax table, a Market plan with the Equity deposits) were recorded on the code before
DEF9 and match at golden tolerance with every default (`tests/api/test_equity_defaults.py`).

## Consequences
- Every Equity default has one home; changing one is one edit, and a copy fails a test.
- The `espp_price` indicator's registry defaults (15 and 6) are not settings and do not change.
- The Worlds and the Sweep always run in the background, as before; they have no threshold of their own.
