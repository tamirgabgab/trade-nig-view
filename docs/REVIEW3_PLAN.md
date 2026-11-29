# Review 3 — a broad review of the whole app: the plan

> Asked for by the user on 2026-11-29, after Phase 4: a big, broad review that finds problems and fixes them, before
> Phase 5 (the paper agent). One round per session, as always: a Hebrew plan first, then the round, the full suite,
> the cleanup pipeline (CLAUDE.md §9) and a demo checklist. Every finding and how it was closed goes to
> `docs/REVIEW3.md` (the findings register, created by V0).

## How every round works
- **Read first:** the area's code and its ADRs, before any change.
- **Review:** the `code-review` skill on all the area's files (a path target, not only a diff), plus the checks
  listed for the round below.
- **Fix:** every important finding gets a test that fails before the fix and passes after it (a mutation-style proof,
  as in B7). Minor findings: as the user decides (see the open decisions).
- **Limits:** indicator ids, parameter names, defaults and numeric results are not changed, and no golden model is
  touched to make a test pass. A real numeric bug that changes results stops the round: the user decides, and the fix
  gets an ADR.
- **Pipeline:** the fixes add code, so the cleanup pipeline runs at the end of each round.

## The rounds
In the order recommended: the numbers and security first, the docs last (they describe the state after the fixes).
The model is chosen at the start of the session (`/model`); switching mid-session drops the cache.

| Round | Area | Size | Recommended | Economical | What the economical option gives up |
|---|---|---|---|---|---|
| V0 | Baseline and map | S | Opus 5.5, high | Sonnet 5.5, medium | Almost nothing: mostly running tools and sorting findings |
| V1a | The backtest core | L | Fable 5.2, high | Opus 5.5, high | Some depth on subtle mathematical bugs; not lower than Opus here |
| V4 | API, storage and security | M | Fable 5.2, high | Opus 5.5, high | Some depth on concurrency and leak scenarios |
| V1b | The Planner core | L | Fable 5.2, high | Opus 5.5, high | As V1a: numbers financial decisions may rest on |
| V2 | Indicators and analysis | L | Opus 5.5, xhigh | Sonnet 5.5, high | Little: golden, TA-Lib and properties already exist |
| V3 | The data layer | M | Opus 5.5, xhigh | Opus 5.5, high | Little; Sonnet might miss DST and half-day edge cases |
| V5a | The frontend core | M | Opus 5.5, xhigh | Opus 5.5, high | Little: ChartEngine and time zones need care |
| V5b | The Phase 4 screens | L | Opus 5.5, xhigh | Sonnet 5.5, high | Some of the more complex state bugs |
| V5c | Planner, learn and settings UI | L | Opus 5.5, high | Sonnet 5.5, high | Little: mostly display code |
| V6 | UX and accessibility | M | Sonnet 5.5, high | Sonnet 5.5, medium | Some precision in design remarks |
| V7 | Tests and CI | M | Sonnet 5.5, high | Sonnet 5.5, medium | Almost nothing |
| V8 | Docs and scripts | M | Sonnet 5.5, high | Sonnet 5.5, medium | Almost nothing |

- **Prices** (Anthropic's list prices per million tokens, input / output): Fable 5.2 $8 / $40, Opus 5.5 $4 / $20,
  Sonnet 5.5 $2 / $10. Lower effort saves further (fewer thinking tokens), by an amount not measured.
- **Effort:** Opus 5.5 defaults to medium, too low for a review: set it explicitly. Fable 5.2: start at high, xhigh
  only where a gain is measured.
- **Not used:** Haiku 5.5. It is 40 times cheaper than Opus, but misses too much in a review.
- **The mixed choice** (recommended to save tokens): Opus 5.5, high for V1a, V1b and V4; the economical column for the
  rest; `code-review` at high in every round.

## What each round checks
- **V0, baseline and map:**
  - Code coverage of the backend and the frontend: where there are no tests at all.
  - Known vulnerabilities in the dependencies, outdated versions, dead code.
  - Slow and flaky tests, the CI history (the cancelled runs are concurrency, not failures: to confirm).
  - Run times: a leaderboard run, a replay step, the frontend bundle.
  - `HANDOFF.md` shortened to the current state (about 2,900 lines today, read at the start of every session); the
    old session logs move to `docs/history/`.
  - The output: `docs/REVIEW3.md`, the first findings, which the later rounds close.
- **V1a, the backtest core** (`app/backtest`, `app/api` backtest, evaluate, research, ideas, watchlist runs,
  practice, leaderboard):
  - The engine, costs, sizing, metrics, portfolio, DSR, PBO, the bootstraps, walk-forward, the leaderboard, practice.
  - Every golden model is independent of the implementation (B7b found one that called the implementation's own
    schedule).
  - Lookahead on every path (the cursor, context intervals, Python strategies, the cut of long histories).
  - Off-by-one in windows and splits; annualisation of intraday bars; ruin and empty-history paths.
- **V4, API, storage and security** (`app/api`, `app/storage`, `app/assistant`, `app/main.py`):
  - Errors that come back as 500 instead of 422 (malformed input on every endpoint).
  - Concurrency of `DocumentStore`, the background jobs and their revisions.
  - Path traversal in names (documents, strategy files, learn slugs); Python strategy files that run without a
    sandbox (saved only after confirmation, C1).
  - Data leaks to Claude (symbols or dates where the prompts promise none); Claude's answers treated as data.
  - Keys only in `.env`, never logged or sent to the frontend; CORS; the Alpaca safety test.
  - The `security-review` skill.
- **V1b, the Planner core** (`app/planner`, `app/macro`, the synthetic symbols):
  - Mortgage tracks, rent or buy, withdrawals, tax and cost basis, the Bank of Israel data, the synthetic symbols.
  - Golden independence and hand vectors against published examples where they exist.
- **V2, indicators and analysis** (`app/indicators`, `app/analysis`):
  - 39 indicators, the forecast, volatility, VaR and the regime.
  - Golden independence, lookahead and lookback for every indicator, the TradingView conventions
    (`docs/TRADINGVIEW_RESEARCH.md §5`), each looser tolerance with its written reason.
  - The numbers the learn pages quote: do they still reproduce.
- **V3, the data layer** (`app/data`, `app/models`; not `trade_rules` and the seconds while A2a is open in another
  session):
  - Providers, the cache and its planner of missing ranges, resample, sessions, DST and half days.
  - The rate limiter, backoff and circuit breaker; offline mode; the Alpaca safety rule.
- **V5a, the frontend core** (`src/chart`, `src/drawings`, `src/store`, `src/api`):
  - `ChartEngine` (the only importer of the chart library), time zones, replay, drawings and their persistence.
  - Stores, react-query keys and invalidation, subscriptions that leak, error states.
- **V5b, the Phase 4 screens:** the Strategy tab, the results panel, Research and Ideas, Evaluate, the watchlist run,
  practice, the leaderboard.
- **V5c, Planner, learn and settings UI:** `src/planner`, the learn drawer and labs, settings and appearance.
- **V6, UX and accessibility:**
  - A screenshot of every screen at two widths, keyboard navigation, an automatic accessibility check.
  - The `ux-audit` skill against `.ux-profile.md`; empty and error states, texts.
- **V7, tests and CI:**
  - Flaky tests, tests that assert nothing, sampled mutations on the critical modules.
  - The Windows CI, and the run time (about five minutes for each suite today).
- **V8, docs and scripts:**
  - README, ARCHITECTURE, ROADMAP and the ADR index (superseded ADRs marked).
  - `CLAUDE.md` checked with the `prompt-audit` tool (contradicting or outdated instructions).
  - The PowerShell scripts (setup, update, dev, the shortcut, the collector).

## Saving tokens, whatever the model
1. **The `code-review` level:** the skill starts review agents and is usually a round's largest consumer; at high (as
   in the usual pipeline) it uses fewer than at xhigh and still finds the important findings.
2. **`HANDOFF.md` shortened in V0:** every later session starts cheaper.
3. **One session a round, one model from its start:** a switch mid-session pays for the whole context again.
4. **Each round reads only its area's files.**

## Notes
- **A2a** is being worked on in another session: V3 does not touch `trade_rules` and the seconds until it is done.
- **Checks only the user's machine can do** (the PowerShell scripts, the backfill, real data) are listed as the
  user's tasks in each round's demo checklist.
- **A parallel review** with several agents (a workflow) is possible, but costs many more tokens; the plan uses plain
  rounds.

## Open decisions (asked at the start of V0)
1. **New dev-only tools:** `pytest-cov` and `@vitest/coverage-v8` (coverage), `pip-audit` (vulnerabilities), `knip`
   (dead TypeScript code), `@axe-core/playwright` (accessibility).
2. **The `code-review` level:** xhigh in every round, high (economical), or max in V1a and V4 (the most thorough, the
   most expensive).
3. **Minor findings:** fix them all, or the important ones and a selection of the minor.
4. **`HANDOFF.md`:** shorten it to the current state and move the old logs to `docs/history/`.
5. **The model column:** recommended, economical, or the mixed choice above.
