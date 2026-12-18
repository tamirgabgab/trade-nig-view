# ADR 0184 — Wide tabs, a second tab below, and two-column layouts in the side panel

- Status: Accepted (2026-12-18)
- Round: UT3 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-18, before UT3)". Presentation only:
  no number, id or default of a computation moved, and no backend change. Builds on ADR 0182 (the rail and its
  pins) and the panel widths' store (`store/panelWidthStore.ts`).

## Context
The side panel had one width for every tab (320 px, dragged up to 900) and showed one tab at a time. Strategy's
builder, backtest and leaderboard were cramped at 320 px, and comparing two tabs (the watchlist beside the desk,
the news beside the trade plan) meant switching back and forth.

## Decisions
- **A width per tab, in the browser** (the user's answer): `panelWidthStore.tabs` maps a tab to its width in px or
  `'wide'` (half the window). A tab with no entry takes `TAB_DEFAULTS` (Strategy: `'wide'`), then the legacy
  dragged `sidebar` width, so a width dragged before UT3 is kept. Dragging the left edge or the arrow keys set the
  open tab's entry; a double-click deletes it. The store's persist version is 3; `sanitizePersisted` keeps only
  known tabs with `'wide'` or a finite width, clamped. `sidebar.max` is 1400, since a wide tab on a large screen
  can pass 900. Nothing is in the settings document.
- **Widen the panel / Narrow the panel** in the header toggles the open tab between `'wide'` and the legacy width.
  The CSS cap (`100vw − the rail − 360 px`) still keeps the chart's room.
- **A second tab below** (the user's answer: two at most): `uiStore.sidebarBelow`, persisted, never the top tab.
  It opens from Open below in the header (an `ActionMenu` of the other tabs, the lower one ticked) or a Shift+click
  on a rail button; a third pick replaces it. The rail marks both, and a plain click on the lower tab's button
  closes it. The lower part is its own region, labelled by its title, with a Close button, `Esc` on its header or line
  (the focus goes back to Open below; in its content `Esc` stays the content's, e.g. a rename), and a line between the two (`ResizeHandle panel="below"`, height 160–1200 px,
  capped at the panel's height − 160 px).
- **The tab bodies in one map** (`PanelBody.tsx`): both parts render a tab from the same `BODIES` record, the lazy
  Strategy and Claude chat under their boundary.
- **Where wide and the split stop:** under 1100 px (`NO_SPLIT_QUERY`) there is no Widen, no Open below and no lower
  part, and a wide tab uses the legacy width; from 1024 to 1099 px the panel stays capped at 280 px, and below
  1024 px it floats as before. The query is written as "max-width" so jsdom (no `matchMedia`) allows the split.
- **Two columns from 600 px:** `#side-panel` carries `data-wide` once its width is 600 px or more, and
  `PanelColumns.module.css` lays out `.columns` in two columns under it, with `.span` for a full-width child.
  Strategy (build | backtest and evaluate, the leaderboard and ideas full width below), the leaderboard (controls |
  rows), Scan and the Journal (the lessons spanning both) use it. A CSS container query was rejected:
  `container-type` adds layout containment, which makes the panel the containing block of the `position: fixed`
  popovers and menus inside it.
- **One test of "the panel shows this tab"** (`uiStore.showsTab`): the top tab, or the lower one when docked from
  1100 px. The News tab's bar pick, a finished run's toast, the Equity sweep and the palette's Show/Hide use it; a
  drawing that feeds a tab calls `openSidebar`, which leaves a lower tab where it is.
- **Where a tab's width does not apply:** under 1100 px every tab shows the one panel width (so the edge drags what
  is shown), a wide tab takes the panel width beside a learn page on the chart, and two columns need the split.
  A top edge (the line, the results) moves from its panel's height on screen.
- **Tooltips near the right edge** of the panel's header use `tooltipSide="bottom-end"`: a centred hidden tooltip
  widened the page by its overflow.

## Consequences
- `e2e/sidepanel.spec.ts` covers Strategy wide by default beside a tab at 320 px, each width across a reload, the
  split with its line, `Esc` and Shift+click, four charts beside a wide tab with nothing overflowing, 1920 px, and
  no Widen and no split under 1100 px.
- The guide walk visits Open below and a lower tab; `controls.json` matches the header's new buttons by pattern on
  every tab. The guide has a new shot, `sidebar-split.png`.
