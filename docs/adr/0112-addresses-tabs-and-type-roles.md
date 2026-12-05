# ADR 0112 — Addresses, Back over overlays, one Tabs, keyboard paths and type roles

- Status: Accepted (2026-12-05). Rounds UX9 (U-2, U-15) and UX10 (V-17, V-23) of `docs/UX_PLAN.md`. The address's
  depth, what Back does, the keys and the type scale are the user's decisions of 2026-12-05 (`docs/UX_PLAN.md`,
  "Answers (before UX9 and UX10)").

## Context
The app had no address: a reload or a bookmark always opened the view and tab kept in the browser, Back left the
app, and every page drew its own tab strip (five copies, some with no keyboard model, the results panel's with the
Settings dialog's CSS). The keyboard had no way past the top bar and the drawing tools (about 30 Tab stops before
the chart). Text sizes were 14 literals and five tokens, with weights from 400 to 700. Tables lost their header
on scroll, the equity chart's drawdown shared the equity's scale with no dates, and units repeated in every cell.

## Decision
- **Hash routes** (`frontend/src/routes.ts`). `#/<view>[/<tab>[/<profile>]]`; the slug is the name on screen in
  kebab case (Research is `#/sectors`, `#/research` is read as an alias); the profile only in Agents'
  Recommendations, Accounts and Reviews. A view or a tab pushes an entry, a profile replaces it. On load the address
  wins over the kept state, and Agents keeps an address's profile instead of moving to the newest model's. An
  unknown or partial address is made the place's own (`replaceState`). The chart's symbol and the sidebar are not
  in the address (the layout and `uiStore` keep them). The tab of each page is `uiStore.pageTabs`, not local state.
- **Back closes an overlay.** A modal (`ModalShell`) or an Agents side panel (`useEscape`) pushes an entry of its
  own through `useBackCloses`; each entry lists the overlay keys open at it, and Back closes those its entry does
  not list and stays in place (the address is rewritten from the stores, so a profile picked under the overlay
  stays). Closed another way (Esc, ×), its entry is taken back with `history.back()` when it is still the current
  one; history writes wait for that Back's popstate (a 2 s fallback, its late popstate still ours). A reload starts
  on a fresh entry, and keys are seeded from the clock so an earlier load's entries never match.
  Known limit: an Agents panel open while its view is left is closed by `<Activity>` and pushes its entry again on
  return, which drops the Forward history.
- **One `Tabs`** (`components/Tabs.tsx` + `tabPanel.ts`): WAI-ARIA tabs with automatic activation, ←/→ wrapping,
  Home/End, one Tab stop and `aria-controls`; every tab strip (the three pages, Settings, the account and agent
  details, the learn drawer, the results panel) uses it.
- **Keyboard paths.** Two skip links ("Skip to content", and on the chart "Skip to the side panel") are the first Tab
  stops, shown only when focused. The drawing tools and the sidebar's rail are toolbars with a roving tabindex
  (`useRovingToolbar`): one stop, ↑/↓ and Home/End move, → opens the focused button's group menu.
- **Type roles** (`styles/tokens.css`): caption 11, small 12, body 13, subtitle 14, title 16, page 20, display 24 px,
  each times `--text-scale`; weights 400, 500 and 600 only. `typeRoles.test.ts` fails on any other size or weight.
- **Tables and charts.** One global rule keeps every `thead th` sticky over `--table-head-bg` (set by each surface).
  The equity chart's drawdown has a band of its own (a quarter of the height) with ticks at 0, the middle and the
  deepest, and 2–6 dated ticks along the bottom, each day once. Table cells show units and amounts as numbers under
  a header that names the unit.

## Consequences
- A bookmark or a reload opens the same page and tab; Back steps through views and tabs, then closes overlays.
- A new page's tabs go into `PAGE_TABS`; a new overlay gets Back for free through `ModalShell` or `useEscape`.
- A new size or weight must be a role, or the test fails.
