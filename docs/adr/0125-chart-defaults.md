# ADR 0125 — Settings › Chart and the default chart (DEF4)

- Status: Accepted (2026-12-06). Round DEF4 of `docs/DEF_PLAN.md`; the user's answers are in "Answers
  (2026-12-06, before DEF4)". Builds on ADR 0015 (the chart's backdrop), ADR 0105 (numbers on screen), ADR 0115
  (several charts), ADR 0117 (the small chart), ADR 0119 (the settings document) and ADR 0123 (Ask before).

## Context
Every chart's grid, crosshair, legend, opening view and right margin were fixed in the code, and a chart shown for
the first time copied the active chart without its indicators. The user asked for them as settings, and for a
default chart a new chart opens with. Every default is today's look and behaviour; an open chart and a saved layout
do not change.

## Decision
- **The look is global and immediate** (the user's answer 1), as the candle colours: `chart.grid` (both,
  horizontal, vertical, off), `crosshair` (free, close, ohlc: LWC's `CrosshairMode` Normal, Magnet, MagnetOHLC),
  `legend` (both, ohlc, change), `bars_at_open` (50–1000, 150), `right_margin` (0–50, 5; a forecast still widens
  it, and the view scrolled into the history stays), `session_breaks` and `countdown` (off). `ChartEngine.setDisplay`
  applies them to every open chart.
- **Session breaks** are a series primitive (`SessionBreakLayer`, z-order bottom): a dashed line in the grid's
  colour at half a bar before each day's first bar, intraday up to 4h, the day in the exchange's zone (crypto: UTC).
- **The countdown** is a price-axis view of a primitive (`CountdownLayer`) under the last-price label: `mm:ss` or
  `h:mm:ss` to the bar's close (`barCloseAt`: the bar's end, capped by the session's close; a daily bar the session's
  close; crypto's day at UTC midnight), 1m to 1D, only while the market is open. A 1 s timer redraws it.
- **The grid of charts:** `split` (columns and rows, 250–750 ‰, 500) is the line of a grid never dragged and after
  a double-click (`panelWidthStore` keeps a dragged line, null otherwise; its version 2 reads a stored 500 as
  null); `small_chart` (width 400–1000, 600; height 300–800, 420) or null, never small.
- **What a new chart opens with** (answers 2, 12, 13): `extended` and `adjusted`, and `default_chart`: interval,
  chart type, line source, scale and the indicators with their params, styles and visibility (as a layout keeps
  them). One default chart (answer 3); Settings › Chart edits its fields (answer 4). `newChart` builds a chart shown
  for the first time: the active chart's symbol, the rest from the default chart (the active chart's interval while
  Sync interval is on), new uids past every chart's. Without one, today's: the active chart's interval and type.
  With Restore the last session off, the start-up chart is the default chart on the start-up symbol and interval
  (answer 5). The default chart comes before my defaults (DEF11) and the registry (answer 6).
- **Against the registry** (answer 7): when the indicator list loads, `checkedAgainst` drops quietly an indicator
  the app no longer has, a param it no longer has or out of its limits (the registry's default then applies) and a
  style of an output it no longer draws, and saves the result. No toast.
- **Save as default chart** and **Reset default chart** (answer 14) are in the chart's right-click menu, the Layout
  menu (and More) and Settings › Chart, each with Undo in its message; Reset asks first under Ask before: Always.
  Reset section and Reset all reset the default chart too (answer 15).
- **The document.** The fields are added to `ChartPrefs` with today's defaults: an older document reads today's
  look, so the schema stays at version 3 with no migration (no field moved: the background, watermark and pulse
  stay in `appearance`). `settingsSync` treats `chart.default_chart` as one leaf, so a merge never mixes two default
  charts.

## Consequences
- `DefaultChart` round-trips the params exactly (a property test runs every indicator on its params before and
  after the round trip through `AppSettings` and asserts equal arrays).
- A new chart of the grid can open with indicators; `uidSeq` moved to `indicatorStore` so the workspace and the
  defaults share it.
- The countdown's closes follow `isMarketOpen`'s hours; a holiday's early close is not known.
