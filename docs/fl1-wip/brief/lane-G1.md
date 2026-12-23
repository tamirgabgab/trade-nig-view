# Lane G1 — names in the side panels and dialogs

Read `lanes/G1-sites.md` (every place, file by file) and map-names.md (design "AT EACH SITE", defaults, tests_touched).

You own the files that list names. Nothing but names: `symbolName(x)` where the ticker is printed, one word and one import a place.
- Shared sentences change once, in their helper: `evaluationText.ts` (trialsText), `strategyText.ts` (spreadText), `runDiff.ts` (runTitle).
- `TopToolbar.tsx` and `ChartBackdropDialog.tsx` have a hand-written lookup: `symbolName(symbol)` replaces it, and `useSymbols` goes where it was
  used for nothing else (App reads the symbols, so names stay current).
- Inputs, CSV files and their names, stored titles, `data-*` and the typed stock keep the ticker, as the sites list says place by place.
- `SymbolSearchDialog.tsx`: only its comment. Its test's stub: a saved pair now comes from the API as 'SPX/AAPL'.
Then grep your files once more for symbols that reach the screen another way, and list in the report any you were unsure of.
Tests: a name in each helper (trialsText, spreadText, runTitle) and in three of the panels of different kinds (a title, a tooltip,
a joined list) with `setSymbolNames([{ symbol: '^GSPC', display: 'SPX' }])`; the rest is covered by the rule and typecheck.
Run the test files beside your files.

`needs`: E2E lines that expect a raw ticker (grep `frontend/e2e` for `\^GSPC|\.TA\b|=X|=F|-USD|\^`), and other lanes' files where you saw a raw one.
