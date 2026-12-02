# ADR 0085 — Several charts at once: a grid of up to four, the active one in the stores, synced by time

- Status: Accepted (2026-12-02)

## Context
G9 (`docs/DESIGN_PLAN.md`) shows two or four charts at once, each its own `ChartEngine`, with the crosshair and the
visible time span synced. The user's answers (2026-12-02, recorded in `docs/DESIGN_PLAN.md`): one grid button in the
top bar with four grids (1, 2 side by side, 2 stacked, 2 × 2) and four sync toggles (crosshair and time range on,
symbol and interval off); the active chart framed in the accent colour, picked by a click, the keyboard focus or
Alt+1 to Alt+4; each chart its own symbol, interval, type, scale, ADJ / ETH / SPR, Compare, indicators, pane heights
and visible range; drawings by symbol on every chart; the forecast, signals and trades on the active chart only; one
replay cursor for all; the crosshair mapped by time; the same time span on every chart; hidden charts kept; every
chart live. A single chart must look and behave exactly as before.

## Decision
- **The active chart lives in the existing stores.** `chartStore` and `indicatorStore` hold the active chart's
  settings and indicators, so the toolbar, the rail's panels, hotkeys, undo/redo, Create alert, the palette and the
  replay act on it unchanged. `workspaceStore` (persisted) holds the grid, the active index, the sync toggles and
  every chart opened (`charts[0..3]`, null: never opened); `startWorkspaceSync` copies the active chart's settings
  into it as they change, and `activateChart` swaps another chart in (`loadChart`, without an undo step) and its own
  undo history (`switchHistory`). A chart other than the active one reads its settings from the workspace
  (`useChartSetting`, `useChartInstances`), and the changes it makes itself (a fallback symbol, the axis's auto-fit)
  go to the workspace (`updateChart`). Indicator uids stay unique across the charts: loading a chart raises the
  counter past every chart's uids.
- **One `ChartArea` per chart, in `ChartWorkspace`.** The workspace renders the grid (CSS grid, 1 px border lines
  between the charts), the toast and the learn drawer once, the active symbol's drawing sync, and Alt+1 to Alt+4. A
  `ChartArea` is memoised and keyed by its place, so a chart keeps its engine when another is activated. With one
  chart the DOM, roles and labels are the old ones; with several each chart is a `group` named "Chart N: name
  interval (active)", and the active one has a 1 px accent frame (a pseudo-element over its edges, above the
  transparent canvas, never a canvas hack).
- **What only the active chart does.** Signals, Strategy trades and practice trades, the forecast and its origin,
  the chart data the side panels read (`chartDataStore`), focusing a bar, the legend emphasis, Alt+R, the snapshot,
  the replay bar, the context menu, the drawing manager and the indicator and drawing settings panels. The other
  charts show their symbol's drawings read-only (`useSymbolDrawings`: the drawing store's while it holds that
  symbol, else as last seen in this window, fetched once when never seen). Gaps and news marks show on every chart.
- **Time on one clock (`chart/syncTime.ts`).** A bar covers [start, end): intraday bars start at their UTC second,
  daily and longer ones at their exchange's midnight; a bar ends at the next one's start or one nominal interval
  after its own, whichever is first. Pure functions map a bar or a span of one chart onto another's bars
  (`barAtSpan`: the first bar overlapping it, else the last before it, as of), count the bars closed by a time
  (`closedBy`) and convert a logical range to times and back (`toTimeRange`, `fromTimeRange`; the room right of the
  last bar is kept in bars, not time). Tested by hand vectors and round trips.
- **The sync (`components/chartSync.ts`).** Each shown chart joins with its clock (its bar starts as drawn in this
  commit, and its data set's key), a `follow` and a `show`. The chart under the pointer (DOM pointer enter / leave on
  its cell) leads the crosshair: the others mark the bar at that time with the vertical line only
  (`ChartEngine.setSyncedCrosshair`) and their legends show it; they let go when the pointer leaves, its chart is
  hidden or the sync is turned off. Of several charts only the one under the pointer reports its own crosshair: a
  marked chart can echo its mark as its own crosshair a frame later, which would keep the mark after the let-go. The active chart leads the time span (its keys,
  range buttons, replay steps), and another chart only while a wheel or a drag moves it (300 ms after the last
  movement), so a chart moved by the others never echoes back. A chart shares its span only once its view of its
  current data set has settled (it took the shared span, a saved view or a range button's), so a chart switched to
  another interval never pushes its default view onto the others. The shared span is kept with one chart too: a
  chart shown next takes it.
- **Replay on all charts.** The active chart replays as before and publishes `replayStore.cutoff`, the end of its
  cursor bar measured from all its bars (the next bar's start). The other charts show only their bars closed by
  then (`closedBy`), so a daily bar appears once an hourly replay passes the end of its day. The grid and the active
  chart are locked meanwhile, as the interval is.
- **Layout schema v2.** `{grid, active, sync, charts:[…]}`, each chart a whole v1 layout's fields. The backend
  upgrades a stored v1 document as it reads it (`DocumentStore` steps: `layout_v1_to_v2`), accepts a v1 `PUT` body
  as one chart, checks that the grid's charts exist and the active one is shown, and drops a hidden chart whose
  symbol left the universe (a deleted synthetic one), so the layout stays savable; a shown chart's unknown symbol is
  still a 422. The summary names the active chart's symbol and interval and the grid. A hidden chart's view is kept
  in `layoutStore.pending[slot]` and saved meanwhile; it comes back when the chart is shown again.
- **Live prices.** The active chart's symbol first, then the other shown charts', then the watchlist.

## Consequences
- The top bar gains the grid button; below 1120 px the chart view leaves out the Shortcuts button (`?` and the
  palette still open the dialog), so nothing overflows down to 960 px.
- Four charts are four engines and four bar queries; each loads and stays live as one chart does.
- shortcut: the last intraday bar of a session on a chart without extended hours ends one nominal bar after its
  start (the bars carry no session hours), so a replay's other charts can show up to one bar past that close; exact
  once intraday pages carry their sessions.
- The indicator and backtest numbers, the alerts and a single chart's behaviour are unchanged.
