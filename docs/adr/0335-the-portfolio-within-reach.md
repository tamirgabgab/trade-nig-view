# ADR 0335 — Today and Portfolio on every page, one line for the headline, and tables to Excel

- Status: Accepted (2027-01-02)
- Round: DP1, the first of Phase DP ([DP_PLAN.md](../DP_PLAN.md)). On ADR 0231 (the page chip), 0247 (the portfolio's tabs), 0253 (the headline), 0290 (the carried prices in one line), 0320 (the phone).
  Amends 0231: the chip no longer names Today and Portfolio. No number of the portfolio changes. `app.db` stays at version 21; the settings document goes from 8 to 9.

## Context
1. Portfolio had no button in view: under **More tabs** on the chart, and in the chip's menu only once another page was open. Today was in the chart's rail alone.
2. Above every tab of the Portfolio stood the same four large numbers, and in most tabs, under them, a copy of the same orange lines (a holding with no price, a carried price), before the tab's own subject.
3. The planner's and the agents' tables could be saved as CSV since LP; no table of the real portfolio could.
4. Today listed every transaction typed since the last look, a whole evening's typing one under the other.

## Decision (the user's, 2027-01-02)
- **Today and Portfolio stand after the views on every page but the chart.** The chart's bar has no room for two more words, so there the rail pins Portfolio beside Today. The settings'
  v9 adds it once to a rail saved before, after Today (last when Today was unpinned); a rail the user changes afterwards is left alone. `Alt+Shift+0` is Today, the tenth of the order the digits already had.
- **On those two pages the chip reads "More pages".** The switch already marks the page, and a second "Portfolio" beside it would say the same twice.
- **The headline is one line on seven tabs**: the value in shekels, the day, the start and what is held in percent, and the days of the closes. The shekels of the three are in the tooltips. Holdings and Performance, which
  are about these numbers, keep them large.
- **What is said of the numbers stands once, above the tabs.** The overview carries its own warnings (`LedgerHeadline.warnings`: the market's and the chosen accounts'), the same the allocation gives. A tab's
  list leaves out, word for word, what stands above it; when the overview fails nothing stands above and the tab says everything. The phone, a day's page and the chart's dialogs have no headline over them and
  keep their lines.
- **Nine tables have Download CSV and Copy for Excel**, by the rules the other files have: the rows on screen in their order, the API's names, full precision. The copy is the same table with tabs, with the same guard of a
  cell that starts like a formula. With **Hide amounts** on the numbers are still full, and the copy's message says so. Neither is on the phone.
- **Today shows the newest 5 typed transactions** and folds the rest.

## Limits
- Between Holdings or Performance and another tab, the tabs move by about 75 px, the headline's two heights.
- The chart still needs the rail or a key to reach Portfolio.
- The two words take one symbol's room from the market strip. On a window 1280 wide it holds three on a view and two beside the chip (Today, Portfolio and the other pages), so the third of the app's own list
  (the dollar) is not seen there; from 1366 three fit everywhere, and four from 1440 on a view.
- A sentence that differs by a word between the overview and a tab is shown twice. Both come from the same functions today, and a test holds the overview's equal to the allocation's.

## Tests
- `test_portfolio_is_pinned_to_a_saved_rail_once` and its twin in `settingsSync.test.ts`; the overview's warnings against the allocation's in `test_ledger_overview.py`.
- `Warnings.test.tsx`, `PortfolioPage.test.tsx` (one line, each warning once by account, all of them when the overview fails), `ledgerTables.test.ts`, `csv.test.ts`, `TodayPage.test.tsx`.
- Steps 2551 to 2555 in `e2e/demo-dp.spec.ts`: the two words, the one line, the lines once in all nine tabs, a file and the clipboard, and the fold of Today.
