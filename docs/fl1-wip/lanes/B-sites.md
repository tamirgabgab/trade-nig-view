# Lane B: what the maps ask of each file (full text)


## frontend/src/components/RuleRow.tsx
- [rules :113] Open <div className={styles.parts}> right inside the row's group; close it before the remove button
- [rules :190-216] One .until span around the check box's label and its NumberField; new visible text, accessible name (line 194) and title
- [rules :231] The remove button outside .parts, still last, with tooltipSide="bottom-end"

## frontend/src/components/StrategyPanel.module.css
- [rules :112-124] .row no longer wraps; .parts and .operand wrap with min-width 0; selects as wide as their choice, at most 34ch; a hairline between rows; the 32 px button centred on the 28 px fields

## frontend/src/components/Button.module.css
- [rules :48] Add :not(:disabled) to the danger rule

## frontend/src/screener/RuleGroups.test.tsx
- [rules test :83] Finds the check box by the name 'Row 1.1: until' at 83, 91, 98 and 108: all four take the new name. Line 85 ('until >') still passes. Add: unticked, the text shows no sign

## frontend/src/screener/ScreenResults.tsx
- [names :125,120,143] The result's symbol, its tooltip, the Left out list. Lines 89 (added to the watchlist) and 98, 149 (CSV) keep the ticker.
- [names :32] Sorting by Symbol follows the shown name.
- [menu :106-131] data-symbol-menu on the button (117); a sparkline column after Symbol (decision 3)

## frontend/src/screener/ScreenerPage.tsx
- [rules :247-284] Saved, Name, Save screen, Rename and Delete leave the header's actions
- [rules :328] They go first in the existing bar; Rename and Delete only while a saved screen is open

## frontend/src/screener/ScreenerPage.test.tsx
- [names test :36,192,255-280] Passes as it is (its stub has no BTC-USD). Extend: a renamed symbol in the rows and in Left out, the order when sorted by Symbol, and the CSV still with the ticker.
- [menu test :30-34] Result rows with no spark: the table must read an absent one as none. Row headers at 196 are unchanged
- [rules test :281-335] The Delete and Rename tests open a saved screen first, so they should pass unchanged. Add: a new screen shows neither button
