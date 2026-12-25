# ADR 0268 — The portfolio's days, and the way to its value

- Status: Accepted (2026-12-25)
- Round: WV5 (`docs/WV_PLAN.md`). Builds on the ledger's returns (ADR [0191](0191-the-portfolio-value-and-returns.md)), the
  Decisions tab (ADR [0234](0234-did-the-decisions-add-value.md)) and the backtest's calendar (ADR
  [0075](0075-backtest-results.md)). `GET /api/ledger/decisions` has one new field, `way`. No calculated number moves, no
  `app.db` migration, no new dependency.

## Context
Performance drew the value as a line and gave three returns; it did not show which days and months made them. Decisions split the profit by
holding, not by cause: how much was put in, what the dollar did, what went to fees and tax. The user's answers before the round are in
`docs/WV_PLAN.md`.

## Decision
**A day's colour is its time-weighted return.** It is read from the growth the tab already has (`growth[t] / growth[t−1] − 1`), so a
deposit colours nothing, and the tooltip's amount is the value's move less what came in. A month under the squares compounds its own days.
Nothing new is asked of the server.

**A day a balance was typed is framed and unranked.** Between two balances a fund stands still, or follows its basket; the next balance puts
the whole gap into one day. It is a true part of the return and no day's work, so it has its colour and a frame, and is never the best or the
worst.

**Below half a hundredth of a percent a day is flat.** A management fee accrues on weekends too. Counting its trickle would open two
rows of red squares and call every Saturday a loss. A flat weekend is left out, and with no other weekend the calendar has five
rows; a flat weekday keeps an empty square and is not counted up or down.

**The way is by cause, and the table by holding.** Dividends and interest before tax, every fee in one step and every tax paid in another. The
table takes the withheld tax and the commission off each holding's own line. Two splits of one profit: `way()` leaves the prices as the
remainder, and a test holds its causes to the contributions and to the yearly costs on random ledgers.

**The chart goes on past the value.** The user chose the tax not paid yet as the last step, over a line beside the chart. The value stays
a bar of its own, so the number at the top of the page is still in the picture. The tax and the commissions are `/if-sold`'s
(`Desk.sell_all`, used by both), for every real account together: the tax of one account depends on the losses of the others. The notes of that tax (no CPI, no cost, a loss
bought again) are said with it (`Desk.sale_notes`). `/if-sold` and `/ledger/performance` count a transaction typed ahead, and Decisions does not
(RM11), so with one the numbers differ. A portfolio in shekels alone needs no dollar rate for it.

**One year of squares and one waterfall.** `YearSquares` draws the backtest's calendar and the portfolio's; `WaterfallChart` the Planner's way
to an end value and this one, with a total drawn from zero anywhere on the way.

- *Not chosen:* a calendar page of large days (a year is the question, and WV6 has the day's own page); shekels as the colour (the days after a
  deposit would all be the strong ones); the years one under the other; deposits and withdrawals as two steps.

## Consequences
- The sale of everything is computed for every period, and not only since the start.
- The last square and the headline's **Day's change** can differ: the headline takes each holding from its own last session.
- A click on a square does nothing until WV6 gives the day a page.
