# ADR 0235 — A chart's own background, a snapshot with it, and the replay's watermark

- Status: Accepted (2026-12-22)
- Round: ER5 (`docs/DESIGN_PLAN.md`, Phase ER; A3, A6, A7); amends ADR 0015 (snapshots without the backdrop) and
  extends ADR 0223 (the backgrounds) and UX11 (a small chart has no watermark). A layout field, no settings change,
  no `app.db` change, no new dependency.

## Context
Settings › Appearance gives every chart the same background, so a grid of four looks like one chart four times (A6).
A snapshot left the background out (ADR 0015): the PNG shows the bars on the theme's plain colour, unlike the screen
(A7). And in a bar replay the watermark still named the symbol and interval, so a screenshot of a replay did not say
it was the past (A3).

## Decision
- **A chart's own background** (the user's answer A): the chart's right-click menu has **Background of this chart…**,
  a dialog with Settings' gallery and **As in Settings** first. It is in the menu with one chart alone too (the
  user's answer). The choice is `backdrop` on the layout's chart (`LayoutChart.backdrop`, left out when null, so old
  layouts read and write byte for byte), and the chart store's `backdrop` (null: Settings'). One resolver in
  `ChartArea`, `own ?? Settings'`, feeds the backdrop, the ghost's weekly history and the Regime tint.
  - A new chart of a grid starts with none; **Save as default chart** does not carry it; changing it is not an undo
    step (like the chart type).
  - **Dim**, **Blur**, the picture of **My image** and **Market pulse** stay Settings' for every chart; the Ticker tape
    stays on the active chart only (ADR 0223). **My image** with no picture stored says where to add one.
  - `useChartSetting` read a null of a non-active chart as "ask the active chart" (`own ?? current`); it now returns
    the chart's own null, else every new chart of a grid showed the active chart's background.
  - `BackdropGallery` takes `value`, `onChange` and `inherited` (the As in Settings tile), so Settings and the dialog
    share it. The `Backdrop` literal moved to `app.models.layouts` (settings imports layouts).
  - The frontend's `BACKDROPS` and `Backdrop` live in `store/backdrops.ts`, a module with no imports: the chart and
    workspace stores read them while they are created, from localStorage. Read from `settingsStore`, they were not yet
    initialised in the built bundle, the restore threw, and every reload opened the default chart until the stored
    layout came (found by `workspace.spec` on Windows; a test now reloads with the stored layout unreachable).
- **A snapshot with its background** (the user's answer A, amending ADR 0015): **With the background**, a checkbox of
  the camera menu (and of More), off at first and remembered in this browser (`chartlab.snapshot` in localStorage: a
  habit, not a setting, so the settings document and its snapshot tests do not move). It applies to the camera menu,
  `Alt+S` and the chart's **Copy chart image**.
  - The background is DOM beneath the transparent canvas (ADR 0015), so `backdropImage` (outside `chart/`) copies the
    layer with every element's computed style inlined and each canvas as a picture of its current frame, and the
    browser paints the copy through an SVG `foreignObject` at the screen's pixel ratio. Its pictures are data URLs,
    so nothing is fetched and the canvas stays readable. No library: `html-to-image` was weighed and refused (eleven
    releases in a day, a supply-chain risk for a few dozen lines).
  - `ChartEngine.snapshot(under?)` only composites: the theme's colour, then `under` scaled to the image, then the
    chart. Without it the image is as before, byte for byte (`drawings.spec` asserts stable bytes).
  - The clipboard is asked at once with the PNG to come (`ClipboardItem` takes a promise): the browser allows a write
    only soon after the click.
  - The Regime tint was in every PNG already: it is a primitive drawn with the bars.
- **The replay's watermark** (the user's answer A): in a replay every chart's watermark reads "REPLAY · <the date of
  the last bar it shows>" (`formatBarTime` in the display time zone): the active chart's cursor, the others' last
  closed bar. It shows with the watermark setting off and on a small chart too. A watermark line wider than 85 % of
  the chart shrinks to it, and is fitted again as the chart is resized (the replay's date at 96 px is about 1,400 px).

## Consequences
- The guide's chart area section names the menu item and the dialog, the toolbar's section the checkbox, and Bar
  replay the watermark; `controls.json` lists the checkbox (walked) and the menu item and the dialog (manual).
- `demo-er.spec.ts` steps 1858 to 1861 check each part on the E2E data; step 1860 compares the PNG with the
  background on screen, pixel by pixel, on the background's marks (a shift of four pixels fails it).
- Another browser may paint a `foreignObject` differently or refuse to read the canvas (Safari taints it): the copy
  or the download then fails with its error toast. ChartLab runs in Chrome or Edge.
