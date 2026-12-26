# ADR 0276 — The demo centre: the pending steps, their marks and the demo day inside the app

- Status: Accepted (2026-12-26)
- Round: DC1, by the user's answers of that day (below). Builds on ADR 0210 (the demo debt), 0174 (CI) and 0222 (the
  year-end list). `app.db` goes to version 20 (table `marks`). The settings document stays at 7. No new dependency, no Claude tool.

## Context
`HANDOFF.md` lists 783 open demo steps, 186 of which only the user can check. They were read in one place, done in another,
and reported from memory. The user asked for a demo centre, with step 1979's bank questions and a shorter CI beside it.

The answers: the manual steps first, the rest behind a filter; the steps in Hebrew as written, the buttons in English; a
floating window that stays open; a report with number, result and notes, shown before it is copied; a **Run the demo day**
button; the bank checks beside the year-end list, ticked for each year.

## Decisions
- **`HANDOFF.md` stays the only list.** `app.demo.steps` reads its section "דמו שממתין לסוף" on each request: number, tag,
  kind (from the bold prefix), last day, phase, text. It never raises: a line it cannot read is not a step. The app
  writes nothing to the file, so a mark closes no step; Claude moves it to the archive from the report.
- **A mark is `{id, result, note, at}`** in `app.db`, `id` being the step's number and tag (`1979 [RM]`), so a number that is used
  again for another round does not inherit a mark. `PATCH /api/marks` changes only the fields it is sent, so a
  result picked before the page has read the marks keeps the note; a mark with neither a result nor a note is no row. The bank's ticks are
  the same rows (`bank 2026 fee`), so each year starts empty.
- **The demo day is the same script.** `app.demo.day` runs `scripts/demo_day.py` as a child process against the app's own address. The
  script saves `data/demo-day.txt` after each check, and the page reads that file back once a second while it runs, so a run made by hand in a
  terminal shows too. One run at a time; the app's exit ends it. The script's rules hold: read only, and no amount, holding or key in a reason.
- **The window is not a dialog.** It has no backdrop, no focus trap and no history entry, and Esc and a click outside leave it, because it is read
  beside the screen it is about. It lies over the pages and the drawers and under dialogs and tooltips, moves by pointer or by the arrow keys on its
  handle, and its place is kept in the browser (`chartlab.demo`), clamped by CSS to the window.
- **The steps are Hebrew: the one exception to "the app UI is English only".** They are a document's text, shown right to left as it is; the window's own
  words are English.
- **It opens from a button of the top bar** too, not from the `⋯` menu and Ctrl+K alone: that menu exists only on the chart, under 1,440 px.
  Its room on the chart, beside a long run's chip: the bar's separators narrow from 1,440 to 1,560 px, and the layout's quiet state (Saved) is left out from 1,680 to 1,760 too.
- **The report is what is seen:** the preview's text is the copied text, amounts hidden when Hide amounts is on. A note goes out as written, and
  the window says so. No step's text is in it.
- **Not for Claude's tools.** Marks and notes may hold what the user saw in their portfolio: no chat, MCP or skill tool names `/marks` or `/demo`, and
  `test_broker_safety.py` fails if one does.
- **The bank checks show in December only,** with the number left on Today's year-end line. They change no number.
- **CI: the ubuntu E2E runs in two jobs,** `walkthroughs` (demos, guide, accessibility) and `screens` (the rest). By name and not by
  `--shard`, which would have split 39 minutes into 25 and 14; by name they were measured at 17.6 and 21.4.

## Consequences
- A demo step written in another form than the section's does not appear: `test_demo_steps.py` reads the real file and fails on a numbered line that is lost
  and on a step with no phase.
- The guide's coverage test accepts a control listed under `manual` when its walk meets it, so December's controls need no clock.
