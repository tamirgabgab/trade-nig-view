# Lane E2: what the maps ask of each file (full text)


## frontend/src/research/AgentTab.tsx
- [notes :314] 3 lines to 2. Keep "Claude reads the goal only, never a symbol, date or bar", where the costs and the limits are set, and "Paper research: a proposal is a condition to watch, never an order". Cut the rest (docs/guide/research.md:403-412).

## frontend/src/research/BreadthTab.tsx
- [names :57,62] Still downloading / No daily bars lists.

## frontend/src/research/CorrelationTab.tsx
- [names :85,90] Still downloading / No daily bars lists.

## frontend/src/research/EtfLabTab.tsx
- [names :145,150] Still downloading / No daily bars lists.
- [find :187-189] 7: 'Deflated', 'Tracking error', 'Active share' (first table only). 3 marks
- [notes :280] 3 lines to 2. Cut only "The implied returns are λΣw ..." (docs/guide/research.md:255-257).
- [notes :293] 3 lines to 2. Keep "walked over up to ten years (the table above walks the last three)", "each one is a trial of X, so the deflated Sharpe counts them all" and the link. Cut the list of windows and λ (docs/indicators/constrained-portfolios.md:111-112).

## frontend/src/research/EtfLabTab.test.tsx
- [notes test :196] "explains 0.912 of its variance", read from the element that holds the number.

## frontend/src/research/EventResults.tsx
- [names :91,311,357] Left out, the per-symbol table, the occurrences.
- [find :181] 7: 'q' (first table only). 1 mark
- [find :184] 7: 'MFE / MAE' (first table only). 1 mark

## frontend/src/research/PortfolioTab.tsx
- [names :127,132] Still downloading / No daily bars lists.
- [notes :350] 4 lines to 2. Keep the commission and slippage, the borrow rate, "Ruined: −100%, flat after", the pointer to the ETF lab and the link. Cut the monthly re-estimation, "1/Σw²" and "The limits are Settings › Quant's" (docs/guide/research.md:218-231).

## frontend/src/research/PortfolioTab.test.tsx
- [notes test :147] "0.05% of every trade" in the constrained portfolios' note.

## frontend/src/research/RelativeStrength.tsx
- [names :144,146,159,161-165] The status sentence, the chart's title and label: the select says TA35 and the sentence says TA35.TA. Two constants at the top (name, against).

## frontend/src/research/ResearchPage.tsx
- [find :78-84] F7: pass groups={GROUPS}, a constant { residuals: 'Quant', events: 'Studies' }

## frontend/src/research/ResearchPage.test.tsx
- [find test :158] Add a case: the names stand before Residuals and Events and there are still 13 tabs; the present cases stay green
- [notes test :190] Returns: "Total returns (dividends reinvested)" (:190) and a text that starts with "Price returns by calendar date" (:192).

## frontend/src/research/ResidualsTab.tsx
- [menu :122] data-symbol-menu on the button that picks the symbol
- [find :106-110] 7: 'R²', 'Half-life', 's-score' (17, 19, 21). 3 marks
- [notes :144] 3 lines to 2. Every sentence here is a basis (dividend-adjusted), a number of the run (the window) or a limit, and this is the only place that says them, so they all stay. Cut only the words "Explained, with the formulas, in" and leave the bare link, as research/PortfolioTab.tsx:358 does.

## frontend/src/research/RotationTab.tsx
- [names :171,176] Still downloading / No daily bars lists.
- [menu :257] data-symbol-menu on the button that follows the symbol
- [notes :287] 4 lines to 2 (5 to 3 in each symbol's own moves). Keep "Against X (price returns: an index)", "its own average of N sessions" and the momentum window, the "own typical one-day moves" clause, "taken to dollars", "A trail is the last 8 positions, 5 sessions apart", "(with more than 25 symbols, ...)", "ChartLab's own formula, not the published Relative Rotation Graph's" and the link. Cut what strength and momentum are, "Both are 100 on their average", "The quadrants are the same either way" and the Play sentence (docs/guide/research.md:128-150).

## frontend/src/research/SectorMap.tsx
- [names :76,81] Still downloading / No daily bars lists.
- [notes :103] 3 lines to 1. Keep "One tile per stock, all one size: the universe holds no weights" and "a plain tile has no history that far back". Cut the colour (its scale is drawn above the map, :68-72) and what a click does (docs/guide/research.md:91-95).

## frontend/src/research/SectorReturns.tsx
- [names :169,174] Still downloading / No daily bars lists.
- [menu :146] data-symbol-menu on the symbol button
- [notes :270] 3 lines to 2. Keep "Total returns (dividends reinvested) / Price returns by calendar date", what a cell's second line is, and the link. Cut the definitions of 1W to YTD and "Open a sector for its members" (docs/indicators/sector-returns.md:38-40, docs/guide/research.md:77).

## frontend/src/research/SectorTabs.test.tsx
- [notes test :287] Rotation: "A trail is the last 8 positions, 5 sessions apart" (:287), "ChartLab's own formula" (:284), "its own average of 126 sessions" (:298), "typical one-day moves" (:324 absent, :327 shown), "with more than 25 symbols" (:404). Option A breaks no test if the keep list is respected: this file and the next six read words that must stay. I searched every vitest file and E2E spec for the 15 paragraphs and for each sentence to be cut; the two snapshot tests (components/pageChart/pageCharts.test.tsx:169 and planner/plannerCsv.test.tsx:59) hold none of them.

## frontend/src/research/SectorTreemap.tsx
- [menu :108] data-symbol-menu on the tile (Sectors > Map and Markets' map)
