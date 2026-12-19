# ADR 0196 — The navigator under the chart

- Status: Accepted (2026-12-19)
- Round: UT8 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-19, before UT8)". No number of a
  computation moved, and `app.db`'s schema is unchanged (the new setting rides in the settings' JSON).

## Context
Zoomed in to a few weeks of bars, the chart says nothing about where those weeks sit in the history loaded, and the
way back is a long drag or `Alt+R`.

## Decisions
- **A strip under the main chart** (`components/ChartNavigator.tsx`), 40 px: every bar the chart has as a line of
  closes (`navigatorMath.outline`, at most 600 points, each bucket by its last close) and the visible logical range
  as a box. It is React and SVG beside the canvas, not on it: it reads the range through
  `ChartEngine.onVisibleRangeChange` and sets it with `setVisibleRange`, so only `src/chart/` still imports
  Lightweight Charts. It subscribes itself, so a scroll renders the strip, not the whole chart area.
- **What a pointer does:** a drag of the box moves the window, its width kept; a drag of an edge (handles of
  `min(8px, 30%)` of the box, so a narrow box keeps its middle for moving) moves that edge, never narrower than 10 bars; a press beside the box centres the window there and the drag goes
  on from it. A window keeps its left edge at the first bar and at most half of itself past the last
  (`clampWindow`). The box is a `slider` ("Visible bars"): `←` `→` a quarter of its width, `Home`, `End` (the
  chart's own scroll to the latest).
- **The whole history** (the user's answer) is the bars loaded: a window that reaches the left edge triggers the
  chart's own loading of older bars (`LOAD_OLDER_THRESHOLD`), and the strip grows. Nothing is fetched up front.
  A drag held through that load notices the first bar's time change and goes on from its last window shifted by
  the bars prepended, not from the engine's range, which may not have moved yet.
- **Replay** (the user's answer): the strip draws the bars the chart is given, which end at the replay's cursor, so
  it never shows a bar after it.
- **The dates** (the user's answer): the box's first and last bars' times, by `formatBarTime` in the display time
  zone, as one label beside the box on the side with room (inside a box wider than half the strip), shown while
  the pointer is over the strip, while dragging, or with the box focused.
- **Where:** one per chart, not on a grid's small charts; on by default (the user's answer), Settings › Chart ›
  **Navigator under the chart** (`chart.navigator`). In a grid with time sync, a drag in the strip leads like a
  drag on the chart (the pointer moves inside the chart's area). The strip takes the area's bottom: the area sets
  `--navigator-height` (40 px) while it shows, and the overlays placed from the bottom (the replay bar, the
  older-bars pill, the latest button) add it to their `bottom`.

## Consequences
- The test engine keeps a set of range listeners, as the real one does, since the chart area and its navigator
  both listen.
- Every screenshot of the main chart in the guide shows the strip.
- The strip spans the chart's whole width, under the price axis too: its x is the history, not the time axis.
