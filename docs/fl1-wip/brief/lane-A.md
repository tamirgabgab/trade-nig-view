# Lane A — flipping through the watchlist, its menu and its names

Read map-keys.md whole (design, defaults, risks: all of it is in force) and `lanes/A-sites.md`; map-menu.md, design B–C and defaults.

You own: `components/Watchlist.tsx`, `Watchlist.test.tsx`, `WatchlistColumnsMenu.test.tsx`, `WatchlistTabs.test.tsx`,
`WatchlistHeatmap.tsx`, new `WatchlistKeys.tsx` (+ test if you want one apart), `keyTarget.ts`, new `keyTarget.test.ts`, `shortcuts.ts`,
`shortcuts.test.ts`, `useRovingToolbar.ts`, `useRovingToolbar.test.tsx`, `SymbolNoteDialog.test.tsx`, `Watchlist.module.css` if a line is
needed; `store/watchlistStore.ts`, `store/historyStore.ts`, `store/historyStore.test.ts`, `drawings/manager.ts`, `drawings/manager.test.ts`;
`docs/guide/reference.md` (ONLY the two shortcut rows, word for word as in `shortcuts.ts`).

1. **The keys** as in the map's design, items 1–5 and 7–10 (7, the quotes' key, is already done; 6, Recent, is in App.tsx and not
   yours). The user's answers: Space and Shift+Space ONLY while the watchlist is on screen; Alt+↓ and Alt+↑ do the same, also after a
   click on a toolbar button. `flipStep` is the exact code in the map (it was tried on 27 scenarios): use it as written.
   Off for the whole replay. The highlight moves at once, the chart 150 ms after the last press. Stops at the ends.
2. **`marked = ahead ?? activeSymbol`** drives the tint, `aria-current` and the heatmap's active tile. The table is `role="grid"` with
   `aria-label` = the list's name; one Tab stop (the marked row, or the first; in a replay every row stays one).
3. **One undo step for a run of flips** (`flip?: true` in historyStore).
4. **The row's menu**: `useSymbolItems()(symbol)` first, then a divider and the list's own items (ESPP/RSU, Remove, Move to, Edit and
   Delete for a synthetic symbol); its own note item goes (labels in a menu are unique). `maxHeight: '100%'`, `overflowY: 'auto'`. After Esc
   or a pick the focus returns to the row the menu belonged to (today it is lost).
5. **Names**: the two hand-written lookups become `symbolName`; `info.display.replace(SYNTHETIC_PREFIX, '')` so that a pair keeps its
   whole name (today `AAPL/SPY` is drawn `/SPY`: a bug), with a test.
6. `WatchlistHeatmap`'s tile gets `data-symbol-menu`.
7. `useRovingToolbar`: return when Alt, Ctrl, Shift or Meta is held. `drawings/manager.ts`: a half-placed drawing is dropped when the
   symbol's drawings are unloaded.
8. Tests as listed in the sites file and in map-keys.md's tests_touched, with fake timers for the 150 ms.

`needs` for the stitch: App.tsx (do not note a flip in Recent: say how to tell one), `App.test.tsx:181` (table → grid), the E2E
selectors that change (`cell` → `gridcell` and others: grep `frontend/e2e` and list each file:line with the new selector).
