# Lane C — the Settings dialog: headings, the mark, Changed only, a search that knows every setting

Read map-settings.md whole (design, defaults and risks are in force, the "RECOMMENDED" version with the per-setting list) and
`lanes/C-sites.md`. The picture the user approved: `v2/sheet-5-settings.png`, `v2/set-changed.png`.

You own: `components/SettingsDialog.tsx`, `SettingsDialog.module.css`, `SettingsDialog.test.tsx`, new `settingsIndex.ts`, new
`settingsIndex.test.ts`. Settings sections' own files are not yours (read them to learn each label).

What the user chose: a dot beside a section with a changed setting, a "Changed only" check box that lists every changed setting,
each with its own Reset and an Undo, and a search that finds the ~97 settings it cannot find today.

1. `settingsIndex.ts`: SECTIONS, the headings, INDEX `[name, section, ...paths]`, NOT_SETTINGS, `differs()`. Every name is the label
   the user READS on that section's screen for that path: open the section's component and check each one; do not guess from the
   path. A second agent will check every entry against the rendered label, so note any label you had to choose.
   Settings added after the map was written (RM10: `goal_odds_pct` "Odds a goal should have", `goal_real_pct` "Cautious yearly
   growth above prices", and any other leaf of `appDefaults()` the test finds) are entries too.
   Bound settings share one row (design, item 6).
2. Tabs' props are `groups` and `groupClassName` (LANES.md), not `headings`. Your heading class: the dialog's small heading look from the
   design, hidden under 600 px. Groups: General alone | Display: Appearance, Chart, Numbers, Dates & time, Currency | Data & analysis: Day
   trading, Market data, Calculations, Backtests, Quant | Money: Planner, Equity, Portfolio, Tax | Automation: Agents, Claude,
   Notifications | Defaults & app: Indicators & drawings, My defaults, Storage, Keys & privacy, About. No section moves.
3. The mark: 8 px accent dot after the name, `aria-hidden`, class `.changed`; the words "N settings here differ from the app's
   defaults." beside Reset section (singular "1 setting here differs from the app's defaults."). My defaults and About never get one.
4. "Changed only": a check box beside the search field, on the same line. Rows are "name · Section" as search results are today, plus
   `Reset` with `aria-label="Reset <name>"` when the setting differs. Empty: "Every setting is at the app's default." Cleared on
   opening a section, a link into Settings, or closing.
5. One setting's Reset goes through `askFirst`, then a toast with Undo, as the other resets. Focus moves to the next row's Reset, or
   to the check box when none is left.
6. `reset()`'s Tax block reads its paths from the index (one list instead of two), with today's result.
7. Tests: the index test (every leaf of `appDefaults()` but `my_defaults` under exactly one entry or in NOT_SETTINGS; every path exists;
   its message says which line to add); the mark and the count; Changed only; Reset one with Undo and with Ask before: Always; the
   headings do not enter the tabs' names.

Performance: `differs` runs only while the dialog is open. Do not subscribe to stores while it is closed.
