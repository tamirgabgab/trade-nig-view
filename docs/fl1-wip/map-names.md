# names: F1: one symbol, one name (size M)

## current
1. WHERE THE NAME COMES FROM
- The file: backend/config/universe.toml holds 135 symbols, each with `display` ("short name shown in the UI", line 2). 18 differ from the ticker: ^GSPC SPX, ^NDX NDX, ^IXIC IXIC, ^DJI DJI, ^VIX VIX, ^SP500TR SPXTR, ^TA125.TA TA125, TA35.TA TA35, CL=F CL1!, GC=F GC1!, SI=F SI1!, DX-Y.NYB DXY, JPY=X USDJPY, GBPUSD=X GBPUSD, ILS=X USDILS, BTC-USD BTC, ETH-USD ETH, SOL-USD SOL. Every stock and ETF in the file has display = ticker.
- The API: `display` is required (backend/app/models/symbols.py:49). Universe refuses a duplicate symbol or display (backend/app/data/universe.py:44-49), resolves by either name (79-87) and searches both (89-101). GET /api/symbols (backend/app/api/symbols.py:18-32) returns the file's symbols, the added ones and the synthetic ones. The frontend reads it with useSymbols() (frontend/src/api/market.ts:163-169, query key ['symbols'], staleTime Infinity).
- By kind. Index, future, FX, crypto: the 18 above. Tel Aviv share: display = ticker (TEVA.TA); only the two indexes have a short name. Added Tel Aviv security: display = its ticker (backend/app/data/tase_search.py:122). Synthetic symbol: display = SYN:... (backend/app/models/synthetic.py:82). Pair: a symbol with two names as well. Its key is SYN:AAPL_SPY (or SYN:AAPL-SPY for a spread, synthetic.py:383-388) and its display is AAPL/SPY, built from the legs' RAW tickers (synthetic.py:391-392). So the names that differ are the 18 and every saved pair. Past member of the research universe: display = ticker (backend/app/data/research.py:154), and it is not in /api/symbols. A ticker the app does not know, in the planner: what was typed (backend/app/planner/data.py:192).
- Fallback: the raw ticker, written by hand each time. `universe.get(symbol)?.display ?? symbol` in components/Watchlist.tsx:220,284; `useSymbols().data?.find(...)?.display ?? symbol` in components/AlertForm.tsx:99, WatcherForm.tsx:98, TopToolbar.tsx:55, ChartBackdropDialog.tsx:48; variants in GeneralSettings.tsx:77, useSessionStart.ts:58, lab/ReplayLab.tsx:36, ChartArea.tsx (from `info`), useChartSnapshot.ts:51,57. There is no shared map, hook or component.

2. WHAT EACH SCREEN SHOWS (all of frontend/src, from an AST scan of every .ts/.tsx file, then read by eye)
Group A, the display name today: Watchlist.tsx:454-461, WatchlistHeatmap.tsx:58,63, TopToolbar.tsx:79,87, SymbolSearchDialog.tsx:131,153,210,221, usePaletteCommands.ts:390, SymbolCard.tsx:40, CompareLegend.tsx:47,56,57, ChartArea.tsx:480,502,561,1050,1362,1388, useChartSnapshot.ts:51,57, animatedScenes.ts:65, AlertForm.tsx:198-294,380 (an alert's title is saved with the display), WatcherForm.tsx:308, ChartBackdropDialog.tsx:54, GeneralSettings.tsx:77,81,160, useSessionStart.ts, addedSymbol.ts:44,78,108, ActionsSummarySection.tsx:64, BackfillSection.tsx:195,227,247,264,286,300, ScanPanel.tsx:56,161,196, ShuffleFields.tsx:57, TwinFit.tsx:91, PairFields.tsx:49, lab/SourcePicker.tsx:103, api/bars.ts:68-70 (all under components/ unless another folder is named); markets/IndexTiles.tsx:34,45,58,59,64, MarketMap.tsx:68,71, Movers.tsx:129,134, NewsCard.tsx:48,53; desk/DeskTrigger.tsx:115; research/SectorReturns.tsx:40-83,149,154,235,250,260,274, SectorMap.tsx:91,94, SectorTreemap.tsx:89-127, CorrelationTab.tsx:115-183, RotationChart.tsx:92,218, RotationTab.tsx:117,194,261,267,297, RelativeStrength.tsx:77,97 (the two selects), ResidualsTab.tsx:80-92,130, EtfLabTab.tsx:86,271, PortfolioTab.tsx:341,386; the Calendar's and Today's event titles (the backend writes info.display).
Group B, the raw ticker, to be changed: 88 files, each with its lines in change_sites. A saved pair shows there as SYN:AAPL_SPY, although the guide says it is "shown as AAPL/SPY" (docs/guide/chart.md:71-73). Besides Today and the Screener: the Watch board, Alerts, Follow-ups, Journal, the Agents pages, the strategy results, the chart's side panels, chat proposals, the Desk, and the "Still downloading" / "No daily bars" lines of Sectors and Markets.
Group C, the raw ticker, no visible effect because only US stocks and ETFs (or dividend payers) can be there: agents/Ranking.tsx:242,379,397,414; research/RelationsTab.tsx:304-347, TreeMap.tsx:113,130,138, UniverseTab.tsx:142, ResidualsTab.tsx:66,71,81,94 (benchmark = the sector's ETF, market = SPY: backend/app/api/sectors.py:792); components/NewsPanel.tsx:111, NewsStudyTable.tsx:18, verdicts.ts:298 (benchmark = SPY: backend/app/api/news.py:135), ScanPanel.tsx:156 (US only: backend/app/api/scan.py:104-106); calendar/events.ts:29-44.
Group D, the raw ticker on purpose, or correctly:
 - Files: components/csvTables.ts:162,220,255,314,432,440,557 and csvFileName (BacktestPanel.tsx:216, JournalPanel.tsx:207).
 - Addresses in api/*.ts, React keys, `data-symbol` (Watchlist.tsx:417, RotationChart.tsx:169), option values.
 - What an input holds: CheckListSection.tsx:66, LeaderboardBoard.tsx:157, EquitySettings.tsx:108, NotificationsSettings.tsx:302 with defaults ^TA125.TA and BTC-USD (store/notificationSettings.ts:67).
 - Symbols whose display is the ticker: TaseSearchDialog.tsx:123-176,246, and the "Created SYN:..." message of SyntheticForm.tsx:323, which a pair never reaches (it returns at 295-305).
 - chat/toolLabel.ts:19: what Claude sent to a tool.
 - The Planner, which takes "any Yahoo ticker" and repeats what was typed (PlannerAssets.tsx:12,42, PlannerAssetsTable.tsx:26,33, PlannerDepositRule.tsx:143,145, PlannerDepositsTable.tsx:34-37, PlannerEquityResults.tsx:110,161,199-203, compare.ts:150, plannerSentence.ts:119, withdraw.ts:286).
 - The Portfolio, which shows the ledger's symbol as typed (PortfolioPage.tsx:319,407,415,442,535, AllocationTab.tsx:272, Costs.tsx:57,130,244,249, ImportDialog.tsx:310, IncomeTab.tsx:162-397, LedgerHealth.tsx:33-48,101, MyRules.tsx:211, NetWorthTab.tsx:108-109, PastSales.tsx:35,104,332, PricesDialog.tsx:44,64,109, RiskTab.tsx:156,296, SaleDialog.tsx:76,252-254,285,376, StandInDialog.tsx:31,48, StressTab.tsx:56,62,282,450-458, TaxPapers.tsx:371, Theses.tsx:54-55,148, ThesisDialog.tsx:43, TradeWords.tsx:42,57, YearEndList.tsx:146,277), and Today's portfolio and thesis lines (today/TodayPage.tsx:259,271,366).

3. TWO DEFECTS FOUND ON THE WAY
- A saved pair is cut in the watchlist. Watchlist.tsx:455 always drops the first 4 characters of a synthetic symbol's display (`slice(SYNTHETIC_PREFIX.length)`), and a pair counts as synthetic (api/synthetic.ts:287-289) but its display has no SYN: prefix. AAPL/SPY shows as "/SPY", ^GSPC/QQQ as "C/QQQ" (checked in node; no test has a pair in the watchlist).
- A pair changes its name when it is saved. The search offers SPX/QQQ, from the legs' displays (SymbolSearchDialog.tsx:36); once saved it is ^GSPC/QQQ everywhere (synthetic.py:391-392).

4. SENTENCES WRITTEN BY THE BACKEND
- Already with the display: the alerts' titles and values (backend/app/data/alerts.py:927,934,941,1525,2426), the calendar and its .ics (backend/app/api/calendar.py:174), seasonality (api/seasonality.py:102,108), indicator notes (api/indicators.py:237), the ETF lab (api/etf_lab.py:128-139,314), the paper accounts' refusal of a pair (api/agents.py:313), the bar warnings (data/bar_service.py:844,908,937,1714).
- With the raw ticker, and read by the user as a message: Telegram's title (backend/app/notify/service.py:588-589), so one message can say "ChartLab alert: ^GSPC" and then "SPX crossed ..."; the follow-up's sentence for the symbol and its benchmark (backend/app/data/follow_ups.py:781,808), which also becomes the title in the notification centre (notify/inbox_feed.py:33-45); the browser notification (frontend/src/api/alerts.ts:307).
- With the raw ticker, and not worth it now: the paper accounts' stored notes (backend/app/agent/service.py:95-122), the portfolio guard (backend/app/ledger/guard.py:241-244, as typed) and about 200 error and warning strings (for example backend/app/data/backfill.py:331, data/bar_service.py:404, api/forecast.py:198, api/regime.py:99, api/risk.py:107).

5. SORTING, FILTERS AND SEARCH
- Sorted by the visible symbol: the watchlist already sorts by the display (Watchlist.tsx:220); the Screener sorts by the raw ticker (ScreenResults.tsx:32) and so does the Watch board (board/boardView.ts:190-191). No other table sorts by symbol.
- Search takes both names everywhere: components/symbolSearch.ts:15-26, commands.ts:38-40 with keywords = ticker (usePaletteCommands.ts:392), GeneralSettings.tsx:79-82, parsePair (api/synthetic.ts:207-231), Universe.resolve and search.
- The Journal's "Only {symbol}" filter compares symbols, not text (JournalPanel.tsx:178). No filter reads the visible text.

## design
ONE FUNCTION, in a new file frontend/src/components/symbolName.ts (about 12 lines, no imports):

  /** Each symbol's short name (SPX for ^GSPC), as /api/symbols was last read. */
  let names: ReadonlyMap<string, string> = new Map();
  export function setSymbolNames(symbols: readonly { symbol: string; display: string }[]): void {
    names = new Map(symbols.map((s) => [s.symbol, s.display]));
  }
  /** A symbol's name on screen; the symbol itself while the list loads, and for one it lacks. */
  export const symbolName = (symbol: string): string => names.get(symbol) ?? symbol;

useSymbols' queryFn (frontend/src/api/market.ts:166) calls setSymbolNames(symbols) before it returns them. No API field, no schema change, no new store, no prop.
Its own file, beside formatNumber.ts and dateSettings.ts, and not api/market.ts: api/alerts.ts and desk/deskSteps.ts, which need the name, are already inside market.ts's own import graph (computed), so importing it from there would close a cycle. api/ already imports from components/ (api/client.ts:8).

WHY A FUNCTION, NOT A HOOK OR A COMPONENT
- It is how the app already writes numbers, dates and currency: a module value, set once, read by a plain function (components/formatNumber.ts:127-133,181-182, dateSettings.ts:65-67, set in store/settingsStore.ts:403-405, with the root re-render explained at App.tsx:142-144).
- The 88 files of group B are 79 components and 9 plain .ts files. 67 of the 79 do not call useSymbols() today, so a hook would add a line to each. The 9 are helpers or an effect, where a hook cannot be called or would need the name passed in: agents/ticketText.ts, chat/proposals.ts, desk/deskSteps.ts, board/boardView.ts, components/runDiff.ts, evaluationText.ts, strategyText.ts, useDrawings.ts, api/alerts.ts.
- A <SymbolName> component cannot be used in a title, an aria-label, an <option>, a join(', ') or a template, which is most of the list.

WHILE THE SYMBOLS LOAD
The ticker shows, as today, and is replaced when the list arrives. App calls useSessionStart() (App.tsx:220), which reads useSymbols().data (components/useSessionStart.ts:25), so the whole tree renders again when the list arrives or changes; a new pair or an added security invalidates it (SyntheticForm.tsx:309, openPairSymbol.ts:16, addedSymbol.ts:32). The three memo boundaries were opened: ChartArea subscribes itself (ChartArea.tsx:186), ChartView renders only the canvas's container and the backdrop it is given, which reads the symbols itself (AnimatedBackdrop.tsx:67-70), and MarketStatus shows no symbol. main.tsx:45 is the only React root, portals render with their parent, and only useSymbols fills the ['symbols'] cache (no setQueryData, fetchQuery or second reader), so the names cannot be older than the list. No list is sorted by symbol inside a useMemo. If /api/symbols fails, the ticker stays. No skeleton.

AT EACH SITE
- symbolName(x) where the ticker is printed; `list.map(symbolName).join(', ')` for lists. Values, keys, addresses and callbacks keep the ticker.
- Shared sentences change once, inside the helper: trialsText (evaluationText.ts:17), spreadText (strategyText.ts:165,170), keyLine (ticketText.ts:99-106), runTitle (runDiff.ts:87), the proposals' titles, the Desk's steps.
- The six hand-written lookups become symbolName(symbol): Watchlist.tsx:220,284, AlertForm.tsx:99, WatcherForm.tsx:98, TopToolbar.tsx:55, ChartBackdropDialog.tsx:48. In the last four useSymbols is used for nothing else, so its import goes too. The other variants (GeneralSettings.tsx:77, useSessionStart.ts:58, ReplayLab.tsx:36, ChartArea.tsx, useChartSnapshot.ts) already hold the SymbolInfo and stay.
- Sort by the shown name: ScreenResults.tsx:32 and boardView.ts:191.

PAIRS (one place in the backend)
Universe is the only way a pair's SymbolInfo leaves the store (backend/app/data/universe.py:86 and 93). A private `_named(info)` of about 8 lines there: when info.legs is set, replace the display by the legs' displays with the same separator (`info.display[len(a)]`), using resolve for each leg. The saved definition, the symbol (SYN:^GSPC_QQQ), the long name (written from the legs' names when it is saved, backend/app/api/synthetic.py:505) and the API's shape do not change, pairs saved before are named at once, and the alerts' sentences follow because they read info.display. Doing it only in the frontend would leave those sentences with the old name.
In Watchlist.tsx:455: `info.display.replace(SYNTHETIC_PREFIX, '')` in place of the slice (one expression), so a pair keeps its whole name.

THREE MESSAGES FROM THE BACKEND
- follow_ups.py: a small `_name(symbol, research=False)` that returns self._info(...).display, or the symbol when it is unknown (ChartLabError), used at 781 and 808. The 4th element of the lines' tuple stays the ticker: it is the link in the notification centre (notify/inbox_feed.py:42).
- notify/service.py: the Notifier has no symbol info; it gets each symbol's decimals through one callable (service.py:335, stored with the row at 370, wired in main.py:801). Add `name: Callable[[str], str] = lambda s: s` the same way, store `body["name"]` in enqueue and enqueue_follow_ups, and write `head.get("name") or head["symbol"]` in the title (588-589). Rows queued before keep the ticker.
- frontend/src/api/alerts.ts:307: symbolName(f.symbol).

ORDER OF WORK: the function with its tests; Today, Screener, Markets, Sectors, Calendar; Agents, chat, Desk and the side panels; the backend; and last, after merging main, the 13 files LK16 works on.

## defaults
- A plain function, symbolName(symbol) in components/symbolName.ts, not a hook and not a component: it is the pattern of format and formatDay, 67 of the 79 components do not read the symbols today, and 9 files are not components.
- While the list loads, when it fails, and for an unknown symbol: the ticker, as today. A skeleton for a word that arrives in one local request would only flicker.
- Files, addresses, stored values and inputs keep the ticker: ADR 0163, and an input must show what is saved. The guide gets a sentence about the CSV.
- The Portfolio and the Planner keep what the user typed: ADR 0192:34, ADR 0197:36, and the Planner takes any Yahoo ticker. So a coin typed as BTC-USD in the ledger reads BTC-USD there and BTC elsewhere. The holdings already carry chart_symbol, so this can be a later one-word change if the user wants it.
- A pair is named by its legs' short names, in the backend (Universe), because the alerts' sentences read the same field. It covers the likely real pairs (BTC/ETH, GC1!/CL1!).
- The cut pair name in the watchlist is fixed here: it is the same cell and one expression.
- Of the backend's sentences, three change: Telegram's title, the follow-up's sentence and the browser notification. They reach the user as messages, and an alert's message holds both names today.
- The backend's errors and warnings (about 200) stay: they name what the provider was asked for, which is what one needs to look it up, and rewriting them is a round of its own.
- The paper accounts' stored notes stay: they are a log already written, and changing only the new ones would leave two names in one log.
- Sorting by Symbol follows the shown name in the Screener and the Watch board, as the watchlist does. Otherwise ^GSPC, shown as SPX, would sort before AAPL.
- No tooltip with Yahoo's ticker is added: the search finds a symbol by both names, and the CSV holds the ticker.
- Screens that can only hold US stocks and ETFs are not touched (Ranking, Relations, the Universe tab, the news study, Residuals): the two names are equal there.
- No ESLint rule: the raw ticker is right in too many places (portfolio, planner, keys, CSV). One line in today.spec.ts guards the item's own example.
- A short ADR records the rule (the short name wherever the app writes a symbol; the ticker in files, addresses, inputs, and what the user typed), with the next free number after merging main (0244 at the moment).

## risks
- Line numbers are those of c9b85e7. origin/main is 3 commits ahead (ec8c240): it changes backend/app/data/follow_ups.py (781 and 808 are 782 and 809 there), its test, and docs/guide/chart.md, research.md and settings.md. It changes nothing in frontend/src.
- The item is wider than the brief: 98 frontend files (88 that print the raw ticker, 5 with a hand-written lookup, 4 for the function itself, 1 comment), nearly all one word and one import. The change is mechanical, but the merge with two active sessions needs small commits per area, and LK16's files last.
- The names are module state. A test that sets them must not leak into the next one, hence the reset in test/setup.ts; and a component test that wants a short name must call setSymbolNames itself.
- A name that is stored as text stays as it was written: alert titles of existing pairs, Telegram's queue and the notification centre's messages, the default names of saved research.
- Errors and warnings will still say Yahoo's ticker, sometimes beside the short name: 'SPX 1D: Yahoo rate limit for ^GSPC' (BackfillSection.test.tsx:100).
- A chart picture's file is named by the display (components/snapshot.ts:9) and a CSV by the ticker. That stays as it is.
- Universe._named takes the separator from the pair's own display (the character after leg A). It is exact as long as PairDefinition.display is A + sign + B; the new test pins it.
- Not verified: no test, build or E2E was run, and nothing was changed to see it on screen. The sites come from an AST scan plus reading; a symbol that reaches the screen through a differently named field could still be missing. The screenshots not listed as viewed were judged from the symbols guide-shots.spec.ts uses (AAPL, MSFT, SPY, synthetic ones).

## change_sites
- {"file": "frontend/src/components/symbolName.ts:1", "what": "NEW FILE, about 12 lines: setSymbolNames and symbolName. The only new code in the frontend."}
- {"file": "frontend/src/api/market.ts:166", "what": "useSymbols' queryFn sets the names with the list it read."}
- {"file": "frontend/src/App.tsx:220", "what": "One comment on useSessionStart(): it reads the symbols, so a new list renders every name again."}
- {"file": "frontend/src/test/setup.ts:13-19", "what": "afterEach also calls setSymbolNames([]): the tests run in random order and the names are module state."}
- {"file": "backend/app/data/universe.py:79-101", "what": "New _named(info): a pair takes its legs' displays; used in resolve (86) and search (93)."}
- {"file": "backend/app/data/follow_ups.py:781,808", "what": "The follow-up's sentence names the symbol and its benchmark by display (new small _name; 782 and 809 on the newest main)."}
- {"file": "backend/app/notify/service.py:335,370,383-403,588-589", "what": "A `name` callable beside `decimals`, stored with the row, used in the message's title."}
- {"file": "backend/app/main.py:801", "what": "Pass name=... to the Notifier beside decimals=... ."}
- {"file": "frontend/src/components/Watchlist.tsx:220,284", "what": "Hand-written lookups replaced by symbolName."}
- {"file": "frontend/src/components/Watchlist.tsx:455", "what": "Bug: a pair loses its first 4 characters (AAPL/SPY shows as /SPY). Drop the SYN: prefix only when it is there."}
- {"file": "frontend/src/components/AlertForm.tsx:99", "what": "Hand-written lookup replaced (LK16's area)."}
- {"file": "frontend/src/components/WatcherForm.tsx:98", "what": "Hand-written lookup replaced (LK16's area)."}
- {"file": "frontend/src/components/TopToolbar.tsx:55", "what": "Hand-written lookup replaced."}
- {"file": "frontend/src/components/ChartBackdropDialog.tsx:48", "what": "Hand-written lookup replaced."}
- {"file": "frontend/src/today/TodayPage.tsx:243", "what": "Movers: the row's name (the item's own example)."}
- {"file": "frontend/src/today/TodayPage.tsx:130,154,171,224,238", "what": "The accounts' fills, the journal's rows, the calendar row's tooltip, the data problems, the mover's tooltip. Lines 259, 271 and 366 are the portfolio's and stay as typed."}
- {"file": "frontend/src/screener/ScreenResults.tsx:125,120,143", "what": "The result's symbol, its tooltip, the Left out list. Lines 89 (added to the watchlist) and 98, 149 (CSV) keep the ticker."}
- {"file": "frontend/src/screener/ScreenResults.tsx:32", "what": "Sorting by Symbol follows the shown name."}
- {"file": "frontend/src/markets/MarketsPage.tsx:57,62", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/BreadthTab.tsx:57,62", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/CorrelationTab.tsx:85,90", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/EtfLabTab.tsx:145,150", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/PortfolioTab.tsx:127,132", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/RotationTab.tsx:171,176", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/SectorMap.tsx:76,81", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/SectorReturns.tsx:169,174", "what": "Still downloading / No daily bars lists."}
- {"file": "frontend/src/research/RelativeStrength.tsx:144,146,159,161-165", "what": "The status sentence, the chart's title and label: the select says TA35 and the sentence says TA35.TA. Two constants at the top (name, against)."}
- {"file": "frontend/src/research/EventResults.tsx:91,311,357", "what": "Left out, the per-symbol table, the occurrences."}
- {"file": "frontend/src/calendar/CalendarPage.tsx:241", "what": "Still reading the dividends, splits and earnings of ... ."}
- {"file": "frontend/src/agents/AccountDetail.tsx:127,299,328,369,426", "what": "The account's symbols, positions, orders, trades and journal."}
- {"file": "frontend/src/agents/AgentDetail.tsx:151,251,290,325", "what": "The symbol select's text (its value stays), positions, orders, journal."}
- {"file": "frontend/src/agents/BoardPortfolio.tsx:55", "what": "Allocation rows."}
- {"file": "frontend/src/agents/FilterCard.tsx:187,222", "what": "Left out list, trades."}
- {"file": "frontend/src/agents/NewAgentPanel.tsx:197", "what": "Its symbols (N): ... ."}
- {"file": "frontend/src/agents/Recommendations.tsx:268,288", "what": "Not read: ..., the ticket's name in the list."}
- {"file": "frontend/src/agents/ReconciliationTab.tsx:187,222,261", "what": "Row, fill and lot symbols."}
- {"file": "frontend/src/agents/RiskCard.tsx:39", "what": "The largest symbol."}
- {"file": "frontend/src/agents/TicketView.tsx:128", "what": "The ticket's heading."}
- {"file": "frontend/src/agents/ticketText.ts:99,103,106", "what": "keyLine: Buy 0.01235 BTC at the next open."}
- {"file": "frontend/src/agents/ReviewCard.tsx:14", "what": "symbol A: ... ."}
- {"file": "frontend/src/chat/proposals.ts:127,141,156,171", "what": "The proposals' titles and their set of symbols."}
- {"file": "frontend/src/chat/ProposalCard.tsx:115", "what": "Open {symbol}."}
- {"file": "frontend/src/api/alerts.ts:307", "what": "The browser notification's title."}
- {"file": "frontend/src/desk/DeskPanel.tsx:37", "what": "The Desk's heading."}
- {"file": "frontend/src/desk/DeskTrigger.tsx:104", "what": "No scan row for ... ."}
- {"file": "frontend/src/desk/deskSteps.ts:151,153,155,167", "what": "The steps' sentences."}
- {"file": "frontend/src/components/AssistantAnswer.tsx:20", "what": "The suggested run's symbol."}
- {"file": "frontend/src/components/BackfillSection.tsx:72,74,76,77", "what": "The status line: Downloading ... ."}
- {"file": "frontend/src/components/BacktestPanel.tsx:199,203,205,206", "what": "The results panel's title. The CSV's file name (216-224) keeps the ticker."}
- {"file": "frontend/src/components/ChartContextMenu.tsx:77", "what": "Simulate a sale of ... ."}
- {"file": "frontend/src/components/CheckListSection.tsx:178", "what": "The check list's rows (66 is an input's value: stays)."}
- {"file": "frontend/src/components/DataQualityPanel.tsx:71", "what": "Nothing cached for ... ."}
- {"file": "frontend/src/components/DayEntriesList.tsx:48,57", "what": "Today's entries and the Remove button's name."}
- {"file": "frontend/src/components/EquitySweepPanel.tsx:110", "what": "The sweep's title."}
- {"file": "frontend/src/components/EquitySweepTab.tsx:178", "what": "The chart's (...). Line 186 is the typed stock: stays."}
- {"file": "frontend/src/components/FollowUpsTab.tsx:54,152,164", "what": "The benchmark (^TA125.TA by default for Tel Aviv), the trade's heading, I took it."}
- {"file": "frontend/src/components/ForecastPanel.tsx:230,238", "what": "The headline's place and its tooltip."}
- {"file": "frontend/src/components/IdeaCard.tsx:129,131", "what": "The idea's line."}
- {"file": "frontend/src/components/InboxButton.tsx:148", "what": "The notification centre's row."}
- {"file": "frontend/src/components/IndicatorPreviewChart.tsx:75", "what": "The preview's tooltip."}
- {"file": "frontend/src/components/JournalPanel.tsx:178,398,403", "what": "Only {symbol}, the row's name and text. The CSV name (207) keeps the ticker."}
- {"file": "frontend/src/components/LayoutDialogs.tsx:123", "what": "The saved layout's line."}
- {"file": "frontend/src/components/LeaderboardBoard.tsx:435", "what": "buy-and-hold on ... (157 is an input's value: stays)."}
- {"file": "frontend/src/components/LeaderboardDetail.tsx:67", "what": "The per-symbol table."}
- {"file": "frontend/src/components/LeaderboardStatus.tsx:35", "what": "Not loaded: ... ."}
- {"file": "frontend/src/components/evaluationText.ts:17", "what": "trialsText: covers LuckResults.tsx:78, SweepResults.tsx:107, WalkResults.tsx:66 and IdeaCard.tsx:134."}
- {"file": "frontend/src/components/SweepResults.tsx:129", "what": "N points on ... ."}
- {"file": "frontend/src/components/strategyText.ts:165,170", "what": "spreadText: covers BacktestNotes.tsx:61."}
- {"file": "frontend/src/components/NewsPanel.tsx:173", "what": "No news for ... (an index or a coin gets this line)."}
- {"file": "frontend/src/components/PracticeResults.tsx:109,165,190", "what": "The practice run's line, table and title."}
- {"file": "frontend/src/components/PrintReport.tsx:52", "what": "The printed report's heading."}
- {"file": "frontend/src/components/RecordDecision.tsx:109", "what": "The recorded decision's toast."}
- {"file": "frontend/src/components/RegimePanel.tsx:47", "what": "The headline's tooltip."}
- {"file": "frontend/src/components/ResearchArea.tsx:143", "what": "On ..., at the backtest's costs."}
- {"file": "frontend/src/components/ResearchView.tsx:160", "what": "The per-symbol table."}
- {"file": "frontend/src/components/RiskPanel.tsx:106,110", "what": "The panel's line and tooltip."}
- {"file": "frontend/src/components/SavedResearch.tsx:82", "what": "The saved research's option."}
- {"file": "frontend/src/components/ScanPanel.tsx:213", "what": "Left out: ... (the rows above it already show the display)."}
- {"file": "frontend/src/components/ScreenerResults.tsx:146,151,172", "what": "The strategy screener's rows and tooltips."}
- {"file": "frontend/src/components/SectorResults.tsx:102,113,153", "what": "The sector's symbols (tooltip) and its benchmark, TA35.TA for Tel Aviv."}
- {"file": "frontend/src/components/SetupHistoryPanel.tsx:310,478", "what": "Two sentences with the symbol."}
- {"file": "frontend/src/components/SizeAnswer.tsx:91", "what": "Counted: ... ."}
- {"file": "frontend/src/components/StrategyResearch.tsx:52", "what": "The default name of a saved research."}
- {"file": "frontend/src/components/SymbolNoteDialog.tsx:58", "what": "Note on ... ."}
- {"file": "frontend/src/components/SymbolNoteLine.tsx:17", "what": "Edit the note on ... ."}
- {"file": "frontend/src/components/SymbolSearchDialog.tsx:29", "what": "Only its comment: it explains why a pair typed as SPX/QQQ comes back as ^GSPC/QQQ, which stops being so."}
- {"file": "frontend/src/components/SyntheticForm.tsx:348,360,388", "what": "Deleting a pair: Delete SYN:AAPL_SPY."}
- {"file": "frontend/src/components/SyntheticSymbolDialog.tsx:38", "what": "Edit SYN:AAPL_SPY, opened by a button that says Edit AAPL/SPY... (SymbolSearchDialog.tsx:221)."}
- {"file": "frontend/src/components/TookItForm.tsx:72", "what": "I took it: ... ."}
- {"file": "frontend/src/components/VolatilityCone.tsx:66", "what": "The cone's label."}
- {"file": "frontend/src/components/VolatilityPanel.tsx:137,141", "what": "The panel's line and tooltip."}
- {"file": "frontend/src/components/WatchlistResults.tsx:155,161,199,223", "what": "Auction and halt notes, the Symbols table (sorted by its number columns only)."}
- {"file": "frontend/src/components/runDiff.ts:87", "what": "runTitle: the saved runs' names."}
- {"file": "frontend/src/components/useDrawings.ts:48", "what": "Could not load the drawings of ... ."}
- {"file": "frontend/src/board/WatchBoard.tsx:184,197,395,407,418,429,439,440,455,457", "what": "The Symbol column, its tooltip, the row buttons' names, the detail's heading. LK16's area: last, after merging main."}
- {"file": "frontend/src/board/boardView.ts:191", "what": "Sorting by Symbol follows the shown name. The CSV (278) keeps the ticker. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/AlertsPanel.tsx:68,212,360", "what": "The watcher's line, Show ... on the chart, the polled prices' list. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/ExpressionSchematic.tsx:251", "what": "The drawing's label. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/MachineCoverage.tsx:94,103,122", "what": "How often: the symbol's name, passed to MachineCounts too, and the select's option. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/MachineFollowed.tsx:105", "what": "Left out: ... . LK16's area: last, after merging main."}
- {"file": "frontend/src/components/PhasePlane.tsx:111", "what": "The plane's label. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/PlanePanel.tsx:266", "what": "The plane's title. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/RuleMachine.tsx:92", "what": "State machine on ... . LK16's area: last, after merging main."}
- {"file": "frontend/src/components/RuleReads.tsx:20", "what": "The line of what the rule reads. LK16's area: last, after merging main."}
- {"file": "frontend/src/components/RuleSchematic.tsx:37", "what": "Schematic on ... . LK16's area: last, after merging main."}

## tests_touched
- {"file": "frontend/e2e/sectors.spec.ts:65", "why": "BREAKS: expects 'TEVA.TA against TA35.TA: '; it becomes 'TEVA.TA against TA35: '. The only existing assertion found that fails."}
- {"file": "frontend/e2e/today.spec.ts:21-37", "why": "Still passes: it reads the first mover's text and clicks the row that starts with it. Add one line: the Movers block has no '^GSPC' or 'BTC-USD'."}
- {"file": "frontend/src/components/symbolName.test.ts", "why": "New file: the name before the list is read, after it, and for an unknown symbol; and that useSymbols sets it."}
- {"file": "frontend/src/today/TodayPage.test.tsx:42", "why": "New case: a ^GSPC mover shows SPX and still opens ^GSPC."}
- {"file": "frontend/src/screener/ScreenerPage.test.tsx:36,192,255-280", "why": "Passes as it is (its stub has no BTC-USD). Extend: a renamed symbol in the rows and in Left out, the order when sorted by Symbol, and the CSV still with the ticker."}
- {"file": "frontend/src/components/Watchlist.test.tsx", "why": "New case: a pair shows its whole name; a SYN: symbol still without its prefix."}
- {"file": "frontend/src/components/SymbolSearchDialog.test.tsx:273-300", "why": "Its stub writes '^GSPC/AAPL' as a saved pair's display. It does not fail, but the API will no longer send that: change the stub and the assertion to 'SPX/AAPL'."}
- {"file": "frontend/src/agents/ticketText.test.ts:93-97", "why": "Expects 'Buy 0.01235 BTC-USD at the next open' with no names set: passes. Add the same line with BTC once the names are set."}
- {"file": "frontend/src/board/boardView.test.ts:85", "why": "Sorts by symbol with names equal to the tickers: passes. LK16 may be editing it."}
- {"file": "frontend/src/components/ScanPanel.test.tsx:44,87", "why": "Expects 'Left out: ^GSPC'. Passes unchanged: ScanPanel reads /api/symbols, but the test does not stub it and test/render.tsx:28-107 has no default for it, so it answers 404 and no name is set. Better to stub the symbols and expect SPX, as the app will show."}
- {"file": "frontend/src/components/WatchlistTabs.test.tsx:259-281", "why": "Reads the cells' text and expects '^GSPC'. Passes unchanged for the same reason (404 for /api/symbols)."}
- {"file": "frontend/src/components/BackfillSection.test.tsx:50,100", "why": "'SPX 1D: Yahoo rate limit for ^GSPC' is a backend error, which stays: passes unchanged."}
- {"file": "frontend/src/components/WatchlistColumnsMenu.test.tsx:68-191", "why": "Holds: it reads data-symbol, which keeps the ticker, and line 191 already expects the order by the display name."}
- {"file": "frontend/src/api/alerts.test.tsx:94", "why": "'ChartLab alert: MSFT': the same name either way, passes."}
- {"file": "backend/tests/api/test_pair_symbols.py:67-83", "why": "New case: a pair with ^GSPC is listed as SPX/AAPL, its symbol and legs unchanged. The AAPL/SPY assertion (80) holds, and so do 302-305 and 320-352, which read a pair's symbol and calendar, not its display."}
- {"file": "backend/tests/unit/test_notify_service.py:55,98,388", "why": "New case: the title takes the name from the callable, and a row queued without one keeps the ticker. The AAPL assertions hold."}
- {"file": "backend/tests/unit/test_follow_up_service.py:278,282", "why": "Hold: AAPL's display is AAPL, and SPY is unknown to the fake bars, so it falls back. Add one renamed symbol. The file changed on the newest main."}
- {"file": "frontend/src/components/SyntheticSymbolDialog.test.tsx:186-288,549,735", "why": "'Edit SYN:WALK' and 'Delete SYN:WALK' hold: a synthetic symbol's display is its symbol. New case: a pair reads Edit AAPL/TSLA."}
- {"file": "frontend/e2e/pairs.spec.ts:44-69", "why": "Holds: it reads AAPL/SPY from the search. The place for one line that a side panel says AAPL/SPY."}
- {"file": "frontend/e2e/synthetic.spec.ts:11", "why": "Holds: a synthetic symbol's display is SYN:NAME."}

## guide_touched
- docs/guide/chart.md:59-60 (Symbol and compare): one new sentence: an index, a future, a currency or a coin goes by its short name on every screen (SPX for ^GSPC, BTC for BTC-USD); both names find it in the search.
- docs/guide/chart.md:71-73 (A pair): it already says SYN:AAPL_SPY is 'shown as AAPL/SPY', which becomes true everywhere; add that a pair takes its legs' short names (SPX/QQQ).
- docs/guide/chart.md:1117-1127 (CSV files): it says the file holds the rows on screen; add that its symbol column keeps the data's ticker (^GSPC where the screen shows SPX).
- docs/guide/chart.md:949 (Movers), 1033-1034 (the Screener's result) and markets.md:22-25 name no raw ticker: no change. settings.md:759-760 lists the benchmarks' stored values (^TA125.TA, BTC-USD): stays.
- docs/guide/controls.json: no entry is added, renamed or stale; none names one of the 18 tickers or its short name (grep). The walk runs on the E2E universe, whose short names (SPX, BTC, TA35) all match the patterns (checked with a script).
- docs/guide/controls.json, optional: the patterns of 'Screener', 'Results panel > Screener', 'Watch board > Watch board rows' and 'Agents > Recommendations' accept [A-Z0-9^.=-] only, so CL1!, GC1!, SI1! and a pair would not match. CI does not break, because the E2E data has none of them; adding ! / : to the four classes makes them true for real data.
- Screenshots to retake (scripts/guide-shots): docs/guide/img/today.png (Movers shows BTC-USD and ^GSPC; e2e/guide-shots.spec.ts:111-123) and docs/guide/img/screener.png (BTC-USD in the rows, ^GSPC in Left out; :189-201). Checked by eye.
- Viewed and unchanged: research-residuals, research-rotation, research-etf-lab, research-portfolio, research-events, research-relations, research-agent, watch-board, scan, news, calendar, leaderboard, watchlist-sectors, watcher, data-quality, backfill (the last two already say SPX and BTC). No picture shows the Relative strength tab.
- The demo: one demoStep in the round's walkthrough (Today's movers and the Screener say SPX and BTC; the click opens the chart). No step for the eye is needed.

## conflicts
- {"source": "LK16 (parallel session)", "what": "Its scope is the learn pages, the guide, the guide's screenshots, a code review and demo-lk.spec.ts (docs/LK_PLAN.md:40), so it may touch 13 files on this list: board/WatchBoard.tsx, board/boardView.ts, components/AlertsPanel.tsx, AlertForm.tsx, WatcherForm.tsx, RuleMachine.tsx, RuleReads.tsx, RuleSchematic.tsx, ExpressionSchematic.tsx, MachineCoverage.tsx, MachineFollowed.tsx, PlanePanel.tsx, PhasePlane.tsx. Both sessions also retake pictures in docs/guide/img and edit docs/guide/chart.md."}
- {"source": "RM10 and RM11 (parallel session)", "what": "They own frontend/src/portfolio and backend/app/ledger, which this item leaves alone. The one shared file is today/TodayPage.tsx: this item edits lines 130-243; the portfolio's block starts at 250 and the thesis line is 366."}
- {"source": "ADR 0163:14-16, 24-27 (CSV)", "what": "Files are built from the API's values and only prose is formatted. So the CSVs, and their names, keep the ticker. Not a conflict as long as the round does not 'fix' them too."}
- {"source": "ADR 0192:34 and ADR 0197:36 (Today, the ledger on the chart)", "what": "A ledger symbol is shown and quoted as typed, and a symbol typed by its display name is the same symbol. Changing the portfolio to short names would go against the first, so it is left out."}
- {"source": "ADR 0158:41-42 (pairs)", "what": "It says 'the display is A/B or A-B as typed in the search'. The code does not do that today: SPX/QQQ typed in the search is shown as ^GSPC/QQQ once saved. With the proposal both spellings read SPX/QQQ, so the new ADR must amend that sentence: a pair is named by its legs' short names, however it was typed."}
- {"source": "CLAUDE.md section 5", "what": "'No global mutable state' stands in the Python bullet. The frontend's module value follows formatNumber.ts and dateSettings.ts (ADR 0105, 0120, 0121)."}
- {"source": ".ux-profile.md", "what": "No rule about symbol names; nothing in it is against this."}

## corrections
- 'Today's Movers and the Screener's results show the raw ticker': true (TodayPage.tsx:243, ScreenResults.tsx:125), but they are 2 of 88 files that do.
- 'The watchlist shows the display name': not for a saved pair, which is cut to '/SPY' (Watchlist.tsx:455). The pair's display itself also holds raw tickers (synthetic.py:391-392).
- 'The lookup universe.get(symbol)?.display ?? symbol is repeated by hand in several files': that exact form is in Watchlist.tsx only (220, 284). Four other files repeat it as useSymbols().data?.find(...)?.display ?? symbol (AlertForm.tsx:99, WatcherForm.tsx:98, TopToolbar.tsx:55, ChartBackdropDialog.tsx:48).
- 'Markets' index tiles show the display name': yes (IndexTiles.tsx:34-64), but the same page's 'Still downloading' and 'No daily bars' lines show the ticker (MarketsPage.tsx:57,62).
- '18 of the 135 universe symbols': confirmed by reading the file (indexes, futures, currencies and coins; no stock or ETF). But every saved pair has two names too: SYN:AAPL_SPY on the raw screens, AAPL/SPY on the others.
- 'The TASE search lists Yahoo tickers': right, and there is no second name to show there: an added Tel Aviv security's display is its ticker (tase_search.py:122).

## decisions
- {"question": "The raw ticker is printed in 88 frontend files, not only in Today and the Screener, and the open LK16 session may be editing 13 of the files this touches. How much of it goes into this round?", "options": [{"label": "Every screen, LK16's files last", "detail": "SPX, BTC and TA35 everywhere the app itself writes a symbol: Today, Screener, Sectors, Agents, Journal, Follow-ups, strategy results, side panels, chat, Telegram's title. The Watch board, Alerts and the rule drawings are done last, after merging main. Size M.", "mock": "Today, Movers          before            after\n  BTC-USD  91,000.00     ->   BTC   91,000.00\n  ^GSPC     6,812.40     ->   SPX    6,812.40\n\nSectors, Relative strength\n  [TA35 v]  TEVA.TA against TA35.TA: ...   ->   TEVA.TA against TA35: ...\n\nTelegram\n  ChartLab alert: ^GSPC                    ->   ChartLab alert: SPX\n  SPX crossed 6,800.00                          SPX crossed 6,800.00"}, {"label": "Every screen except LK16's", "detail": "The same, without the Watch board, Alerts and the rule drawings; those wait for LK16 to close. Until then an index or a coin there is still ^GSPC or BTC-USD. Size M, with less risk of a merge conflict."}, {"label": "Only Today, the Screener and Sectors", "detail": "The screens the review saw, 11 files. Agents, Journal, Follow-ups, strategy results and the side panels keep the ticker, so the app still uses two names. Size S."}], "recommended": "Every screen, LK16's files last", "why": "The goal is one name per symbol, and a partial change leaves two. Each site costs one word. Doing LK16's 13 files last, on a merged main, keeps any conflict to single lines."}
