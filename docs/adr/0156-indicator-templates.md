# ADR 0156 — Indicator templates: named sets of indicators, applied exactly as saved or not at all (LP6)

- Status: Accepted (2026-12-12)
- Round: LP6 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-12, before LP6)". Builds on ADR 0076
  (the Indicators dialog), ADR 0085 (layouts of several charts), ADR 0139 (my defaults) and ADR 0091 (backups).

## Context
A layout saves a whole workspace and the default chart one chart's look; neither is a reusable set of indicators to
put on whatever chart is open. The user wants such sets by name, from the Indicators dialog and the command palette,
without the chart's type, scale or background (question 7). The one thing that can go wrong is silent: a template
saved under one registry and applied under another would draw other numbers than the ones it was saved with.

## Decision
- **What a template is.** A name and up to 20 items; each item holds the indicator's id, **the registry version it
  was saved with**, **every** param (not only the ones off their default: a param added later, or a changed default,
  is then a visible difference), the style of each output (`LayoutStyle`), visibility and the pane's height
  (`pane_stretch`). Nothing about the chart's look (answer 1).
- **Stored apart.** `DocumentStore(app.db, "templates")`, so the daily backup copies them with `app.db` and the
  settings document (my defaults, DEF10's snapshot) is unchanged. Settings' export writes a `templates` key beside
  `settings` (each template's name and items); an import merges them by name; a file without the key (any file from
  before LP6) leaves the templates alone (answer 6).
- **`/api/templates`:** `GET` lists every template by name with its `problems`; `PUT /{name}` saves on top of a
  `revision` (0 creates; a stale one is a 409) and is strict: an unknown id, another version, a param missing, unknown
  or out of its limits, an unknown output or a dash on a non-line is a 422; `POST /{name}/rename` renames in one
  transaction (`DocumentStore.rename`; a taken name or a stale revision is a 409); `DELETE /{name}?revision=`;
  `POST /import` merges by name and checks only the shape, so an Undo or an old file puts a template back as it was.
- **Exactly as saved, or not at all** (answers 4 and 9, the user's choice against the proposal to apply the rest).
  `problems` lists every difference between a stored item and today's registry, read on every list: a missing
  indicator, another version (a bump says the computation changed, even when the params still fit), a param added
  or removed, a value out of range (`resolve_values`, per param), an output gone. A template with any problem is not
  applied: the message names them all, its row says "Can't apply", Replace and Add are off. Nothing is repaired on
  a read, and there is no "apply the rest" (answer 10).
- **Applying** (answers 2, 3, 5 and 11): on the active chart only; **Replace** puts the items in place of its
  indicators, **Add** beside them, skipping an item whose id and effective params are already on the chart and
  stopping at the 20 indicators with the ones left out named. New uids from the indicator store's counter (unique
  across the charts), one `setState`, so Undo in the message and `Ctrl+Z` are one step. The pane heights go to the
  chart through `layoutSync.setActiveStretches` (merged with the panes it has). My defaults are not read: an output
  without a style looks as it did when saved (ADR 0139's "copied in, never read as a fallback").
- **Saving over a name** asks "Replace template …?" whatever Settings › General › Confirm says (it is a choice), with
  an Undo that imports the old one back (answer 8); Delete asks as any removal and has the same Undo; Rename's Undo
  renames back.
- **UI:** a Templates group in the Indicators dialog (beside All, Favourites, Recently used): the templates with
  their indicators, the preview listing them or the problems, and under the list Save as template…, Replace, Add,
  Rename… and Delete for the highlighted one; Enter or a click is Add (answer 7). The palette has "Apply template:
  name (Replace)" and "(Add)" for each, and "Save indicators as template…".

## Consequences
- No indicator number moves: a template stores params and applies them through the same instances and compute as a
  hand-added indicator. The fixtures recorded before LP6 (`tests/fixtures/lp6_*_before.json`: a saved layout, the
  settings document with my defaults, and a settings file) read the same, and the frontend imports that file as is.
- A version bump of an indicator blocks every template that holds it until it is saved again; the guide says so.
- A template changed in another window is seen after a reload (the list is read once, as the watchlists).
