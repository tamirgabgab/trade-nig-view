# ADR 0087 — The user guide: chapters served as learn pages, a `?` per panel, and a coverage test against the UI

- Status: Accepted (2026-12-02)

## Context
Phase PU ([GUIDE_PLAN.md](../GUIDE_PLAN.md)) writes a guide to the whole app. The user's answers (2026-12-02):
English; inside the app; every button, tab and field, with automatic screenshots and the concepts and limits of
each tool; in parallel with Phase 5. The phase is called PU; the `?` goes only on the larger panels (the sidebar
tabs, the dialogs, the views) that have a section. The risk the user named: a guide that goes stale as the app
changes.

## Decision
- **Pages:** `docs/guide/<chapter>.md` (readable on GitHub too), listed in `app.api.learn.GUIDE_PAGES` as
  `guide-<chapter>` and served by `/api/learn/{slug}` like the indicators' pages, so `LearnPage` renders them
  (Markdown, KaTeX, `learn:` links). The learn index gives them `kind = "guide"`; the Learn pages list shows them
  first, in their order, as **Guide**.
  - Pictures sit in `docs/guide/img/` and a page names them `img/<name>.png`. `/api/learn/guide/img/{name}` serves
    only a PNG whose name is lower-case letters, digits and dashes, from that folder; `LearnPage` rewrites the
    path.
- **Context help:** `GuideButton`, a `?` icon button ("Open its guide section"), opens the drawer at
  `page:<slug>#<anchor>`. `ModalShell` (and `SearchDialog`) take a `guide` prop and close the dialog first; the
  dialog's first focus skips the `?`. The sidebar's `TABS` carry a `guide` for the tabs that have a section.
- **Coverage, the guide as a specification checked against the UI:**
  - `e2e/guideWalk.ts` walks the app on the E2E data: the chart view, every toolbar menu and dialog, an
    indicator's legend and settings, replay, the settings tabs, every sidebar tab, and the other three views with
    their tabs. It reads the accessibility tree and keys each control (buttons, tabs, menu items, form fields; not
    a select's options or links) by its named containers and name, `App toolbar › Interval › 1 day`. A surface
    counts as loaded when nothing says "Loading" and four reads in a row agree.
  - `docs/guide/controls.json` maps each key to `<slug>#<anchor>` or `"todo"`; `patterns` cover names that carry
    data or state (a symbol, a price, a count, "Saving…"); `manual` lists controls seen only in some states (a
    selected drawing, a right-click menu), which the walk does not reach.
  - `e2e/guide-coverage.spec.ts` fails on a control with no entry, an entry the app no longer shows, and a pattern
    that matches nothing. `tests/unit/test_guide.py` checks that every section named is a heading of its chapter,
    every picture exists and every `learn:` link resolves.
- **Screenshots:** `e2e/guide-shots.spec.ts`, skipped unless `GUIDE_SHOTS=1`, run by `scripts/guide-shots.ps1`
  and `.sh` on the E2E servers at 1280 × 800 and twice the pixels, dark theme. CI checks that the pictures exist,
  not their pixels (fonts differ between machines).
- **Rule:** `CLAUDE.md` §9 and §11: a round that changes a control updates its guide line, `controls.json` and its
  screenshots.

## Consequences
- UG0 and UG1 write Getting started and The chart; the other views' and tabs' controls are `"todo"` (313 of 630
  keys) until their rounds. Each later UG round turns its share into sections and extends the walk where its
  screens have states the walk does not open.
- The walk took about a minute and a quarter in the E2E job; since UG4 and UG5 it also runs a backtest, its
  evaluations, a small leaderboard and the Planner's runs, with Claude stubbed, and takes about four minutes. It
  saves no strategy and hides the ideas and deletes the practice session its runs keep; the trial counts, the hidden
  ideas (still counted as tried) and the Position leaderboard run stay in the e2e backend's data.
- Markets, Research and the Planner got their `?` with their chapters (UG5); a view's `?` opens the section of the
  tab on screen.
- UG6 and UG7 (2026-12-03) close the phase: The paper agent, Troubleshooting and FAQ, and Reference. The walk also
  runs the Agents view on a long-term model saved on synthetic symbols (`e2e/agentModel.ts`): a board, a paper
  agent's replay and an account's whole life, every agent, the model and the symbols deleted after; the Long-term
  leaderboard run stays. No entry is `"todo"` any more and `test_guide.py` refuses one. The shortcuts table is
  generated from the dialog's registry (`components/shortcuts.ts`) and a vitest keeps the guide's copy equal to it.
