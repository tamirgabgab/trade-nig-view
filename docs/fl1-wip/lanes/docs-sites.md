# Lane docs: what the maps ask of each file (full text)


## .ux-profile.md
- [settings :38-50] one line: a changed section's mark, 8px accent, never alone
- [notes :45] ONLY IF OPTION B: lines 45-47, the list of root attributes; plus a new ADR (the newest on disk is 0243).

## README.md
- [keys :187] The keyboard flip in the features list; also docs/ROADMAP.md and HANDOFF.md (Hebrew)

## docs/ARCHITECTURE.md
- [window :639] The sentence on the layout's autosave: a window that has shown only pages saves none

## docs/adr/0103-shared-primitives.md
- [rules :27] One line: a disabled danger button is neutral

## docs/adr/0244-*.md  (NEW)
- [settings] the decision: the index with paths, what counts as changed, the groups

## docs/adr/README.md
- [keys :1] A row for the new ADR (0245 or later: 0244 is taken on origin/main); it amends 0186's Recent rule if D2 says so
- [window :215] A new ADR (0245 or later: RM10 took 0244 on origin/main): amends 0207 (how the page opens), refers to 0189 and 0123

## docs/guide/chart.md
- [rules :1022-1025] The until paragraph with the check box's new words
- [rules :1043-1046] Saved screens: the row under the header; Rename and Delete while a saved screen is open

## docs/guide/controls.json
- [rules :1735] Rename and Delete (1735-1736) move from controls to manual; the until entries (1802, 2361) take the new name

## backend/tests/unit/test_guide.py
- [settings test :54-80] the guide's pictures and the headings controls.json names: passes, the anchor exists
