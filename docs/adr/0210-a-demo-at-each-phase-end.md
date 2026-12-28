# ADR 0210 — A demo at each phase's end

- Status: Accepted (2026-12-20)
- Round: OP3 (`docs/OP_PLAN.md`); the user's answers are under "Answers (2026-12-20, before OP3)". Amends the end of a
  round in `CLAUDE.md` §9 (step 6, the demo). No API, no number, no screen and no `app.db` change.

## Context
Every round wrote its demo as numbered steps under "דמו שממתין לסוף" in `HANDOFF.md`, for the user to walk through in
the app. Rounds came faster than demos: the list held 953 steps of some twenty phases, the oldest from the first UX round.
Many had long since been asserted by a test written in the same round, a few described controls a later round
removed or replaced, Phase UT's combined track (1475 to 1487) repeated ten steps of its rounds, and 38 steps only
said "run the tests on Windows", which the CI does on every push. What was left for the user's eye could not be
found in the rest.

## Decision
- **The triage.** Each of the 953 steps was read against the code and the tests and given one class. Closed:
  - `test`: an automated test (E2E, vitest or pytest) does the step and asserts its result; the test is named.
  - `ci`: the "tests on Windows" block, which the CI runs on ubuntu and Windows on every push.
  - `dup`: another step checks the same thing; it is named.
  - `gone`: a later round removed or replaced what the step describes.
  - `setup`: a setup step of a track with no open step left.

  Open: `video` (UI on the E2E data), `data` (needs the user's real data, checked by the demo day) and `hands` (needs
  the user's machine, Telegram, Claude Desktop, market hours or a judgement). A closure needs evidence; in doubt the
  step stays open. Closed steps move as they are, with what closed them, to `docs/history/demo-archive.md` (Hebrew,
  like the handoff log); `HANDOFF.md` keeps the open ones, numbers unchanged, each marked with how it is checked.
- **The walkthroughs.** A phase's UI steps are a Playwright spec, `frontend/e2e/demo-<phase>.spec.ts`: each step is a
  `demoStep(page, '<number>', '<line>', body)` (`e2e/demo.ts`) that does the step and asserts its result on the E2E
  data. It is an ordinary E2E test, so CI runs it and a step that breaks fails the build. `scripts/demo-videos`
  runs the same specs with `DEMO_VIDEO=1`: Playwright records one video per test at 1280×800 with `slowMo`, each
  step's caption shown in a closed shadow root (out of every locator's reach), and `saveDemo` writes the video, a
  JSON of its steps and an `index.html` that lists them into `data/demo-videos` (not in git). A step's number is
  shown only when the video shows the whole step and asserts it; the `[סרטון]` mark in `HANDOFF.md` follows the
  specs (a step is marked when its phase's spec has its `demoStep`), so it never claims more. TY and UT are the
  pilot; the other phases follow in OP4 and later.
- **The demo day.** `scripts/demo_day.py` (`scripts/demo-day.ps1` / `.sh`) runs, against the running app's API
  (`app.tools.http`), one check per real-data step, each with its step numbers, and writes `PASS`, `FAIL` or
  `SKIP` (the data the step needs is not there, e.g. no keys) with a short reason to `data/demo-day.txt` (not in
  git). It only reads: a step whose check would write to the user's data (save a run, add a symbol) is left for the
  user's hands. A reason never holds an amount, a holding or a key: an
  unexpected exception is reported by its type only, and a test feeds it planted amounts and asserts none reaches
  the report. The user pastes the report into the session.
  **Amended 2026-12-26:** on an app that runs on test data (offline, with the test universe), what every real app has and
  that data lacks (a symbol, a first date, a backup) is a `SKIP` that says so, `need_data`; on the user's app it stays
  a `FAIL`, and a wrong number fails on both. `backend/tests/skills/test_demo_day_run.py` runs the whole demo day in
  CI on the app with the E2E data, before and after a sample ledger is written: no `FAIL`, and the ledger's checks
  pass, so a new check is not first run on the user's portfolio.
- **The rule** (`CLAUDE.md` §9 step 6): a round adds its UI steps to its phase's walkthrough and its real-data
  checks to the demo day, and writes in `HANDOFF.md` only what needs the user's eye or hands, at most five steps.
  At a phase's end there is one demo: the videos, the demo day and those steps, and the session stops for the
  user's approval.

## The triage's numbers (2026-12-20)
Of 953 steps, 227 were closed: 174 by a test, 38 by CI, 12 as duplicates and 3 as removed (no track's setup steps
were left without an open step). 726 stay open: 17 shown in the TY and UT walkthroughs, 535 UI steps without a video
yet, 25 on the demo day, 132 by hand, and 17 setup steps of tracks that still have open steps. A sample of the
closures was read against their tests; eight that the test did not assert whole (an API count for an on-screen
text, a helper for a chart, a mock for a tab) were reopened, and five `data` steps that write to the user's data
moved to `hands`. Steps whose text no longer matches the app carry a Hebrew note under them.

## Consequences
- The steps that still need the user are few enough to be done, and each says how it is checked.
- A UI demo step can no longer go stale silently: it is a test.
- The real-data checks are repeatable: one command, one report, no amounts.
- A round writes a spec step instead of a sentence, which costs some minutes more per step.
- The archive keeps every closed step with its evidence, so a closure can be checked or reopened by its number.

## Alternatives considered
- **A checklist inside the app** (a screen that ticks steps): it needs a new screen and an `app.db` table with its
  migration, for a list that the walkthroughs and the demo day mostly replace.
- **Keeping the list and only marking closed steps:** the open steps stay buried in a file of 953.
- **Recording the videos in CI:** an artifact per push that nobody watches; CI runs the specs without recording.

## The second triage (2026-12-28)
At the user's request the 535 UI steps left open were read again against the tests and walkthroughs added since. 112 were
closed by a test and 2 as gone, and with them the rollback steps 1257 to 1260, written for schema version 8. A sample was
read against its tests; four held below the screen only stay open. 421 stay open, and what each lacks is in
[the list](../history/demo-triage-2026-12-28.md): nearly always a text, a label or a click on the page, over logic that a
test does hold. A script can check 417 of them; 4 need a person.
