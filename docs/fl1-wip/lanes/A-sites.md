# Lane A: what the maps ask of each file (full text)


## frontend/src/components/Watchlist.tsx
- [names :220,284] Hand-written lookups replaced by symbolName.
- [names :455] Bug: a pair loses its first 4 characters (AAPL/SPY shows as /SPY). Drop the SYN: prefix only when it is there.
- [menu :188-190] closeMenu(restoreFocus): focus goes back to the row (today it is lost)
- [menu :315-343] Shared items first, then a divider and the list's own items; drop the duplicate note item (317-322)
- [menu :507-519] maxHeight 100% and overflowY auto: the menu grows by up to six items plus a 'Move to' per section
- [keys :213-215] Compute each section's shown symbols once; read `ahead` and the replay's mode (hooks above the early returns, 192-212)
- [keys :362-363] role="grid" and aria-label = the list's name on the table; render <WatchlistKeys order={...} />
- [keys :401-419] Rows from the computed order; tint and aria-current from `marked`; one Tab stop
- [keys :443-448] Enter only; Space is the matcher's
- [keys :503] The heatmap's active tile follows `marked`

## frontend/src/components/Watchlist.test.tsx
- [names test] New case: a pair shows its whole name; a SYN: symbol still without its prefix.
- [menu test :145-160] Picks items by name (also 195-196, 254-260), so it stays green; add: shared items first, one note item, Esc returns focus to the row
- [keys test :36-113] Extend: one Tab stop, the arrows move the row at once and the chart after 150 ms (fake timers), a held key, the ends, the sorted order, a charted symbol that is not in the list, a replay, a dialog, a symbol picked meanwhile. No test asserts the rows' tabIndex, Space or the "click to chart" tooltip today

## frontend/src/components/WatchlistColumnsMenu.test.tsx
- [names test :68-191] Holds: it reads data-symbol, which keeps the ticker, and line 191 already expects the order by the display name.
- [keys test :69-128] Checked, stays green: it finds rows and column headers by role, which a grid keeps

## frontend/src/components/WatchlistTabs.test.tsx
- [names test :259-281] Reads the cells' text and expects '^GSPC'. Passes unchanged for the same reason (404 for /api/symbols).

## frontend/src/components/WatchlistHeatmap.tsx
- [menu :52] data-symbol-menu on the tile

## frontend/src/components/WatchlistKeys.tsx  (NEW)
- [keys :1] New file, draws nothing: the hotkey, the last-press listener, the 150 ms timer, scrolling and focus. Check on Windows: no file differs from it by case only

## frontend/src/components/keyTarget.ts
- [keys :41-46] New matcher `flipStep(event, pressed)` with its helper `pages`, on the existing outsideField

## frontend/src/components/keyTarget.test.ts  (NEW)
- [keys test :1] New file (none exists): flipStep on a row, on body, after a press in a scroller (scrollHeight must be faked, jsdom has no layout), in fields, with each modifier

## frontend/src/components/shortcuts.ts
- [keys :29-43] Two rows in the Chart section

## frontend/src/components/shortcuts.test.ts
- [keys test :17-27] Fails until docs/guide/reference.md has the same two rows

## frontend/src/components/useRovingToolbar.ts
- [keys :35] Ignore a held Alt, Ctrl, Shift or Meta

## frontend/src/components/useRovingToolbar.test.tsx
- [keys test :33-60] Stays green; add: Alt+Down does not move along the toolbar

## frontend/src/components/SymbolNoteDialog.test.tsx
- [menu test :94-103] Covers a watchlist row's note; the note item now comes from the shared hook with the same label

## frontend/src/store/watchlistStore.ts
- [keys :4-31] New unsaved field `ahead: string | null`; partialize (26) stays as it is

## frontend/src/store/historyStore.ts
- [keys :26-31] `flip?: true` on the chart entry
- [keys :140-171] Consecutive flips merge; recordHistory marks a flip

## frontend/src/store/historyStore.test.ts
- [keys test :40-62] Stays green (one symbol switch is still one step); add: a run of flips is one step, a click between two flips splits it, undo returns to the start

## frontend/src/drawings/manager.ts
- [keys :251-255] Drop a half-placed drawing when the symbol's drawings are unloaded

## frontend/src/drawings/manager.test.ts
- [keys test :247-256] Add beside it: a half-drawn line is dropped when the symbol's drawings are unloaded
