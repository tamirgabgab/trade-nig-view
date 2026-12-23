# Lane E1 — Today, Markets, Calendar

Read `lanes/E1-sites.md`, map-menu.md (design B and F, defaults), map-names.md (defaults), map-notes.md (the entries of MarketMap and NewsCard).
Picture: `v2/sheet-4-movers-menu.png`.

You own: `today/TodayPage.tsx`, `today/TodayPage.test.tsx`, `today/Today.module.css`, `markets/IndexTiles.tsx`, `markets/MarketMap.tsx`,
`markets/MarketsPage.tsx`, `markets/Movers.tsx`, `markets/Movers.test.tsx`, `markets/NewsCard.tsx`, `calendar/CalendarPage.tsx`, and the CSS modules and
tests beside them.

1. **Names** (LANES.md). TodayPage's portfolio lines stay as the user typed them (map-names.md says which); the movers, alerts, journal
   and calendar lines take the short name.
2. **Today's movers**: `NVDA  NVIDIA Corporation  ⟋sparkline  834.34  +2.85%`: the symbol first, then the company's full name (from
   `useSymbols()`, muted, one line, cut with an ellipsis; nothing when it equals the symbol or is unknown), then the sparkline
   (`m.spark`, `align-self: center`), then the price and the change as today. The row must not wrap at 1280 px or in the narrow
   column at 960 px: the company's name gives way first. The accessible name still starts with the symbol.
3. **Markets' movers**: a narrow sparkline column after the symbol, header visually hidden "Last 20 days" (as Watchlist.tsx's spark column
   does it), not sortable. `Sparkline` is the existing component; empty data draws nothing.
4. **`data-symbol-menu`**: Today's `Row` gets an optional `symbol` prop (movers, holdings that moved: with the chart's symbol); Markets' movers, the
   index tiles (the index and its ETF), the news card's symbol.
5. **Shorter notes**: MarketMap and NewsCard per map-notes.md: keep and cut exactly what it lists.
6. Tests: a mover shows its short name, its company and its line; a mover of an unknown symbol; no spark; the holdings lines keep the
   typed text; the attribute on the button. `today markets calendar` folders must pass.

`needs`: E2E lines that read these rows (`e2e/today.spec.ts`, `e2e/markets*.spec.ts`...), guide lines.
