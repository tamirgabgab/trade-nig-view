# ADR 0181 — One-line key values, a rail that scrolls in its cell, and headers that wrap

- Status: Accepted (2026-12-18)
- Round: UT1 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-18, before UT1)". Presentation only:
  no number, id or default moved. Builds on ADR 0105 (numbers on screen) and ADR 0073 (the shell).

## Context
A sweep of every view at 1280×800, 960×700 and 1920×1080 found text cut or wrapped where it should not be: KPI
values broken over two lines, the equity chart's left ticks clipped, the Strategy panel's section tabs on two rows,
long names covering the lessons table, the rail's last buttons over the bottom bar at 800 px, the Settings list cut
with no hint, a gap under the Watchlist on a tall window, and three pages that showed a bare button when empty.

## Decisions
- **A key value stays on one line.** `useFitLine` (`components/useFitLine.ts`) marks each `[data-line]` child whose
  `scrollWidth` exceeds its `clientWidth` with `data-fit="small"`, on every render and on resize. The CSS then
  steps it down one tier (16→14 px, a lead's 24→16 px, a Planner card's 24→16 px). A change or a count goes to the
  card's small line (`sub` / a caption), not into the value. One measured step, no font-fitting loop.
- **The equity chart's left room comes from its labels.** `axisRoom(labels, fontPx)` estimates the widest tick
  label's width (0.62 em a character, less for `,`, `.` and spaces) plus 8 px, scaled by the text size, instead of
  a fixed 56 px.
- **The rail scrolls inside its own cell** with no scrollbar. A scroller clips what sticks out, so its box reaches
  600 px (times the text scale) to the left, transparent and click-through (`pointer-events: none` on the box,
  `auto` on its buttons), and the buttons' left tooltips stay whole. Names and pins are UT2's.
- **Rows that scroll sideways rather than wrap:** the Strategy panel's sections (the current one scrolled into
  view) and every `Tabs` row (`overflow-x: auto`, `flex: none` tabs).
- **Headers that wrap rather than cut:** `PageHeader`'s actions (the `?` goes with them), the backtest header and the
  equity chart's head. The hover readout keeps one line with an ellipsis, so the chart does not jump on hover.
- **The Settings list** shows a thin inset shadow at its bottom while more sections are below.
- **The lessons table** pins its name column, wraps a name to at most two lines and puts the interval under the hit
  rate.
- **Empty pages** (Ranking, Relations, Paper agents) use `EmptyState` with the page's action; the focus moves to the
  new list's button after the first paper agent.

## Consequences
- `e2e/polish.spec.ts` holds each defect: it failed on the code before the round (checked with `git stash`).
- A merge with `main` the same day met XY8's own rail fix (`overflow-y: auto` for the Claude group's height); the
  reach above contains it, and `smoke.spec`'s no-page-overflow check still passes.
