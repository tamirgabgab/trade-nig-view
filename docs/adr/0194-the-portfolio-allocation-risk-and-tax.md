# ADR 0194 — The real portfolio's allocation, rebalancing plan, risk, income and tax

- Status: Accepted (2026-12-19)
- Rounds: XY14 and XY15 in one session (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before
  XY14 and XY15)". No number of a computation moved: the ledger's holdings, cost and value, the Planner, the paper
  accounts and `portfolio_risk` are as they were. `app.db` goes to schema version 8 (AB3, ADR 0176).

## Context
XY12 gave the ledger and XY13 its value each day. XY14 asks how it is spread against what the user wants and what it
would cost to move it there; XY15 how risky it is, what it paid and the tax it owes by year. Both read the same
positions on the last day, so they share one engine and one session.

## What was checked first
- **The lots.** `capital_gains.first_in` takes a sale's lots first in, first out; `book` already kept the lots with
  their shekel cost at the buy day's rate. A sale now returns its pieces (`book.Piece`), so the tax of a past sale and
  of a planned one are the same arithmetic.
- **The tax.** `capital_gains.taxable` is the Planner's real gain (the CPI for a shekel lot, the dollar for a dollar
  lot, a loss nominal, the Moses ruling); `settle` sets losses off within a year, against the year's dividends up to
  their 25% and forward only.
- **The risk.** `covariance.grid` (common days), `simple_returns`, `covariance.estimate` with Settings › Quant's
  estimator and `portfolio_risk.normal`/`historical`/`scenarios` (EWMA λ) are QB2's.
- **The dividends.** The calendar's dividends are Alpaca's only: a Tel Aviv symbol has none, so it is listed as not
  covered. The plan said Yahoo; corrected here.

## Decisions
- **Positions** (`app/ledger/allocation.py`): every real account's lines on the last day in shekels, as XY13's
  engine values them, so they add up to its last value: an account of securities gives each holding and its cash per
  currency; a fund gives its last value split by its basket (each member and the cash share) or one line. A Model
  portfolio is out. Only an account of securities trades (answer 3).
- **Groups** by one dimension the user picks (answer 1): holding, asset type and sector (the universe's `type` and
  `sector`, "Unclassified" when missing, answer 20), currency (a fund's foreign member counts `1 - h` in its
  currency, `h` the hedged share) and account. Cash is a group of its own, inside its currency in the currency
  dimension (answer 19). A fund named "Cash" is never the cash group.
- **Targets**: one set per dimension, one active, weights in percent that add up to 100 (±0.01, else 422). A held
  group with no target line has a target of 0.
- **The plan** (answers 4 to 8), a list to read, nothing sent: new money only or with sales. A group above its target
  sells from its tradable holdings, a symbol in several accounts first where the tax per shekel is lowest (exempt,
  then a loss, then the least tax), whole units. A sale's tax is its lots' pieces (`book.sell` on a copy) through
  `tax.taxable_ils`; an account's tax is the gains rate on its net (0 when exempt), withheld from its cash. The money
  to spend is the cash above the cash target where cash is a group, otherwise the new money and the proceeds; the
  groups below their target share it by their deficits, within a group by value, a holding target for a symbol not
  held buys it at its last close (never a pair). Units are whole and the fee `max(min, pct × amount)` fits inside the
  amount; one more unit goes where it is furthest below while the money allows. A trade below the smallest amount or
  whose fee is above the largest share is dropped and listed (answer 6, both conditions). A currency an account
  lacks is converted at the Bank of Israel's rate; in the currency dimension a buy is paid from the money to spend,
  converted, never from cash already in its currency. In the account dimension money never moves: it sells nothing
  and only an account's own money fills it. A plan with dollars and no Bank of Israel rate is refused.
- **Fees and exemption** per account in a side table `ledger_account_terms` (the minimum in the account's currency,
  a percent, and a flag that overrides the kind: study, provident, investment provident and pension funds are exempt
  by default, answer 10). The accounts table is unchanged.
- **The tax base** (answer 9): by the law by default (real gain), nominal in Settings › Portfolio.
- **Risk** (`app/ledger/risk.py`, answers 13 to 15): VaR and ES at Settings › Portfolio's level for a day, normal
  (with the estimator) and filtered historical, on each column's shekel returns over Settings › Quant's window, the
  ledger's weights the same as `portfolio_risk` takes (the test compares them to 1e-12). Cash in shekels is riskless,
  dollar cash moves with the dollar. A column with no bars, a dollar column with no rate, and while fewer than 60
  common returns remain the column whose removal leaves the most, are left out and listed. Component VaR per holding.
  Five warnings, each with its number against its threshold: one holding, one currency, one sector (not Cash, not
  Unclassified), one holding's share of the VaR, the five largest together.
- **Income and tax by year** (`app/ledger/income.py`, `app/ledger/tax.py`): dividends received gross, withheld and
  net by month and year in shekels; the dividends the calendar announces for the next year times today's units (a
  held symbol it does not cover is listed, priced or not); the capital-gains tax by year from the taxable accounts'
  sales, set off as the Planner does, with one manual loss carried from before the ledger (`ledger_carried_loss`),
  the dividend tax by currency (answer 12), marked "Estimated" with what it does not compute.
- **Storage**: `ledger_account_terms`, `ledger_targets` and `ledger_carried_loss`, migration 7 to 8, `app-v8.db`.
- **The API** (`app/api/ledger_allocation.py`): `GET /api/ledger/terms`, `PUT /api/ledger/accounts/{id}/terms`,
  `GET /api/ledger/allocation`, `PUT/DELETE /api/ledger/targets/{dimension}`, `POST /api/ledger/plan`,
  `GET /api/ledger/risk`, `GET /api/ledger/income`, `PUT/DELETE /api/ledger/carried-loss`. No Claude tool reads them
  (CLAUDE.md §10; XY16's switch).
- **Settings › Portfolio** (answer 18): the smallest trade, the largest fee share, the tax base, the VaR level and
  the five thresholds. The risk, income and plan requests send the saved settings first.
- **The screen**: three tabs, Allocation (by, the table, targets, the plan), Risk and Income & tax; a Fees & tax
  button for the account picked.

## Consequences
- The plan's tax ignores the year's earlier sales and the carried loss; the tax by year has them.
- The surtax, foreign losses set against foreign gains first, a substantial shareholder's 30%, the annual return a
  carried loss needs and the bank's own set-off during the year are not computed; the tab lists them. The plan does
  not count the bank's conversion spread.
- A Tel Aviv holding has no announced dividends until a calendar covers it.
