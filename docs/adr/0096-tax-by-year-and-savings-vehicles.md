# ADR 0096 — The tax by year, and the savings vehicles beside the market account

- Status: Accepted (2026-12-04)

## Context
Phase M (`docs/PHASE_M_PLAN.md`), rounds M4 and M5, done in one session by the user's decision. M4: the Market tab
taxed a plan once, when everything is sold; the user wants the tax as the law takes it, year by year, with losses
set off and carried. M5: the user wants the same deposits in a study fund and an investment provident fund beside
the market account. The user's answers to the session's questions (16 in all, PHASE_M_PLAN questions 5 and 6 among
them) fix the choices below. Without a new choice no existing number changes; the baselines guard this.

## Decision

### M4 — Tax by year
- **A choice, default at the end** (`TaxesIn.timing`: `end` or `yearly`). Taxed every year, `app/planner/tax_years`
  keeps FIFO lots per asset; each year's sales (the monthly fee sales, a rebalance, the year's own tax sale) are
  taxed on its last month end. The tax is paid once a year by selling the same share of every asset; that share is
  found by Illinois regula falsi (`ROOT_STEPS`, `ROOT_OVERPAY`, `ROOT_WIDTH`), since its own sale has gains.
- **The law's order** (`app/planner/capital_gains`): a piece's taxable result is its real gain, never turned into a
  loss by the index; a loss is nominal; a year's net loss is set first against the same year's dividends taxed at no
  more than 25 % (section 92(a)(4), returning their tax), then carried, not indexed, against later capital gains only.
- **"By the law"** (a new `TaxBase.LAW`): a shekel asset's cost is indexed by the CPI and a dollar asset's by
  USD/ILS (the Moses ruling, Circular 10/2025), with the caps above. The index comes only from `cpi_path` (ADR 0093).
- **Foreign tax**: a per-asset `withheld_abroad_pct` (default 0) is credited against Israel's dividend tax, up to it.
- **A deposit's row**, taxed every year, is its shares of the account, bought at the account's value when it joins
  (a tax sale or a rebalance mixes the lots), so the rows sum to the account.
- **Rebalance** to the weights every year: optional, and only with the tax by year (422 otherwise).
- **Tax shield** (the user's request): a checkbox for the simple version, tax = rate × gain even when negative. Said
  on screen not to be the law.
- **Reach**: the Market tab (a *Tax by year* table with its CSV), Compare (run, windows, worlds) and the handover to
  Withdraw, which takes the lots after the last year's tax and the loss carried (`Plan.carried`); no tax twice.
- Every simplification is a line on screen (`tax_notes`), only when its choice is made. The statute was not read; its
  rules are cited from the Tax Authority's circulars and forms (the learn page *Tax by year*).

### M5 — The savings vehicles
- **Three only**: the market account, an employee's study fund and an investment provident fund, on the same
  deposits, mix and buy prices (each part is run by `run_market` with the account's fills and days), rebalanced
  when the account is. Nothing is taxed inside a fund; a tax withheld abroad is paid.
- **Ceilings**: 2026's presets (18,854 and 83,641), moved by the plan's CPI from 2026-01-01 (the law froze them for
  2025-2027; the model moves them and says so). A plan that does not reach 2026 draws its CPI to that day through
  `cpi_path`. A year's deposits fill its ceiling first come, first in; a crossing deposit is split on its day.
- **Tax at the end**, on what a fund gives back less what was put in (so its fees lower it): a study fund's part
  above the ceiling on the nominal gain (unverified), a provident fund as a lump sum on the real gain, as an annuity
  none. A provident fund's money above its ceiling waits in the market account with its fees and taxes.
- **Fees**: the published averages, 0.55 % and 0.64 % a year. Ceilings and rates are editable on screen; the form's
  defaults are checked against the backend's request defaults in the OpenAPI document.
- **Display**: a *Savings vehicles* section in the Market tab, a table with its CSV (no chart: the table's
  "Against the account" column says what each one makes).
- Every number carries its source and read date in `app/planner/vehicles.FACTS`, the docstring and the learn page
  *Savings vehicles*; two are marked unverified (the provident fund's 83,641 against an official 81,711, and the
  nominal gain above a study fund's ceiling).

## Consequences
- A plan taxed every year runs about twice as slowly in Compare's simulated worlds (200 worlds: 4.8 s against 2.4 s).
- Tests: hand cases from the circulars, a scalar golden model of the year, properties (the yearly tax is never
  negative in total, and equals the end tax without sales before the end and without a loss), the three vehicles
  equal without tax and fees, hand cases of each vehicle's tax, and the API.
- Not modelled: the surtax, a foreign loss set first against foreign gains, a substantial shareholder's 30 %, the
  annual return a carried loss needs, the self-employed's study fund, and the pension itself.
