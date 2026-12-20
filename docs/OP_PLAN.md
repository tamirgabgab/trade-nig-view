# Phase OP — Operation: one process, a CI that skips docs, the demo debt (plan)

- Status: **in progress** (OP1 and OP2 done 2026-12-20).
- Asked for by the user on 2026-12-20: research from another angle, proposals across topics, of which the user picked
  three (proposals 4, 7 and 10 of that list): the app as one process with a smaller first download, a CI that does
  not run in full on a commit that changes only documents, and the debt of demos waiting for the user's check.
- **No number moves and no screen changes** in this phase: it changes how the app starts, how CI runs and how the
  demos are checked.

## Rounds
| Round | What | Status |
|---|---|---|
| OP1 | One process and a smaller bundle: the backend serves the built page on http://localhost:5173 beside the API on 8000; the desktop shortcut and the background task start it; the page is rebuilt when its code changed; the first download about half | done 2026-12-20, ADR 0207 |
| OP2 | A CI that skips docs-only commits: a push of documents only runs a short check of their links, never in place of the last code push's full run | done 2026-12-20, ADR 0209 |
| OP3 | The demo debt: the 895 pending demo steps in `HANDOFF.md` checked in a few sittings on real data, and a rule for the demos after | planned |

## OP1 — one process and a smaller bundle
- **The app:** `uv run python -m app.serve` (from `backend/`) binds 127.0.0.1:8000 and the page's port 5173 on both
  loopbacks (127.0.0.1 and ::1: `localhost` may reach either) in one uvicorn server, so the lifespan, the paper
  accounts' thread and the stores run once. The page is `frontend/dist`, served at `/` after every API route:
  `index.html` revalidated on every load, the hashed assets kept a year; an unknown `/api/...` stays the API's 404.
  A taken 5173 is a warning: the API runs on, and the page is on 8000 meanwhile (without the settings saved under
  5173).
- **The build:** keyed by the frontend's git tree at HEAD (`git rev-parse HEAD:frontend`), written in the build. The
  launcher rebuilds before it binds when the key differs: a pull that changed the frontend, a rollback's pinned
  commit, a first run, a failed build. It builds into `dist-new` and swaps, so a failed build serves the last one.
  Vite is run by node itself (no `npm.cmd` / `npx.cmd`) and without the typecheck, which CI runs.
- **The scripts:** `dev.ps1 -Open` (the desktop shortcut) starts the launcher instead of Vite, waits for the API and
  opens the browser. "Already open" is the foreground PID file, not the addresses, since the hidden backend serves
  them too. `agents-background.ps1` starts the launcher, so the page answers while the hidden backend runs.
  `dev.ps1` without `-Open` and `dev.sh` stay Vite with reload for development.
- **The bundle:** every side panel tab but the Watchlist, Settings, the synthetic symbol's dialog and the learn page
  inside it (KaTeX and the markdown stack) load with their first opening. A tab opened before an update reloads once
  on the first chunk it cannot load (`vite:preloadError`).
- **E2E and the guide's screenshots** run on a build made at their start, served by the E2E backend (one server on
  8010), never on a stale `dist`.

## Answers (2026-12-20, before OP1)
1. **The address:** keep http://localhost:5173 (the browser keeps the app's settings under it); the API stays on
   8000 for the tools (the MCP server, the skills).
2. **The window:** as today: a window with the logs, closing it stops the app; the hidden backend comes back within a
   minute and serves the page too; the takeover on open stays.
3. **E2E and the guide's screenshots:** on the build, not on the Vite dev server.
4. **The phase's name:** Phase OP (operation), with OP1, OP2 and OP3 as above.

## OP2 — a CI that skips docs-only pushes
- **Documents:** the root's Markdown (`README.md`, `HANDOFF.md`, `CLAUDE.md`) and `docs/`, but not `docs/indicators`
  or `docs/guide`: the learn pages and the guide are the app's own pages, with tests, and a change there runs all.
- **CI:** its push trigger has a `paths` filter (`'**'`, then `!*.md` and `!docs/**`, then the two folders back), so
  a push of documents only does not start it, and does not cancel the last code push's run in its concurrency group.
- **Docs (`docs.yml`):** a push that changes Markdown or `docs/` runs `scripts/check_links.py` on ubuntu with the
  runner's Python (standard library only), about a minute: every relative link and picture in the Markdown names a
  file that exists (code, URLs and `#anchors` aside; the learn pages and the guide are checked by their own tests).
  The same script is a static gate of `scripts/test` (8 gates), so a push with code checks the links too. The old
  handoff log's links, broken since it moved to `docs/history`, are fixed.
- **The end of a round (CLAUDE.md §9):** a documents-only pushed commit is checked by its Docs run and by the newest
  full CI run on `main`, which holds the round's code; both must be green.

## Answers (2026-12-20, before OP2)
1. **What counts as a document:** the root's Markdown and `docs/`, without the learn pages and the guide.
2. **What a docs-only push runs:** a short link check (one ubuntu job), which the full CI's static gates run too.
3. **The end of a round:** two checks: the Docs run of the pushed commit and the newest full CI run.

## Questions before OP3
Asked at the start of the round.
