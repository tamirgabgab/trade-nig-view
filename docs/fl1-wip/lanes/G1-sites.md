# Lane G1: what the maps ask of each file (full text)


## frontend/src/components/AssistantAnswer.tsx
- [names :20] The suggested run's symbol.

## frontend/src/components/BackfillSection.tsx
- [names :72,74,76,77] The status line: Downloading ... .

## frontend/src/components/BackfillSection.test.tsx
- [names test :50,100] 'SPX 1D: Yahoo rate limit for ^GSPC' is a backend error, which stays: passes unchanged.

## frontend/src/components/BacktestPanel.tsx
- [names :199,203,205,206] The results panel's title. The CSV's file name (216-224) keeps the ticker.

## frontend/src/components/ChartBackdropDialog.tsx
- [names :48] Hand-written lookup replaced.

## frontend/src/components/CheckListSection.tsx
- [names :178] The check list's rows (66 is an input's value: stays).

## frontend/src/components/DataQualityPanel.tsx
- [names :71] Nothing cached for ... .

## frontend/src/components/DayEntriesList.tsx
- [names :48,57] Today's entries and the Remove button's name.

## frontend/src/components/EquitySweepPanel.tsx
- [names :110] The sweep's title.

## frontend/src/components/EquitySweepTab.tsx
- [names :178] The chart's (...). Line 186 is the typed stock: stays.

## frontend/src/components/FollowUpsTab.tsx
- [names :54,152,164] The benchmark (^TA125.TA by default for Tel Aviv), the trade's heading, I took it.

## frontend/src/components/ForecastPanel.tsx
- [names :230,238] The headline's place and its tooltip.

## frontend/src/components/IdeaCard.tsx
- [names :129,131] The idea's line.

## frontend/src/components/InboxButton.tsx
- [names :148] The notification centre's row.

## frontend/src/components/IndicatorPreviewChart.tsx
- [names :75] The preview's tooltip.

## frontend/src/components/LayoutDialogs.tsx
- [names :123] The saved layout's line.

## frontend/src/components/LeaderboardDetail.tsx
- [names :67] The per-symbol table.

## frontend/src/components/LeaderboardStatus.tsx
- [names :35] Not loaded: ... .

## frontend/src/components/NewsPanel.tsx
- [names :173] No news for ... (an index or a coin gets this line).

## frontend/src/components/PracticeResults.tsx
- [names :109,165,190] The practice run's line, table and title.

## frontend/src/components/PrintReport.tsx
- [names :52] The printed report's heading.

## frontend/src/components/RecordDecision.tsx
- [names :109] The recorded decision's toast.

## frontend/src/components/RegimePanel.tsx
- [names :47] The headline's tooltip.

## frontend/src/components/ResearchArea.tsx
- [names :143] On ..., at the backtest's costs.

## frontend/src/components/ResearchView.tsx
- [names :160] The per-symbol table.

## frontend/src/components/RiskPanel.tsx
- [names :106,110] The panel's line and tooltip.

## frontend/src/components/SavedResearch.tsx
- [names :82] The saved research's option.

## frontend/src/components/SectorResults.tsx
- [names :102,113,153] The sector's symbols (tooltip) and its benchmark, TA35.TA for Tel Aviv.

## frontend/src/components/SetupHistoryPanel.tsx
- [names :310,478] Two sentences with the symbol.

## frontend/src/components/StrategyResearch.tsx
- [names :52] The default name of a saved research.

## frontend/src/components/SweepResults.tsx
- [names :129] N points on ... .

## frontend/src/components/SymbolNoteDialog.tsx
- [names :58] Note on ... .

## frontend/src/components/SymbolNoteLine.tsx
- [names :17] Edit the note on ... .

## frontend/src/components/SymbolSearchDialog.tsx
- [names :29] Only its comment: it explains why a pair typed as SPX/QQQ comes back as ^GSPC/QQQ, which stops being so.

## frontend/src/components/SymbolSearchDialog.test.tsx
- [names test :273-300] Its stub writes '^GSPC/AAPL' as a saved pair's display. It does not fail, but the API will no longer send that: change the stub and the assertion to 'SPX/AAPL'.
- [keys test :44-50] Stays green (it calls setSymbol, not a flip); add: a flip is not in Recent, if D2 is answered so

## frontend/src/components/SyntheticForm.tsx
- [names :348,360,388] Deleting a pair: Delete SYN:AAPL_SPY.

## frontend/src/components/SyntheticSymbolDialog.tsx
- [names :38] Edit SYN:AAPL_SPY, opened by a button that says Edit AAPL/SPY... (SymbolSearchDialog.tsx:221).

## frontend/src/components/SyntheticSymbolDialog.test.tsx
- [names test :186-288,549,735] 'Edit SYN:WALK' and 'Delete SYN:WALK' hold: a synthetic symbol's display is its symbol. New case: a pair reads Edit AAPL/TSLA.

## frontend/src/components/TookItForm.tsx
- [names :72] I took it: ... .

## frontend/src/components/TopToolbar.tsx
- [names :55] Hand-written lookup replaced.

## frontend/src/components/VolatilityCone.tsx
- [names :66] The cone's label.

## frontend/src/components/VolatilityPanel.tsx
- [names :137,141] The panel's line and tooltip.

## frontend/src/components/WatchlistResults.tsx
- [names :155,161,199,223] Auction and halt notes, the Symbols table (sorted by its number columns only).

## frontend/src/components/evaluationText.ts
- [names :17] trialsText: covers LuckResults.tsx:78, SweepResults.tsx:107, WalkResults.tsx:66 and IdeaCard.tsx:134.

## frontend/src/components/runDiff.ts
- [names :87] runTitle: the saved runs' names.

## frontend/src/components/strategyText.ts
- [names :165,170] spreadText: covers BacktestNotes.tsx:61.

## frontend/src/components/useDrawings.ts
- [names :48] Could not load the drawings of ... .
