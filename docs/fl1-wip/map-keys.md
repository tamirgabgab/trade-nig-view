# keys: Addition 3: flip through a list from the keyboard (next / previous symbol of the watchlist) (size M)

## current
Paths are under /home/user/trade-nig-view/frontend/src unless they start with docs/, backend/ or e2e/ (e2e/ = frontend/e2e/). Read at HEAD c9b85e7.

The review's three claims are true. A watchlist row answers only Enter and Space (components/Watchlist.tsx:443-448), no shortcut goes to the next or previous symbol (the whole list: components/shortcuts.ts:12-76), and nothing global handles Space.

1. GLOBAL KEYS
- One hook, useGlobalHotkey (components/useGlobalHotkey.ts:10-32): a window keydown listener, so a focused control's own handler runs first. It is silent while a dialog is open or a page covers the chart (selectModalOpen, store/uiStore.ts:292-295). The matchers live in components/keyTarget.ts: isBareKeyOutsideField (5-11) and outsideField (42-46) skip text fields, selects and every input (a checkbox and a range slider too), but not buttons.
- Registered: components/useAppHotkeys.ts:24-100 (letters and digits open the symbol search, also from a focused watchlist row: components/symbolSearch.ts:48-50; Ctrl+S, undo and redo, /, ?, Ctrl+K, Ctrl+/, Alt+Shift+1-9, Alt+A, Alt+S, the drawing tools' Alt+letters, Alt+Shift+H), Alt+1-4 (components/ChartWorkspace.tsx:24-26 and 43-48), Alt+R (components/ChartArea.tsx:329-335) and Shift+Right in a replay (components/ChartArea.tsx:1281, components/keyTarget.ts:73-83).
- Drawings: the manager's own listener takes only Esc, Delete and Backspace (drawings/manager.ts:572-597). A selected drawing answers neither the arrows nor Space.
- Space today, measured in Chromium 159 on in-memory pages (see risks): on a button it presses it, and a button clicked with the mouse keeps the focus, so Space presses it again; after a click or a drag on a real lightweight-charts canvas the focus is on body and Space does nothing; after a click on text in a panel that scrolls, the focus is on body too, and Space pages that panel. The page itself never scrolls (styles/global.css:25, e2e/smoke.spec.ts:197-205), and neither does anything around the real canvas: the styles of App, ChartWorkspace, ChartArea and ChartView have no auto or scroll rule, and the chart library's own wrappers are hidden. The navigator strip, a slider, ignores Space and any key with a modifier (components/ChartNavigator.tsx:115-117). The app has no video or audio element (grep).
- Up and Down are taken locally, whatever modifier is held, by the drawing toolbar and the side rail (components/useRovingToolbar.ts:35-59), by the closed Chart type and Chart grid buttons (components/ChartTypeMenu.tsx:58-63, components/ChartLayoutMenu.tsx:32-37), by dividers (components/ResizeHandle.tsx:77-85, components/GridSplitter.tsx:60-68), strips of choices (components/SegmentedControl.tsx:11 and 46-62), the sweep's heat map (components/EquitySweepHeat.tsx:56-69) and open menus (components/ActionMenu.tsx:92-103).

2. THE SHORTCUTS LIST
- components/shortcuts.ts:12-76 is a constant: the ? dialog draws it, and components/shortcuts.test.ts:17-27 requires the table in docs/guide/reference.md:248-281 to match it row for row. No shortcut can be customised (grep).

3. THE WATCHLIST
- A native table with no name (components/Watchlist.tsx:362-363). Every row is a tr with tabIndex 0 (419), so every row is a Tab stop. aria-current (418) and a tint (407, components/RightSidebar.module.css:180-183) mark the charted one. A click charts (440-442), a right click opens the row's menu (430-439), and a row drags unless the list is sorted (420).
- Sections are title rows that do not fold (381-400). There is no filter. Column titles are sort buttons (234-255), and the sort works inside each section (401, components/watchlistColumns.ts:57-65). A symbol is in a list once (backend/app/models/watchlists.py:3-4), so "next" is unambiguous.
- Helpers: useRovingToolbar knows only buttons, wraps and opens menus (components/useRovingToolbar.ts:4 and 41-55), so it does not fit rows; useRowFocus only marks a clicked chart marker's row (components/useRowFocus.ts:5-34). The patterns to copy are agents/Recommendations.tsx:152-160 and 275-286 (one Tab stop, arrows, aria-current) and components/SearchDialog.tsx:114-130 (scroll the pick into view, stop at the ends).
- The list is mounted only while its tab is on screen, on top or below another tab, never both (components/PanelBody.tsx:41-43, components/RightSidebar.tsx:61-68 and 147-174, store/uiStore.ts:387-416). Under 1,024 px (components/useMediaQuery.ts:5) the panel floats, and a click on the chart closes it (components/RightSidebar.tsx:70-88).

4. WHAT A SYMBOL CHANGE COSTS
- setSymbol (store/chartStore.ts:212-224) does nothing for the same symbol. Otherwise it clears the highlighted range and takes the new symbol out of the chart's comparison.
- Requests: the bars (api/bars.ts:264-289), one compute per indicator (api/indicators.ts:428-449) and the drawings (components/useDrawings.ts:36-54), all aborted by the next change; plus news, signals, event marks, forecast and compare bars where shown (components/ChartArea.tsx:899, 876, 913, 1016, 1040). Bars and indicators stay fresh for 60 s, so going back is free.
- One request is avoidable: the quotes of the whole list are asked again on every change, because the query key is the ordered array that starts with the charted symbol (api/market.ts:177 and 197-201). Meanwhile the line "Updating prices…" pushes the rows down (components/Watchlist.tsx:354-358).
- The live prices' stream closes and reopens (components/useLivePrices.ts:36, api/live.ts:104-137).
- With one chart the view returns to the opening range (components/ChartArea.tsx:433, components/ChartView.tsx:138, chart/ChartEngine.ts:646-648): 150 bars unless Settings says otherwise (store/chartDefaults.ts:123). A grid with time sync keeps the shared span (components/ChartArea.tsx:858-863, components/chartSync.ts:119-122).
- So a delay is needed: a held key would start and abort all of this about 30 times a second.
- Undo: each symbol change is one step and never merges (store/historyStore.ts:148 and 160-171); 100 steps are kept (38). Thirty flips are thirty steps, and a hundred push out every earlier drawing and indicator step.
- Recents: each symbol change is noted (App.tsx:230-237) and ten are kept (store/indicatorPicksStore.ts:10 and 69-76), so ten flips replace the whole Recent group.
- Another symbol ends a replay (components/ChartArea.tsx:1207-1210) and cancels a practice with it (store/replayStore.ts:83-94).
- An existing bug that flipping makes easy to hit: a drawing half placed (the first of two clicks) survives the change and lands on the new symbol with the old symbol's first point. The draft is dropped only when the tool changes (drawings/manager.ts:251-255), and finish() adds it to whatever is loaded (547-558).

5. THE OTHER LISTS
- The Screener's results (screener/ScreenResults.tsx:113-133, screener/ScreenerPage.tsx:51-56), Movers (markets/Movers.tsx:122-147, markets/MarketsPage.tsx:34-37) and the Watch board (board/WatchBoard.tsx:74-94) are pages over an inert chart (App.tsx:123-134, components/ChartWorkspace.tsx:56). Opening a symbol leaves the page, so the chart cannot follow there. The Screener already hands its results to a watchlist (Add to <list>, screener/ScreenResults.tsx:86-93), where they can be flipped.
- Beside the chart, only the Scan tab (components/ScanPanel.tsx:150-161) and the strategy's screener rows (components/ScreenerResults.tsx:59-64) could take the same pattern later.

6. OTHER KEYS
- Alt+Down and Alt+Up are free in the app and fit its Alt scheme. They open a focused select, which is excluded as a field. Alt+Left is Back (components/shortcuts.ts:24). By general knowledge, Alt+Space is the window's system menu and Alt+Shift switches the keyboard language on Windows, so neither should be used.
- PageDown and PageUp mean a month in the date picker (components/DatePicker.tsx:130-131) and ten steps on the Planner's slider (planner/PlannerHistogram.tsx:80-81), and by general knowledge they page a clicked panel as Space does.
- TradingView, by a search result quoting its Charting Library docs: Space or Down is next, Shift+Space or Up is previous.

## design
Paths are under /home/user/trade-nig-view/frontend/src unless noted.

In short: while the watchlist is on screen, the keys move its highlighted row at once, and the chart follows 150 ms after the last press. One new component that draws nothing, one new store field and one matcher; the rest are small edits. No backend change.

Keys (with D1 as recommended): on a row, Up, Down, Home and End move and Enter charts at once; Space and Shift+Space work on a row, after a click on the chart, or with nothing pressed yet; Alt+Down and Alt+Up also work while a button has the focus, but not in a text field or on a control with its own arrow keys (see risks).

1. store/watchlistStore.ts: `ahead: string | null`, the row the keys have reached and the chart has not. Not saved, like editingSection (8-9, 26).
2. components/keyTarget.ts: one matcher beside the others, on its outsideField. This exact code type-checks under strict settings and passed 27 scenarios on an in-memory page:

const STEPS: Record<string, number> = { ArrowUp: -1, ArrowDown: 1, Home: -Infinity, End: Infinity };

/** Whether Space would page something: `at` is inside an element that scrolls. */
function pages(at: Element | null): boolean {
  for (let e = at; e !== null; e = e.parentElement) {
    if (e.scrollHeight > e.clientHeight && /auto|scroll/.test(getComputedStyle(e).overflowY))
      return true;
  }
  return false;
}

/** How far a key moves through the watchlist (0: not its key); `pressed` was clicked last. */
export function flipStep(event: KeyboardEvent, pressed: Element | null): number {
  if (event.defaultPrevented || event.ctrlKey || event.metaKey || !outsideField(event)) return 0;
  const arrow = STEPS[event.key] ?? 0;
  if (event.altKey) return event.shiftKey || !Number.isFinite(arrow) ? 0 : arrow;
  const target = event.target;
  const onRow = target instanceof Element && target.matches('tr[data-symbol]');
  if (event.key !== ' ') return onRow && !event.shiftKey ? arrow : 0;
  const onChart = target instanceof Element && target.id === 'chart-main';
  const free = onRow || onChart || (target === document.body && !pages(pressed));
  return free ? (event.shiftKey ? -1 : 1) : 0;
}

3. components/WatchlistKeys.tsx (new, returns null, about 45 lines), rendered by Watchlist.tsx after its early returns with `order`, the symbols as shown:
- a window pointerdown listener (capture) keeps the last pressed element in a ref, for `pages`. A press on something since removed (a search result in a closed dialog) counts as nothing pressed;
- useGlobalHotkey with `!replaying && flipStep(event, pressed.current) !== 0`, so dialogs and pages silence it like every chart shortcut. `replaying` is replayStore.mode !== 'off', which includes picking the start;
- it goes on from `ahead`, else from the charted symbol; when that is not in the list, from the focused row; with neither, to the first row. It stops at the ends, and sets `ahead`;
- an effect on `ahead` scrolls the marked row into view (block: 'nearest'), moves the focus with it only when a row already has it, and starts the FLIP_MS = 150 timer that calls setSymbol(ahead);
- an effect on the charted symbol whose cleanup sets `ahead` to null: that covers landing, another symbol picked meanwhile, and the list closing.
4. components/Watchlist.tsx: compute each section's shown symbols once (sortedSymbols and the universe check, inline at 401-403 today) and pass them flat as `order`; `marked = ahead ?? activeSymbol` drives the tint, aria-current and the heatmap; the table gets role="grid" and aria-label = the list's name; one Tab stop, the marked row or else the first (in a replay every row stays a stop, as today); the row's onKeyDown keeps Enter only.
5. store/historyStore.ts: a chart entry recorded while `ahead` equals the new symbol gets `flip: true`, and a flip that follows a flip merges into it, whatever the time between. (The stores call their subscribers at once, before React clears `ahead`; the same holds for item 6.) One undo returns to where the run began; Shift+Space goes back one.
6. App.tsx:234, if D2 is the recommended answer: do not note a flip (`ahead` equals the new symbol).
7. api/market.ts:177: key the quotes by the sorted symbols, as api/screens.ts:60-69 does; the URL keeps its order. A flip inside the list then asks for no quotes, and the rows do not jump.
8. components/useRovingToolbar.ts:35: return when a modifier is held, the line ChartNavigator.tsx:116-117 already has. Without it, Alt+Down after a click on a rail or drawing button moves along that toolbar.
9. drawings/manager.ts:253: also drop the half-drawn one when the symbol's drawings are unloaded (`s.symbol === null || ...`). It fixes the bug for a click on a row too, and no drawing tool then needs to block the keys.
10. components/shortcuts.ts, section Chart: `Space` `Alt+↓` "Next symbol of the watchlist" and `Shift+Space` `Alt+↑` "Previous symbol of the watchlist"; the guide, an ADR, a demo step.

Items 7, 8 and 9 can be left out to save scope. Without 7 each landing asks for the whole list's quotes and the rows jump. Without 8 Alt+Down after a click on the side rail or the drawing toolbar moves along it. Without 9 a half-placed drawing crosses symbols, as it does today after a click on a row.

Why role="grid": screen readers keep the arrows of a plain table for themselves and pass a grid's on. A listbox cannot hold the sort buttons and would lose the row roles the tests use. A treegrid is for rows that fold, and these do not.

How the answers change it: D1 "Alt+arrows only" drops `pages`, the press listener and the Space branch (the smallest version). D1 "Space only" drops the Alt branch and item 8. D3 "always" mounts WatchlistKeys in components/ChartWorkspace.tsx and moves the order into a hook shared with the list.

## defaults
- The highlight moves at once and the chart follows after 150 ms: without a delay a held key would start and abort every request about 30 times a second, and 150 ms is the delay the app uses elsewhere (components/ChartArea.tsx:149, components/usePresence.ts:6).
- It stops at the ends and does not wrap, like the search dialogs (components/SearchDialog.tsx:130): you know when you have seen the whole list.
- The order is the one on screen, all sections in turn, with the sort. Symbols the universe does not know are skipped, as in the table (components/Watchlist.tsx:402-403).
- Next is counted from the charted symbol, also when the focus is still on another row (closing the symbol search gives it back to the row clicked before, components/ModalShell.tsx:48-61). If the charted symbol is not in the list, it is counted from the focused row, else the first press goes to the first row.
- On a row Space means next, not "chart this row". The guide promises only a click or Enter (docs/guide/chart.md:878).
- Off during a bar replay, picking the start included: another symbol ends the replay and cancels a practice, which a key pressed by mistake must not do. A click or Enter on a row still charts it there, as today; Space only scrolls the list.
- Drawing tools, and the picks of an AVWAP anchor or an Equity compare day, do not block the keys: the tool or the pick stays armed for the new symbol, as after a click on a row. A half-placed drawing is dropped.
- A run of flips is one undo step, however long you stop on a symbol, so it cannot push drawings and indicators out of the 100 steps. Any other step ends the run: a symbol opened by a click or a search, an interval, an indicator, a drawing. So after A, B, C, a pause and D, one Ctrl+Z returns to A, while Shift+Space goes back one at a time. A time limit would not help: looking a few seconds at each symbol is the normal use.
- The view after a flip is the one a click on a row gives today (Settings › Chart, Bars at opening), so every symbol opens with the same number of bars.
- No button, menu item, palette command or setting for it: the shortcuts dialog and the guide list the keys, and a new control would need its own guide entry.
- The Screener, Movers and the Watch board are not in this round: they are pages over the chart, so nothing can follow, and the Watch board is LK16's. The Screener's results can be added to a watchlist and flipped there.
- Tab leaves the list in one press instead of one per row; in a replay every row stays a Tab stop, so none becomes unreachable.

## risks
- Provenance of the browser facts: headless Linux Chromium 159 on small in-memory pages, not the app and not Chrome or Edge on Windows. The axe result comes from a replica of the table with axe-core 4.14.1. No test suite was run and the app was not started. Only the matcher's code was type-checked and tried; the component, the store field, the undo and the drawing fix are a sketch. The new E2E must repeat these checks in the app.
- TradingView's keys come from a search result's excerpt of https://www.tradingview.com/charting-library-docs/v29/getting_started/Shortcuts (its Charting Library, not its site), and the dislike of Space from an excerpt of https://chromewebstore.google.com/detail/tradingview-magical-keybo/aplaifeggmkjehllicfccdmioeffbooh. Neither page was opened. www.tradingview.com is outside this session's allowed network, so allow it in the network settings to check. Whether TradingView needs its list open is unknown.
- No screen reader was tried. A grid whose rows, not cells, take the focus is common but is not the textbook form of the pattern.
- Landing on a compared symbol takes it out of the comparison for good: setSymbol drops it (store/chartStore.ts:220-221) and undo restores only the symbol and the interval (store/historyStore.ts:33-36 and 84-90). A click on that row does the same today; flipping past SPY makes it likelier. Not in this design: store/chartStore.test.ts:154-156 asserts the rule.
- A button clicked with the mouse keeps the focus, so Space presses it again until the chart or a row is clicked: right after opening the list from the side rail, Space closes it, as today (store/uiStore.ts:387-400). Alt+Down is the way out.
- Alt+Down and Alt+Up do not reach the list from a control that takes the arrows itself whatever modifier is held: a horizontal divider just dragged (components/ResizeHandle.tsx:77-85, components/GridSplitter.tsx:60-68), a strip of choices (components/SegmentedControl.tsx:46-62), the closed Chart type and Chart grid buttons, which open their menus (components/ChartTypeMenu.tsx:58-63, components/ChartLayoutMenu.tsx:32-37), and the sweep's heat map (components/EquitySweepHeat.tsx:56-69). A click on the chart frees them; item 8's one-line guard would free each for good.
- Somebody who pages with Space right after loading the page, or after clicking a panel too short to scroll, now changes the symbol instead.
- A held key charts twice, not once: the first step after 150 ms, because the system's repeat delay is longer, and then the landing.
- While the list is sorted by a live column (Chg%), its order moves under the flipping; next is always the next row on screen at that moment.
- With symbol sync in a grid, each landing loads up to four charts (store/workspaceStore.ts:264-270).
- The live badge blinks at each landing because the stream reopens (api/live.ts:132-137), as with a click today. Not fixed here: the stream puts the charted symbol first on purpose (components/useLivePrices.ts:14-19).
- Quotes are cut at 201 symbols (backend/app/api/quotes.py:18 and 50) while a list may hold 200 a section (backend/app/models/watchlists.py:14-15 and 23). On a longer list, with the sorted key, a landing past the cut shows no price until the next poll (a minute by default, api/market.ts:171-183).
- Line numbers are of c9b85e7. Merge origin/main first.
- If another item of this round edits Watchlist.tsx (the status line at 354-358, the row's markup), do them together.

## change_sites
- {"file": "/home/user/trade-nig-view/frontend/src/store/watchlistStore.ts:4-31", "what": "New unsaved field `ahead: string | null`; partialize (26) stays as it is"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/keyTarget.ts:41-46", "what": "New matcher `flipStep(event, pressed)` with its helper `pages`, on the existing outsideField"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/WatchlistKeys.tsx:1", "what": "New file, draws nothing: the hotkey, the last-press listener, the 150 ms timer, scrolling and focus. Check on Windows: no file differs from it by case only"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.tsx:213-215", "what": "Compute each section's shown symbols once; read `ahead` and the replay's mode (hooks above the early returns, 192-212)"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.tsx:362-363", "what": "role=\"grid\" and aria-label = the list's name on the table; render <WatchlistKeys order={...} />"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.tsx:401-419", "what": "Rows from the computed order; tint and aria-current from `marked`; one Tab stop"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.tsx:443-448", "what": "Enter only; Space is the matcher's"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.tsx:503", "what": "The heatmap's active tile follows `marked`"}
- {"file": "/home/user/trade-nig-view/frontend/src/store/historyStore.ts:26-31", "what": "`flip?: true` on the chart entry"}
- {"file": "/home/user/trade-nig-view/frontend/src/store/historyStore.ts:140-171", "what": "Consecutive flips merge; recordHistory marks a flip"}
- {"file": "/home/user/trade-nig-view/frontend/src/App.tsx:230-237", "what": "Recents skip a flip (only if D2 is answered so)"}
- {"file": "/home/user/trade-nig-view/frontend/src/api/market.ts:174-180", "what": "Quotes keyed by the sorted symbols; the URL's order unchanged"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/useRovingToolbar.ts:35", "what": "Ignore a held Alt, Ctrl, Shift or Meta"}
- {"file": "/home/user/trade-nig-view/frontend/src/drawings/manager.ts:251-255", "what": "Drop a half-placed drawing when the symbol's drawings are unloaded"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/shortcuts.ts:29-43", "what": "Two rows in the Chart section"}
- {"file": "/home/user/trade-nig-view/docs/adr/README.md:1", "what": "A row for the new ADR (0245 or later: 0244 is taken on origin/main); it amends 0186's Recent rule if D2 says so"}
- {"file": "/home/user/trade-nig-view/README.md:187", "what": "The keyboard flip in the features list; also docs/ROADMAP.md and HANDOFF.md (Hebrew)"}

## tests_touched
- {"file": "/home/user/trade-nig-view/frontend/src/App.test.tsx:181", "why": "BREAKS: findByRole('table') in the sidebar; role=\"grid\" hides the table role, so ask for 'grid'. The only unit test that looks the watchlist up by that role"}
- {"file": "/home/user/trade-nig-view/frontend/e2e/interface.spec.ts:32", "why": "BREAKS: page.getByRole('cell', { name: '+0.38%' }) is a watchlist cell, which becomes a gridcell inside a grid (checked with Playwright on a small table). The only E2E lookup by table or cell role that reaches the list: the others are inside other panels"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/shortcuts.test.ts:17-27", "why": "Fails until docs/guide/reference.md has the same two rows"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/keyTarget.test.ts:1", "why": "New file (none exists): flipStep on a row, on body, after a press in a scroller (scrollHeight must be faked, jsdom has no layout), in fields, with each modifier"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/Watchlist.test.tsx:36-113", "why": "Extend: one Tab stop, the arrows move the row at once and the chart after 150 ms (fake timers), a held key, the ends, the sorted order, a charted symbol that is not in the list, a replay, a dialog, a symbol picked meanwhile. No test asserts the rows' tabIndex, Space or the \"click to chart\" tooltip today"}
- {"file": "/home/user/trade-nig-view/frontend/src/store/historyStore.test.ts:40-62", "why": "Stays green (one symbol switch is still one step); add: a run of flips is one step, a click between two flips splits it, undo returns to the start"}
- {"file": "/home/user/trade-nig-view/frontend/src/api/shownQuotes.test.tsx:17-39", "why": "Stays green (the URL keeps its order, also Watchlist.test.tsx:90); add: another symbol of the same list asks nothing"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/useRovingToolbar.test.tsx:33-60", "why": "Stays green; add: Alt+Down does not move along the toolbar"}
- {"file": "/home/user/trade-nig-view/frontend/src/drawings/manager.test.ts:247-256", "why": "Add beside it: a half-drawn line is dropped when the symbol's drawings are unloaded"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/SymbolSearchDialog.test.tsx:44-50", "why": "Stays green (it calls setSymbol, not a flip); add: a flip is not in Recent, if D2 is answered so"}
- {"file": "/home/user/trade-nig-view/frontend/src/components/WatchlistColumnsMenu.test.tsx:69-128", "why": "Checked, stays green: it finds rows and column headers by role, which a grid keeps"}
- {"file": "/home/user/trade-nig-view/frontend/e2e/flip.spec.ts:1", "why": "New: click the chart and press Space, a held key, Alt+Down after a click on a toolbar button, Space after a click on the News text pages it, arrows and End in the list, quiet in a replay, a dialog and a field, one undo for the run. Wait for the legend before the first key (docs/FLAKES.md:37)"}
- {"file": "/home/user/trade-nig-view/frontend/e2e/demo.ts:44-59", "why": "One demoStep of the flip in the round's walkthrough, e2e/demo-<phase>.spec.ts (CLAUDE.md §9)"}
- {"file": "/home/user/trade-nig-view/frontend/e2e/a11y.spec.ts:21-46", "why": "No edit; it scans the list and must stay at zero violations with role=\"grid\""}
- {"file": "/home/user/trade-nig-view/frontend/e2e/workspace.spec.ts:35-112", "why": "Checked, stays green: rows found by role, as in planner.spec.ts:842; the tr[data-symbol] selectors of lanes, tase, tase-funds, smoke, watchlist-columns and demo-lk stay too"}
- {"file": "/home/user/trade-nig-view/frontend/e2e/guide-coverage.spec.ts:1", "why": "Checked, no new key: `row` is not among the walk's roles (guideWalk.ts:22-36) nor `grid` among its containers (88-104)"}

## guide_touched
- docs/guide/reference.md:257-266 (Chart rows of the shortcuts table): `| Chart | `Space` `Alt+↓` | Next symbol of the watchlist |` and `| Chart | `Shift+Space` `Alt+↑` | Previous symbol of the watchlist |`, word for word as shortcuts.ts
- docs/guide/chart.md:878-881 (The watchlist, The table): the keys in the list and from the chart, that the chart follows a moment after the last press, that the list must be on screen, and that Space pages a panel whose text you clicked
- docs/guide/chart.md:577 (Undo and redo): a run of flips is one step. The line is already imprecise: symbol and interval changes never merge (store/historyStore.ts:148)
- docs/guide/chart.md:65-66 (Recent): not the symbols passed by flipping, if D2 is answered so
- docs/guide/chart.md:570-571 (Bar replay): the flip keys are off in a replay
- docs/guide/controls.json: no entry to add or rename (no new button, menu item or field)
- docs/guide/img: no retake. The shortcuts dialog is in no picture, and the list at rest looks the same in sidebar.png, sidebar-split.png and watchlist-sectors.png

## conflicts
- {"source": "ADR 0186 (docs/adr/0186-small-additions.md:13-14) and docs/SA_PLAN.md:38-39", "what": "\"The chart's symbol, however it was picked, goes to the front\" of Recent. Leaving flips out goes against it, so it is asked as D2 and the new ADR amends 0186. SA_PLAN lists the rule among the defaults that were not asked"}
- {"source": "ADR 0112 (docs/adr/0112-addresses-tabs-and-type-roles.md:34)", "what": "It gave the two toolbars their arrow keys. Item 8 only makes them ignore a held modifier; the plain keys stay"}
- {"source": "ADR 0063 (docs/adr/0063-review3-v6-accessibility.md:44)", "what": "Zero axe violations on every screen: role=\"grid\" must stay clean. It did on a replica of the table, not in the app"}
- {"source": "ADR 0175 (docs/adr/0175-watchlist-columns-and-day-note.md)", "what": "No clash: next follows its sort inside each section, dragging stays off while sorted, and its set-keyed request is the model for item 7"}
- {"source": "docs/REVIEW3.md:472 (V6-20)", "what": "\"The chart takes no keyboard focus … No change now\". Kept: the design looks at the last press and does not make the chart focusable"}
- {"source": ".ux-profile.md:38-44 and 80-82", "what": "No clash: the marked row keeps the soft fill, the frame stays the focus ring's, and one Tab stop still reaches every row"}
- {"source": "CLAUDE.md §9 (user guide, demo) and §11", "what": "The guide lines, one demoStep and an ADR are part of the item"}
- {"source": "Parallel session RM10/RM11", "what": "RM10 is already on origin/main (42bc812a, 22 commits ahead of this checkout, read through the GitHub API). It took ADR 0244 and touched docs/guide/chart.md (391-396, no line shift), controls.json, README.md, ROADMAP.md, HANDOFF.md, docs/adr/README.md and e2e/guideWalk.ts, but none of the code files above. RM11 closes the phase in the same documents"}
- {"source": "Parallel session LK16", "what": "Open: the guide, its screenshots, a phase review and demo-lk.spec.ts (docs/LK_PLAN.md:40). Likely overlaps: docs/guide/chart.md, controls.json, README.md, ROADMAP.md, HANDOFF.md, docs/adr/README.md, and keyTarget.ts, which an LK commit changed on 2026-12-22 (eb473758). No unmerged work of either session was visible on origin's branches"}

## corrections
- There is no useKeyboardShortcuts. The global keys are components/useAppHotkeys.ts, useGlobalHotkey.ts and keyTarget.ts; App only calls the hook (App.tsx:216). drawingTools.ts has no key handler: Esc and Delete are the drawing manager's (drawings/manager.ts:572-597), the Alt+letters are in useAppHotkeys.ts:90-96.
- "The focus on the chart (or nowhere)" is not a usable condition. The chart never takes the focus (docs/REVIEW3.md:472): it is on body both after a click on the chart and after a click on a panel's text, where Space pages that panel. The rule has to look at the last press.
- The list's sections do not fold and it has no filter, only a sort inside each section (components/Watchlist.tsx:381-401).
- Digits open the symbol search too, not only A-Z (components/symbolSearch.ts:49).
- There is no video in the app. The sliders are the navigator, which ignores Space, and native inputs, which count as fields.
- useRovingToolbar is not a general roving-focus helper: buttons of a toolbar only (components/useRovingToolbar.ts:4).
- The guide's "Changes of the same kind within 0.6 s are one step" (docs/guide/chart.md:577) does not hold for the symbol and the interval (store/historyStore.ts:148).

## decisions
- {"question": "Which keys should go to the next and previous symbol when the focus is not in the list?", "options": [{"label": "Space and Alt+arrows", "detail": "Space / Shift+Space after a click on the chart, and Alt+Down / Alt+Up also after a click on a toolbar button. One hand for flipping, and a second key for when a button has the focus. A stray Space changes the symbol."}, {"label": "Alt+arrows only", "detail": "No accidental flips and the least code, but it takes both hands or leaving the mouse."}, {"label": "Space only", "detail": "TradingView's habit. After a click on a toolbar button, Space presses that button again until you click the chart or a row."}], "recommended": "Space and Alt+arrows", "why": "Space is the comfortable key and the one TradingView uses, but it has two costs only the user can weigh: it can change the chart by accident (a browser extension offers to switch it off on TradingView, saying lots of its users hate it), and a button you just clicked takes it for itself. Alt+arrows solve the second one. In all three options the plain arrows work inside the list."}
- {"question": "Should symbols you only flip past go into the symbol search's Recent group?", "options": [{"label": "No", "detail": "Recent keeps the ten symbols opened by search, a click or a link. A flipped symbol is in the watchlist anyway."}, {"label": "Yes, as today", "detail": "Every charted symbol counts. Ten flips replace the whole group."}], "recommended": "No", "why": "ADR 0186 says every charted symbol counts, however it was picked, so changing it needs the user's word."}
- {"question": "Should the keys also work when the watchlist is not on screen (another tab, or the side panel closed)?", "options": [{"label": "Only while the list is on screen", "detail": "On top, or below another tab with Open below, so News or Regime can stay open beside it. You always see what is next, and a stray Space does nothing without a list in view. In a window under 1,024 px the panel floats and a click on the chart closes it, so there the keys work only until that click."}, {"label": "Always on the chart", "detail": "Goes through the list shown last, even with the panel closed. You then do not see what comes next. It costs more: the list's order is computed outside the list, and a list sorted by a price column needs its prices polled while it is hidden."}], "recommended": "Only while the list is on screen", "why": "A matter of working habit: whether you flip with News, Statistics or a closed panel beside the chart. The recommended answer is the smaller one and can be widened later without undoing anything; Always needs the list's order and its prices kept outside the list."}
