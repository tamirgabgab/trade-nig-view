# Phase UI — Results you can trust at a glance, and the ledger easier to work with (plan)

- Status: **in progress**: UI1 (ADR 0255) done on 2026-12-24. Next: UI2, once the user asks for it (QW5 is done).
- Asked for by the user on 2026-12-24, after a review of the interface: three fixes and seven additions, in two rounds. None
  of them is in [QW_PLAN.md](QW_PLAN.md).
- The review ran the app on the E2E data with a sample ledger. The user's real data, the themes and Settings were not
  part of it.
- **No calculated number moves.** UI1 adds one value to a response: the Market plan's path in shekels of the first
  deposit's day.

## The findings and the additions

| # | What | Where | Round |
|---|---|---|---|
| 1 | An input changed after a run left the old results on screen with no sign of it: a deposit of ₪99,000 beside the result of ₪10,000 | Planner › Market, Apartment, Compare, Withdraw; the backtest | UI1 |
| 2 | A transaction cannot be edited, only deleted and typed again, and the list has no search or filter | Portfolio › Transactions | UI2 |
| 3 | With a strategy chosen, a click on Evaluate in the section menu marked Backtest | Strategy | UI1 |
| 4 | The results of Market and Apartment were tables only | Planner | UI1 |
| 5 | How much each headline number moved since the last run | Planner › Market, Apartment | UI1 |
| 6 | Long tables: 120 rows of deposits, 300 of a mortgage | Planner › Market, Apartment | UI1 |
| 7 | A jump between the sections of the long tabs: Holdings, Decisions, Income & tax | Portfolio | UI2 |
| 8 | An import fills Today with a line a transaction; one line that opens instead | Today | UI2 |
| 9 | Ready-made screens: near the year's high, unusual volume | Screener | UI2 |
| 10 | **Run backtest** looked like every other button of its form | Strategy | UI1 |

## Rounds

| Round | What | Needs |
|---|---|---|
| UI1 | The Planner and the Strategy tab: 1, 3, 4, 5, 6, 10 | — |
| UI2 | The Portfolio, Today and the Screener: 2, 7, 8, 9 | QW5 (done), which changed the same pages |

## UI1 — the user's answers (2026-12-24)
- **All six** items in one round.
- **Results of other inputs (1):** a line over them, dimmed numbers and a button that runs again, with Ctrl+Enter from any
  field. In the backtest only a change of its settings marks (the strategy, a cost, the capital, a date), not another symbol
  on the chart, and never a saved run.
- **The charts (4):** Market: the value against the deposits, with a line of the real value too. Apartment: the value, the
  loan and the net worth.
- **The difference (5):** both: from the previous run, and from a baseline the user keeps. The baseline is kept in the browser
  until it is replaced or cleared.
- **Long tables (6):** a row for each year, which opens to its months.

What "real" means on the new line follows the app's own rule: shekels of the first deposit's day, as in **Net value, real**,
not shekels of today.

## UI2 — before it starts
- Measure the tabs' heights again: QW4 and QW5 change those pages. (The review gave Apartment's results as 8,183 px; they are
  1,901 px, the rest is inside tables that scroll.)
- Ask the user, in Hebrew, what an edit of a transaction may change, and what happens to a sale, a split or a note that hangs
  on it.
- Declined by the user on 2026-12-24, not to be offered again: the tax withheld from a dividend typed as two fields (abroad
  and in Israel).
