# ADR 0151 — Tags on the decision journal and on paper trades (LP3)

- Status: Accepted (2026-12-12)
- Round: LP3 (`docs/LP_PLAN.md`)

## Context
The journal's lessons (LP4) rank setups, mistakes and emotions by the R they made or cost. That needs labels on the
decisions first. The decision journal (DT13, ADR 0133) is append-only by SQLite triggers: a decision's inputs and its
outcome are frozen and never rewritten, so a label cannot be a field of the decision.

## Decision
- **Three fixed groups** (the user's answer, 2026-12-12): `setup`, `mistake` and `emotion`. Each group is a list the
  user edits. On the tables' first creation each group gets four examples (Breakout, Pullback, Opening range,
  Reversal; Entered early, Moved the stop, Too large, No plan; FOMO, Fear, Confident, Revenge); deleting them all
  does not bring them back.
- **Storage beside the journal** (`app.storage.journal_tags`, in `app.db`): `journal_tags(id, grp, name)`, a name
  unique in its group ignoring case, and `decision_tags(decision, tag)` with `ON DELETE CASCADE`. A rename keeps the
  id, so every link. The journal's table is never read or written there. Both ride in the daily backup with the rest
  of `app.db` (SQLite's online backup copies every table; a test reads them back from a backup).
- **A tag is a label, not a field:** `POST /api/journal` takes `tags` (ids) and links them after it appends the
  decision; the frozen record is the same with or without them. `GET /api/journal` gives each entry its `tags`, and
  no score reads them, so DT13's numbers do not change (a test compares the response with and without tags).
- **API:** `GET /api/journal/tags` (each with the decisions holding it), `POST` (with `decisions`: a deleted tag put
  back by Undo), `PATCH /api/journal/tags/{id}` (rename; 409 on a name taken), `DELETE` (answers the tag and its
  decisions, for Undo), `PUT /api/journal/{id}/tags` (a decision's set, a void one too). An unknown tag is a 404.
- **UI:** Record decision gets a tag picker (checkboxes by group); the Journal tab shows each decision's tags, **Edit
  tags** changes them, and a **Tag** list filters the decisions. The lists are edited in **Settings › Day trading ›
  Journal tags** (beside the Journal knobs, where the journal's settings already are): rename in place on leaving
  the field, **×** deletes after Confirm's question with Undo, **Add** per group. Saved at once through the API, not
  with the settings document (whose save is a revision of one JSON document, no place for ids and links).
- **Paper trades:** read only, their strategy is their setup tag: the account's Journal tab has a **Setup** column
  with the row's strategy. Nothing is stored for them; LP4 groups them by strategy.

- **The Trade plan's Size & check tab is renamed Check** (the user's request, 2026-12-12): the two-word name broke
  over two lines and stood taller than the other tabs. Only the label changes (with the guide's heading, its
  anchor `#check`, the learn pages, the skills' words and the E2E); the tab's id stays `size`.

## Consequences
- LP4 can compute R by tag on the decisions and by strategy on the paper trades without touching the journal.
- The journal deletes no decision, so no link is left behind; deleting a tag deletes its links.
- No new dependency. No number of an existing feature changes.
