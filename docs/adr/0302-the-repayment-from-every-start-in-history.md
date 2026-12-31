# ADR 0302 — The repayment from every start in history

- Status: Accepted (2026-12-31)
- Round: MG3 of Phase MG ([MG_PLAN.md](../MG_PLAN.md)). Builds on ADR 0300 (the fee and the bar), 0301 (the Mortgage tab), 0023 (every start in history) and 0232 (today's portfolio with its stand-ins). No change of `app.db`,
  no new dependency, no trade and nothing written. No number of another screen moves: Compare gets a histogram of the numbers it had.

## Context
MG2 answers with one number: the yearly return investing needs. MG3 puts it beside what happened: how often the money passed it, and how the bad starts ended. The rates of a mortgage differ from one time to another, and the
user asked for a sweep over the times, with a histogram.

The user chose (2026-12-31): a sweep of its own in Mortgage, and a histogram in Compare's **Run history**; a mix that is picked and today's portfolio; the start, the length and the Bank of Israel's rate as what is swept; loans
of one length in a sweep, where only the start moves; rates that move with the Bank of Israel's, with a switch; the fee computed at each start; shekels of the start's day or points of yearly return; and the same amount from each
track when tracks are compared.

## Decisions
### A loan moved in time
- **As much is left on the start's day as today, for as long, on a loan of the same age.** All of it runs on the months of that time: the rate, the CPI, the prices and the dollar. A start is refused unless all of them are known
  to its last payment, and the answer says why the one before the first and the one after the last cannot run.
- **A sweep per length:** the loan's own time left, and 5, 10, 15 and 20 years. A sweep of 10 years is of loans with 10 years left, never of a longer one stopped on the way.
- **The Bank of Israel's rate is known from 1994**, and a loan has the age of the one typed. A loan taken four years ago starts the sweep in 1998. The user's example, a loan from 1990 to 2010, cannot run.

### The rates of a start
- A rate that is not linked was as far above the Bank of Israel's rate on the day it was set as it is today. So were the average rates of the fee, each by the day it is of. **A loan taken before a fall of the rates pays the fee
  of one**; after a rise there is next to none.
- Prime follows by itself. **A linked rate is real, and stays as it is today to the end**, a variable one's too. The table of tracks and the rest of the tab move a linked variable rate with the Bank of Israel's at its change
  (ADR 0301); over a sweep that would take ten points of 1998 off a real rate and leave it at 0%.
- A rate moved below 0 is counted from there at its next change, and no month pays less than 0.
- **It is an estimate.** A long fixed rate moves less than a point for a point. With **The rates move with the Bank of Israel's** unticked every loan starts at today's rates.

### The money
- `POST /api/planner/mortgage/history` puts it into the Market tab's mix with its fees. `POST /api/ledger/mortgage-history/job` puts it into today's portfolio: its securities by their part today, brought back to it at every month's
  end since 2000, with the stand-ins of the Stress tab, no cash and no fees. It is under `/ledger`, so no Claude tool has it. The screen says that the holdings were chosen knowing how they did.
- The money is new also where the tab takes it from a holding: the tax of a sale today says nothing of a sale in 2003.
- A random fill is drawn for each start alone, and is the same for both ways of repaying, so a start's number does not depend on which others ran.
- It takes seconds (780 starts of four lengths: 11 seconds), so the page runs it as a job; a new sweep stops the one before.

### Two measures that can disagree
- **Investing ahead** is what it leaves above repaying, in shekels of the start's day. **Points** are the yearly return the money made, less the one it needed on the same months.
- They are not two views of one number. The return needed is a constant one. In history the payments saved are invested later, at the prices of their own months: after a fall they buy cheap. Measured on the monthly S&P 500 of
  1992 to 2026 (a fixed 4.8%, dividends of 2% a year, no tax):

  | Length | Starts | The two disagree |
  |---|---|---|
  | 5 years | 360 | 11% |
  | 10 years | 300 | 17% |
  | 15 years | 240 | 17% |
  | 20 years | 180 | 24% |

  In those of 20 years the money passed its needed return by 0.7 to 4.6 points, and still left ₪2,000 to ₪141,000 less on ₪100,000.
- So the screen opens on shekels, which are what was left, and counts the starts that disagree. A constant return that leaves the same as history did was considered, and is not there for a large loss.

### The histogram
- All the starts, then the thirds of them by the Bank of Israel's rate on their day. No thirds when the rate never moved. It is the Planner's histogram with its handles, which open at 0 and at the right end: its first sentence is how
  often investing won.
- **Separate loans** is beside it: two starts a month apart are nearly the same years, and since 1998 there is hardly more than one separate loan of 20 years.
- In Compare the chart and its three measures are one component, for the simulated worlds and for the starts.

### Which track to repay first
- The same amount to each track by itself, or all of one that has less left: its fee, and the return investing needs against it at the Bank of Israel's rate assumed and a point below and above it. The highest is the one to repay
  first. A row is the tab's own answer with that track picked and that rate typed.
- An average rate that is typed is the picked track's; the others take the published ones. When a holding is the money and is not enough for a track, its return is empty and the row stays.

## Tests
- One start against a scalar model, lot by lot and month by month, with every fee, at three times; and on a market that grows evenly the sweep is ADR 0300's formula, on every kind of track, linked, variable and below 0 included.
- At its bar the two ways end equal. Where the loan was it is as typed. Nothing after the last payment, and no price before the repayment, is read.
- Each row of the tracks is the answer of the tab for it, at each rate.
- The portfolio's path: the weights of today at every month's end, a security that joins later, and that nothing of it is in a Claude tool.
- `e2e/demo-mg.spec.ts` (steps 2390 to 2396) and the demo day's 2399 on the real portfolio.

## Left out
A repayment split between tracks; more than one repayment; the way the dollar or a tax of another year would have changed the sale of a holding; refinancing (MG4).
