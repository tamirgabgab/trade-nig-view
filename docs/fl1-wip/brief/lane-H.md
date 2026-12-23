# Lane H — alerts, watchers, the Watch board, the rule drawings

Read `lanes/H-sites.md`; map-menu.md (design D, risks); map-names.md (defaults).

You own: `board/WatchBoard.tsx`, `board/boardView.ts`, `board/boardView.test.ts`; in components/: `AlertDialog.tsx` + test, `AlertForm.tsx`, `AlertsPanel.tsx`,
`WatcherForm.tsx`, `RuleMachine.tsx`, `RuleReads.tsx`, `RuleSchematic.tsx`, `ExpressionSchematic.tsx`, `MachineCoverage.tsx`, `MachineFollowed.tsx`, `PlanePanel.tsx`,
`PhasePlane.tsx`, `drawingAlerts.test.tsx`, and the tests beside them.

1. **Names** (LANES.md) in all of them; the Watch board sorts by the shown name (`boardView.ts`). An alert's stored title keeps its text.
2. **`data-symbol-menu`** on the Watch board's symbol button.
3. **Create alert for a symbol that is not on the chart** (it is opened from the symbol menu: `openModal('alert', symbol)` leaves the symbol in
   `uiStore.symbolSeed`; `''` = the chart's):
   - `AlertForm`: symbol = the seed or the chart's. The chart's `data` (drawings, indicators, its bars) is used only when the symbol IS the
     chart's; otherwise it is null and the kinds that need the chart are left out, as the form already does with no data. Which kinds
     stay: Price, the clock's kinds, Correlation break: check the code and say which. Decimals from `useSymbols()`; the level starts at
     that symbol's last price, rounded as today.
   - `AlertDialog`: for a seeded symbol other than the chart's it waits for `useSymbolQuote(symbol)` (LANES.md: `data` is that symbol's or
     undefined) before it mounts the form, so the level is never another symbol's price; on an error, or a symbol with no price, the form
     opens with an empty level. While waiting: the dialog is open with the app's usual loading line. The title names the symbol.
   - Editing an existing alert, and an alert on a drawing, work exactly as today.
4. Tests: an alert on another symbol opens with its name, its decimals and its price (not the chart's, and not the previous symbol's
   while the quote loads), saves on that symbol, and offers no kind that needs the chart; an error opens an empty level; the chart's
   own flow is unchanged; the board's order by the shown name.

`needs`: E2E lines (`e2e/alerts*.spec.ts`, `watch*.spec.ts`, `demo-lk.spec.ts`...), guide lines.
