# ADR 0207 — One process and a smaller bundle

- Status: Accepted (2026-12-20); amended by ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (the icon opens a window of its own)
  and ADR [0249](0249-a-silent-server-and-a-frame-that-holds.md) (a page whose server does not answer)
- Round: OP1 (`docs/OP_PLAN.md`); the user's answers are under "Answers (2026-12-20, before OP1)". Amends ADR
  [0056](0056-review3-v4-fixes.md) (which servers listen where). No API, no number and no screen changes.

## Context
The desktop shortcut ran two processes: uvicorn on 8000 and Vite's dev server on 5173, which compiled the 170,000
lines of the frontend in the user's browser on every start and sent a first chunk of 1.86 MB (KaTeX and the markdown
stack in it). The hidden backend of the paper accounts served the API only, so the page needed the shortcut's
window. The browser keeps the app's settings (22 local stores) under the origin http://localhost:5173, so the
address had to stay.

## Decisions
- **One process, two addresses** (`app.serve`, `uv run python -m app.serve`): one uvicorn `Server` runs on sockets
  bound before it starts: 127.0.0.1:8000 (the API, for the MCP server and the skills) and 5173 on 127.0.0.1 and,
  when the machine has IPv6, ::1 (`localhost` may reach either). One lifespan: the paper accounts' thread and the
  stores run once. A taken 5173 (Vite left running) is a warning, not a stop: the API and the accounts run on, and
  the page is on 8000 meanwhile, without the settings kept under 5173. A taken 8000 stops it. Both stay on this
  machine only.
- **The page at `/`** (`app.ui`): `CHARTLAB_UI_DIR` names a build, mounted after every API route. `index.html` is
  `no-cache` (it names the current assets), `/assets/*` (named by their hash) a year and `immutable`. The types of
  `.js`, `.css`, `.svg` and the fonts are set by the server, not by `mimetypes`, which on Windows reads the
  registry, where `.js` can be `text/plain` (a blank page). A path under `/api` is never the page's: an unknown one
  stays the API's 404 in problem+json. Without the setting (development, the tests), the backend is the API only.
- **The build is keyed by the code:** `git rev-parse HEAD:frontend`, the frontend's tree at HEAD, is written in the
  build (`.chartlab-build`). The launcher rebuilds before it binds when the key differs: a pull that changed the
  frontend, a rollback's pinned commit (whose old backend then has its own page, not a newer one), the first run, a
  build that failed. Vite is run by node itself (`node node_modules/vite/bin/vite.js build`), with no `npm.cmd`, and
  without the typecheck (CI's frontend job has it); about 2 to 10 seconds. It builds into `dist-new` and swaps it
  in: a failed build serves the last one, and is tried again on the next start.
- **The scripts:** `dev.ps1 -Open` (the shortcut) starts the launcher, waits for the API, opens the browser and stays
  until the window is closed, as before. "Already open" is the foreground PID file, not the two addresses: the
  hidden backend now answers them too, and it gives way to the shortcut's window as before. `agents-background.ps1`
  starts the launcher, so the page answers whenever the hidden backend runs. `dev.ps1` without `-Open` and `dev.sh`
  keep Vite with reload for development. `update.ps1` is unchanged: the launcher decides the build.
- **A smaller first chunk:** every side panel tab but the Watchlist, Settings, the synthetic symbol's dialog and the
  learn page inside it load with their first opening (`lazy`). The first chunk: 1,857 kB (566 kB gzip) → 971 kB
  (310 kB gzip). A dialog stays mounted once opened, for its closing animation. A tab opened before an update asks
  for chunks the swap removed: on the first `vite:preloadError` it reloads once; a second failure within a minute
  (no server yet) is left to the panel's "Could not load" note, not a loop.
- **E2E and the guide's screenshots on the build:** `e2e/serve-backend.mjs` builds the page into the run's temporary
  folder and the E2E backend serves it on 8010, one server instead of two. A spec never meets a stale `dist`.
  A lazy tab's fallback carries `data-chunk`: `openTab` waits for it to go, so a spec that counts a tab's controls
  counts them once its code is in.
- **Checked on Windows in CI:** the static job starts the launcher under PowerShell 5.1 with no build yet, then reads
  the page through `localhost:5173` and checks its script's type and the build's key.

## Consequences
- The shortcut starts one process, with no compile in the browser; the page also answers while only the hidden
  backend runs, for a bookmark or a link from a Telegram alert.
- Production React (no `StrictMode` double effects, no dev warnings) is what E2E tests and what the user runs.
- A pull of frontend code makes the next start build first (seconds). Development is unchanged.
- A frontend edit not committed does not change the key: the launcher is for the app; development uses Vite.

## Alternatives considered
- **A build step in `update.ps1`:** a run without the update (`-NoUpdate`), a failed pull, a rollback and the
  hidden backend would each need it again; the launcher sees every one of them.
- **A static server beside uvicorn** (`vite preview`, a second Python server): two processes again, and the hidden
  backend would need both.
- **A new address (the page on 8000 only):** one port, but the browser's saved settings stay under 5173; the user
  kept the address.
- **Splitting by hand into vendor chunks:** the first load still fetches them; loading on first use removes them
  from the start.
