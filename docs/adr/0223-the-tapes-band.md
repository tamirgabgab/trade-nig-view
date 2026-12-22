# ADR 0223 — The chart's backgrounds fixed: the tape's band, the cap, a soft Ghost

- Status: Accepted (2026-12-22)
- Round: ER1 (`docs/DESIGN_PLAN.md`, Phase ER); refines ADR 0015 (the backdrop beneath the transparent canvas). No
  setting, token or number changes. No new dependency.

## Context
The review of Phase ER found the Ticker tape drawn across the whole chart at 86 % of its height (ER-F1): over the
volume bars, under the price scale's labels, and once per chart in a grid of four. Gradient (9 %) and the drifting
candles (10 %, 10 px wide) were nearly invisible, while Ghost read as a second series although it is the whole
history stretched to the chart's width, not on its time axis (ER-F2).

## Decision
- **A band for the tape.** `ChartEngine.setTapeBand(px)` keeps that many CSS px free at the bottom of the price pane:
  the price scale's bottom margin and the volume's margins move up by the band's share of the pane (capped at 20 %),
  computed again when the pane's height changes, so the band keeps its pixels. `tapeArea()` gives the band (the
  plot's width, left of the price scale, its top and height, under the same cap). The animated backdrop clips the
  tape to that rect and centres it in it: 22 px, a 12 px font.
- **One tape in a grid.** Only the active chart's backdrop gets its engine; the others draw no tape and keep no band.
  The band goes back to the bars when the tape stops: a replay, another background, another active chart, the chart
  removed (`setTapeBand` after `dispose()` does nothing, since React runs a removed tree's cleanups parent first).
- **A still frame follows** the chart's size (a ResizeObserver on the canvas), its panes (`onPaneLayout`) and the
  quotes, so reduced motion keeps the tape in its band.
- **The cap, 12 %**, for every background (Q2): Gradient's accent and the aurora at 12 %, the candles at 12 % and twice
  as large (18 of them, 20 px bodies) rather than stronger.
- **Ghost stays** (Q8), fainter (6 %) and blurred 3 px, and Settings › Appearance says under the select that it is
  decorative: the whole history, not on the time axis. The Ticker's line says one tape, on the active chart, under
  the volume.

## Consequences
- With the Ticker on, the bars and the volume of the active chart lose 22 px of height; the other charts of a grid
  keep theirs.
- `e2e/backdrops.spec.ts` reads the tape's pixels at 960 and 1440 px, with one chart and with four: never right of the
  plot, never above the band, no volume in the band; one tape, moving with the active chart; a still tape after an
  indicator pane opens and before a wider price scale; no tape in a replay, even before Play; no error when the
  grid goes back to one chart. The walkthrough `e2e/demo-er.spec.ts` shows it.

## Alternatives considered
- **The tape on top of the chart, under the time axis:** no margins to move, but it covers the newest bars' wicks.
- **A tape on every chart of a grid:** four moving lines in one view is noise; the user chose the active chart only.
- **Dropping Ghost:** the user kept it, softened.
