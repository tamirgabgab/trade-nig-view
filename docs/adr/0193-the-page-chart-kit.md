# ADR 0193 — The page chart kit

- Status: Accepted (2026-12-19)
- Round: UT6 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-19, before UT6)". No number of a
  computation moved, and `app.db`'s schema is unchanged.

## Context
The charts outside the main chart are hand-made SVG, each with its own gutter, pointer and readout: some read the
point under the pointer above the plot, some only in a `<title>`, some not at all; none zooms or saves an image.
UT1 fixed one clipped axis by hand (`axisRoom`); the others still had a fixed gutter.

## Decisions
- **A hook and a frame, not a chart library:** `components/pageChart/usePageChart.ts` holds the x window, the
  pointer and the zoom over the chart's own x unit (an index, a day, a month, a year); `ChartFrame.tsx` draws the
  readout's line, Reset zoom and Download PNG, the SVG with the axes unclipped and the marks clipped to the plot,
  the crosshair under the marks and a zoom being dragged over them. Each chart keeps its own marks, colours and
  words, so the series drawn are the same arrays.
- **The charts** (the user's answer): `EquityChart` (with its underwater strip, so XY13's value and performance),
  `RollingChart`, the Planner's lead, worth, band, withdraw and rates charts, `MacroChart`, `LineChart` and the
  forward record's `RollingSharpe` take all of it; `FrontierChart` takes the axis, the readout (the portfolio
  nearest the pointer across) and the PNG, `RotationChart` the readout (the symbol pointed at or followed) and the
  PNG, neither the zoom. Compare, Distribution, Reliability and the volatility cone are unchanged.
- **Zoom** (the user's answer): a drag of 6 px or more across the plot shows that range; the wheel zooms around the
  pointer only with Ctrl (or ⌘) held, so a plain wheel still scrolls a page of stacked charts (the listener is
  not passive, to keep the browser's own zoom out). The value axis fits the points in the window and one either
  side (`around`); a reference level (100, 0) stays in it only while the whole is shown. A log scale's choice
  stays the whole run's. **Reset zoom** shows only while zoomed; a zoom is keyed by the domain it was made on, so
  new data shows its whole with no effect to reset it. A printed report (`controls={false}`) has no zoom and no
  buttons. The SVG keeps `touch-action: none`, as the research charts had: a drag on a touch screen zooms.
- **The readout** (the user's answer): a line of its own above the plot (nowrap, ellipsis, so its length never
  moves the plot), the date and every series' value through `format`, the last point without the pointer.
  `RollingSharpe` and the Planner's charts gain one; the others keep their text. Equity's scale selector and its
  reason sit on a row of their own under it (`controls`). The Planner's `<title>`s and hover columns stay.
- **The axis:** a value axis in a gutter is `axisRoom` of the labels of the window shown (`plot` may be a function
  of the window); the Planner's labels sit inside the plot over their grid lines, as before, so they never clip.
- **The PNG** (the user's answer): the SVG cloned with each element's computed paint inlined (no style sheet
  reaches an `<img>`), the pointer's marks (`data-png="skip"`) left out, drawn on a canvas at the screen's pixel
  ratio under the chart's title and a legend built from its `data-series` (each name once, its stroke or fill and
  dash), on `--color-bg`; `<Title>_<YYYY-MM-DD>.png`. A failure says so in a toast (and the notification centre).
- **No number moves:** `pageCharts.test.tsx` snapshots every word each chart writes on fixed data (its label, its
  readout, its ticks and titles, sorted) and was taken before the move; the only changes are the new readouts.

## Consequences
- A new page chart takes the hook and the frame and names its series with `data-series`.
- The guide's "Charts on the pages" section covers every chart's buttons (one pattern for Download PNG; Reset
  zoom is in `manual`, since the walk never zooms).
