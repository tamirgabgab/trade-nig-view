# Lane G2: what the maps ask of each file (full text)


## frontend/src/components/SymbolMenu.tsx  (NEW)
- [menu :1] New: the document contextmenu listener, its state with usePresence, and the ActionMenu at the pointer

## frontend/src/components/SymbolMenu.test.tsx  (NEW)
- [menu test] Opens on a carrier; leaves the browser's menu elsewhere, on an unknown symbol and after preventDefault; the items per grid, replay and sync; focus return; axe on the open menu

## frontend/src/components/ChartContextMenu.tsx
- [names :77] Simulate a sale of ... .
- [menu :119-137] Copy price through copyText

## frontend/src/components/ChartContextMenu.test.tsx
- [menu test :16-33] Copy price through the helper: writeText is still called at once. Indicators.test.tsx:429-444 is the same path

## frontend/src/components/ScanPanel.tsx
- [names :213] Left out: ... (the rows above it already show the display).
- [menu :153] data-symbol-menu on the symbol button

## frontend/src/components/ScanPanel.test.tsx
- [names test :44,87] Expects 'Left out: ^GSPC'. Passes unchanged: ScanPanel reads /api/symbols, but the test does not stub it and test/render.tsx:28-107 has no default for it, so it answers 404 and no name is set. Better to stub the symbols and expect SPX, as the app will show.

## frontend/src/components/ScreenerResults.tsx
- [names :146,151,172] The strategy screener's rows and tooltips.
- [menu :143] data-symbol-menu on the strategy screener's symbol button

## frontend/src/components/ChancesTable.tsx
- [find :110-114] 7: 'Kelly' (60-64), its title becomes the note; the other rows keep their title. 1 mark

## frontend/src/components/ChancesTable.test.tsx
- [find test :22-49] No change expected: it renders without a QueryClient, so it stays green only because the definition mounts on demand. The same holds for verdictPanels.test.tsx, VolatilityDetails.test.tsx and RiskDetails.test.tsx

## frontend/src/components/ForecastValidation.tsx
- [find :58-60] 7: 'R²', its title becomes the note. 1 mark

## frontend/src/components/JournalPanel.tsx
- [names :178,398,403] Only {symbol}, the row's name and text. The CSV name (207) keeps the ticker.
- [find :266] 7: 'Brier score'. 1 mark

## frontend/src/components/LeaderboardBoard.tsx
- [names :435] buy-and-hold on ... (157 is an input's value: stays).
- [find :368] 7: 'DSR', its title becomes the note. 1 mark

## frontend/src/components/RiskDetails.tsx
- [find :60-61] 7: 'VaR' and 'ES'. 2 marks

## frontend/src/components/SizeAnswer.tsx
- [names :91] Counted: ... .
- [find :169] 7: 'Kelly at the lower bound' (sizingView.ts:54). 1 mark
- [find :217] 7: 'PBO' (sizingView.ts:197). 1 mark

## frontend/src/components/TradesTable.tsx
- [find :49-53] 7: 'MFE' and 'MAE' (47-48). 2 marks

## frontend/src/components/VerdictCard.tsx
- [find :39] 7: dt through Term: 'Calibration (Brier)' in Trade plan (label at verdicts.ts:243) and 'Brier, combined' in Odds (oddsView.ts:68). 2 marks

## frontend/src/components/VolatilityDetails.tsx
- [find :157] 7: 'QLIKE'. 1 mark
