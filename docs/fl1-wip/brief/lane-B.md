# Lane B — the rule row, the Screener's header and results

Read map-rules.md whole (its design for the header is NOT the one chosen, see 2) and `lanes/B-sites.md`.
Pictures of the result the user approved: `v2/sheet-1-rule-row.png`, `v2/sheet-2-watcher.png`, `v2/sheet-3-screener-header.png`.

You own: `components/RuleRow.tsx`, `components/StrategyPanel.module.css`, `components/Button.module.css`,
`screener/RuleGroups.test.tsx`, `screener/ScreenResults.tsx`, `screener/ScreenerPage.tsx`, `screener/ScreenerPage.test.tsx`, and the
Screener's own CSS module(s) if a line is needed there.

1. **The rule row** (map-rules.md, F2, exactly): all fields in `<div className={styles.parts}>`, the × last in the DOM, outside it,
   `tooltipSide="bottom-end"`; the check box and its number in one `.until` span. Text: `stays true until…` unticked,
   `stays true until <` or `stays true until >` ticked. Accessible name `${label}: stays true until`; `title` "Keep the row true
   until the value is back past a second number, so it does not switch on and off around the first". The number's name stays
   `${label}: until value`. The CSS is the block in the map's design. The Strategy tab's editor uses the same row.
2. **The Screener's header**: Saved, Name, Save screen, then ONE new `⋯` button (`IconButton`, Lucide `Ellipsis`, as
   `components/MoreMenu.tsx` does), then Watch this screen and Run screen. The button opens an `ActionMenu` with two items, no dialogs:
   - `Rename to “<what the Name field holds>”`, disabled exactly when today's Rename button is; with nothing typed or the same
     name it reads `Rename` and is disabled;
   - `Delete “<the open saved screen's name>”`, disabled while no saved screen is open (then it reads `Delete`).
   They call the same functions as today's buttons, with the same toasts and the same Undo for Delete. The button's label is
   `Saved screen actions`, its tooltip `Rename or delete the saved screen`, `tooltipSide` as the header's other buttons. Focus
   returns to the button after Esc or a pick. The header must stay one line at 1280 px and at 1440 px.
3. **A disabled red button is grey everywhere**: `Button.module.css`: `.button[data-variant='danger']:not(:disabled)`.
4. **Results** (`ScreenResults.tsx`): names (rule in LANES.md; sorting by Symbol follows the shown name; the CSV keeps the ticker);
   `data-symbol-menu` on the symbol's button; a sparkline column after Symbol: `<Sparkline values={hit.spark ?? []} />` in a narrow
   column whose header is visually hidden "Last 20 days" (how `Watchlist.tsx` does its spark column), not sortable, not in the CSV.
   A result saved before has no `spark`: an empty cell. The column's width must not change while results come in.
5. Tests: the four renamed selectors in RuleGroups.test.tsx; unticked shows no sign; the × is outside the wrapping block and last;
   the header's menu renames and deletes with Undo and disables both on a new screen; a renamed symbol in the rows and in Left
   out, the order by the shown name, the CSV with the ticker; a row with no spark. `screener/*.test.tsx`,
   `components/StrategyEditor*.test.tsx`, `components/Watcher*.test.tsx`, `research/Events*.test.tsx` must pass.

Changes you will need elsewhere, for the report's `needs`: `e2e/demo-lk.spec.ts` (`Row 1.1: until`), `docs/guide/controls.json`
(the until entries, Rename, Delete, the new button), `docs/guide/chart.md` (the until paragraph, Saved screens). Give the exact lines.
