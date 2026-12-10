# ADR 0141 — Keys & privacy, the log level as a setting, About's diagnostics, and the close of Phase DEF (DEF11)

- Status: Accepted (2026-12-10). Round DEF11 of `docs/DEF_PLAN.md` (sections 15 and 16); the user's answers are in
  "Answers (2026-12-10, before DEF11)". Builds on ADR 0119 (the settings document), 0129 (Market data's key status),
  0134 (Claude's tasks), 0040 (Alpaca market data only) and 0101 (the attribution in About).

## Context
The keys (`ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY`, `ANTHROPIC_API_KEY`, `TIINGO_API_KEY`) live in `.env` only.
Settings › Market data showed the providers' keys as set or not; nothing showed Anthropic's, nor where the backend
sends what. `LOG_LEVEL` was read once at start. About held the attribution only, so a bug report had no versions.
ADR 0119 left the old localStorage keys' end to this round.

## Decision
- **One list in the backend (`app.privacy`).** `KEYS` (each key's `.env` names, the command that sets it, what it is
  for; a pair needs both halves) is read by Settings › Keys & privacy and by Market data's status, so the two never
  disagree. `DESTINATIONS` names each host the backend calls, what is sent, when and with which key, built from the
  modules' own URLs (`alpaca.BASE_URL`, `alpaca_stream.STREAM_URL`, `tiingo.BASE_URL`, `boi.BASE_URL`; Yahoo through
  yfinance; Anthropic's SDK default, checked by a test). A test fails on a URL constant, in a module that imports a
  network client, whose host the table does not name.
- **Never a key.** `GET /api/settings/privacy` and `GET /api/diagnostics` return booleans only. A test calls every
  `GET` of the OpenAPI document without a path parameter, with every key set to a fake value and the log at DEBUG,
  and fails on a key in any response, in `app.db` or in the log.
- **The log level** is `privacy.log_level` in the document (DEBUG, INFO, WARNING, ERROR; null: `LOG_LEVEL`), set on
  the root logger and uvicorn's (`uvicorn`, `uvicorn.error`, `uvicorn.access`, which keep their own level) at start,
  on every `PUT` and on a reset, so it applies with no restart. The stream's websocket
  logger stays at WARNING whatever the level (it would log the auth frame).
- **About** shows ChartLab's, Python's and Lightweight Charts' versions (`version()` from the library, through
  `chart/libraryVersion.ts`) and the data folder; **Copy diagnostics** copies them with the operating system, the
  keys as yes or no, Offline, the providers, the log level, the revision and schema version, and every setting that
  differs from the defaults (by path). It saves the change waiting to be saved first, and a saved document that
  cannot be read gives `settings_readable: false` with the defaults, never a 500. The Claude client is built with
  `base_url` = the table's `api.anthropic.com`, so `ANTHROPIC_BASE_URL` cannot send a prompt elsewhere. The guide's About picture masks the data folder (a user name on Windows).
- **The old localStorage keys stay for good** (`chartlab.settings`, `chartlab.theme`, `chartlab.myDefaults`): they are
  the document's local copy (no theme flash, the app runs with no backend); `app.db` is the source of truth. No code
  changed for this.
- The sections' list scrolls when a window is shorter than it (the 19th section sat under the footer at 800 px), and
  a settings fieldset is never wider than the panel.
- `SCHEMA_VERSION` stays 3: a v3 document from before reads with `log_level` null.

## Consequences
- A new outbound host needs a row in `DESTINATIONS`, or the test fails.
- Phase DEF is done: every section of `DEF_PLAN.md` is in the dialog, the guide's `settings.md` was read whole
  against the screen, and every screenshot was retaken (the ones that changed only with the clock were put back).
