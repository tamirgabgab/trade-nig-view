# Lane E1: what the maps ask of each file (full text)


## frontend/src/today/TodayPage.tsx
- [names :243] Movers: the row's name (the item's own example).
- [names :130,154,171,224,238] The accounts' fills, the journal's rows, the calendar row's tooltip, the data problems, the mover's tooltip. Lines 259, 271 and 366 are the portfolio's and stay as typed.
- [menu :62-70] Row: optional `symbol` prop that sets data-symbol-menu on its button
- [menu :235-247] Movers: pass the symbol; Sparkline after the symbol's span
- [menu :265-275] Holdings that moved: pass the symbol

## frontend/src/today/TodayPage.test.tsx
- [names test :42] New case: a ^GSPC mover shows SPX and still opens ^GSPC.
- [menu test :42] The mover fixture has no spark, and Today's answer is not parsed field by field (api/today.ts:16-21): a missing field would crash the row. Line 95's click by name stays

## frontend/src/today/Today.module.css
- [menu :57-65] The row aligns to the baseline: the sparkline needs align-self: center

## frontend/src/markets/IndexTiles.tsx
- [menu :30] data-symbol-menu on the index's button, and at 55 on its ETF's button

## frontend/src/markets/MarketMap.tsx
- [notes :81] 3 lines to 2. Keep "One tile per stock, all one size", the change on the last session "(the price; live in market hours where streamed)" and "a plain tile has no value". Cut the colour (its scale is drawn above the map, :55-59) and the sector's title (docs/guide/markets.md:36-47).
- [notes :81] ONLY IF OPTION B: data-explains="" on this paragraph and on the other 38 listed in design.

## frontend/src/markets/MarketsPage.tsx
- [names :57,62] Still downloading / No daily bars lists.

## frontend/src/markets/Movers.tsx
- [menu :108-147] Colgroup, hidden header and cell for the sparkline; data-symbol-menu on the button (126)

## frontend/src/markets/Movers.test.tsx
- [menu test :18-32] A typed StockRow literal: tsc fails until it has spark; add a sparkline case

## frontend/src/markets/NewsCard.tsx
- [menu :45] data-symbol-menu on the symbol button
- [notes :66] 5 lines to 3 in its narrow card. Keep the coverage and "unusual from 3× with three headlines or more", with the link. Cut the definition of the median (docs/guide/markets.md:76-78, docs/indicators/news.md:32-37).

## frontend/src/calendar/CalendarPage.tsx
- [names :241] Still reading the dividends, splits and earnings of ... .
