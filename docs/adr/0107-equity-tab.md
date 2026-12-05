# ADR 0107 — The employer's stock and the Planner's Equity tab (ES2)

- Status: Accepted (2026-12-05).

## Context
Phase ES needs to know the employee's employer's stocks (one for the ESPP, one for the RSUs, maybe the same) and the
salary whose marginal rate taxes a section 102 sale's work part. ES1 (ADR 0106) gave the engine, backend only. ES2
puts the inputs on screen and marks the stocks wherever a symbol is listed.

## Decision
- **A store of its own** (`frontend/src/store/equityStore.ts`, `localStorage` key `chartlab.equity`): `espp`, `rsu`
  (symbol ids or null), the gross monthly `salary`, its `growthPct` and the credit `points` (2.25). Not part of the
  Planner's options A and B nor of its saved scenarios: an employee has one employer. A stored value of the wrong
  kind, or outside the fields' bounds, reads as the default. Phase DEF moves it to `app.db`.
- **The Planner's Equity tab** (`PlannerEquity.tsx`): the two stocks (any symbol the app has, matched whatever the
  case, applied on Enter or when the field is left, so a half-typed ticker is never marked; refused while the
  app's symbols have not loaded; Clear), the salary, and
  the year's tax for a **Tax year** from 2022 to four years ahead (this year by default; this year's salary grown to
  it), asked once the typing stops (300 ms). The gross salary is the taxable income, as ES1 decided.
- **`POST /api/planner/income-tax`** (`app/api/income_tax.py`): the year's taxable salary, the year (from 2022, the first
  table) and the points →
  ES1's `year_tax` parts, the net, whether the assumed 2% CPI moved the amounts, `verified`, and
  the marginal rate: `added_tax` of 1,000 ₪ paid in one month over 1,000 (surtax and insurance included).
- **The badge** (`EquityBadge.tsx`): "ESPP", "RSU", or one "ESPP·RSU" when the two are the same symbol, beside the
  ticker in the watchlist, the symbol card and the chart's legend, in the shape of the Synthetic badge.
- **A watchlist row's menu** sets either stock ("Set as the ESPP stock", "Set as the RSU stock"), or clears the one
  already set ("Clear the ESPP stock").
- The tax line says "Not verified" while ES1's tables are `verified=False` and, after 2026, that the assumed 2% CPI
  moves National Insurance's limits (from 2027) and the tax amounts (from 2028).

## Consequences
- ES3a's "From my salary" and ES3/ES4 read the salary and the stocks from the store and the marginal rate from the
  endpoint (or `added_tax` in the backend).
- The guide's Planner chapter has an Equity section and a screenshot; `controls.json` lists the new controls.
