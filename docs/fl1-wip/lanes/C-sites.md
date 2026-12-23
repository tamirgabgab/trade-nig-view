# Lane C: what the maps ask of each file (full text)


## frontend/src/components/SettingsDialog.tsx
- [settings :66-102] SECTIONS and INDEX leave (GUIDE_ANCHORS stays)
- [settings :483-495] state of "Changed only"; subscriptions while open; a link to a section also unticks it and clears the query
- [settings :519-523] rows = query AND changed, in the sections' order; the changed entries of each section
- [settings :524-573] put(paths, from) for one setting; Tax's list (537-560) read from the index
- [settings :582-584] closing clears the filter and the query
- [settings :586-597] the "Changed only" checkbox beside the search field
- [settings :605-617] labels with the mark, the headings; a click on a tab unticks the filter
- [settings :621-640] a row with its Reset; the text when nothing differs
- [settings :691-700] the count line beside Reset section
- [notes :125] ONLY IF OPTION B: the settings search index.

## frontend/src/components/SettingsDialog.module.css
- [settings :8-15] .search becomes a row; its 100 % width only for the search input
- [settings :43-104] the heading (hidden under 600px), the mark, a result row with its button

## frontend/src/components/SettingsDialog.test.tsx
- [settings test :51-61] does not break while Chart stays the third section (Down twice from General must reach it) and tab names keep no extra text. New tests here: the mark, the count line, "Changed only", Reset one with Undo, Ask before: Always
- [settings test :63-96] result names "Time zone · Dates & time" and four Day trading names must stay as they are
- [settings test :113-159] Reset section, Reset all and Tax's own reset: the guard for reading Tax's list from the index

## frontend/src/components/settingsIndex.ts  (NEW)
- [settings] SECTIONS, the headings, INDEX with paths, NOT_SETTINGS, differs(); about 420 lines, most of them moved

## frontend/src/components/settingsIndex.test.ts  (NEW)
- [settings test] every setting under exactly one entry or in NOT_SETTINGS; every path exists; the bound groups are one entry each

## frontend/src/components/DatesSettings.test.tsx
