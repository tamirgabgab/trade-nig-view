# Lane stitch: what the maps ask of each file (full text)


## frontend/src/App.tsx
- [names :220] One comment on useSessionStart(): it reads the symbols, so a new list renders every name again.
- [menu :307] Mount <SymbolMenu /> beside SymbolNoteDialog
- [keys :230-237] Recents skip a flip (only if D2 is answered so)
- [window :302] Mount <WindowTitle /> beside <Toast />
- [notes :146] ONLY IF OPTION B: read it (:146), set data-explanations on the root (:198) and add it to the effect's list (:206).

## frontend/src/App.test.tsx
- [keys test :181] BREAKS: findByRole('table') in the sidebar; role="grid" hides the table role, so ask for 'grid'. The only unit test that looks the watchlist up by that role

## E2E  (NEW)
- [settings test] not broken while the sections' accessible names stay; run the settings ones

## frontend/e2e/a11y.spec.ts
- [menu test :160] Add a scan with the symbol menu open (on Markets, scanned near this line)
- [keys test :21-46] No edit; it scans the list and must stay at zero violations with role="grid"
- [settings test :107-112 and 228-252] axe on every section and on a non-default look, where marks show: headings must stay aria-hidden with no role, and their text must keep 4.5:1
- [find test :60-85] No change expected: axe already scans the cards and details of the marked panels, and the Sectors tabs at 134-158

## frontend/e2e/calendar.spec.ts
- [window test] No change expected: 'Open calendar' + Enter (:71-77) still picks 'Open calendar': both labels start with the words typed, and the View group comes first (commands.ts:40-44). The same holds for demo-ut.spec.ts:211-214. No palette test types 'screen', 'window', 'new' or 'monitor'. Run both

## frontend/e2e/demo-<phase  (NEW)
- [settings test] a demoStep: change a setting, see the mark, tick Changed only, Reset, Undo

## frontend/e2e/demo-lk.spec.ts
- [rules test :335] Demo step 1738 ticks 'Row 1.1: until': new name (LK16 owns this file)
- [notes test :218] "typical one-day moves" on Rotation. This is LK16's file: do not edit it, only keep the words.

## frontend/e2e/demo-ut.spec.ts
- [window test] Or a new demo-<phase>.spec.ts: demoStep for the title, for the second window by context.waitForEvent('page'), and for the layout kept after it

## frontend/e2e/demo.ts
- [keys test :44-59] One demoStep of the flip in the round's walkthrough, e2e/demo-<phase>.spec.ts (CLAUDE.md §9)

## frontend/e2e/flip.spec.ts  (NEW)
- [keys test :1] New: click the chart and press Space, a held key, Alt+Down after a click on a toolbar button, Space after a click on the News text pages it, arrows and End in the list, quiet in a replay, a dialog and a field, one undo for the run. Wait for the legend before the first key (docs/FLAKES.md:37)

## frontend/e2e/guide-coverage.spec.ts
- [menu test :29-47] Fails on a control with no entry: only decision 1's new buttons add walked controls
- [keys test :1] Checked, no new key: `row` is not among the walk's roles (guideWalk.ts:22-36) nor `grid` among its containers (88-104)
- [rules test :43-44] Fails on an entry the walk does not find. The walk never opens a saved screen (guideWalk.ts:488-499), so Rename and Delete must leave controls
- [settings test :29-47] fails until "Settings › Changed only" is in controls.json; headings, marks and the count line are not controls
- [find test :1] No change expected: group names are aria-hidden and the walk does not collect links or palette options

## frontend/e2e/guide-shots.spec.ts
- [menu test :111-123] Retakes today.png; also the screener (189-201) and markets (1019-1029); with decision 1's second option portfolio (526-532), agents-paper (1483) and agents-account (1508)
- [rules test :125-137] No change to the code; the watcher and screener (189-202) pictures are retaken
- [settings test :721-790] no selector breaks; 22 pictures are retaken, and a new one with a changed setting is added
- [find test :1036-1098] Retakes the pictures listed in guide_touched

## frontend/e2e/guideWalk.ts
- [settings test :297-305] no change: it clicks every tab and reads its text, so the mark must hold no text

## frontend/e2e/inbox.spec.ts
- [window test] The two-window test (:44-77): the title starts with '(2) ' and loses it after Mark all read

## frontend/e2e/interface.spec.ts
- [keys test :32] BREAKS: page.getByRole('cell', { name: '+0.38%' }) is a watchlist cell, which becomes a gridcell inside a grid (checked with Playwright on a small table). The only E2E lookup by table or cell role that reaches the list: the others are inside other panels
- [window test] No change expected: the start-up view test (:90-112) opens on Markets with restore off and then reads the chart on screen. Run it for the guard
- [settings test :70-88 and keys-privacy.spec.ts:98-118] 375px, Comfortable, 140 % text: the new checkbox and rows must stay inside the window (they did on the static copy)
- [notes test :27] ONLY IF OPTION B: the natural place for one E2E check (a paragraph gone, its caveat still there). frontend/e2e/guide-coverage.spec.ts fails until the new field has its entry.

## frontend/e2e/multichart.spec.ts
- [menu test :28] The place for an E2E case of Open in chart 2 / Open beside the chart

## frontend/e2e/pairs.spec.ts
- [names test :44-69] Holds: it reads AAPL/SPY from the search. The place for one line that a side panel says AAPL/SPY.

## frontend/e2e/planner.spec.ts
- [menu test :844-845] Right-clicks a watchlist row and picks by name: unchanged labels keep it green. The same for tase.spec.ts:93-94 and synthetic.spec.ts:124-138

## frontend/e2e/polish.spec.ts
- [settings test :179-194] the list's shadow at 1280x800: holds while the tablist is the box's direct child (322px will be hidden, 189 today)

## frontend/e2e/screener.spec.ts
- [rules test :62-105] Its selectors still match. Add one layout check: a row's remove button is level with its first select at 1440 and 960

## frontend/e2e/sectors.spec.ts
- [names test :65] BREAKS: expects 'TEVA.TA against TA35.TA: '; it becomes 'TEVA.TA against TA35: '. The only existing assertion found that fails.
- [find test :55] ONLY with a two-row strip or a select: this and a11y, digits, events, agent, guide-shots, guideWalk, demo-ut, demo-lk and the unit tests of the tabs click a tab by name and would all change. The recommended design breaks none of them
- [notes test :159] "(price returns: an index)" on Rotation.

## frontend/e2e/smoke.spec.ts
- [menu test :269-277] Finds the watchlist's menu by the name 'Symbol' at the window's right edge: keep that label; the menu is now taller
- [window test] One toHaveTitle on the chart against the CSV fixture, one on a page

## frontend/e2e/strategy.spec.ts
- [rules test :112-120] Its selectors still match. Add one check that the side panel's own scroller is not wider than the panel with the rule editor open; sidepanel.spec.ts:13-14 and polish.spec.ts:221 only measure the page

## frontend/e2e/structure.spec.ts
- [find test :139] No change expected: columnheader 'ES' (exact) still takes its name from the link's text

## frontend/e2e/synthetic.spec.ts
- [names test :11] Holds: a synthetic symbol's display is SYN:NAME.

## frontend/e2e/today.spec.ts
- [names test :21-37] Still passes: it reads the first mover's text and clicks the row that starts with it. Add one line: the Movers block has no '^GSPC' or 'BTC-USD'.
- [menu test :24] Reads a mover row's first span as the symbol: the sparkline must come after it

## frontend/e2e/workspace.spec.ts
- [keys test :35-112] Checked, stays green: rows found by role, as in planner.spec.ts:842; the tr[data-symbol] selectors of lanes, tase, tase-funds, smoke, watchlist-columns and demo-lk stay too
