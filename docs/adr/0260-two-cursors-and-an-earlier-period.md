# ADR 0260 — Two cursors on the chart, and an earlier period of a symbol over it

- Status: Accepted (2026-12-25)
- Round: WV2 (`docs/WV_PLAN.md`). Builds on ADR [0251](0251-price-alerts-as-lines-on-the-chart.md) (a line dragged on the chart) and on the
  compared symbols. No calculated number moves, no `app.db` migration, no new route, no new dependency.

## Context
The Data window read one bar, so the difference between two was done in the head. Compare lines different symbols up on the same
dates; nothing put a symbol's own past over its present. The user's answers before the round: the table is in the Data window; the
cursors stay on their dates when the symbol or the interval changes; periods are lined up by trading session, on the main chart,
picked by a year, from A over B, or by exact dates, two at most; past the chart's last bar the old line goes on, dashed.

## Decision
**A cursor is a time, not a bar.** `cursorStore` holds A and B as a day or an instant, one pair for the app, for the session. Each
chart finds its own bar for them (`barHolding`): a day is matched to the exchange's day, so a daily bar of Tel Aviv does not
become New York's day before, and an instant to the bar that holds it. **A over B** takes the times of the two bars the cursors
stand on, not the cursors' own, so the line starts where the cursor is seen. A closed day stands on the bar
before it; a time outside the bars (before the history, or past a replay's bar) draws nothing, and the Data window says so.

**Both are read from the chart's own bars.** The table's values are those the chart and its indicators already hold. An earlier period is
a slice of the same list (`periodSpan`), so ADJ, ETH, the line source, a live price and the cut of a replay are the chart's with no
second request that could disagree. Its older pages are loaded by the pager the chart has until the period is in or a page fails. How far
back a start is, in bars, is read from how close the loaded ones stand (`inReach`): one more than 100,000 bars back is not loaded at all,
and the dialog does not offer its year.

**The nth bar stands on the nth bar.** The first bar from the period's first day is drawn on the first bar from the day it is drawn from.
A holiday is no gap, and nothing is interpolated.

**Its height is the chart's price:** `old[k] × chart[over] / old[0]`. The line starts on the chart's own price and its distance from it is the
difference in return, on the normal, the logarithmic, the percent and the indexed scale alike, without forcing one of them. The legend gives
the old bar's real date and the two changes, never the scaled price.

**Dashed past the last bar.** What came next that time is drawn in the room to the right (30 bars at most are kept free for it), in another stroke. The
guide says it is no forecast. In a replay the list ends at the replay's bar, so the line does too when the two overlap.

**One owner for what is dragged.** `DrawingManager` asks the surface's `grips` in order (the cursors, then the alerts' lines): one `PaneGrip` takes the
pointer, so a drag moves one thing and the chart does not pan. A drag that is given up goes back to the time it began on, as older bars may have
loaded under it. Locking the drawings locks the alerts' lines and not the cursors, which are not kept.

**Kept where Compare is kept:** a period belongs to the chart, in its layout (`LayoutChart.periods`, left out while empty, so older layouts are
as they were). The cursors are not kept over a reload, as Find's condition is not.

- *Not chosen:* a percent axis of its own for the period (two axes that move apart); lining up by the calendar date (weekends and
  holidays fall apart after a week); an endpoint for the old bars (a second reading of the same data); more than two periods (four lines with
  Compare's three were already hard to tell apart, so the two caps stay apart); a cursor on the time axis alone (a drag has to be found).

## The top bar
With a run's chip in it, the bar was wider than a 1,280 px window: the layout's name lay 32 px over the bell, and at 1,500 px a button was
outside the window. On the chart below 1,680 px the chip shows its share alone (its name is in its tooltip and its accessible
name), and the layout's name shortens inside its own room. A test walks 1,280 to 1,920 px with a short name, a long one, and a run.

## Consequences
- `ChartSurface.alertLines` is `grips`. Something else to drag over the chart joins that list.
- **Known limits:** on intraday bars a half day has fewer bars, so after one the hour of the two drifts. The scaled line is not a price the
  symbol traded at. A period on seconds or minutes from years ago is not reached (100,000 bars). Under 1,200 px, a run in the bar still leaves the layout's
  button too little room.
