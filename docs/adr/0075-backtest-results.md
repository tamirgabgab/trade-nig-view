# ADR 0075 — Look and feel III: the backtest results open on the key numbers (G3)

- Status: Accepted (2026-12-01)

## Context
A backtest's results opened on a chart and a long table: the five numbers a run is judged by sat among sixteen rows,
the equity used a linear axis even when it hid a strategy's whole history under a line, the drawdown had its own
chart, and the returns were by month only (`docs/DESIGN_PLAN.md`, Phase G). The user's answers (2026-12-01, recorded
in the plan): one KPI strip (B), one equity chart with a log scale by a stated rule and a selector (A), a thin
drawdown strip (A), a day calendar for runs up to two years (A), and the Strategy tab's table unchanged.

## Decision
- **A KPI strip** (`KpiStrip`, "Key numbers") over every run tab: net profit at 20 px, net annual return, Sharpe,
  max drawdown and trades at 16 px, each with buy-and-hold under it. The rows and their formatters are
  `MetricsTable`'s own (`metricRows.ts`), so a value reads the same in both; no new number is derived. Its height is
  measured (`useBoxHeight`), not assumed, and the panel's minimum height includes it.
- **The equity** is one chart with a "Scale" select: Auto (the default), Linear or Log. Auto is log when both curves
  stay positive and, on a linear axis, the strategy's own range would fill under a quarter of the plot
  (`autoLog`); the line beside the select says which rule applied. A log axis is labelled 1-2-5 a decade, or by
  decades, by `logTicks`. Log is refused while an equity reaches zero, and the line says so.
- **The drawdown** is a strip of 18 % of the chart's height: the strategy's lightly filled, buy-and-hold's as a muted
  line, only the deepest tick labelled.
- **Monthly becomes Calendar** (the tab's id stays `monthly`): the month table as before, and for runs of at most 504
  sessions on daily or intraday bars a row of weeks per year (`DayCalendar`), each square a session's net return,
  full colour at 3 %. Past 504 sessions a note says why the squares are missing. A day's return is its last equity
  over the previous day's last (the capital for the first): the rule of the engine's `_by_period`. The days come
  from the backend: `BacktestResponse.days`, each row's day by `row_days` (an intraday bar's session, a weekly bar's
  last trading day), the same list the months are built from. A test compounds a real 1h run's days to its months
  (12 decimals).
- **A replay's cut** keeps the previous result on screen only while an earlier cut of the same backtest loads
  (`earlierCut`, the queries compared by `hashKey`); a later cut never shows behind an earlier one.
- **The month cells' tint** stops at 55 % of the colour, so their text keeps 4.5:1 in every theme (axe now scans the
  Calendar tab).
- Kept: the Symbols, Portfolio, Sectors and Screener tabs, the measured-spread note, E6's note and the Strategy tab's
  table.

## Verified
- Unit: the KPI strings equal the Performance table's; `autoLog`, `logTicks`, `dayReturns` (weekdays before 1970
  included) and `earlierCut`; the Scale select and its reason; the Calendar with and without days.
- API: `days` has one entry per equity row and matches `row_days`.
- No numeric result changed: the backtest responses and the panel's text on every run tab and the Strategy tab were
  captured before the change and compared after; the only difference is the new `days` list.
- E2E: the strategy specs read the KPI strip, the Calendar and the Scale; axe scans the Calendar with its days.

## Consequences
- A run is read from one strip; the axis says why it is log; short runs show their days.
- The response grows by one integer per equity row.

## Alternatives considered
- **Two KPI rows (strategy, then buy-and-hold):** rejected for one strip with buy-and-hold under each value (B).
- **Two equity charts (linear and log):** rejected for one chart with a stated rule and a selector (A).
- **Deriving the days in the frontend from the bars' times:** rejected; the chart's bars are paged and a week's day
  is the engine's rule, so the backend sends the days it already uses for the months.
