# ADR 0119 — The settings document: one `AppSettings` in `app.db`, a local copy, and my defaults (DEF0)

- Status: Accepted (2026-12-06); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (the settings' index).

## Context
Phase DEF (`docs/DEF_PLAN.md`) gathers the app's preferences in one Settings dialog and adds the user's own
defaults: a form, an indicator or a tool opens the way the user saved it. Until DEF0 the dialog's values lived in
two localStorage keys (`chartlab.settings`, `chartlab.theme`): lost with a cleared browser, not in the backup, and
unreadable by the backend. The user's answers are in `docs/DEF_PLAN.md`, "Answers (2026-12-06, before DEF0)".

## Decision
- **One document.** `AppSettings` (pydantic, `extra="forbid"`, `backend/app/models/settings.py`) with the sections
  `appearance`, `chart` and `my_defaults`, stored by the existing `DocumentStore` in `app.db` (table `settings`,
  one document `app`, `schema_version` 1). Every field has today's value as its default, so a missing section or
  field reads its default and a later round adds fields without a migration. Numbers that are a fixed choice (text
  size, VaR level) are checked by an `AfterValidator` (JSON Schema has no float enum).
- **The API.** `GET /api/settings` (revision 0 and every default when never saved), `PUT /api/settings` with the
  revision read (a stale one is 409, as layouts and watchlists), and `DELETE /api/settings?revision=` (204; used
  by the E2E `freshStart`, since every test's browser shares `app.db`; nothing saved is not an error).
- **The stores stay; they are the local copy.** `settingsStore`, `themeStore` and the new `myDefaultsStore` keep
  their localStorage keys and hydrate synchronously, so the theme never flashes. `settingsSync` (started by `App`):
  - at start the server's document wins (`revision > 0`), except the fields changed here before it arrived (a
    click right after a reload), which are saved on top; never saved, this browser's copy is moved in, only when
    one of the old keys exists (a clean browser sends nothing); an unreachable backend is retried (2, 5, 10, 30 s,
    as `layoutSync`);
  - a change is saved 300 ms later (one queue, one PUT at a time, Import in it too; `pagehide` flushes with
    `keepalive`); a save that failed (not a conflict) is tried again 5 s later;
  - on a 409 the document is re-read and only the fields this window changed are applied on top (paths compared
    leaf by leaf; an entry of `my_defaults` is one leaf), three tries; the same field: the last save wins;
  - with no backend the app runs on the copy.
  The old keys stay as that copy until DEF11 decides their end. The background image stays in its own local store
  (its size).
- **My defaults.** `my_defaults` holds only what was saved, one entry a form (`risk` first: position, side, level),
  `null` for the app's default. The code's and registry's defaults never change; a form opens on
  address/state → my default → the code's default, and follows its entry when it changes (from the server, from
  Settings, a reset), keeping the fields that are not part of it. One shared control, `MyDefaultButtons` ("Save as my default",
  "Reset to app default"), and a Settings section that lists, edits and deletes (with Undo) each entry.
- **The dialog.** Full height on the gear: a search over a fixed index of the settings' names, the sections in a
  vertical tab list (`Tabs` gains `vertical`: ↑/↓, `aria-orientation`), Reset section (Appearance, Chart) and
  Reset all (the settings only, with Undo), Export (`chartlab-settings.json`: the document) and Import (saved
  through the same validation: a 422 names the bad value). The controls stay hand-built; the Data tab is now
  Storage. The guide's chapter `settings.md` replaces "Chart settings" in `chart.md`.
- The dead `uiStore.openSettingsOn` is removed.

## Consequences
- Settings are in the daily `app.db` backup and survive a cleared browser; two windows keep each other's changes.
- Every later DEF and DT round adds its fields to `AppSettings` and its form to `my_defaults`, with
  `MyDefaultButtons`, and a line in the search index.
- The E2E suite resets the document in `freshStart`; a spec that skips it would inherit the last test's settings.

## Alternatives considered
- **One new store replacing the three** (DEF_PLAN's first draft): a rewrite of every reader of the settings for no
  behaviour change; postponed to DEF11, when the old keys go.
- **The server as the only source** (no local copy): a theme flash at every start and no app without the backend.
- **A conflict dialog on 409:** the user's answer was a quiet merge by field.
- **A General section now:** it has nothing to hold until DEF3.
- **A search index built from the rendered controls:** more code for five sections; the fixed list is checked by
  the dialog's test and grows with each round.
