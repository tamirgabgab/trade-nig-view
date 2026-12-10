# ADR 0136 — Claude skills over ChartLab's own API (DT15)

- Status: Accepted (2026-12-10). Round DT15 of `docs/DT_PLAN.md` (DT15a and DT15b together, questions 17 and 18);
  the user's answers are in "Answers (before DT15)". Reads the endpoints of ADR 0012 (the Trade plan), B3 to B5
  (backtest, luck, screener), G8 (alerts), AG1b and AG2 (boards, paper accounts), the Planner, and DT1 to DT13
  (ADR 0122, 0124, 0126, 0127, 0128, 0130, 0132, 0133). Display rules: ADR 0105 and 0120. Safety: ADR 0040.

## Context
The Day Trader pack is a set of Claude skills over plain scripts. ChartLab already has the computations behind the
screens, so its skills should not have their own: a skill that recomputed a number could disagree with the screen.
Read only from everything else: no number of F1, G1, AG6, AG7 or DT1 to DT14 changes, no endpoint changes, no new
dependency. Paper only: no trading, account or order endpoint.

## Decision
- **Eighteen skills** (answers 1 and 2): `.claude/skills/chartlab-<name>/SKILL.md` and a standard-library
  `run.py`. DT15a: plan, scan, brief, backtest, risk, alerts, agents, planner. DT15b: history, session, size,
  check, orb, alert-plan, news, odds, why, journal. No `/chartlab-desk`, because the desk's step states are a
  TypeScript function and every step has its own skill. No `/chartlab-earnings` or `/chartlab-congress`, because
  DT9 and DT10 were not built.
- **One shared helper** (answer 3), `chartlab-common/chartlab_api.py`. Each script declares its `ENDPOINTS` and
  `WRITES` as data, and a call outside them raises before anything is sent. The helper also turns a refused
  connection into one line ("ChartLab is not running …", exit 3) and an RFC 9457 problem into its title and
  detail (exit 1). Its one HTTP function (`SEND`) and clock (`NOW`) are what the tests replace.
- **The address** (answer 4): fixed, `http://127.0.0.1:8000/api`, opened with no proxy.
- **Install and run** (answers 5 and 6): the skills work from the repo. `scripts/install-skills.ps1` and `.sh`
  copy the `chartlab-*` folders (the helper too) to `~/.claude/skills`, replacing only those, with `-Remove`.
  A skill runs `uv run --no-project python "${CLAUDE_SKILL_DIR}/run.py" $ARGUMENTS`: any folder, no virtual
  environment, no uv-made `.exe` (Smart App Control).
- **Output** (answer 7): a short text and Markdown tables of the screen's main numbers, with the API's own
  warnings and notes as they are. `--json` prints every answer as it came.
- **Numbers** (answer 8): `Formatter` is a standard-library twin of `app.display.fmt`, read from the saved
  Settings › Numbers and Currency (`GET /settings`) and the symbol's tick (`GET /symbols`). A number is only
  written, never computed. The age of a price is the clock minus the API's time ("as of …, n min old"; a daily
  close is "the close of <day>"), as answer 15 decided.
- **Writes** (answers 9 and 10): the alerts (add, pause and resume with `PUT active`, delete; Alert my plan) and
  the decision journal (record, note, void: append-only, through `POST /journal` only). Without `--yes` a write
  sends nothing and prints its request; the write skills carry `disable-model-invocation: true`. Nothing else is
  written: no drawings (a `PUT` replaces the whole document), today's entries, earnings date, news seen mark,
  settings, or agents' journals and accounts.
- **Hidden counts** (answers 11 and 12): `POST /setup-history` and `POST /backtest` / `POST /evaluate/luck` count
  a trial as on the screen; the skill says so and shows m. `/chartlab-backtest` calls neither `sweep` nor
  `walk-forward`, which also save an idea. `/chartlab-news` reads only.
- **Inputs** (answer 13): a plan's prices and entry time come from the symbol's last visible Trade plan drawing
  (`GET /drawings/{symbol}`, read only), each overridden by a typed value. `h` and the interval are always typed,
  never taken from the box's width. Size requests are sent as the Size & check tab sends them before a History
  Run (no edge).
- **The planner** (answer 14): Claude builds the request from the user's words by the OpenAPI schema and shows
  it; the script sends it and prints the totals and warnings. Nothing is saved.
- **Never called** (answer 16): in-app Claude (`research/explain`, `reviews`, `assistant`, `propose`, the agents'
  `why`), running agents (`run`, `reconcile`, `accounts/update`, `pause`, `resume`, `retire`), `backfill`,
  `bars-cache`, settings, drawings, backups.
- **Endpoint names in the plan, against the schema:** `/api/evaluate` is `/evaluate/luck`. DT2 has no endpoint:
  `GET /trade-plan` with `same_time`, `k` and `flat_by`. DT12 has none: the `explain` of `POST /odds` and
  `POST /trade-plan/size`. DT5 is the `check` of `POST /trade-plan/size`. The brief's move is `GET /quotes`.

## Tests
`backend/tests/skills`, offline:
- Every `SKILL.md`'s frontmatter (name, description, argument hint, `disable-model-invocation` exactly on the
  writers).
- Every declared endpoint is in `openapi.json` with its method and in the read or write allowlist, and none is
  on the never-called list.
- The formatter against `formatVectors.json` and against `fmt` (hypothesis over kinds, values and settings).
- Every skill runs on the app's own `TestClient` (the e2e universe, the planner on the test fixtures, a fixed
  clock). Its printed numbers equal `fmt` of the response's values, and `--json` equals the answers.
- A write goes out only with `--yes` and only through its endpoint. The journal stays append-only (a recorded
  decision unchanged after a second one, a note and a void), the agents' accounts are unchanged, and today's
  entries stay empty.
- One line when the app is not running, a refusal's title and detail, loopback only, no `.env`.
- `test_alpaca_safety.py` scans `.claude/skills`, its `SKILL.md` included.
- pyright (strict) and ruff cover the scripts (`include`, and `scripts/test`).

## Consequences
- A skill answers with the screen's numbers, and only while the app runs.
- A new endpoint or a renamed field shows up in these tests (schema, allowlist, offline runs) before a user sees
  it.
- The skills do not see the screen's form state: a plan's `h` and interval are typed, and a backtest uses the
  API's default costs and sizing. The guide says so.
