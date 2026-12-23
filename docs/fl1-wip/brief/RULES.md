# Rules for every agent of round FL1

Repo: /home/user/trade-nig-view (or the worktree your brief names). The round's plan: `docs/FL_PLAN.md`. Read it first,
then `.ux-profile.md` when you touch UI. CLAUDE.md is already in your context; its section 5 (numbers, conventions) is binding.

**Ownership.** You edit only the files your brief lists (and tests beside them that must follow your change). When another
file must change for your work to be right, do NOT edit it: say so in your report under `needs`, with the exact change.

**Never**: `git commit/stash/checkout/reset/push/add`, a branch change, `scripts/gen-api` (unless your brief says so), a full
test suite, Playwright/E2E, a dev server, `npm install`, deleting a file you did not create, network requests.
Other agents work in the same tree at the same time: errors in files that are not yours are theirs, ignore them.

**The detailed maps** are in /tmp/claude-0/s/485016263033/scratchpad/fl/: `map-names.md`, `map-menu.md`, `map-keys.md`,
`map-window.md`, `map-rules.md`, `map-settings.md`, `map-find.md`, `map-notes.md` (each: current, design, defaults, risks,
change_sites, tests_touched). Your brief says which parts of them are yours. Where the brief and a map differ, THE BRIEF WINS.
Line numbers in the maps are of an older commit: find the place by its content.

**How to write.**
- The smallest code that fully does the job (ponytail): reuse the helper, component, CSS class or token that exists; no new
  abstraction, option, prop or comment that nobody needs. No refactoring around your change.
- English only, in code, comments, tests and UI text. Sentence case in the UI. Comments say why, in one line, in the style of
  the code around them, with the round's mark where the file already uses such marks: `(FL1, ADR 0245)`.
- Every number on screen goes through `format(value, kind)` / `formatPrice`; colours, spaces and sizes only from tokens.css.
- TypeScript strict, no `any`. Function components and hooks. CSS Modules.
- No numeric result, indicator id, param name or default changes. Never edit a golden model or loosen a test to make it pass:
  a test changes only when the behaviour it states was changed on purpose by this round.
- New logic has a test that fails without it. Test names say the behaviour.

**Before you finish** run, on your files only, and paste the real result in the report:
- frontend: `cd frontend && npx vitest run <your test files or folders>`; `npx eslint <files>`; `npx prettier --check <files>`
  (fix with `--write`); `npm run typecheck` (errors in files you do not own may be ignored, say which).
- backend: `cd backend && uv run python -m pytest <your test files> -q`; `uv run python -m ruff check <files>`;
  `uv run python -m ruff format --check <files>`; `uv run python -m pyright <files>`.

**Report** (your final message is data for the lead, not for the user): what you did, file by file; what you left out and why;
every place you departed from the brief; `needs` (changes in files you do not own); the test and lint output lines.
