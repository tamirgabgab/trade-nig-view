# ADR 0179 — One read-only tool catalogue over the API, and an MCP server on it

- Status: Accepted (2026-12-17)
- Round: XY7 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-17, before XY7)". Builds on ADR 0136
  (the skills over the app's own API), ADR 0105 (numbers on screen), ADR 0056 (the local-only middleware) and
  ADR 0176 (`app.db`'s schema, untouched here).

## Context
The phase's track C puts Claude inside the interface: a chat (XY8 to XY11) and, first, an MCP server so Claude
Desktop can read ChartLab. Both need the same tools, defined once, and the same promise: they only read, and they
quote the screen's numbers, which come from the app's own computations (CLAUDE.md section 2). The skills (DT15)
already read the API, but they are standard-library scripts copied to `~/.claude/skills`. The user chose to keep
them as they are.

## What was checked first
- **The package.** `mcp` 2.3.0 (2026-10-02) is the current release of the official Python SDK. FastMCP is
  `mcp.server.mcpserver.MCPServer` in version 2 (`mcp.server.fastmcp` raises). The low-level
  `mcp.server.Server(name, on_list_tools=..., on_call_tool=...)` takes each tool's JSON schema as data, which fits
  a catalogue better than a decorator that derives the schema from a function. `mcp.server.stdio.stdio_server()`
  gives the streams, and `mcp.Client(server)` connects in-process for tests. `mcp_types.Tool` has `input_schema`
  and `annotations` (`read_only_hint`, ...), and `CallToolResult` has `content` and `is_error`. It needs Python 3.11
  or newer. On Windows, `import mcp` loads pywin32 (`mcp.os.win32.utilities`) at once.
- **Claude Desktop's config** (modelcontextprotocol.io's "Connect to local MCP servers"): on Windows
  `%APPDATA%\Claude\claude_desktop_config.json`, on macOS `~/Library/Application Support/Claude/`, and on Linux
  `~/.config/Claude/`. Servers go under `mcpServers`, each with `command`, `args` and an optional `env`. The paths
  must be absolute. Claude Desktop must be quit fully and started again. The logs are in `%APPDATA%\Claude\logs`
  (`mcp.log`, `mcp-server-<name>.log`).
- **What writes.** Every candidate endpoint was called with alerts, a journal decision, a saved run and a paper
  account seeded, and `app.db`'s tables were compared before and after each call. `POST /backtest`,
  `/setup-history` and `/evaluate/luck` write a trial. `GET /journal` writes the outcome of a decision that closed
  since the last read (the review found it). `GET /calendar` with `symbols` starts a download of their events.

## Decision
- **The catalogue** (`backend/app/tools/catalog.py`). Each tool is data: a name, the description the model reads, a
  pydantic input model (`extra="forbid"`, so its JSON schema is the tool's), one endpoint, the lists it cuts to
  `limit` and which end it keeps, the keys it drops, the number kinds it writes and where, and fixed query values.
  `call(name, arguments, send)` validates the input, sends one request through `send`, and shapes and writes the
  answer. It computes no number. `send` is the one transport: the app's `TestClient` in the tests, HTTP to
  127.0.0.1:8000 in the MCP server (`app/tools/http.py`: urllib with no proxy), and the app in-process for the chat
  (XY9).
- **Fourteen tools** (answer 1): `watchlists`, `quotes`, `bars`, `indicator`, `backtest_runs`, `backtest_run`,
  `journal`, `alerts`, `screen_fields`, `calendar`, `news`, `paper_accounts`, `learn_pages`, `learn_page`. The guide
  and the learn pages are a tool, not an MCP resource (answer 5). A list and one item are two tools, so each tool
  has one endpoint.
- **Read only** (answer 4). `ALLOWED` is the tools' endpoints plus `GET /settings` and `GET /symbols` (the reads
  behind `display`). The only POST is `/indicators/compute`, which keeps nothing. A backtest is read from the
  saved runs, never run, so no trial is counted. The calendar is asked for the watchlists' symbols, as the
  Calendar screen asks. The journal is read with a new query value, `GET /journal?settle=false`: an outcome joined
  now is shown and not kept. The default, `true`, is the screen's read, unchanged. No catalogue endpoint is among
  the skills' writes or the trial writers.
- **Numbers** (answer 7). The API's values stay as they are, at full precision. Beside each dict's numbers (or a
  list of them) goes `display`: `app.display.fmt` with the saved Settings › Numbers and Currency, and a price by
  its symbol's tick. The symbol is the row's own, a part's (a journal entry's decision, beside its outcome) or the
  request's. The kinds follow the screens: a quote's change % is a signed percent, a backtest's returns are signed
  fractions, an indicator is a price on an overlay and a plain number in a pane (only under `outputs`, not its
  `offsets`), and a paper account is shekels with the day's rate, the capital without a rate and the profit
  signed.
- **Size** (answer 6). A `limit` per tool with a default and a cap (bars and indicator values 100 up to 500, the
  journal 50 up to 200, saved runs 20 up to 50, a run's trades 20 up to 200, calendar events 100 up to 300,
  alerts and the log 50 up to 200, news bars 20 up to 50). The newest rows are kept where the API orders them, and
  `cut` says how many were left out. A saved run comes back without its equity curves, days and rolling series.
  `render` cuts any answer over 100,000 characters with a note.
- **The MCP server** (`backend/app/tools/mcp_server.py`, the only module that imports `mcp`) is the low-level
  `Server` over stdio. It lists exactly the catalogue, every tool annotated read-only. A call's answer is the
  catalogue's JSON text. The app not running, a refusal (RFC 9457: title, detail, fields), a wrong input, a
  timeout (120 s) or an answer it cannot read is one line with `is_error` (answer 8). Nothing is started.
- **The dependency** (answer 3): `mcp==2.3.0` in its own dependency group, listed in `[tool.uv] default-groups`
  so that a plain `uv sync` (setup, update, CI) installs it and the tests run. The app never imports it.
- **Install** (`scripts/install-mcp.ps1` and `.sh`, over `install_mcp.py`, standard library). They set the
  `chartlab` entry to `<uv> run --directory <backend> python -m app.tools.mcp_server`, with absolute paths and no
  uv-made `.exe` (Smart App Control). Every other key and server is kept, and the file is backed up
  (`.<stamp>.bak`) before any change. A second run says the entry is there, `-Remove` deletes the entry, and
  `-Config` names another file (a Store install may keep the config elsewhere: compare it with Settings ›
  Developer › Edit Config). A file that is not JSON is left as it is. The file is read with or without a BOM and
  written without one.

## Tests
`backend/tests/tools`, offline:
- Every tool is called on the app's `TestClient`. The example calls are checked against the catalogue, so a new
  tool needs one.
- `app.db`'s tables are unchanged after each tool and each helper read, with two alerts, two journal decisions
  (one closing during the read), a saved run and a paper account seeded. The seeds are read back.
- Every allowed endpoint is in `openapi.json` and is a GET or the one read POST. None is a skill's write or a
  trial writer.
- The values without `display` equal the API's answer, and `display` equals `fmt`'s under Numbers far from the
  defaults (floor, parens, no plus, space grouping, 1 and 0 digits).
- The limits: kept, capped, the newest rows, the `cut` lines. An indicator's every output is cut with its time,
  and a run keeps its first trades with no curves. The 100,000-character cut is tested.
- Through the protocol (`mcp.Client` in-process): the server lists exactly the catalogue with the same schemas and
  read-only annotations, and answers with the catalogue's text. A wrong input, a refusal, an unknown tool, a
  closed loopback port, a slow loopback server and an unreadable answer each come back as one line with
  `is_error`. The module is started as a real process on stdio (`python -m app.tools.mcp_server`). On Windows, CI
  loads pywin32 there.
- Safety, in the style of `test_alpaca_safety`: the package, the server and the install scripts name no host but
  127.0.0.1:8000 and import no network library of their own. Only the server imports `mcp`, and the app's `main`
  and API never import `app.tools`. No key or `.env` is read.
- `install_mcp.py` on a temporary config: keeps the other servers and keys, backs up, idempotent, creates a missing
  file, reads a BOM, removes only its own entry, refuses a file that is not a config, writes nothing without `uv`.
  The `.ps1` is ASCII with CRLF.

## Consequences
- Claude Desktop reads ChartLab while it runs, and it gets the screen's numbers.
- The chat (XY9) gets the same tools from the same list. A tool added later is added once, with an example call.
- Journal notes and paper accounts reach Claude Desktop when it calls those tools (the guide says so). The
  privacy row in Settings › Keys & privacy comes with the chat (XY8).
- On the user's Windows, `import mcp` loads pywin32's DLLs. If Smart App Control blocks them, the server does not
  start. That is a demo step. The catalogue does not depend on `mcp`, so the chat would not be affected.
