# Lane H: what the maps ask of each file (full text)


## frontend/src/board/WatchBoard.tsx
- [names :184,197,395,407,418,429,439,440,455,457] The Symbol column, its tooltip, the row buttons' names, the detail's heading. LK16's area: last, after merging main.
- [menu :181] data-symbol-menu on the symbol button (LK16 may touch this file)

## frontend/src/board/boardView.ts
- [names :191] Sorting by Symbol follows the shown name. The CSV (278) keeps the ticker. LK16's area: last, after merging main.

## frontend/src/board/boardView.test.ts
- [names test :85] Sorts by symbol with names equal to the tickers: passes. LK16 may be editing it.

## frontend/src/components/AlertDialog.tsx
- [menu :6-11] Wait for the seeded symbol's quote before mounting the form, and pass it on

## frontend/src/components/AlertDialog.test.tsx
- [menu test :51] Opens with an empty seed: must stay the chart's own form. Add: a seeded symbol gives its title, its last close and no indicator options

## frontend/src/components/AlertForm.tsx
- [names :99] Hand-written lookup replaced (LK16's area).
- [menu :96-121] Symbol from symbolSeed; data null unless it is the chart's symbol; decimals and close from the symbol and its quote

## frontend/src/components/AlertsPanel.tsx
- [names :68,212,360] The watcher's line, Show ... on the chart, the polled prices' list. LK16's area: last, after merging main.

## frontend/src/components/ExpressionSchematic.tsx
- [names :251] The drawing's label. LK16's area: last, after merging main.

## frontend/src/components/MachineCoverage.tsx
- [names :94,103,122] How often: the symbol's name, passed to MachineCounts too, and the select's option. LK16's area: last, after merging main.

## frontend/src/components/MachineFollowed.tsx
- [names :105] Left out: ... . LK16's area: last, after merging main.

## frontend/src/components/PhasePlane.tsx
- [names :111] The plane's label. LK16's area: last, after merging main.

## frontend/src/components/PlanePanel.tsx
- [names :266] The plane's title. LK16's area: last, after merging main.

## frontend/src/components/RuleMachine.tsx
- [names :92] State machine on ... . LK16's area: last, after merging main.

## frontend/src/components/RuleReads.tsx
- [names :20] The line of what the rule reads. LK16's area: last, after merging main.

## frontend/src/components/RuleSchematic.tsx
- [names :37] Schematic on ... . LK16's area: last, after merging main.

## frontend/src/components/WatcherForm.tsx
- [names :98] Hand-written lookup replaced (LK16's area).

## frontend/src/components/drawingAlerts.test.tsx
- [menu test :103] Add: a drawing alert opened after a list's alert is on the chart's symbol (the seed is reset)
