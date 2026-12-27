# ADR 0281 — The Hindsight tab: amounts in, the best route out, row by row

- Status: Accepted (2026-12-27)
- Round: MX3a of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 (the search), 0280 (the replay), 0102 (the Planner's jobs), 0195
  (a result opens with its answer), 0255 (results that know their inputs) and 0254 (Hide amounts). No new dependency, no change of `app.db` or of any
  existing number; no Claude tool reads it.

## Context
MX1 and MX2 built the search and the day-by-day account, with no screen. This round gives them one: a seventh Planner tab, after Market.

Asked before building, the user chose: **cash that waits earns 0% at first** (2% before this), with a rate or the Bank of Israel's on demand; the result beside
an **equal split** and the **S&P 500**; a form that opens with **no stock**; only the **last form** kept, no saved plans yet; deposits typed in **shekels or
dollars**.

## Decisions
### One endpoint, mostly run as a job
`POST /api/planner/hindsight/job` (and the same at once, for scripts and tests) loads the prices, searches, runs the replay on the route and twice more for the two plain
ways. Every number on screen is the replay's. A run whose two calculations differ by more than rounding says so in a warning, on the user's own data and not only in the tests.

- **Exact** is shown when the replay reaches the search's bound. Otherwise the bound is shown; with whole shares there is none (ADR 0280), and the screen says so.
- **The end** is the last day with prices unless one is typed, and a later one is brought back to it.
- **Dollar deposits** are worth their own day's rate, and the results stay in shekels. Without the dollar's effect they all take the first day's rate.
- **At most 2,000 deposits**, counted inside the plan only.

### The plain ways buy on each deposit's own day
They wait for no decision, since that is what a person who does not choose does. So with one sum at the start the best route is never below the equal split, but a route that may
buy once a year can end below them, when its deposits wait long. The first version of the screen, the demo and the demo day said "never"; the review showed a case, and the words
and the checks were changed, not the numbers.

### The form
Money, Stocks and How often are open; Limits, Cash, Costs, and Tax, dollar and CPI are folded, each with what it holds beside its title. The request carries Settings' rates and loss
rules as they are now, so a change there marks the results as any other input does. What was confirmed of a stock in Income & tax goes with it, as in Market.

Nothing typed is guessed silently. A list of amounts shows how it was read; one that may be read two ways ("500,800,900"), a pasted third column and a list with no amounts are
refused, with the line or the row named.

### What was done, by date
Every action of the replay, and a row for each decision that did nothing: **Stayed in cash** when the route left money waiting past that day, **Kept** otherwise (hidden at first). A row
of waiting money says what the best stock did until the next decision, before costs and tax. In place of the plan's row a holding, **What each stock made**
adds up to the net profit with the cash's and the account's own rows; a holding's own profit is on its sale's row.

### Speed
The replay kept a list with an entry for every purchase. It now keeps the units by stock and day: an equal split of 60 stocks over 30 years, monthly, went from 45 s to 13 s, with
the same numbers. A usual plan (up to 20 stocks over 15 years) takes one to three seconds besides the first download of prices.

## What the review found
Twelve findings, all fixed, each with a test. The worst: a list with no amounts deposited a hidden 1,000 a month; the claim above; a number of times past the plan's end could fail the
run or refuse it; the tax ignored what was confirmed of a stock; typed amounts stayed readable under Hide amounts.

## How it is held
- The endpoint on the E2E bars: the steps, the stocks' rows and the last row all give the final sum; one stock held is the same all three ways and equals the search's own leg.
- The store: what the form opens with, every rhythm, every way a deposit changes, the pasted lines, and a damaged stored form.
- The screen in the browser: type, run, follow the rows, change an input, open the app again; accessibility, 2 decimals and Hide amounts with its results on screen.
- The demo's steps 2253 to 2257 as an E2E test, and 2258 on the user's own data in the demo day.

## Consequences
- MX3b draws the net money on every day: the replay has it, and the endpoint will send it then.
- *Left for later:* a graph of the deposits before a run (with MX5's comparison of deposit plans); named plans; half the spread, which is the same as a higher commission.
