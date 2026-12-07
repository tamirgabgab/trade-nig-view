# ADR 0134 — Settings › Agents and Claude: what a new account, a new board and each Claude task start with (DEF7)

- Status: Accepted (2026-12-07). Round DEF7 of `docs/DEF_PLAN.md` (sections 11 and 12); the user's answers are in
  "Answers (2026-12-07, before DEF7)". Builds on ADR 0039 (Claude in ChartLab), ADR 0090 (paper accounts), ADR 0094
  (limits and portfolios), ADR 0098 (Why), ADR 0119 (the settings document and My defaults), ADR 0105 (numbers on
  screen) and ADR 0131 (DEF6, the same pattern for runs).

## Context
The inventory (2026-12-07, in DEF_PLAN) found the agents' and Claude's defaults as literals, often copied: ₪100,000
in four places, the recommendations' count 5 that also sized each ticket (a fifth) and the board's risk parity
(τ/(5σ)), the target volatility 10 % in five places, the service's 30 s step copied in the screen's polling, the
background task's hours only in the PowerShell scripts, Opus and medium in five pickers, `MAX_TOKENS` 16,000, and the
meta-label filter's minimums in `analysis/meta_models.py`. Nothing recorded what Claude cost beyond each answer.

The Claude facts were checked against the `claude-api` skill's model table (2026-11-03) and the installed SDK
(`anthropic` 2.14.0): Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50 a million input/output tokens, cache
reads a tenth of input and 5-minute cache writes 1.25 ×, Haiku ×5 above a 100,000-token prompt; all three take the five
efforts; the SDK refuses a request without streaming above 128,000 × 600 / 3,600 = 21,333 tokens (a test calls the
SDK's own check, no request).

## Decision
- **One constant per value** (`app/models/agents.py`, `app/assistant/claude.py`, `analysis/meta_models.Minimums`) and
  one copy on the screen, `store/agentSettings.ts`, checked against `openapi.json` (`agentSettings.test.ts`); the
  profiles' limits are plain field defaults so the schema carries them. DEF6's AST test also fails on a copy of the
  gathered names.
- **The document gains `agents` and `claude`**, every field at today's value and the API's ranges (a 422 outside
  them; the EPV must keep down ≤ GAM ≤ up). Nothing moved or changed shape: **`SCHEMA_VERSION` stays 3**, and a
  version-3 document from before DEF7 reads whole with today's values (a test).
- **A change applies to what is made after it.** Start account, Start portfolio and New agent open with Settings'
  capital, limits (a portfolio's the strictest of its profiles', computed on the screen as the backend's
  `strictest`) and target volatility, and their **Save as my default** / **Reset to app default** write Settings ›
  Agents itself (one source, answer 18). An account already started keeps its definition, its hash and its P&L; the
  hash's `_drop` literals stay, so a definition from before DEF7 keeps its hash. The target volatility is sent with
  risk parity only (another weighting sends the app's 10 %, so its hash does not move with Settings). `GET
  /accounts/limits` reads Settings, and a start through the API with no capital, target or limits takes Settings'.
- **The board** reads Settings when it is made: N tickets, each sized on the capital over N, its risk parity
  τ/(N·σ) with the board's own target volatility, its portfolio cut by Settings' limits of its profile, and the
  meta-label line only when shown (off: the Filter card is hidden and nothing is computed). A board stored before
  keeps its numbers; the response carries its `count`. The agents' evaluation (AG5) stays on 5.
- **The service** reads its step and board capital at each step (a read that fails falls back to 30 s and keeps
  the thread); the screen polls at the same pace. The background
  task's hours live in Settings: `install-agents.ps1` reads them from `app.db` (`python -m app.agent.hours`; an
  explicit `-At`/`-Hours` wins), and is run again after a change.
- **The meta-label filter** is found by its model and its rule: the rule's text and hash at the defaults are byte
  for byte today's (`0c18e51647cf`), so a stored filter is still found; other minimums store a filter `name@hash`
  beside it, each under the rule it was computed with. The Odds read the filter of the current rule.
- **Claude.** Each of the six tasks has a model and an effort; a picker opens on its task's, follows Settings until it is
  changed, and wins for one answer (answer 9); Why, with no picker, uses its own. An effort a model does not take goes down to the nearest it takes,
  and the effort sent is recorded. One `max_tokens` (4,000 to 21,000, 16,000) for every task, no streaming; a
  cut-off answer says the limit and where to change it.
- **The meter.** Every answer is a row in `app.db` (`claude_usage`, append-only by a trigger): the task, the model
  asked and answered, the effort, `max_tokens`, the stop reason, the tokens and the estimated cost. The calls cut off
  or failing the checks are counted too (they are billed). An answer of a model the app does not price adds 0 and
  makes the sum "at least". `GET /api/assistant/usage` sums the calendar month in Settings › Dates & time's zone
  ("exchange", which has no single zone, is UTC), by task and by model. The budget (none at first, $1 to $1,000)
  blocks: at or above it, every Claude endpoint answers 402 `claude_budget` before any request, until the next month
  or a higher budget (answer 5). Only "set / not set" about the key leaves the backend.

### The defaults that can move a number or a cost
Each moves only what is made after it changes, and each is recorded where it is used.

- **Account capital** ₪100,000, **portfolio target volatility** 10 %, **each profile's limits** (Day 100/25/8/2/10,
  Swing 100/25/10/3/15, Position 100/25/12/off/20, Long-term 100/30/12/off/25: exposure %, per symbol %, positions,
  daily loss %, kill switch %): a new account's definition (kept in it).
- **Recommendations a board** 5, **board capital** $100,000, **board target volatility** 10 %: a new board's sizing.
- **Events a model needs** 50 and the **EPV** 10/12/8: a new meta-label filter (stored under its rule).
- **Each task's model and effort** (Opus 5.5, medium), **max tokens** 16,000: what an answer costs (recorded per
  call); **the budget**: whether a call goes at all.
- With every default, the boards, accounts and portfolios read as before DEF7 (`test_agent_defaults.py`, recorded on
  the code before the round, floats within the golden tolerance, hashes and the rule exactly).

## Consequences
- The same values cannot drift between the backend, the screen and the scripts: each copy is a test.
- A month's spend is an estimate from list prices, not the invoice; the meter says so.
- Another round adding a Claude task adds a field to `Claude` and a line to `CLAUDE_TASKS`.
