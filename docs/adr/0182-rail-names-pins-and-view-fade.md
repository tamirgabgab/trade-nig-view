# ADR 0182 — The rail's names and pinned buttons, More tabs, and the views' cross-fade

- Status: Accepted (2026-12-18)
- Round: UT2 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-18, before UT2)". Presentation only:
  no number, id or default of a computation moved. Builds on ADR 0181 (the rail scrolling in its cell), ADR 0119
  (one settings document in `app.db`) and ADR 0123 (Settings › General).

## Context
The rail held 22 icons with no names: 18 side-panel tabs, Learn and three pages. At 1280×800 it scrolled, and the
user had to know each icon by its shape. View changes and the docked side panel switched with no transition.

## Decisions
- **One list of rail buttons** (`components/railItems.ts`): id, name, icon, group and guide section. The rail, its
  More tabs menu and Settings read it. `RAIL_ITEMS` in `generalSettings.ts` holds the ids for the store, so the
  store imports no icons.
- **A setting, not browser state:** `general.rail = { names, pinned }` in the settings document (backend model
  `Rail`, `extra="forbid"`, each button pinned once). It is kept through a cleared browser and in the backup, and
  Reset section on General puts it back. A document saved before UT2 reads the default rail.
- **The defaults (the user's answers):** closed (icons only); pinned Watchlist, Data window, Alerts, Trade plan,
  Strategy, News, Claude chat, Learn pages and Calendar. The other nine tabs, Screener and Watch board are under
  More tabs. That fits 1280×800 and 960×700 with no scrolling.
- **The order:** the groups keep their order, so their headings mean something. Inside a group, the pinned buttons
  follow `pinned`, and Settings' Move up/down swap a button with its pinned neighbour in the same group.
- **The rail's foot never scrolls:** More tabs (an `ActionMenu` grouped by group, a tick on the open tab, the
  button looking pressed while it is open) and the names' toggle (`aria-expanded`). The pinned part keeps UT1's
  scroll and its click-through reach for the tooltips.
- **Names:** the rail widens to 176 px × the text scale by redefining `--size-widgetbar` on the sidebar (`:has`),
  so the side panel's width rule follows. Group headings appear and tooltips are hidden. Below 1024 px it stays
  icons only.
- **Pinning:** a right-click on the rail opens "Rail buttons", every button with a tick, staying open for several
  picks. Settings › General › Side panel tabs does the same and also orders.
- **The views' cross-fade:** the store changes its view at once (the address, Back and Forward and the guards read
  it); `useFadedView` in App renders the store's newest view inside `document.startViewTransition` with
  `flushSync`, so two quick switches end on the second. It uses the browser's default fade at `--duration-fast`
  (global.css). It is instant without the API, under reduced motion (the root's `data-reduced`), in a hidden tab,
  or when the view does not change. No dependency was added. (A first version deferred `setView` itself into the
  transition; the review found it rewrote the history entry on Back, so only the rendering waits.)
- **The docked side panel:** its width changes at once (the chart redraws once, not on every frame). Its content
  (keyed by the tab) slides in at `--duration-base` on opening and on a change of tab, and out at
  `--duration-exit`. The floating panel keeps its slide.

## Consequences
- About 45 E2E steps that opened a now-unpinned tab use `openTab(page, name)` (`e2e/fixtures.ts`): the rail
  button if pinned, else the More tabs item. The guide walk first visits More tabs, the names and the right-click
  menu, then pins every button so each tab is still walked.
- `e2e/rail.spec.ts` covers the fit at 1280×800 and 960×700, More tabs, the names and pins across a reload with
  nothing in the browser, and the fade with and without reduced motion.
