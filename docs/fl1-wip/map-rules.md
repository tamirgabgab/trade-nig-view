# rules: F2 and F3: the rule row (RuleRow) and the Screener's header (size M)

## current
RULE ROW. One component, frontend/src/components/RuleRow.tsx:52-234. In DOM order: left operand (114-126), operator (127-141), then the right side as names (142-158), typed values (159-173) or an operand (174-189), the "until" check box (190-202) and its number (203-216), the weight (217-230), and the remove button last (231). All are direct children of one wrapping flex line, `.row` in StrategyPanel.module.css:112-117; `.operand` (119-124, used by OperandPicker.tsx:86) wraps inside it. The remove button is simply the last item of a line that wraps, so it lands wherever the last field lands.

INSIDE AN OPERAND (OperandPicker.tsx, used by RuleRow alone, as is CalendarValues.tsx): the picker (87-135), "bars ago" (136-148), an expression (149-161), a typed number (162-175), the indicator's parameters (176-221) and "from another interval" (222-243). Under an expression, its check line always takes a line of its own (ExpressionField.module.css:36-41).

WHY THE SELECTS ARE ~470 PX. No rule sets their width: the only limit is `.cell { max-width: 100% }` (StrategyPanel.module.css:126-128), and the shared select style (styles/global.css:41-91) has none, so a select is as wide as its longest option. That is one option of 68 characters, "Rotation · Quadrant (1 leading, 2 weakening, 3 lagging, 4 improving)" (options built at OperandPicker.tsx:122-133); the next longest has 37.

HOSTS. RuleRow is imported in two files only (StrategyEditor.tsx:4, screener/RuleGroups.tsx:10), which gives four places:
(a) the Screener page (ScreenerPage.tsx:353-361);
(b) Create watcher (WatcherForm.tsx:373-385), a dialog of min(880px, 100%) (WatcherDialog.module.css:1-4), 820 px for a row;
(c) Sectors › Events (research/EventsTab.tsx:341-353);
(d) the Strategy tab's rule editor (StrategyEditor.tsx:55-71), which passes no expressions, fields or weights, so it has no until, expression or weight.

HOW THEY WRAP TODAY (measured on the real components and CSS in headless Chromium with a stubbed API, not in the running app):
- Screener, the first row: from 960 to 1364 px two lines, the second holding the whole right side and the remove button; from 1365 to 1431 only until and the remove button are on line 2; from 1432 to 1467 px (the brief's 1440 shot) the remove button is alone there; from 1468 px one line.
- Create watcher: the first row takes 2 lines. A row of the template "Moving averages lined up" takes 6 lines (192 px) with the remove button alone on the sixth, at the left edge, and no space before the next row. That form is 1,675 px high in a 738 px window.
- Strategy editor: the selects do not wrap there, they stick out. They are 435 px wide in a row of 285 px (panel at 320) or 317 px (the tab's default, half of a 1440 window: panelWidthStore.ts:27-34). From 260 to 400 px the panel scrolls sideways; at 600 and 720 px the selects stick out by 178 and 118 px, over the second column. The 100% limit does not hold because `.operand` is a flex item with no `min-width: 0`.

WHAT LK CHANGED. LK7 added until, the weight and the two new gates (RuleRow.tsx:32-49, 79-80, 111, 190-230; ruleDraft.ts:40; ADR 0217:31-33). LK12 only passed `extended` through (commit e34bc6c). The clone's history is shallow and starts at LK9: since then the row's CSS has not changed, and LK7's part is taken from the code's comments and the ADR.

UNTIL. The visible text is "until" and the sign of the band's other edge (RuleRow.tsx:200): "until <" on a > row, "until >" on a < row. The accessible name is "Row 1.1: until" (194). The guide explains it (docs/guide/chart.md:1022-1025).

HEADER. ScreenerPage.tsx:245-322 hands PageHeader (326): Saved (247-263), Name (264-274), Save screen (275), Rename (276-281, disabled until a saved screen is open and the name differs), Delete (282-284, disabled until one is open), Watch this screen (285-306), Run screen or Stop (307-320). PageHeader adds "?" (PageHeader.tsx:34). They need 982 px, so the header takes three lines below 1008 px (105 px high, with Run screen on the third), two below 1120 and one from there up.

DISABLED RED. One rule for the whole app: Button.module.css:48-51 colours every danger button, and 65-68 only halves the opacity when it is disabled. Danger buttons that can be disabled: ScreenerPage.tsx:282 and PlannerScenarios.tsx:202-204 (until a scenario is picked); and, while a request runs, BlockEditor.tsx:76-79, agents/AccountDetail.tsx:153-156, PlannerTrack.tsx:290-292 and SyntheticForm.tsx:382-385 (the filled confirm, also until it has looked up what uses the symbol).

OTHER PAGES. The Screener is the only page that manages a saved thing in its page header. Watch board: Columns and a CSV button (WatchBoard.tsx:243-261). Calendar: export range, Export .ics, Month/Agenda (CalendarPage.tsx:148-195). Today: Mark all as seen (TodayPage.tsx:394-411). Portfolio: three add/import buttons in the header (PortfolioPage.tsx:149-182), and the account picker with its Delete, shown only when an account is picked, in a bar under it (205-233). The Strategy tab (StrategyPanel.tsx:512-541) and Events (EventsTab.tsx:500-548) keep name, save and delete in the page body, and show Delete only when there is something to delete. Planner's saved scenarios are a card in the tab (PlannerScenarios.tsx:116). Rename and Delete in a menu: watchlists (WatchlistHeader.tsx:107-127). An overflow button exists in the top bar (MoreMenu.tsx:107-136): an ellipsis IconButton that opens an ActionMenu. An ActionMenu item can be disabled but has no danger look (ActionMenu.tsx:16-36), and a rename dialog is ready (NameDialog.tsx:10-34).

## design
About 40 product lines in four files, no backend. The rest is tests, the guide, two pictures and the look matrix.

F2: two files, no new prop, store or API field.

RuleRow.tsx: put every field in one `<div className={styles.parts}>`; the remove button stays last in the DOM, as the row's second child, with `tooltipSide="bottom-end"`. Put the until check box and its number in one `.until` span, so they move to the next line together. New wording as in the first decision: `stays true until…` unticked, `stays true until <` (or `>`) and the number ticked, with the accessible name `${label}: stays true until` and a `title`.

StrategyPanel.module.css, in place of lines 112-124:
.row { display: flex; align-items: flex-start; gap: var(--space-1); padding-block: var(--space-1); }
.row + .row { border-top: 1px solid var(--color-border); }
.parts, .operand { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-1); min-width: 0; }
.parts { flex: 1; }
.row select { field-sizing: content; min-width: 0; max-width: 34ch; text-overflow: ellipsis; }
.row > button { flex: none; margin-block: calc((var(--size-control) - var(--size-icon-button)) / 2); }

`field-sizing: content` is already used in DayNote.module.css:17-18. The cap must not be written as min(100%, 34ch): a percentage is ignored when the operand's own width is computed, and a trial with it left a wide gap after the Rotation select.

Measured on that build: the remove button is on the first line, at the right edge, at every width tried in the Screener (960 to 1920), the dialog and the side panel (260 to 720), and nothing scrolls sideways. The first row is one line in the dialog and from 960 px; a moving-average row takes 2 lines instead of 6, and that form is 1,059 px high instead of 1,675.

F3: two files.

ScreenerPage.tsx: move Saved, Name, Save screen, Rename and Delete from `actions` (247-284) to the start of the existing `styles.bar` (328), before the Screen select. Render Rename and Delete only when `loaded !== null`; Rename stays disabled until the name differs, so nothing moves while typing. The header keeps Watch this screen and Run screen (or Stop). No new component or CSS.

Button.module.css:48 becomes `.button[data-variant='danger']:not(:disabled)`, so an outlined danger button that cannot act looks like any other disabled button, everywhere. Fixing it at the root is right: red warns about an action, and there is none to warn about. The one exception is deliberate: the filled button inside a confirmation (53-58) stays red at half opacity, because the rule for filled still matches.

Measured: the header is one line (41 px) at every width from 960 to 1920. The height does not vanish, it moves: the row below takes two lines under 1134 px, or under 1292 px with a saved screen open.

## defaults
- The remove button stays last in the DOM. Tab goes through the row's fields and then to it, screen readers hear the same name inside the same group, and only the layout moves it to the first line. First in the DOM would make a destructive button each row's first Tab stop and the first thing read out
- Flex, not grid: a grid of two columns, minmax(0, 1fr) and auto, should give the same picture and saves nothing. This is reasoned; only the flex version was built and measured
- It sits in one column at the right edge instead of right after the last field: the state machine's rows in the same dialog already do so (MoveRows.tsx:39-76, MachineFields.module.css:60-67), and it does not jump when a row wraps
- A hairline and 4 px above and below separate the rows, so it is clear which row a button belongs to. Today there is no gap at all
- Selects are capped at 34ch (279 px at 13 px text): at 32ch a second option would be cut, at 34ch only Rotation · Quadrant is
- Rename and Delete are not simply hidden inside the header. Measured at 1280 and 1440: after Save screen on a new screen, Delete appears on the spot where Save screen was just clicked, so a second click there would delete the screen it saved, with only the Undo toast to bring it back. In the row below, Save screen stays where it is, and what slides under Delete is the Screen select, which is harmless
- Disabled danger is fixed in the shared button, not in the Screener: PlannerScenarios.tsx:202 has the same red while nothing is picked. A disabled filled button keeps its red, since it only stands inside a confirmation
- The label's tooltip starts with a verb (.ux-profile.md:97): "Keep the row true until the value is back past a second number, so it does not switch on and off around the first"
- The number's accessible name stays "Row 1.1: until value", and the backend's text ("until > 35.00", backend/app/analysis/watch.py:400-404) stays as it is
- A group's own remove button stays right after the group's operator (RuleGroups.tsx:119-125), as a state's does in the state machine
- The label stays lower case like its neighbours "bars ago" and "weight": it is part of a sentence, not a title

## risks
- All widths come from headless Chromium on Linux with its own font. Segoe UI on Windows shifts them by a few percent, so read every breakpoint here as approximate. I did not run the app or any test suite
- Not verified: Sectors › Events was not measured (it uses the same RuleGroups in a page body, like the Screener). The trial build kept the old accessible name and had no title, so the new name and tooltip were not rendered; the layout does not depend on them. The clone's history starts at LK9, so what LK7 changed is read from the code and its ADR, not from its diff
- field-sizing works in Chromium browsers. Elsewhere a select is up to 34ch wide: measured without it, the remove button is still on line 1 and nothing scrolls sideways, but the first row takes 2 lines in the dialog
- tooltipSide="bottom-end" is needed: with the default side the hidden tooltip makes the side panel scroll 60 px sideways, the dialog 9 px and the Screener page 10 px. No existing E2E would notice
- At the side panel's minimum (260 px) the three sample rows take 9, 9 and 13 lines against 7, 8 and 8 today, because today's fields run out of the panel instead of wrapping
- The row below the header becomes two lines (66 px) under 1134 px, or under 1292 px with a saved screen open. So the groups start 26 px higher than today below 1008 px, 10 px lower up to 1119, 38 px lower from 1120 until that row fits one line, and 4 px lower from there. Between 1134 and 1291 px, opening a saved screen moves the groups down by 34 px
- Danger buttons that are disabled only while a request runs (AccountDetail.tsx:156, PlannerTrack.tsx:292, BlockEditor.tsx:79) will turn neutral for that moment
- One option of 154, Rotation · Quadrant, is cut with an ellipsis in the closed select. Its list still shows what 1 to 4 mean
- No axe test covers a rule row: a11y.spec.ts opens neither the Screener nor Create watcher, and never the rule editor
- Seen and left out: in an expression row 'is true' stands far from the field, because the field's check line widens it (ExpressionField.module.css:36-41). It is so today

## change_sites
- {"file": "frontend/src/components/RuleRow.tsx:113", "what": "Open <div className={styles.parts}> right inside the row's group; close it before the remove button"}
- {"file": "frontend/src/components/RuleRow.tsx:190-216", "what": "One .until span around the check box's label and its NumberField; new visible text, accessible name (line 194) and title"}
- {"file": "frontend/src/components/RuleRow.tsx:231", "what": "The remove button outside .parts, still last, with tooltipSide=\"bottom-end\""}
- {"file": "frontend/src/components/StrategyPanel.module.css:112-124", "what": ".row no longer wraps; .parts and .operand wrap with min-width 0; selects as wide as their choice, at most 34ch; a hairline between rows; the 32 px button centred on the 28 px fields"}
- {"file": "frontend/src/screener/ScreenerPage.tsx:247-284", "what": "Saved, Name, Save screen, Rename and Delete leave the header's actions"}
- {"file": "frontend/src/screener/ScreenerPage.tsx:328", "what": "They go first in the existing bar; Rename and Delete only while a saved screen is open"}
- {"file": "frontend/src/components/Button.module.css:48", "what": "Add :not(:disabled) to the danger rule"}
- {"file": "docs/adr/0103-shared-primitives.md:27", "what": "One line: a disabled danger button is neutral"}
- {"file": "docs/guide/chart.md:1022-1025", "what": "The until paragraph with the check box's new words"}
- {"file": "docs/guide/chart.md:1043-1046", "what": "Saved screens: the row under the header; Rename and Delete while a saved screen is open"}
- {"file": "docs/guide/controls.json:1735", "what": "Rename and Delete (1735-1736) move from controls to manual; the until entries (1802, 2361) take the new name"}

## tests_touched
- {"file": "frontend/src/screener/RuleGroups.test.tsx:83", "why": "Finds the check box by the name 'Row 1.1: until' at 83, 91, 98 and 108: all four take the new name. Line 85 ('until >') still passes. Add: unticked, the text shows no sign"}
- {"file": "frontend/src/screener/ScreenerPage.test.tsx:281-335", "why": "The Delete and Rename tests open a saved screen first, so they should pass unchanged. Add: a new screen shows neither button"}
- {"file": "frontend/e2e/demo-lk.spec.ts:335", "why": "Demo step 1738 ticks 'Row 1.1: until': new name (LK16 owns this file)"}
- {"file": "frontend/e2e/guide-coverage.spec.ts:43-44", "why": "Fails on an entry the walk does not find. The walk never opens a saved screen (guideWalk.ts:488-499), so Rename and Delete must leave controls"}
- {"file": "frontend/e2e/screener.spec.ts:62-105", "why": "Its selectors still match. Add one layout check: a row's remove button is level with its first select at 1440 and 960"}
- {"file": "frontend/e2e/strategy.spec.ts:112-120", "why": "Its selectors still match. Add one check that the side panel's own scroller is not wider than the panel with the rule editor open; sidepanel.spec.ts:13-14 and polish.spec.ts:221 only measure the page"}
- {"file": "frontend/e2e/guide-shots.spec.ts:125-137", "why": "No change to the code; the watcher and screener (189-202) pictures are retaken"}

## guide_touched
- docs/guide/chart.md:1022-1025: the until paragraph takes the check box's new words
- docs/guide/chart.md:270 (watchers, 'the gates and until too'): same words
- docs/guide/chart.md:1043-1046: Saved screens, now in the row under the header, Rename and Delete while a saved screen is open. Line 287 ('Watch this screen (the screener's header)') stays true
- docs/guide/controls.json:1802 (controls): 'Create watcher › Group 1 › Row 1.1 › Row 1.1: until' takes the new name
- docs/guide/controls.json:2361 (manual): '(until checked)' takes the new name
- docs/guide/controls.json:1735-1736: 'Screener › Rename' and 'Screener › Delete' move to manual as '... (a saved screen open)'
- docs/guide/controls.json, no change: the pattern at line 93 covers every control of the Screener's rows, and 1732-1734, 1737, 1739 and 1787 keep their keys because the region stays 'Screener'
- docs/guide/img/screener.png (header and rows) and docs/guide/img/watcher.png (rows): retake with scripts/guide-shots
- No other guide picture shows a rule row or the disabled Delete: watcher-machine.png, research-events.png, the strategy pictures and planner-compare.png do not
- No change needed, they name the feature and not the check box: docs/guide/chart.md:1077, docs/guide/research.md:342 and 353, docs/indicators/screener.md:65, docs/indicators/watchers.md:32-33, README.md:616

## conflicts
- {"source": "LK16 (docs/LK_PLAN.md:40)", "what": "It closes the learn pages, the guide, its screenshots and demo-lk.spec.ts, so it shares chart.md, controls.json, screener.png, watcher.png, demo-lk.spec.ts:335 and the learn pages screener.md and watchers.md with this item. Its phase review can also change RuleRow.tsx, RuleGroups.tsx and StrategyPanel.module.css, where LK7's code is. Whoever lands second retakes both pictures on the merged code"}
- {"source": "RM10, RM11", "what": "No shared code: Portfolio's My rules has its own component of the same name (portfolio/MyRules.tsx:29). Only controls.json, HANDOFF.md and ROADMAP.md can meet in a merge"}
- {"source": "ADR 0103 (docs/adr/0103-shared-primitives.md:27)", "what": "Not a contradiction: it says danger is outlined and filled only in a confirmation, and nothing about disabled. It needs one added line"}
- {"source": "ADR 0217 (lines 31-33)", "what": "Not a contradiction: it names the row's field 'until', but the label's wording is not among the four answers it records"}
- {"source": "ADR 0161, ADR 0105", "what": "Not a contradiction: neither says where a saved screen's controls go. ADR 0105 fixes the header's order (title, tabs, actions, ?), which stays"}
- {"source": ".ux-profile.md:77 (WCAG 2.1 AA)", "what": "A longer visible label with the old accessible name would break 'label in name' (2.5.3), so the name has to change with the text"}
- {"source": ".ux-profile.md:107-111", "what": "Run ux-audit at 1280 and 960. The Screener is one of the look matrix's views (look-matrix.spec.ts:62), so take it before and after"}

## corrections
- Portfolio's My rules does not use this component. It has its own RuleRow, a table row (portfolio/MyRules.tsx:29-36)
- One host is missing from the brief: Sectors › Events uses the same groups (research/EventsTab.tsx:341-353)
- RuleRow has no CSS module of its own; its styles are in StrategyPanel.module.css. The buttons' file is Button.module.css, not buttons.module.css
- "Held for" is not part of the row. It is a field of the watcher form (WatcherForm.tsx:403-414)
- The label is not always "until <": on a < row it reads "until >" (RuleRow.tsx:200)
- The ~470 px is not a width someone set. It is the width of one 68-character option
- The remove button is alone on its line only near 1440 px. From 960 to 1431 px it shares line 2 with other fields, and from 1468 px the row is one line
- The 320 px panel is not where the Strategy editor opens: that tab starts at half the window (panelWidthStore.ts:27-34), where a row gets about 317 px. The fault there is worse than wrapping: the selects stick out of the panel
- Little of LK is in this row: LK7 added until and the weight, LK12 passed one prop through, and its CSS has not changed since LK9 (where this clone's history starts)
- Confirmed as written: seven header controls, Rename and Delete disabled on a new screen, and Delete red while disabled, from one rule for the whole app

## decisions
- {"question": "What should the check box that now reads \"until <\" say?", "options": [{"label": "stays true until", "detail": "The guide's own words (chart.md:1023). Unticked it ends with an ellipsis; ticked it shows the sign and the number. About 64 px wider, and the first row still fits one line in the dialog and from 960 px. Its accessible name changes too: 5 test selectors and 2 guide entries.", "mock": "unticked  RSI [> v] [a number v] [70]  [ ] stays true until...           x\nticked    RSI [> v] [a number v] [70]  [x] stays true until < [63]       x"}, {"label": "holds until", "detail": "27 px shorter than the first option. The same dialog has \"Held for (bars)\", which counts bars before a watcher fires, so two different things would share a word. Same tests and guide entries change.", "mock": "unticked  RSI [> v] [a number v] [70]  [ ] holds until...                x\nticked    RSI [> v] [a number v] [70]  [x] holds until < [63]            x"}, {"label": "Keep \"until <\", add a tooltip", "detail": "No test or guide entry changes. The meaning shows only when the mouse rests on it.", "mock": "unticked  RSI [> v] [a number v] [70]  [ ] until <                       x\nticked    RSI [> v] [a number v] [70]  [x] until < [63]                  x"}], "recommended": "stays true until", "why": "It says what the box does without the guide, and keeps the word \"until\" that the Watch board and the messages print (\"until > 35.00\")."}
- {"question": "How should the Screener's header get shorter?", "options": [{"label": "Move the saved screen's controls to the row below", "detail": "The header keeps Watch this screen and Run screen, in one line from 960 px. Rename and Delete show only while a saved screen is open, as Portfolio does with its account picker and Delete account. The cost: that row takes two lines under about 1290 px while a saved screen is open, so at 1280 px the filters start 38 px lower than today.", "mock": "new screen\nScreener                              [Watch this screen] [Run screen] ?\n-----------------------------------------------------------------------\nSaved [New screen v] Name [      ] [Save screen]  Screen [The trading universe v]\n\nsaved screen open\nScreener                              [Watch this screen] [Run screen] ?\n-----------------------------------------------------------------------\nSaved [Movers v] Name [Movers] [Save screen] [Rename] [Delete]  Screen [The trading universe v]"}, {"label": "Put Rename and Delete in a menu beside Saved", "detail": "The header is one line from about 1000 px, the filters stay where they are, and nothing moves when a screen is opened. Rename and Delete cost one more click, Rename opens a small dialog as for watchlists, six controls stay in the header, and the Rename and Delete unit tests change.", "mock": "Screener  Saved [Movers v] [...]  Name [Movers] [Save screen] [Watch this screen] [Run screen] ?\n                           | Rename... |\n                           | Delete    |"}, {"label": "Keep all seven, only fix the colour", "detail": "One line of CSS: a disabled Delete turns grey like Rename. The header keeps its seven controls and still takes two lines below about 1120 px and three below about 1008.", "mock": "Screener  Saved [New screen v] Name [      ] [Save screen] (Rename) (Delete) [Watch this screen] [Run screen] ?\n                                                            grey     grey"}], "recommended": "Move the saved screen's controls to the row below", "why": "It leaves the header with the page's two actions, as on the other pages, and needs no new code beyond moving the fields. At 1440 px the filters stay within 4 px of where they are. The menu is the better choice if you often work in a window narrower than about 1290 px. The colour is fixed in all three."}
