# ADR 0115 — Small screens and the chart grid

- Status: Accepted (2026-12-05). Round UX11 (V-5, U-16) of `docs/UX_PLAN.md`. The compact legend, the watermark,
  the More menu, the side panel's width and the phone are the user's decisions of 2026-12-05 (`docs/UX_PLAN.md`,
  "Answers (before UX11)"); a lone chart keeping its full legend and the draggable grid lines were asked for during
  the round.

## Context
Measured before the round (Playwright, 800 px high): the top bar overflowed by 103 px at 850 px (Layout, Settings
and Snapshot off screen); under 1,440 px Undo, Redo and the theme, under 1,160 px the shortcuts and under 1,120 px
Alert and fullscreen left the bar with no way back to them from it; at 1,024–1,099 px the side panel floated over
the chart and its price scale; in the 2×2 grid at 1,280 px each chart (430 × 363 px) carried a three- or four-line
legend under a 96 px watermark; at 375 px the page scrolled 578 px sideways.

## Decision
- **A small chart is measured, not guessed.** `useSmallChart` puts a ResizeObserver on each chart of the grid;
  narrower than 600 px or lower than 420 px, and with more than one chart shown, the chart is small. One chart
  alone always keeps its full legend, whatever its size (the user's decision: a lone chart is read, not scanned).
- **A small chart's legend is one line** (`LegendOHLC`'s `compact`): symbol · interval, the market dot, C and the
  change, cut with … short of the price scale, the full name in the title's tooltip; while the crosshair is on a bar
  (its own or a synced one) the line shows O H L C. The about line, Vol, the exchange, the badges that are not a
  status (Equity, corporate actions, news, the synthetic edit pencil) and the history notes leave it. The lines
  over the price (indicators and compared symbols) fold into one button ("2 indicators, 1 compared"), open or shut
  per chart; the pane legends stay as they are.
- **No watermark on a small chart.** `ChartDisplay.watermark` is null there (the library's primitive is detached,
  no DOM); "Synthetic" stays, a warning and not a decoration.
- **The More menu** (`MoreMenu`, the chart's top bar, at its right end, opening to the left): it exists only while
  the width hides something, and lists exactly that, in groups: Compare and Bar replay (under 960 px) · Create
  alert (under 1,120 px) · Undo, Redo (disabled with nothing to undo; `ActionMenu` items gained `disabled`) · the
  theme, the shortcuts (under 1,160 px), fullscreen (under 1,120 px) · Copy image, Download PNG · the layout's four
  actions with its save state (under 960 px). The breakpoints live once in `toolbarItems.ts` (`BAR_QUERIES`) beside
  the CSS that hides the buttons; the snapshot's and the layout's items are shared with their own menus. The
  snapshot leaves the bar under 1,440 px and Compare and Replay under 960 px, later than the recorded answer:
  measured, the bar with More still overflowed at 1,280 and 960 px. A menu whose button a resize hides closes. Settings
  never leaves the bar. A tooltip near the bar's right end opens toward it, so no hidden tooltip widens the page.
- **The side panel stays docked from 1,024 px** (`NARROW_QUERY` is `max-width: 1023px`), at most 280 px wide up to
  1,099 px (`useSidePanelWidth`; the resize handle drags the width on screen); a width dragged wider on a larger
  screen comes back there. The learn page's column beside the chart still needs 1,100 px.
- **The grid's lines drag** (`GridSplitter`, the user's request during the round): one split for the columns and
  one for the rows (shared by the grids that have them), from 25 % to 75 % in ‰ of the grid, ←/→ or ↑/↓ by
  2.5 %, a double-click halves the grid; kept in `panelWidthStore` (the browser) with the other dragged sizes, not
  in the layout.
- **The phone is out.** The bar is checked down to 850 px (`multichart.spec`); 375 px is not supported.

## Consequences
- A grid's legends read like TradingView's small panes; the Data window keeps the bar's full detail.
- Every button the bar hides is one click away; the walk of the guide (1,280 px) opens More instead of the camera.
- The thresholds and the panel width are numbers in code, not settings; DEF may make them settings.
