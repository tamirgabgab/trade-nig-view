# menu: Addition 4 (the same symbol menu everywhere) and addition 5 (a sparkline in every symbol list) (size L)

## current
Paths are under frontend/src unless they start with backend/, docs/ or e2e/ (= frontend/e2e/).

(1) MENUS
- A right-click menu exists in three components only: the chart (components/ChartView.tsx:174-177 -> ChartArea.tsx:1569, 1601-1620 -> ChartContextMenu.tsx:34-209, active chart only), the watchlist (rows Watchlist.tsx:430-439, section titles 389-397) and the rail (Rail.tsx:110). The rail's menu is the list of pinned buttons, not a symbol menu.
- A watchlist row's items (Watchlist.tsx:284-343): Edit/Delete for a synthetic symbol (285-300), Add/Edit note… (317-322), Set/Clear as the ESPP/RSU stock (323-324), Remove from the watchlist (325-330), Move to <section> (331-342). It has no Open, alert, copy, other chart or other list. It is an ActionMenu labelled 'Symbol', fixed at the pointer (507-519). Its closeMenu ignores restoreFocus (188-190), so focus is lost after Esc. Rows are focusable (tabIndex 0, 419).
- components/ActionMenu.tsx: item fields 16-36, props 38-50. It focuses the active item on open (67-69) and closes on a press outside (71-80). A position:fixed menu moves itself inside the window (84-90) but has no max-height. Keys: arrows, Home, End, Esc, Tab (92-110). The label is the React key, so labels must be unique (130). onClose(true) runs BEFORE the pick (146-150), so focus put back there is what a dialog later returns to. It renders in place (no portal), so it must sit outside a table, list or button.

(2) EACH ACTION FOR AN ARBITRARY SYMBOL
- Open on the chart: exists. chartStore.setSymbol (store/chartStore.ts:212-224) + uiStore.setView (store/uiStore.ts:301-304). Each page has its own copy: today/TodayPage.tsx:27-30, markets/MarketsPage.tsx:34-37, research/ResearchPage.tsx:69-72, screener/ScreenerPage.tsx:51-56 (also sets 1D), board/WatchBoard.tsx:74-94 (also the interval and the watcher's indicators).
- Open in chart N: no function by that name, but activateChart(slot) (store/workspaceStore.ts:177-186) then setSymbol does it. setGrid('1x2') (191-212; '1x2' = two side by side, 31-34) shows a second chart. Both return silently in a replay (180, 193). updateChart (215-223) patches a chart that is not active and would skip the recents (App.tsx:231-237), undo (store/historyStore.ts:84-90) and symbol sync (workspaceStore.ts:264-269).
- Add to a watchlist: exists for the OPEN list only. useWatchlistEditor().edit(addSymbol) (components/useWatchlistEditor.ts:71-107; watchlistEdit.ts:29-36: no duplicates, end of the last section). An account's holdings list is read-only (61, 73-80). Adding by list name is a private function outside the editor's save queue (addedSymbol.ts:17-26). Precedent: the Screener's 'Add to <open list>' (screener/ScreenResults.tsx:86-93, ScreenerPage.tsx:373-385).
- Create alert: the server takes any universe symbol (backend/app/data/alerts.py:900-901, 1004, 2525-2537). The form is tied to the active chart: symbol, interval, data, decimals (components/AlertForm.tsx:96-101), indicator lines from data.views (102-120), close and level prefill (121, 139). openModal already carries a symbolSeed (uiStore.ts:307-309), but the form ignores it, and openDrawingAlert does not reset it (323-325).
- Note: works for any symbol on any page: openModal('symbolNote', symbol) (components/SymbolNoteDialog.tsx:19-37, mounted at App.tsx:307).
- Copy ticker: does not exist. 'Copy price' (ChartContextMenu.tsx:119-137) calls navigator.clipboard directly, which throws outside a secure context; AboutSettings.tsx:28-32 handles that.

(3) THE LISTS: the element that would carry the menu, and its click today
- Buttons or tiles that already stand for one symbol:
  - Today: movers TodayPage.tsx:235-247 -> chart; moved holdings 265-275 -> Portfolio (both through Row's button, 62-70).
  - Markets: Movers.tsx:126-135 -> chart; IndexTiles.tsx:30-53 and 55-69 -> chart; NewsCard.tsx:45-54 -> chart + News tab; the map's tiles research/SectorTreemap.tsx:108-131 -> chart (shared with Sectors > Map).
  - Sectors: SectorReturns.tsx:146-155 -> chart; RotationTab.tsx:257-268 -> follows it on the map; ResidualsTab.tsx:122-131 -> picks it.
  - Screener: ScreenResults.tsx:117-126 -> chart at 1D. Strategy Screener: components/ScreenerResults.tsx:143-152 -> chart with the strategy's signals.
  - Watch board: WatchBoard.tsx:181-198 -> chart, interval and indicators.
  - Agents > Recommendations: agents/Recommendations.tsx:278-295 -> picks the ticket.
  - Side panel: ScanPanel.tsx:153-162 and the day's-change tiles WatchlistHeatmap.tsx:52-67 -> chart.
- Plain text, no click at all:
  - Portfolio: Holdings portfolio/PortfolioPage.tsx:406-428, Transactions 535.
  - Accounts: agents/AccountDetail.tsx:299, 328, 369, 426.
  - Paper agents: agents/AgentDetail.tsx:251, 290, 325.
  - Others: Ranking.tsx:379, BoardPortfolio.tsx:55, FilterCard.tsx:222, ReconciliationTab.tsx:187, 222, 261.
- The chart opens only symbols in GET /symbols (api/market.ts:163-169). A holding outside the universe has has_bars=false (backend/app/api/ledger.py:148-149, 518-519).

(4) SPARKLINE
- components/Sparkline.tsx:8-39: 36x16, neutral colour (green and red stay for the day's change, comment 6-7), aria-hidden, nothing under 2 values. Used only at Watchlist.tsx:81 and IndexTiles.tsx:52.
- Watchlist data: Quote.spark, the last 20 daily closes (backend/app/data/bar_service.py:181-200, 1616). Index tiles: /markets/overview's own spark (backend/app/api/markets.py:91-93, 218).
- /quotes is cache-only, at most 201 symbols (backend/app/api/quotes.py:18, 50). Each symbol asked goes to the head of the backfill queue, which is why the app does not ask for the whole universe (api/market.ts:188-192).
- Today's movers: Mover has no spark (backend/app/api/today.py:105-110), but each is built from a Quote that holds one (303-314).
- Markets' movers: StockRow has none (markets.py:102-107), but each stock's daily frame is already read (234).
- Screener: ScreenHit has none (backend/app/models/screens.py:314-318). The run reads each symbol's whole daily frame and cuts it to the last closed bar (backend/app/api/screens.py:332-339), so 20 closes cost no extra read. Rows are at most 135 (trading universe) or 200 (a watchlist). Saved results are read back from storage (475-479), so a new field needs a default.
- Claude's tools: only /quotes carries spark, and it is dropped (backend/app/tools/catalog.py:252).

(5) ACCESSIBILITY AND E2E
- ActionMenu already gives a named role=menu with menuitem roles (117-142).
- expectAccessible checks WCAG 2.0/2.1 A and AA and moves the mouse to (1, 899) first (e2e/fixtures.ts:225-240). Only a press closes the menu, so an open menu can be scanned. By grep, e2e/a11y.spec.ts has no scan of Today, the Screener, the Watch board, the Portfolio or Agents, and none of an open right-click menu.
- The guide walk opens only the rail's right-click menu (e2e/guideWalk.ts:313-314). The other right-click menus are hand-written 'manual' entries (ADR 0087:31).
- My check on a static page (headless Chromium, Linux): Shift+F10, the Menu key and a right-click each fire one contextmenu event on the focused button or row, at its centre for the keyboard. So no key handler is needed.

## design
One menu component mounted once; each list adds one attribute to the button it already has.

A. components/SymbolMenu.tsx (new), mounted in App.tsx beside SymbolNoteDialog (307).
- One document 'contextmenu' listener. It does nothing when event.defaultPrevented (the chart, the watchlist's rows and the rail keep their own menus), when event.target.closest('[data-symbol-menu]') is null, or when the symbol is not in useSymbols(). The browser's own menu then stays.
- Otherwise it keeps {symbol, x, y, carrier} with usePresence and renders ActionMenu label="Symbol", style {position:'fixed', left, top, maxHeight:'100%', overflowY:'auto'}. onClose(true) focuses the carrier.

B. The carrier: data-symbol-menu={symbol} on the button or tile that already stands for one symbol. No wrapper, no nested interactive element, no change of accessible name. Today's Row gets an optional `symbol` prop for it.

C. components/useSymbolItems.ts (new) returns (symbol) => MenuItem[], in this order:
1. Open on the chart: setSymbol + setView('chart').
2. Open in chart N (<its symbol>), one per other shown chart: activateChart(N), setSymbol, setView. With one chart shown, Open beside the chart: setGrid('1x2'), then the same on slot 1 (decision 2). Disabled with the hint 'after the replay' in a replay (wording as ChartLayoutMenu.tsx:58). Left out while Sync symbol is on.
3. Create alert…: openModal('alert', symbol).
4. Add note… / Edit note…: openModal('symbolNote', symbol).
5. Add to <open list>: editor.edit((s) => addSymbol(s, symbol)) + toast. Left out when the symbol is already in the list or the list is read-only.
6. Copy <display>: copyText.
The watchlist's row menu puts these first, then a divider and its own items, and drops its own note item (317-322) because labels must be unique. It gets the same max-height, and its closeMenu returns focus to the row.

D. Alert for a symbol that is not on the chart.
- AlertForm: symbol = symbolSeed || chart symbol. The chart's `data` is used only when seed is '' or equals the chart's symbol; otherwise null, which leaves Price, the clock's kinds and Correlation break. Decimals from useSymbols(); level from the symbol's last close.
- AlertDialog mounts the form once useQuotes([symbol]) (api/market.ts:174, to be exported) holds THAT symbol, found by symbol and not by index, because keepPreviousData can hand back the previous one (181). On an error it opens with an empty level.
- openDrawingAlert also sets symbolSeed: ''.

E. components/copyText.ts (new): try/await as in AboutSettings.tsx:28-32, with the toast and the error. Used by Copy <display> and by Copy price, which fixes its throw outside a secure context.

F. Sparkline: a `spark: list[float]` field on answers that already hold the closes. No new request.
- today.py Mover: list(q.spark).
- markets.py StockRow: frame.close[-SPARK:], as IndexTile at 218.
- models/screens.py ScreenHit: default []; _Screened gets it from the frame already cut to the last closed bar.
- UI: <Sparkline values={…} /> in a narrow column with a visually hidden header 'Last 20 days' (as Watchlist.tsx:368-371). In Today, after the symbol's span.

G. Only with decision 1's second option: components/SymbolButton.tsx (new), a table symbol that charts on click and carries the attribute; plain text when the chart cannot open it. Used in Portfolio Holdings (h.chart_symbol) and the agents' positions, orders and trades.

Size: L with the recommended options. It comes down to M without G and without the Screener's sparkline.

## defaults
- The menu sits on the button or tile that stands for one symbol, not on the whole row. Rows also hold numbers you may want to copy and other buttons (the Watch board has five), and a focused button already gives the keyboard route.
- The attribute is new (data-symbol-menu), not data-symbol. That one is already on the watchlist's rows and the rotation map's points and is used by unscoped E2E selectors, and visited pages stay in the DOM.
- 'Open in chart N' makes that chart the active one. Setting its symbol there goes through the normal path, so recents, undo and sync keep working, with no new store function.
- While Sync symbol is on, the chart-N items are left out: every chart would take the symbol, the same as 'Open on the chart'. In a replay they are disabled with the hint 'after the replay', the wording the grid menu uses.
- 'Open on the chart' only sets the symbol. The list's own click keeps its extras (1D from the Screener, the watcher's indicators from the Watch board, the News tab from Markets' news).
- The menu also covers buttons whose click does something else (follow on the rotation map, pick in Residuals, pick a ticket), since they still stand for one symbol.
- 'Add to <list>' uses the open watchlist and names it, as the Screener's button does. It is left out when the symbol is already there or the list is a read-only holdings list.
- Copy copies the name as shown and the item says which: 'Copy NVDA'.
- No key handler: the browser fires the same event for Shift+F10 and the Menu key.
- After Esc or a pick, focus returns to the button, and a dialog opened from the menu returns there too. The watchlist's menu gets the same fix.
- The menu keeps the name 'Symbol', which E2E already uses.
- In the watchlist the shared items come first, then its own (ESPP/RSU, Remove, Move to, and Edit/Delete for a synthetic symbol), which stay there only.
- No menu inside dialogs (they are drawn above it), on alerts and calendar events (they are not symbols), or on a symbol the chart cannot open: there the browser's own menu stays.
- The sparkline keeps its neutral colour and stays hidden from screen readers. Its column has a hidden header, does not sort and is not added to the CSV.
- The closes travel in answers that already have them instead of a second /quotes request: no extra poll, no late arrival, no change to the download queue.
- With decision 1's second option, only Holdings and the agents' positions, orders and closed trades change. Transactions, the journals, Ranking, Capital split, the filter and Reconciliation stay text: they are records of the past or symbols the chart may not have.

## risks
- Not run: activateChart(N) followed by setSymbol and setView from another page. I read the code of each; the sequence needs its own unit and E2E case.
- Not run in the app: that the document listener sees preventDefault from the chart, the watchlist and the rail. It rests on React attaching its handlers to the root container, which runs before document.
- The keyboard check (Shift+F10, the Menu key) ran on a static page in headless Chromium on Linux, not on Windows. It is worth one step for the user's eye.
- A stale quote: useQuotes keeps the previous symbol's answer while a new one loads (market.ts:181), so the alert's level must be taken by symbol or it would show the last symbol's price.
- A stale seed: without the reset in openDrawingAlert, a drawing alert opened after a list's alert would be created on the wrong symbol.
- Right-clicking elsewhere on a row still gives the browser's menu. That keeps Copy for a selected number, but the target is only the symbol, not the whole row.
- The sparkline always shows 20 days. Beside a 1Y or 3Y period in Markets' movers it can point the other way from the number.
- The Screener's closes are dividend-adjusted (get_bars' default, bar_service.py:1237), while the watchlist's Quote.spark is not, so the two lines can differ slightly around a dividend.
- Screens saved before the change show no sparkline until they are run again.
- Every stock row of /markets/overview would carry 20 closes on each poll although only 5 rows are shown. It is a local request, and I did not measure the size.
- Hidden pages stay in the DOM once visited (App.tsx:276-292). Unscoped selectors on data-symbol (lanes.spec.ts:58, workspace.spec.ts:115, smoke.spec.ts:270, demo-lk.spec.ts:448) are why the new attribute has its own name.
- I did not check the grid split below 1100 px, where two charts side by side are narrow.
- The rows of the Alerts list, the calendar's events, and clickable rows with no focusable element (RelationsTab.tsx:295, EventResults.tsx:351) are left out. 'Everywhere' therefore means every list of symbols, not every mention of one.

## change_sites
- {"file": "frontend/src/components/SymbolMenu.tsx:1", "what": "New: the document contextmenu listener, its state with usePresence, and the ActionMenu at the pointer"}
- {"file": "frontend/src/components/useSymbolItems.ts:1", "what": "New: (symbol) => MenuItem[], shared by SymbolMenu and the watchlist's row menu"}
- {"file": "frontend/src/components/copyText.ts:1", "what": "New: clipboard write with try/await, a toast and an error"}
- {"file": "frontend/src/App.tsx:307", "what": "Mount <SymbolMenu /> beside SymbolNoteDialog"}
- {"file": "frontend/src/components/Watchlist.tsx:188-190", "what": "closeMenu(restoreFocus): focus goes back to the row (today it is lost)"}
- {"file": "frontend/src/components/Watchlist.tsx:315-343", "what": "Shared items first, then a divider and the list's own items; drop the duplicate note item (317-322)"}
- {"file": "frontend/src/components/Watchlist.tsx:507-519", "what": "maxHeight 100% and overflowY auto: the menu grows by up to six items plus a 'Move to' per section"}
- {"file": "frontend/src/components/WatchlistHeatmap.tsx:52", "what": "data-symbol-menu on the tile"}
- {"file": "frontend/src/components/ScanPanel.tsx:153", "what": "data-symbol-menu on the symbol button"}
- {"file": "frontend/src/components/ScreenerResults.tsx:143", "what": "data-symbol-menu on the strategy screener's symbol button"}
- {"file": "frontend/src/today/TodayPage.tsx:62-70", "what": "Row: optional `symbol` prop that sets data-symbol-menu on its button"}
- {"file": "frontend/src/today/TodayPage.tsx:235-247", "what": "Movers: pass the symbol; Sparkline after the symbol's span"}
- {"file": "frontend/src/today/TodayPage.tsx:265-275", "what": "Holdings that moved: pass the symbol"}
- {"file": "frontend/src/today/Today.module.css:57-65", "what": "The row aligns to the baseline: the sparkline needs align-self: center"}
- {"file": "frontend/src/markets/Movers.tsx:108-147", "what": "Colgroup, hidden header and cell for the sparkline; data-symbol-menu on the button (126)"}
- {"file": "frontend/src/markets/IndexTiles.tsx:30", "what": "data-symbol-menu on the index's button, and at 55 on its ETF's button"}
- {"file": "frontend/src/markets/NewsCard.tsx:45", "what": "data-symbol-menu on the symbol button"}
- {"file": "frontend/src/research/SectorTreemap.tsx:108", "what": "data-symbol-menu on the tile (Sectors > Map and Markets' map)"}
- {"file": "frontend/src/research/SectorReturns.tsx:146", "what": "data-symbol-menu on the symbol button"}
- {"file": "frontend/src/research/RotationTab.tsx:257", "what": "data-symbol-menu on the button that follows the symbol"}
- {"file": "frontend/src/research/ResidualsTab.tsx:122", "what": "data-symbol-menu on the button that picks the symbol"}
- {"file": "frontend/src/screener/ScreenResults.tsx:106-131", "what": "data-symbol-menu on the button (117); a sparkline column after Symbol (decision 3)"}
- {"file": "frontend/src/board/WatchBoard.tsx:181", "what": "data-symbol-menu on the symbol button (LK16 may touch this file)"}
- {"file": "frontend/src/agents/Recommendations.tsx:278", "what": "data-symbol-menu on the ticket's button"}
- {"file": "frontend/src/components/AlertDialog.tsx:6-11", "what": "Wait for the seeded symbol's quote before mounting the form, and pass it on"}
- {"file": "frontend/src/components/AlertForm.tsx:96-121", "what": "Symbol from symbolSeed; data null unless it is the chart's symbol; decimals and close from the symbol and its quote"}
- {"file": "frontend/src/store/uiStore.ts:323-325", "what": "openDrawingAlert resets symbolSeed; the field's comment (171-173) names its new use"}
- {"file": "frontend/src/api/market.ts:174", "what": "Export useQuotes"}
- {"file": "frontend/src/components/ChartContextMenu.tsx:119-137", "what": "Copy price through copyText"}
- {"file": "frontend/src/api/markets.ts:42-46", "what": "StockRow.spark; read it in parseOverview (near 169), [] when absent"}
- {"file": "backend/app/api/today.py:105-110", "what": "Mover.spark; filled at 304-314 from the quote already read"}
- {"file": "backend/app/api/markets.py:102-107", "what": "StockRow.spark; filled at 235-239 as IndexTile does at 218"}
- {"file": "backend/app/models/screens.py:314-318", "what": "Decision 3: ScreenHit.spark with default [] (saved results have none)"}
- {"file": "backend/app/api/screens.py:240-245", "what": "Decision 3: _Screened.spark, set at 386 from the closed bars and passed on at 437-441"}
- {"file": "frontend/src/api/schema.ts:1", "what": "Regenerated by scripts/gen-api"}
- {"file": "frontend/src/components/SymbolButton.tsx:1", "what": "Decision 1, second option: new button for a symbol in a table"}
- {"file": "frontend/src/portfolio/PortfolioPage.tsx:407", "what": "Decision 1, second option: Holdings' symbol as SymbolButton with h.chart_symbol; text when !h.has_bars"}
- {"file": "frontend/src/agents/AccountDetail.tsx:299", "what": "Decision 1, second option: also 328 (orders) and 369 (closed trades)"}
- {"file": "frontend/src/agents/AgentDetail.tsx:251", "what": "Decision 1, second option: also 290 (orders)"}

## tests_touched
- {"file": "backend/tests/api/test_xy4_unchanged.py:36-44", "why": "Compares a whole free-screener run with a recorded file whose rows have only symbol, time, decimals and values: a ScreenHit.spark must be stripped in the test"}
- {"file": "backend/tests/api/test_nt3_unchanged.py:147-156", "why": "The same, twice: result.rows and the saved screen's stored result.rows are recorded without spark"}
- {"file": "backend/tests/api/test_screens.py:89", "why": "Add: spark is the last 20 closed closes; an old stored result with no spark still parses. No whole-row comparison there by grep"}
- {"file": "backend/tests/api/test_today.py:122-127", "why": "Add: a mover's spark. No whole-mover comparison there by grep"}
- {"file": "backend/tests/api/test_markets.py:68", "why": "Add: a stock row's spark beside the index tile's. No whole-member comparison there by grep"}
- {"file": "frontend/src/markets/Movers.test.tsx:18-32", "why": "A typed StockRow literal: tsc fails until it has spark; add a sparkline case"}
- {"file": "frontend/src/api/markets.test.ts:15-29", "why": "A typed StockRow literal needs spark; the parser test (140) has a member with none, so the parser must give []"}
- {"file": "frontend/src/today/TodayPage.test.tsx:42", "why": "The mover fixture has no spark, and Today's answer is not parsed field by field (api/today.ts:16-21): a missing field would crash the row. Line 95's click by name stays"}
- {"file": "frontend/src/screener/ScreenerPage.test.tsx:30-34", "why": "Result rows with no spark: the table must read an absent one as none. Row headers at 196 are unchanged"}
- {"file": "frontend/src/components/AlertDialog.test.tsx:51", "why": "Opens with an empty seed: must stay the chart's own form. Add: a seeded symbol gives its title, its last close and no indicator options"}
- {"file": "frontend/src/components/drawingAlerts.test.tsx:103", "why": "Add: a drawing alert opened after a list's alert is on the chart's symbol (the seed is reset)"}
- {"file": "frontend/src/components/Watchlist.test.tsx:145-160", "why": "Picks items by name (also 195-196, 254-260), so it stays green; add: shared items first, one note item, Esc returns focus to the row"}
- {"file": "frontend/src/components/SymbolNoteDialog.test.tsx:94-103", "why": "Covers a watchlist row's note; the note item now comes from the shared hook with the same label"}
- {"file": "frontend/src/components/ChartContextMenu.test.tsx:16-33", "why": "Copy price through the helper: writeText is still called at once. Indicators.test.tsx:429-444 is the same path"}
- {"file": "frontend/src/components/SymbolMenu.test.tsx (new)", "why": "Opens on a carrier; leaves the browser's menu elsewhere, on an unknown symbol and after preventDefault; the items per grid, replay and sync; focus return; axe on the open menu"}
- {"file": "frontend/e2e/smoke.spec.ts:269-277", "why": "Finds the watchlist's menu by the name 'Symbol' at the window's right edge: keep that label; the menu is now taller"}
- {"file": "frontend/e2e/today.spec.ts:24", "why": "Reads a mover row's first span as the symbol: the sparkline must come after it"}
- {"file": "frontend/e2e/guide-coverage.spec.ts:29-47", "why": "Fails on a control with no entry: only decision 1's new buttons add walked controls"}
- {"file": "frontend/e2e/a11y.spec.ts:160", "why": "Add a scan with the symbol menu open (on Markets, scanned near this line)"}
- {"file": "frontend/e2e/multichart.spec.ts:28", "why": "The place for an E2E case of Open in chart 2 / Open beside the chart"}
- {"file": "frontend/e2e/guide-shots.spec.ts:111-123", "why": "Retakes today.png; also the screener (189-201) and markets (1019-1029); with decision 1's second option portfolio (526-532), agents-paper (1483) and agents-account (1508)"}
- {"file": "frontend/e2e/planner.spec.ts:844-845", "why": "Right-clicks a watchlist row and picks by name: unchanged labels keep it green. The same for tase.spec.ts:93-94 and synthetic.spec.ts:124-138"}

## guide_touched
- docs/guide/chart.md: new section '### The symbol menu' after '### The watchlist' (860-891), anchor guide-chart#the-symbol-menu: where it opens (right-click, Shift+F10, the Menu key), its items, and which lists have it
- docs/guide/chart.md:883-885: a watchlist row's right-click list starts with the shared items
- docs/guide/chart.md:886-887: the day's-change tiles have the menu
- docs/guide/chart.md:166-173: an alert opened from a list: its Watch options and its level
- docs/guide/chart.md:584-593 (Several charts): Open in chart N and Open beside the chart
- docs/guide/chart.md:949: Today's movers show a line of the last 20 closes
- docs/guide/chart.md:1033-1035: the Screener's results: the sparkline and the menu
- docs/guide/chart.md:1057: the Watch board's Symbol column has the menu
- docs/guide/markets.md:17 and 53-61: the menu, and the movers' sparkline (the last 20 days, whatever the period)
- docs/guide/research.md:70: the menu
- Decision 1, second option: docs/guide/portfolio.md:84-90 and docs/guide/agents.md:347-349: a click on a symbol charts it
- controls.json, 'manual' (near 2174), all to guide-chart#the-symbol-menu: 'Symbol menu (right-click) › ' + 'Open on the chart', 'Open in chart <n> (<symbol>)', 'Open beside the chart', 'Create alert…', 'Add note… / Edit note…', 'Add to <list>', 'Copy <symbol>'. Line 2174 (the row menu's note) stays valid
- controls.json, 'patterns': none for the lists that already have a button, since their names do not change (lines 29, 55, 56, 59, 69, 81, 94, 101, 102). Decision 1's second option: a new pattern for Portfolio's symbols ('^Portfolio › Holdings › Holdings › [\\^A-Z0-9.=-]+$' -> guide-portfolio#holdings-and-cost) and one for the accounts' tables -> guide-agents#accounts; the paper agents' buttons are already covered by line 71
- Screenshots: today.png, markets.png, screener.png. Decision 1's second option: also portfolio.png, agents-account.png, agents-paper.png
- README.md features and a new ADR (the symbol menu, its carrier rule, the sparkline's source)

## conflicts
- {"source": "Parallel session LK16", "what": "Closes Phase LK (docs/LK_PLAN.md:40: guide, screenshots, review, walkthrough). Likely the same files: board/WatchBoard.tsx (one attribute at 181), docs/guide/chart.md, controls.json and docs/guide/img. The PNGs cannot be merged: retake them after merging main"}
- {"source": "Parallel sessions RM10 and RM11", "what": "Work on the Portfolio page and its guide (docs/RM_PLAN.md:90-91, 99). They meet decision 1's second option at portfolio/PortfolioPage.tsx:406-428, docs/guide/portfolio.md, controls.json:117-119 and portfolio.png; TodayPage.tsx may be shared too"}
- {"source": "ADR 0161 (the free screener)", "what": "Every value is read on the last CLOSED daily bar, with no live price. A sparkline from /quotes could end on a bar still forming, so it must come from the run's own frame. Saved results keep none until the screen is run again"}
- {"source": "frontend/src/api/market.ts:188-192 (E0, E1)", "what": "Quotes are deliberately not asked for the whole universe, since each puts its symbol at the head of the backfill queue. This rules out useQuotes for the Screener's rows"}
- {"source": "ADR 0192 (Today)", "what": "One read, nothing new computed: met, since the mover's quote already holds the closes"}
- {"source": "ADR 0084 (Markets)", "what": "Movers are 5 a list in a 360 px column. The sparkline's width comes out of the Name column, which already ends with an ellipsis (Markets.module.css:177-205)"}
- {"source": "ADR 0085 (several charts)", "what": "The grid and the active chart wait during a replay, and symbol sync is off at first. The chart-N items are disabled in a replay and left out while symbol sync is on"}
- {"source": "ADR 0087:31 (the user guide)", "what": "Right-click menus are 'manual' entries, since the walk does not reach them: the new items are written by hand and only their heading is checked"}
- {"source": ".ux-profile.md:80-82", "what": "Overlays must restore focus on close. The watchlist's menu breaks this today (Watchlist.tsx:188-190); the round fixes it"}
- {"source": "CLAUDE.md section 10 (the ledger is personal)", "what": "'Add to <list>' on a holding puts its ticker, not its amounts, in a watchlist, and Claude's tools read the watchlists (backend/app/tools/catalog.py:240-243). It happens only on the user's own pick"}
- {"source": "CLAUDE.md section 9 (end of a round)", "what": "New API fields and schema.ts are shared code, so the full suite runs locally. The round also needs its demo steps and an ADR: 0244 is the next free number at this HEAD, and the parallel sessions may take it"}

## corrections
- 'A symbol in ... Portfolio, Agents ... only opens the chart when clicked': wrong for both. Portfolio's symbols are plain text (PortfolioPage.tsx:407, 535), and so are the agents' tables (AccountDetail.tsx:299, 328, 369; AgentDetail.tsx:251, 290). A click on a recommendation picks the ticket (Recommendations.tsx:283-285).
- Today: only some rows chart a symbol: the movers (TodayPage.tsx:239-241), a symbol's calendar event and data problems (with the quality panel). Moved holdings open the Portfolio (269), fills open the account (125-127).
- Sectors: only Returns and Map chart a symbol. Rotation follows it on the map (RotationTab.tsx:261-264) and Residuals picks it (ResidualsTab.tsx:126-128).
- Some clicks do more than open the chart: the Screener also sets 1D (ScreenerPage.tsx:51-56), the Watch board also sets the interval and adds the watcher's indicators (WatchBoard.tsx:74-94), and Markets' news also opens the News tab (NewsCard.tsx:48-50).
- 'A right-click menu exists only on the chart, the watchlist and the rail': true as places, but the rail's menu pins and unpins its buttons (Rail.tsx:110) and has nothing to do with a symbol.
- The watchlist's menu is not a ready model for the six actions. Of them it has only the note; it lacks Open, alert, copy, another chart and another list (Watchlist.tsx:315-343).
- 'A sparkline in every symbol list' is not all new: the watchlist (Watchlist.tsx:81) and Markets' index tiles (IndexTiles.tsx:52) have one already.
- The sparkline's data is not only the quotes API: the index tiles take theirs from /markets/overview (backend/app/api/markets.py:218).
- 'A Screener with hundreds of rows': at most 135 on the trading universe or 200 on a watchlist. The cost is not the problem, since the run already reads every symbol's bars. The objections to /quotes there are the download queue's order and a bar still forming.
- Shift+F10 and the Menu key need no new code. The browser turns them into the same event, and the watchlist's focusable rows should already respond to them (checked on a static page in Chromium, not in the app).
- The alert dialog has no way today to work on a symbol that is not on the chart: it reads the active chart for the symbol, the price and the indicators (AlertForm.tsx:96-121).

## decisions
- {"question": "Which lists get the symbol menu in this round?", "options": [{"label": "Every list where the symbol is already a button", "detail": "Today, Markets, Sectors, the Screener, the Watch board, the agents' recommendations, Scan and the watchlist. Nothing changes in how the lists look. Portfolio's Holdings and the agents' tables stay without it, because their symbols are plain text today.", "mock": "  [NVDA]   <- right-click, Shift+F10 or the Menu key\n  +----------------------------+\n  | Open on the chart          |\n  | Open in chart 2 (MSFT)     |\n  |----------------------------|\n  | Create alert...            |\n  | Add note...                |\n  | Add to Default             |\n  | Copy NVDA                  |\n  +----------------------------+"}, {"label": "Those, plus Portfolio's Holdings and the agents' positions, orders and trades", "detail": "The symbol there becomes a button: a click opens its chart, a right-click the menu. It adds a control to each row, two guide entries and up to three retaken screenshots, and it touches the Portfolio page that RM10 and RM11 are also changing.", "mock": "Portfolio > Holdings\nnow    Brokerage   AAPL         10.00   $100.20    (plain text)\nafter  Brokerage  [AAPL]        10.00   $100.20    click: chart, right-click: menu\n       Brokerage   NOBARS.TA   No bars  [Prices]   no bars: stays text"}], "recommended": "Those, plus Portfolio's Holdings and the agents' positions, orders and trades", "why": "The item names Portfolio and Agents, and today there is no way from a holding or an open position to its chart. It is also what makes the round large, and it should wait for RM10's push to avoid a clash on the same page."}
- {"question": "With only one chart on screen, what should 'Open in another chart' do?", "options": [{"label": "Split the screen: 'Open beside the chart'", "detail": "The grid becomes two charts side by side, with the picked symbol in the second one, which becomes active. The open layout saves this as it saves any change; the Chart grid menu goes back to one chart.", "mock": "Open on the chart\nOpen beside the chart   ->   +--------+--------+\n                             |  AAPL  |  NVDA  |\n                             +--------+--------+"}, {"label": "Offer it only when two or more charts are shown", "detail": "With one chart the menu has only 'Open on the chart'. The grid never changes from a list.", "mock": "Open on the chart        (one chart: no second item)\nCreate alert...\nAdd note..."}], "recommended": "Split the screen: 'Open beside the chart'", "why": "With one chart on screen the item would otherwise never appear. It is a workflow choice because it changes the grid, and the open layout with it."}
- {"question": "Which lists get a sparkline (the small line of the last 20 daily closes)?", "options": [{"label": "The movers only, in Today and in Markets", "detail": "The data is already read for both. In Markets the line's width comes from the Name column.", "mock": "Markets > Movers (360 px)\nnow    Symbol  Name                     Day\n       NVDA    NVIDIA Corporation    +3.10%\nafter  Symbol  Name                     Day\n       NVDA    NVIDIA Corp...  _/\\_/  +3.10%\n\nToday > Movers\n       NVDA    _/\\_/          120.00  +5.26%"}, {"label": "The movers and the Screener's results", "detail": "Also a line per passing symbol, on the same closed bars the screen read, with no extra request. Screens saved earlier show none until they are run again.", "mock": "The two above, and\nScreener > results\n       Symbol           Last bar     Price   Change %\n       NVDA    _/\\_/    20/11/2026  120.00    +1.50%\n       MSFT    __/\\_    20/11/2026  410.20    +0.80%"}, {"label": "Every symbol list", "detail": "Also Holdings, the Watch board, Sectors' returns and the news. This needs new requests, tables that already have about ten columns get one more, and beside a past trade today's line would mislead.", "mock": "All of the above, and\nHoldings      AAPL _/\\_/  10.00  $100.20 ... (11 columns today)\nWatch board   Pullback  NVDA _/\\_/  Met ...  (11 columns today)"}], "recommended": "The movers and the Screener's results", "why": "These are the lists where you look for something new, so the recent shape helps, and the closes are already in hand. The other tables are full, and most have the chart one click away."}
- {"question": "'Create alert...' from a list: where does the form open?", "options": [{"label": "Over the page you are on", "detail": "The list stays behind it and the level starts at that symbol's last close. The form offers price, time of day, opening bell, % move, ORB and correlation break, but not indicators, because those come from the chart.", "mock": "+-- Create alert on NVDA ------------+\n| Watch      [ Price            v ]  |   no indicators here\n| Condition  [ Crossing         v ]  |\n| Level      [ 120.00             ]  |\n+------------------------------------+\n(Today stays open behind it)"}, {"label": "On the chart, after opening the symbol there", "detail": "The page closes, the symbol opens on the chart, then the full form opens with that chart's indicators too. Back returns to the list.", "mock": "Today  ->  NVDA on the chart  ->  +-- Create alert on NVDA --+\n                                  | Watch [ Price / RSI ... ] |\n                                  +---------------------------+"}], "recommended": "Over the page you are on", "why": "A price alert is the usual reason to act from a list, and the note already opens over the page the same way. When you want an indicator alert, 'Open on the chart' is the first item in the same menu."}
