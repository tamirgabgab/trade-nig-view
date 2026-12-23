# Lane G2 — the symbol menu, the chart's menu, the glossary marks of the side panels

Read map-menu.md whole, map-find.md ("ADDITION 7" and the marks), `lanes/G2-sites.md`. Picture: `v2/sheet-4-movers-menu.png`.

You own: new `components/SymbolMenu.tsx` + test, `ChartContextMenu.tsx` + test, `ScanPanel.tsx` + test, `ScreenerResults.tsx`, `ChancesTable.tsx` + test,
`ForecastValidation.tsx`, `JournalPanel.tsx`, `LeaderboardBoard.tsx`, `RiskDetails.tsx`, `SizeAnswer.tsx`, `TradesTable.tsx`, `VerdictCard.tsx`,
`VolatilityDetails.tsx` (all in components/) and their tests.

1. **`SymbolMenu`**, mounted once at the root by the stitch: one document `contextmenu` listener that does nothing when
   `event.defaultPrevented` (the chart, the watchlist and the rail have their own), when `target.closest('[data-symbol-menu]')` is null, or when
   the symbol is not in `useSymbols()` (the browser's menu then opens as today). Otherwise `preventDefault` and an `ActionMenu label="Symbol"` at the
   pointer with `useSymbolItems()(symbol)`: `position: fixed`, `maxHeight: '100%'`, `overflowY: 'auto'`, inside the window at every edge (see how
   ChartContextMenu and ActionMenu place themselves). From the keyboard (Shift+F10, the Menu key) the browser sends the event with the
   element's position: open there. `usePresence` as the other menus. Closing returns the focus to the button it came from; an item that
   opens a dialog leaves the focus to the dialog, which returns it to the same button. A second right-click on another symbol moves
   the menu to it. No menu while a modal dialog is open over the page.
2. **ChartContextMenu**: "Copy price" through `copyText` (the clipboard error was unhandled); names.
3. **Names** and **`data-symbol-menu`** on ScanPanel's and ScreenerResults' symbol buttons; names in JournalPanel, LeaderboardBoard, SizeAnswer.
4. **Marks** with `Term`: VerdictCard's `dt` (labels 'Calibration (Brier)' and 'Brier, combined' are in TERMS), ChancesTable `Kelly` (its title
   becomes `note`; the other rows keep their title), SizeAnswer 'Kelly at the lower bound' and 'PBO', JournalPanel 'Brier score', RiskDetails 'VaR' and
   'ES', ForecastValidation 'R²' (title → note), VolatilityDetails 'QLIKE', TradesTable 'MFE' and 'MAE', LeaderboardBoard 'DSR' (title → note).
   TradesTable is also in the printed report. A header that sorts is never marked: if one of these now sorts, leave it and say so.
5. Tests: SymbolMenu (opens on a marked button, not beside it, not on an unknown symbol, not when prevented; Esc and a pick return the
   focus; the second right-click); copy error toast; each mark is a link with its entry and the label's text is unchanged.

`needs`: App.tsx's mount line, E2E and guide lines.
