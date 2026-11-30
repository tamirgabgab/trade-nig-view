# Review 3 — the findings register

> Created by V0 (2026-11-29). Every finding of Review 3 ([REVIEW3_PLAN.md](REVIEW3_PLAN.md)) gets an id, a
> severity, the round that closes it and its status. A fix names its commit and the test that failed before it.
>
> **Severity:** high = a wrong number or a broken promise the user would act on; medium = wrong in some cases, or a
> large cost; low = a small inaccuracy, a misleading text, a gap in the tests; info = measured, nothing to fix.
> **Status:** open · decision (waits for the user: it changes numeric results or a design rule) · fixed · won't fix.

## V0 — baseline and map (2026-11-29)

### Measurements
| What | Result |
|---|---|
| All gates (ruff, ruff format, pyright, pytest, eslint, tsc, prettier, vitest, build) | green |
| Backend tests | 4,067 passed, 259 skipped, 617 s; coverage 97 % |
| Frontend tests | 72 s; coverage 79.9 % of lines, 71.7 % of branches (`@vitest/coverage-v8`, run without saving it) |
| Vulnerabilities | none (`pip-audit`, `npm audit`) |
| Outdated | minor versions only; TypeScript 7 stays blocked by typescript-eslint (as in CLAUDE.md) |
| CI history | the cancelled runs are concurrency (a newer push), confirmed; 4 failures, each fixed by the next push; median run 12.7 min |
| Bundle | one JS chunk of 1,525 kB (466 kB gzip) + 124 kB CSS; `LearnDrawer` is the only lazy chunk; `dist` 2.8 MB |
| Run times (e2e synthetic universe, offline, warm) | backtest AAPL 1D (6,500 bars, 316 trades) 80 ms (312 ms cold); a replay step 42 ms; walk-forward 336 ms; luck 460 ms; a Position leaderboard on 4 symbols 26 s |
| Complexity over 15 (ruff C901) | `engine.run` 71, `leaderboard.walk` 21, `withdraw.run_many` 21, `planner.market.run_market` 17 |

### Findings
| Id | Sev | Round | Where | Finding | Status |
|---|---|---|---|---|---|
| V0-1 | medium | V4 | `app/main.py` (lifespan) | The app's lifespan never calls `close_stores`: 6,282 sqlite `ResourceWarning`s in one test run (connections left to the garbage collector). Only `openapi_export` and `test_synthetic` close them. | fixed in `97a4959` (V4) |
| V0-2 | low | V2 | `app/analysis/forecast.py`, `app/indicators/hv.py` | `RuntimeWarning`s (divide / invalid value) in the tests: either expected and silenced locally, or a bug. | fixed in V2 (V2-9): intended inputs; pytest now fails on any `RuntimeWarning` |
| V0-3 | low | V5a | `frontend/src` | One 1.5 MB chunk over Vite's 500 kB warning: the Planner, the learn pages (KaTeX) and the Phase 4 screens could load on demand. A local app, so first-load time is the only cost. | fixed in V5a (`06022f3`): the Planner page and the Strategy tab load on demand |
| V0-4 | low | V7 | `frontend/vite.config.ts` | jsdom is created 134 times, 37 % of the Vitest time (69 s of tracked time); `pool: 'vmThreads'` keeps per-file isolation and creates it once a worker. | closed in V7 (no change, the user's decision) |
| V0-5 | low | V5a | `frontend/src` (knip) | Unused exports (hooks and `parse*` helpers) and many exported types used only in their own file; one false positive (an unused file that is an entry). | fixed in V5a (`17d5275`): 29 values used only in their own file lose their `export` |
| V0-6 | low | V7 | coverage | Backend: `app/data/scoreboard.py` 46 %, `app/analysis/risk.py` 90 %, `app/data/quality.py` and `collect.py` 91 %, the leaderboard (api and core) 92 %, `app/api/evaluate.py` 94 %. Frontend: `drawings/render.ts` 1 %, `components/AnimatedBackdrop.tsx` 3 %, `chart/forecastLayer.ts` 14 % (canvas code, covered by e2e only), `useWatchlistEditor.ts` 44 %, `DrawingSettingsPanel.tsx` 54 %, `StrategyPanel.tsx` 69 %, `ChartEngine.ts` 73 %. | fixed in V7 (`2eb10e1`): `useWatchlistEditor` tested; the canvas files stay with E2E |
| V0-7 | info | — | `HANDOFF.md` | 2,906 lines, read at the start of every session. Shortening it and moving the old logs to `docs/history/` waits for the user (open decision 4). | fixed in V4 (the user chose: shorten now): the logs before the last three sessions moved, as they were, to `docs/history/handoff-log.md` |

## V1a — the backtest core (2026-11-29)

Read: `app/backtest` (engine, costs, sizing, metrics, evaluation, portfolio, research, leaderboard, families,
python_loader), `app/api` (backtest, evaluate, research, ideas, watchlist runs, practice, leaderboard, trials,
strategies) and their ADRs (0036–0051). Each finding below was reproduced with a script unless it says otherwise.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V1a-1 | high | `app/api/strategies.py:35,281`; `app/data/bar_service.py` `_window` | `HISTORY_LIMIT = 20_000` keeps only the newest 20,000 bars on **every** strategy path (backtest, signals, evaluate, research, ideas, leaderboard). With Alpaca's 5m bars since 2016 (157,248 bars in 8 years) a Day run sees 0.99 years: the Day leaderboard gets 6 windows and a 0.30-year holdout, against ADR 0051 ("since 2016"); its `LONG`/`WARM` cut (`backtest/leaderboard.py:55,257`) never runs in production; 1h (Swing) reaches the limit in 2027. The comment ("Yahoo keeps ~2 years of hours") predates Alpaca. The tests build `IndicatorSource` directly and miss it. | A limit per interval (or none for intraday, with the leaderboard's `LONG` cut doing its job); measure the memory on 10–20 symbols. | fixed in `707c5b5`: 250,000 bars per interval (ADR 0053); test `test_a_long_intraday_history_is_loaded_whole_and_cut_before_each_span` (20,000 bars loaded before, 31,200 after) |
| V1a-2 | high | `app/api/research.py:157-191` (`_luck`) | The luck check shuffles the **whole** daily history but both the real run and the copies trade from `start`: each copy's window holds blocks of other years, with another drift, so "beat X % of the shuffled copies" measures the window against the rest of the history. Repro: a skill-free "always long" on a walk with a drift in its last third, started at bar 2,000 of 3,000: `better_than = 1.0`; from bar 0: 0.28. The same mismatch for W1/M1 when the daily history is over 20,000 bars. | Keep the bars before `start` as they are (warm-up) and permute blocks only inside the traded window, from the last close before it. | fixed in `707c5b5`: a copy shuffles the days traded only (ADR 0053); test `test_the_luck_check_shuffles_only_the_days_traded` (the copies spread by 0.88 before, under 0.05 after) |
| V1a-3 | medium | `app/backtest/engine.py:487-498`; `metrics.py:76-80`; `evaluation.py:44-49` | A ruin (a short gapping through its stop) leaves the equity **negative** (repro: −50,175 on 100,000, a −150 % return, max drawdown below −100 %). `metrics.compute` and `evaluation.bar_returns` (PSR, DSR, bootstraps) computed the returns in two places. *Corrected while fixing:* they differ only for an equity ruined at exactly 0 (the metrics read 0/0 as `NaN`, no volatility; the DSR read 0); after a negative ruin both read 0, since the curve is flat. | Either floor the equity at 0 (limited liability: the account is closed) or keep the debt and define the returns once for both. Changes numbers: an ADR. | fixed in `707c5b5`: the debt kept, one `metrics.bar_returns` for the metrics and the DSR (ADR 0053); test `test_an_equity_ruined_at_exactly_zero_has_its_returns` (no volatility before) |
| V1a-4 | medium | `app/api/leaderboard.py:298,325`; `backtest/leaderboard.py:245`; `engine.py:543-546` | `MIN_TRADES` (30) counts the forced close at the end of every window (`reason == "end"`). Long-term, 10 symbols, defaults: `weekly_breakout` counts 60 trades of which 49 are `end` (11 real exits) and passes the threshold. | Count only `reason != "end"` (plus one for a position still open at the end of the last window). | fixed in `707c5b5`: `holdout.decided` counts the strategy's own exits (ADR 0053); test `test_a_close_at_a_windows_end_is_not_counted_among_the_trades` (12 trades counted before, 6 after) |
| V1a-5 | medium | `app/backtest/sizing.py:28-45`; `backtest/leaderboard.py:189-212`; `api/research.py`; `api/watchlist_runs.py:117-121` | `har_volatility` refits `lstsq` every 20 bars over all rows so far (about n²: 1.25 s at 20k bars) and its `lru_cache(maxsize=8)` misses: on 9+ leaderboard symbols (points outer, symbols inner) it is recomputed at every point (8 symbols: 2.4 s a symbol; 9: 7.3 s); every luck copy is a new frame (about 73 s for a volatility-sized research); a watchlist run with risk parity or volatility sizing computes it once or twice per symbol. | An incremental fit (running XᵀX, Xᵀy; a 4×4 solve at each refit; results move by ~1e-12, stated in an ADR), and reuse `market.vol` in `_portfolio`. | fixed in `707c5b5`: running sums on centred columns, 1e-12 against the old loop (ADR 0053), the leaderboard walks the symbols outer (code-review: a cache of 32 would keep 32 frames of up to 250,000 bars alive), `market.vol` in the watchlist; tests `test_each_windows_forecast_is_computed_once_over_many_symbols` (108 computations of 54 frames before), `test_a_volatility_sized_risk_parity_reads_the_forecast_the_run_sized_by`, `test_the_forecast_matches_its_golden_model`; 20,000 bars 0.08 s (1.2–1.8 s before) |
| V1a-6 | low | `app/backtest/families.py:367-373`; `app/indicators/opening_range.py:33-35` | `opening_range_breakout` uses `crosses_above`, but the range is `NaN` on its own last bar, so a close above the range on the **first** bar after it never fires (30 of 250 test sessions; in 5 of them no long entry at all that session). | Publish the range on its last bar (still causal), or test `gt` on the first bar after it. Changes the indicator's values: the user decides. | fixed in `11e0969` (the user chose: the range on its last bar): `opening_range` version 2, the bar length known causally (ADR 0054); test `test_the_breakout_enters_on_the_first_bar_after_the_range` (fails before), the golden model and hand vectors on the new spec |
| V1a-7 | low | `app/backtest/leaderboard.py:81-96` | The windows and the holdout begin at raw calendar seconds, so on intraday bars some begin mid-session (e.g. 2025-06-03 19:00 UTC): an exit and a new entry inside one day, and the daily trade cap restarts mid-session. No leak. | Round `begin` and the holdout's start down to midnight UTC. | fixed in `9ef9bac`: every boundary down to midnight UTC, a window ending where the next begins (ADR 0054); test `test_intraday_windows_begin_between_two_sessions` |
| V1a-8 | low | `app/backtest/metrics.py:87`; `market.py:109` | The CAGR divides `N` bar returns (from the capital, B3) by the years from the first bar's time to the last, which span `N − 1` bars: one bar too few years. 0.02 % on 25 years of days, 2 % on one year of weeks (a walk-forward window). | `years` over `N` bars (one bar's length added), or the span from the first bar's open. Changes numbers: an ADR. | fixed in `78abd95` (the user chose: years over N bars): $Y \cdot N/(N-1)$ in `metrics.compute` (ADR 0054); two hand vectors follow the new definition |
| V1a-9 | low | `app/api/research.py:64,195-207` | `/research/run` inherits `cursor` from `BacktestRequest` and ignores it (uses every bar after the cursor). The frontend never sends it today. Not reproduced (no caller). | Reject `cursor` there, or cut at it as `/backtest` does. | fixed in `f07f0b2`: research, sweep, walk-forward and luck take a `WholeHistoryRequest` that refuses a cursor with a 422 (luck had the same gap); test `test_a_replay_cursor_is_refused_where_it_would_be_ignored` (fails before on all four) |
| V1a-10 | low | `app/api/research.py:96`; `backtest/research.py:474-475` | The cost sweep changes only the commission; slippage, per-unit, per-fill and borrow stay. "It was not profitable even without costs" is then wrong when other costs are set. | "even without commission (the other costs kept)" when any is set. | fixed in `b354826`: "even without commission (the other costs kept)" in the summary, "without commission" in the view; test in `test_the_summary_says_the_numbers_in_the_past_tense` |
| V1a-11 | low | `app/backtest/research.py:160`; `api/research.py:233` | Year and month rows key a weekly bar by its first trading day, so the week of Mon 2024-12-30 (closing Fri 2025-01-03) closes 2024. Up to 4 trading days at each boundary, in the strategy and buy-and-hold alike. Not reproduced (from the code). | Key a W1 bar by its last daily date. | fixed in `73fae99`: a week keyed by its last trading day from its daily bars, in the research's years and the backtest's month heat map (ADR 0054); tests `test_a_week_counts_in_the_year_it_closes`, `test_a_weekly_runs_months_count_each_week_where_it_closes` (219 of 300 months differ before) |
| V1a-12 | low | `app/api/evaluate.py:301-302,322-350` | When no point of a sweep has the metric (all `None`, score −inf), the first point is still saved as an idea, "the best Sharpe of the N points". | No idea when the best score is not finite (a warning instead). | fixed in `58d7da3`: no best point, no idea, no DSR, and a note in the panel; test `test_a_sweep_where_no_point_has_the_metric_saves_no_idea` (an idea saved before) |
| V1a-13 | low | `app/backtest/signals.py:79` (`align_context`) | A monthly (or weekly) context bar is used from the first decision bar whose *time* is after its period, so on weekly decision bars a month becomes known up to a week late. Safe (no lookahead), only late. Not reproduced (from the code). | Use the decision bar's close time against the period's end. | kept and documented in `a34afa1` (the user's choice): ADR 0036, the Long-term learn page, the strategies README |
| V1a-14 | low | `tests/unit/test_evaluation.py` | PBO has three directed tests and no independent model (all `C(10,5)` splits enumerated in a scalar loop); the bootstraps are tested as reproducible and bounded only (no check of their mean, or of the stationary bootstrap's mean block length). | A golden PBO and distribution checks for the bootstraps. | fixed in `4011d9a`: `golden_pbo` over every split (exact), `stationary_index`'s mean block length and uniform marginals, both bootstraps' median and spread; each catches a mutation |
| V1a-15 | info | `app/api/evaluate.py:524`; `api/trials.py`; `api/leaderboard.py:582` | Design question, conservative: a walk-forward records each (point, window) as its own trial, and the leaderboard each (configuration, window). The DSR's N then counts overlapping in-sample windows, and V mixes the windows' regimes, so the DSR deflates more than Bailey and López de Prado's model (the only choice made on out-of-sample data is between rows). Documented in ADR 0047. | Count a configuration once per run (its Sharpe over the windows), or keep the conservative count. | kept and documented (the user's choice): ADR 0047 says the DSR is a lower bound ($N$ counts overlapping windows, $V$ mixes regimes) |

### Checked and clean
- **Golden independence:** `tests/golden/backtest_model.py` implements fee and slippage itself and imports only
  `dataclasses`; it does not call the engine's schedule.
- **Lookahead:** the replay cursor (the engine runs on the frame cut at the cursor; Python strategies keep their
  prefix check); context intervals use closed periods only, and `until` is applied before resampling (by session on
  intraday bars); `donchian` is read with `ago: 1`; `opening_range` publishes only after the range; the forecast fits
  on rows with `s + h ≤ T` and standardises on the training rows only.
- **Holdout (ideas, leaderboard):** the in-sample load has exactly the in-sample decision bars (an assert); the model
  for the holdout is chosen without its bars; windows end before the holdout (`e ≤ h`); Claude receives in-sample
  metrics only, with the symbol and the dates scrubbed.
- **Walk-forward:** the out-of-sample windows follow each other, the curve's length is `e − first`, buy-and-hold runs
  on the same bars; gaps (flat), ruin, ties and −inf/None medians are handled.
- **DSR scaling:** `trials.deflated` divides the annual variance by `bars_per_year` (a bar's Sharpe), as the paper.
- **Portfolio:** two identical sleeves at ½ reproduce the sleeve's equity to 1.3e-15 over 29 seeds (stops, targets,
  time stops, reversals, same-bar trades); risk parity takes σ at the close before.
- **Practice:** orders fill at the next open, the stop on that bar; a later order on the same bar wins.
- **Storage:** `DocumentStore` revisions and the trials' retry loop.

## V4 — the API, the storage and security (2026-11-29)

Read: `app/main.py`, `app/api` (every router), `app/storage`, `app/config.py`, the scripts that start the servers,
and the Alpaca and Claude clients. Fuzzed offline: every route of the OpenAPI schema with malformed values, then the
386 valid requests the API tests make, mutated field by field (sockets blocked, no keys). Measured the memory with
tracemalloc. The user's choices (2026-11-29): cap the memory only, at 2 GB; document the trials' cost and keep them;
refuse removing a family while a run uses it. ADR 0056.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V4-1 | high | `app/main.py` | The backend checked no `Host`: a page whose DNS name is pointed at 127.0.0.1 (DNS rebinding) could save a Python file through `/api/strategies/python` (`confirmed: true`) and run it through `/api/strategies/signals` (verified with a marker file). Two POSTs without a body (`/leaderboard/{profile}/stop`, `/spread/profile`) needed no CORS preflight (CSRF). | A Host allowlist (`CHARTLAB_ALLOWED_HOSTS`: `localhost`, `127.0.0.1`, `::1`) and an `Origin` check on unsafe methods. | fixed in `97a4959`, `df07cfa`; tests in `test_local_only.py` (`test_a_rebound_page_cannot_save_a_python_strategy`: the file was written before) |
| V4-2 | high | `app/api/withdraw_study.py` (`_simulate`) | A withdraw simulation at the form's maximum (runs × months × assets; a symbol may repeat) took about 19 GB. | Refused over 2 GB, estimated before any world is drawn (400 B a world-month + 50 B an asset). | fixed in `6bbdfa2`; test `test_worlds_beyond_the_memory_limit_are_refused_before_any_is_drawn` |
| V4-3 | medium | `app/api/planner.py`, `home.py` | A negative `seed` (fill, inflation, home value) was a 500. | `seed ≥ 0`. | fixed in `8829a75`; tests `test_fields_beyond_their_range_are_validation_errors`, `test_a_negative_seed_is_a_validation_error` |
| V4-4 | medium | `app/api/planner.py`, `spread.py`, `models/synthetic.py` | A year past the calendar (a recurring deposit's start, the spread's `start`/`end`, a synthetic `first_date` of 9999) was a 500. (`MarketRequest.end` of 9999 was already a 422.) | `LAST_DAY` = 2200-12-31 on the dates that build a calendar. | fixed in `8829a75`; tests `test_fields_beyond_their_range_are_validation_errors`, `test_a_time_past_the_calendar_is_a_validation_error`, the synthetic `first_date` case |
| V4-5 | medium | `app/data/synthetic_returns.py` (`targets`) | A strongly negative `memory` with a high `vol_pct` gave complex numbers: the preview was a 500 and a PUT saved a symbol that could not be drawn. | Refused when the memory's variance factor is ≤ 0; a stored definition a newer rule refuses is skipped (logged) at start. | fixed in `8829a75`; tests `test_memory_too_negative_for_its_sigma_is_a_422`, `test_a_definition_a_newer_rule_refuses_is_skipped_at_start` |
| V4-6 | medium | every JSON body; `analysis/trade_plan.py`; `api/evaluate.py` (`_axes`); `indicators/registry.py` | `Infinity`, `NaN` or `1e308` in a body ran to an `IndexError` in `explain.lead`, `null` in fields that are not nullable, and 500s (e.g. 38 on `/planner/run`); `brownian_reference` overflowed under a strong drift down; a sweep's step too small for a float overflowed; a 400-digit integer parameter overflowed `float()` and escaped Claude's repair round. | Every number in a JSON body within ±1e15 and finite (a 422); the trade plan's levels within 1e15; the reference's ratio over $e^b$; the step's count checked as a float; an integer past the float reads as not finite. | fixed in `97a4959`, `2df9cac`, `032a65c`; tests `test_a_number_beyond_any_range_is_a_validation_error`, `test_large_numbers_the_screens_send_still_pass`, `test_brownian_reference_under_a_drift_too_strong_for_exp`, `test_extreme_levels`, the sweep and registry cases |
| V4-7 | medium | `app/api/evaluate.py` and the planner | Heavy requests: a sweep on 5m bars took about 7 GB; at their maximums a planner simulation takes about 12 minutes, an anchored walk-forward on 5m bars about an hour, a research about 3,800 runs, a cold `indicators` 13.7 s. | The sweep refused over 2 GB (70 B a point × bar). Time is not capped (the user's choice). | fixed in `6bbdfa2` (memory); the times kept; test `test_a_sweep_beyond_the_memory_limit_is_refused` |
| V4-8 | medium | `app/api/planner.py` (`_known_zone`) | A time zone the zone database cannot read (a name too long for a file) raised `OSError`: a 500, also through `plan.timezone`. | Any zone-database error is a 422. | fixed in `8829a75`; test `test_fields_beyond_their_range_are_validation_errors` (the long name) |
| V4-9 | low | `app/api/spread.py` | No upper bound on the spread's `start`/`end`. | Within `LAST_TIME`. | fixed in `8829a75` (with V4-4) |
| V4-10 | low | `app/api/synthetic.py` (`clean_up`) | Deleting a synthetic symbol was not atomic across the watchlists: one saved meanwhile kept the symbol (its write lost to a 409 the delete ignored). | Read it again and clean it. | fixed in `57f56bf`; test `test_a_watchlist_saved_while_deleting_still_loses_the_symbol` |
| V4-11 | low | `app/storage/synthetic.py` (`all`) | `SyntheticSymbols.all()` read without the lock: a delete between sorting the keys and reading one was a `KeyError` (500). | Under the lock. | fixed in `d972647`; test `test_listing_waits_for_a_write_in_progress` |
| V4-12 | low | `app/api/leaderboard.py` (`start_run`, `remove_family`) | The busy check and the writes after it were separate steps: two Runs at once both overwrote their documents and one then got a 409 (a finished leaderboard lost); removing a family while a run started made the job's next save a 409 (the run failed). | `Jobs.idle()`: the check and the writes under the jobs' lock; removing a family while a run is alive is a 409 "A leaderboard run is using this family; stop it first" (the user's choice). | fixed in `ef2fa66`; tests `test_a_run_refused_as_busy_leaves_the_last_run_as_it_was`, `test_a_family_is_not_removed_while_a_run_may_use_it` |
| V4-13 | low | `app/assistant/translate.py` | A user turn in `history` carried 200,000 characters, past the text's 4,000. | At most 5,000 (the text and its context). | fixed in `0c174a5`; test `test_a_user_turn_in_the_history_keeps_the_texts_limit` |
| V4-14 | low | `app/assistant/translate.py` | Claude's strategy name was not checked against the prompt's promise (no `/`, 60 characters): saving it under that name failed. | Made saveable as an idea's name is (`/` → `-`, 60 characters), without a second paid call. | fixed in `3c654c2`; `test_a_correction_continues_the_conversation` (the name) |
| V4-15 | low | `app/storage/documents.py`, `drawings.py` | Eleven connections to `app.db` (one a store, a leaderboard thread writing) with the rollback journal and a 5 s busy timeout: "database is locked" under load. | WAL and 30 s, as the bar cache. | fixed in `9462974`; test `test_every_connection_to_app_db_shares_it_safely` |
| V4-16 | low | `app/api/scenarios.py` | A scenario nested 255 levels deep was saved, then neither the answer nor a GET could serialize it (500). A body nested past the parser became a 500 through V4-6's middleware (FastAPI's 400 before). | At most 64 levels, checked level by level; the middleware leaves a `RecursionError` to the route. | fixed in `88da737`; tests `test_a_state_nested_too_deep_to_read_back_is_refused`, `test_a_body_nested_past_the_parsers_limit_is_a_bad_request` |
| V4-17 | info | `app/api/trials.py` | One document per structure and symbol keeps every trial, so each write rereads and rewrites it: 2.5 ms at 1,000 trials, 21.5 ms at 10,000, 281 ms at 100,000 (22 MB). About 20 leaderboard runs on one profile reach 100,000 in its `leaderboard:<profile>` structure. | Kept (the user's choice). | won't fix: measured and documented (ADR 0056) |

### The cleanup pipeline's review (2026-11-30)
The ponytail pass left one alias out (`dba0df6`). The code review at `high` on `22d4c1d..HEAD` found nine. Every fix
has a test that failed before it:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V4-R1 | important | `app/storage/synthetic.py` | A definition skipped at start (V4-5) blocked its name: GET and DELETE were a 404, a create a 409 against its stored revision. | A create replaces it. | fixed in `a24ac96`; `test_a_definition_a_newer_rule_refuses_is_skipped_at_start` |
| V4-R2 | important | `app/main.py` | An unparseable `Origin` (`http://[::1`, a port past 65535) was a 500. | A 403. | fixed in `ff6f97f`; `test_a_change_from_another_sites_page_is_refused` |
| V4-R3 | important | `app/data/synthetic_returns.py` | Just above V4-5's bound the daily mean ran off: phi -0.9 with sigma 33.98 % drew closes of about 1e281, then infinities. | `MIN_LIFT` = 0.5: a memory may take at most half a year's growth. | fixed in `bdff3b7`; `test_memory_too_negative_for_its_sigma_is_a_422` |
| V4-R4 | important | `frontend/src/planner/PlannerNumber.tsx`, `PlannerHistogram.tsx` | The planner's fields took up to `MAX_SAFE_INTEGER` (about 9e15), past V4-6's ±1e15: every planner call and the scenario's autosave were then a 422. | `LARGEST` = 1e15 by default. | fixed in `f3d5da5`; `keeps every number within what the backend takes` |
| V4-R5 | pre-existing | `app/api/synthetic.py`, `watchlists.py` | A watchlist saved after its own clean-up pass, before the definition was gone, kept the deleted symbol; each later save of it was a 422. | The list reads (and so saves back) without a symbol the universe no longer knows. | fixed in `5fef0cc`; `test_a_watchlist_still_holding_a_deleted_symbol_reads_without_it` |
| V4-R6 | pre-existing | `app/api/scenarios.py` | Said: a scenario saved over 64 levels deep before V4-16 breaks the scenario list. | Checked: the list carries no state (200); only that scenario's GET is a 500, and it can be deleted from the list. Only a hand-made request could save one. | no change needed |
| V4-R7 | nit | `app/assistant/translate.py`, `app/api/ideas.py` | V4-14 replaced only `/`: a control character or a name of dots from Claude still could not be saved. | `saveable_name()` next to `DocumentName`'s rule, for both. | fixed in `39f29ce`; `test_a_name_from_claude_is_made_saveable` |
| V4-R8 | nit | `app/main.py` | V4-1's Origin check compared the host only: a page of another server on localhost (a notebook) passed. | The host and a port of `CHARTLAB_CORS_ORIGINS` (the frontend's), or this backend's own page (`/api/docs`). | fixed in `ff6f97f`; `test_a_change_from_another_sites_page_is_refused` (`localhost:8888`) |
| V4-R9 | nit | `backend/tests/conftest.py` | The test settings read `CHARTLAB_ALLOWED_HOSTS` as JSON: the comma-separated form `.env` uses failed every test. | `NoDecode`, as `Settings`. | fixed in `6be857d`; `test_the_test_settings_read_the_hosts_as_env_writes_them` |

**Decided (the user, 2026-11-30): `MIN_LIFT` stays 0.5.** The aim is to keep strange numbers out, not to tune the model. V4-R3's bound stops the runaway, but a negative memory biases the mean below it too. The mean's
correction is second order. Measured on 400 years at 8 %, a year's mean growth was 1.085 at lift 0.92, 1.108 at 0.81
and 1.18 at 0.67. A tighter bound or an exact correction changes which shapes are accepted, or the numbers.

### Checked and clean
- **Paths:** no route joins a request value to a file path. The names in URLs are sqlite keys (the saved documents'
  are a `DocumentName`: no `/`, no control characters, not only dots), and a Python module must match `MODULE`.
- **CORS:** one origin (`CHARTLAB_CORS_ORIGINS`), no credentials.
- **Keys:** the Alpaca and Anthropic keys are never logged, recorded or sent to the frontend; errors from Claude
  carry no key (`test_api_errors_are_problems_without_the_key`, `test_the_key_is_never_logged`).
- **Responses:** no `NaN` or `Infinity` reaches JSON (every route's model or its own guard).
- **What Claude receives:** ideas and families send no symbol, date or result, as their prompts promise.
- **Revisions:** `DocumentStore`'s optimistic revisions, and every retry loop rereads before it writes.
- **CSRF with a JSON body:** the browser preflights it, and CORS refuses another origin.

## V1b — the Planner core (2026-11-30)

Read: `app/planner` (market, mortgage, home, withdraw, deposits, inflation, xirr, fills, explain, scenario, study,
risk, the data loaders), `app/macro`, the synthetic symbols (`app/data/synthetic*.py`, `app/models/synthetic.py`)
and their routes, with their ADRs (0018–0035). The code review at `high` ran on all these paths. No number on the
usual path was wrong. The user's choices (2026-11-30): all four recommendations. ADR 0057.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V1b-1 | low | `app/planner/data.py` (`timed_fills`), `market.run_market` | A timed deposit chose its daily bar by its date in the request's time zone: 23:00 on Monday in Honolulu is 04:00 on Tuesday in New York, and it bought at Monday's close, a price from before the deposit. Only a zone west of the exchange (the default, Asia/Jerusalem, is not). | `buy_days`: the exchange's date of the moment, for an asset with a cash session (after the close, the next one: V1b-R1). | fixed in `567d146`, `37c9c03`; test `test_a_timed_deposit_buys_on_the_exchanges_date_of_that_moment` (bought on the 27th before) |
| V1b-2 | low | `app/api/planner.py` (`load_mix`) | A mix of shekel assets loaded the USD/ILS rate whenever `use_fx` was on: with neither the Bank of Israel nor Yahoo available it failed, for a rate it never uses. | The rate only when some asset is in dollars. | fixed in `a9a8634`; test `test_a_shekel_mix_needs_no_dollar_rate` |
| V1b-3 | low | `app/planner/explain.py` (`forced_sale`) | The forced sale taxed the price plus the purchase costs from the plan's start, ignoring an apartment owned before (`cost`, `bought`), unlike `run_home`. Latent: only scenarios call it, and they never set them. | One `home.basis()` for both. | fixed in `954a982`; test `test_a_forced_sale_of_an_apartment_owned_before_taxes_its_own_cost` (142,000 apart before) |
| V1b-4 | low | `app/planner/scenario_data.py` (`term_months`, `build`) | Without an apartment the term counted calendar months, ignoring the day: a horizon moved the end by N minus the term, so a 12-month cell from the 20th to the 10th covered 11.7 months. | The term is whole months; a horizon of N months ends N months after the first day, the whole term on the plan's end (the user's choice). | fixed in `b9f703a`; test `test_another_horizon_moves_the_sale_and_drops_the_deposits_after_it` |
| V1b-5 | low | `app/planner/scenario_data.py` (`_moved_home`) | The sensitivity's tax move shifted only the betterment rate, which a custom bracket table ignores: that half of the move was always zero. | Every bracket moves by the shift, within 0..100 % (the user's choice). | fixed in `b9f703a`; test `test_a_tax_shift_moves_the_gains_tax_and_the_betterment_tax` |
| V1b-6 | low | `app/api/planner.py` (`accumulate`) | The Market tab dropped deposits on or after the end date without a word (the scenario warns). | "Deposits on or after the end date are left out", as the scenario says. | fixed in `6acb9a9`; test `test_recurring_deposits_and_the_real_result` |
| V1b-7 | info | `app/planner/home_data.py` (`held_flat`) | A window of history may hold the daily Bank of Israel rate for up to 31 days past its data, as it holds a monthly index. | Kept: the rate moves only at its decisions (about eight a year). | kept and documented in `d389647` (the user's choice) |
| V1b-8 | info | `app/planner/xirr.py` | XIRR's year is 365.25 days; Excel's is 365. Microsoft's example reads 37.366 % here, 37.336 % in Excel. | Kept, as everywhere in the planner; the example as a hand vector on both years. | kept and documented in `d389647` (the user's choice); test `test_xirr_reproduces_excels_published_example` |
| V1b-9 | low | `tests/unit/planner/test_market.py` (`golden`) | The market golden model took the fill prices from the engine's own lots: a wrong fill price passed it. | It prices each purchase at its bar's mid or close itself. | fixed in `d35cfe3`, `37c9c03`; a mid moved to 0.51 fails 9 cases (passed before) |
| V1b-10 | low | `tests/unit/planner/test_mortgage.py` | The mortgage property drew a grace of 0 or 1 month only. | Any grace shorter than the term. | fixed in `d35cfe3`; a grace cut to one month fails the property (passed before) |

### The cleanup pipeline's review (2026-11-30)
The ponytail pass made V1b-6's warning one fixed text, as the scenario's (`ba5e5a3`). The code review at `high` on
`09af5b4..HEAD` found five:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V1b-R1 | important | `app/planner/data.py` (`timed_fills`) | V1b-1's fix moved a night deposit in Jerusalem (after New York's close on the exchange's date) to that close, a price from before it; the old code had reached the next open only through the dates' mismatch. | After the exchange's close, the next session's open (the user's choice). | fixed in `0b5525a`; test `test_a_timed_deposit_buys_on_the_exchanges_date_of_that_moment` (01:00 in Jerusalem: 103, the close, before) |
| V1b-R2 | important | `app/planner/market.py` (`run_market`) | A first deposit that reaches its exchange the day before its own lost that bar to the cut at the earliest deposit day: the fill was computed on one bar and applied to the next. | The cut from the earliest purchase day. | fixed in `0b5525a`; the same test (Tokyo at 05:00) |
| V1b-R3 | pre-existing | `app/planner/data.py` (`session_fraction`) | A deposit after the close on the exchange's own date bought at that close. | As V1b-R1. | fixed in `0b5525a`; the same test (23:30 in Jerusalem) |
| V1b-R4 | nit | `app/planner/scenario_data.py` (`build`) | A horizon equal to the term ends on the plan's end, the others N months after the first day: that cell may be up to a month longer. | Kept: the time average's last exit is the plan itself. | won't fix (ADR 0057) |
| V1b-R5 | nit | `app/planner/scenario_data.py` (`_moved_home`) | The tax move shifts a 0 % bracket too. | Kept: the user chose "every bracket". | won't fix (ADR 0057) |

### Checked and clean
- **Golden independence:** the mortgage and withdrawal golden models are plain loops of their own; the market one
  now prices its purchases itself (V1b-9).
- **Closed forms:** Spitzer against the textbook annuity and balance; equal principal; full and partial grace;
  balloon; a linked track scales the unlinked table by the index.
- **Purchase tax:** the brackets of directive 1/2026, by hand.
- **The assumed dwelling index:** its yearly mean growth is exactly $1 + \mu$ (the step's drift less $\sigma^2/24$).
- **The withdrawal's fraction:** the closed form through the carried loss's kink matches the golden bisection.
- **The handover:** a market account handed to a withdrawal plan pays the same tax on the first day.
- **The assumed CPI:** a stationary AR(1), each year of mean $\mu$ and deviation $\sigma$.

## V2 — indicators and analysis (2026-11-30)

Read: `app/indicators` (39 indicators, `core`, the registry), `app/analysis` (the forecast, volatility, risk, the regime,
the filter view, conditions and events, synthetic bars), their golden models, property tests and learn pages. The code
review at `high` ran on both paths. Scripted checks:
- every indicator's lookback against the full history;
- the TradingView defaults and warm-ups (§5);
- each looser tolerance;
- the whole backend with `-W error::RuntimeWarning`;
- about 620 numbers of the learn pages recomputed.

The user's choices (2026-11-30): all four recommendations. ADR 0058.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V2-1 | medium | `app/indicators/hv.py` (`bars_per_year`) | It counted the opens in (t − 1 y, t], one more than the intervals: weekly 53 for 52.18, monthly 12.7 for 12. Annualised volatility was high by 0.2 % (daily), 0.8 % (weekly), about 3 % (monthly); the cone, risk's horizons and the regime's window took the same N. | Intervals over their span, as the backtest's rate (the user's choice); the golden model with it. | fixed in `0ddc086`; test `test_bars_per_year_counts_the_trading_time` (53 before) |
| V2-2 | medium | `app/indicators/vwap.py` | A lookback of 250 bars, under a minute session (390 bars, 960 with extended hours): a chart starting inside a session cut its sums (0.24 % off in the test). | The whole history, as the opening range. | fixed in `59e758c`; test `test_lookback_reaches_the_start_of_a_long_session` |
| V2-3 | medium | `app/indicators/hv_percentile.py` (`percent_rank`) | An (n − m) × m comparison at once: m is a year of bars in the cone's squeeze and the regime, about 0.8 GB on 5m bars, gigabytes on 1m. | Blocks of about 10^6 values. | fixed in `56ebb5d`; test `test_percent_rank_of_a_long_window_works_in_blocks` (288 MB before) |
| V2-4 | medium | `app/analysis/regime.py` (`wild_bootstrap`) | 999 × window at once: 336 MB on a year of 1h forex bars, gigabytes on minute bars. | Chunks that draw the same signs (the p-value unchanged). | fixed in `56ebb5d`; test `test_the_bootstrap_of_a_long_window_works_in_chunks` |
| V2-5 | low | `app/analysis/response.py` | The filter view ran the forecast (refit every session) eight times on 50,000 bars, over a minute, all thrown away. | The flat bars decide first which outputs follow the price. | fixed in `7aaa3a9`; test `test_an_indicator_that_does_not_follow_the_price_is_not_run_on_long_bars` |
| V2-6 | low | `app/indicators/core.py` (`ema_recursive`) | A NaN inside a series stayed to its end: MACD with a VWMA oscillator over bars without volume lost its signal and histogram for the rest of the chart. | The recursion restarts after a gap from an SMA seed, as Pine's (the user's choice); clean bars unchanged. | fixed in `3f54bff`; tests `test_ema_reseeds_after_a_gap`, `test_signal_returns_after_a_gap_in_the_line` |
| V2-7 | low | `app/analysis/regime.py` (`report`) | The map's "month" volatility was 21 bars on every interval: three days of 24-hour hourly bars. | A month of the chart's bars (`horizon_bars`), 21 on daily (the user's choice). | fixed in `f13b3e7`; test `test_the_volatility_map_takes_a_month_of_the_charts_bars` |
| V2-8 | low | `app/indicators/opening_range.py`, `app/api/indicators.py` | With extended hours the range was measured from the 04:00 pre-market bar. | `regular_session`: the range from the regular open, the pre-market bars NaN (the user's choice). | fixed in `10868c6`; test `test_on_extended_hours_the_range_starts_at_the_regular_open` |
| V2-9 | low | `app/analysis/forecast.py`, `app/analysis/response.py` | V0-2: the `RuntimeWarning`s came from intended inputs only: the filter view's zero prices and a price of 0 (or near it) in a forecast property. | Gone with V2-5; silenced in `forecast.design`, `forecast.location_and_scale` and the VaR bands' exp (an infinite band after a steady trend); pytest fails on any `RuntimeWarning`. | fixed in `7aaa3a9`, `3d1bb11`, `803c8c7`, `b5b12b1` |
| V2-10 | low | `app/indicators/hurst.py` | The open `hurst_dfa` tolerance: H moved by up to 2e-12 when later bars arrived, as a matrix product rounds by its shape. | Row and column sums: the same bits on a prefix; the tolerance stays 1e-12. | fixed in `22a9a21`; test `test_dfa_does_not_depend_on_the_bars_after_it` (18 prefixes differed) |
| V2-11 | low | `docs/indicators/*.md` | 19 pages quoted a rule's edge as a log return, four as the lab shows it ((e^r − 1) · 100); stale counts (six or seven scenarios, eight now) and values. | One convention, the lab's (the user's choice); the numbers recomputed, those that ADR 0058 moved too (the regime's window, the squeeze table, N's formula). Kept: market-regime's false alarms and its rule-by-regime table, which did not reproduce before this round either (to check in V8). | fixed in `29c3efa`, `23878eb`; the learn-page tests |
| V2-12 | info | `app/indicators/forecast_signal.py` | The declared warm-up (65) is about 20 bars before the first value. | Kept: a data-dependent warm-up is a lower bound by contract (`DATA_DEPENDENT_WARMUP`). | won't fix |

### The cleanup pipeline's review (2026-11-30)
The ponytail pass changed one comprehension (`c2f34e1`). The code review at `high` on `0442c7c..HEAD` found five:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V2-R1 | important | `app/indicators/hv.py` (`bars_per_year`) | V2-1's rate was NaN on a bar alone in its year (a halt of over a year): the cone, the trade plan's unit and the regime failed on `round(NaN)`. | Such a bar takes its rate from the bar before it. | fixed in `2ba4066`; test `test_bars_per_year_after_a_halt_longer_than_a_year` |
| V2-R2 | nit | `app/indicators/hv.py`, `opening_range.py` | Outputs whose meaning changed kept their version (ARCHITECTURE: bump when output semantics change). | HV 2, the opening range 3. The EMA after a gap is not bumped: a series without one is the same bits. | fixed in `2ba4066`, `11a2e1c` |
| V2-R3 | nit | `docs/adr/0058-review3-v2-fixes.md` | The ADR described V2-11 as done while the pages were still being updated. | The pages are done. | fixed in `23878eb` |
| V2-R4 | nit | `app/indicators/core.py` (`ema_recursive`) | An infinite first value made the whole EMA NaN: the gaps were NaN only, where the old seed skipped any non-finite value. | A non-finite value is a gap. | fixed in `11a2e1c`; `test_ema_reseeds_after_a_gap` (an infinite first value) |
| V2-R5 | nit | `app/indicators/core.py` (`ema_recursive`) | A Python loop per gap: about ten times slower on dense gaps. | One pass that restarts at a gap: 0.16 s for 200,000 values with a gap in five (0.41 s per gap before, 0.05 s without gaps); clean series the same bits. | fixed in `11a2e1c` |

### Checked and clean
- **Golden independence:** `tests/golden/models.py` imports nothing from `app`; the harness takes only the spec.
- **Lookahead:** every indicator has `check_no_lookahead` (dema, tema and zlema through the `ma` types).
- **Lookback:**
  - All 39 on 12,000 daily bars: a value from the declared lookback matches the full history to 2.3e-12 at most, inside the e^-25 contract.
  - VWAP was the exception (V2-2).
- **TradingView conventions (§5):** the defaults, levels and warm-ups of SMA, EMA, WMA, SMMA, MA Cross, BB, RSI, MACD, Stochastic, ATR, OBV, VWAP and Volume SMA.
- **Tolerances:** every one looser than 1e-9 / 1e-12 scales with its inputs (an offset, a scale) or is a statistical bound with its reason.
- **The learn pages:** about 620 numbers reproduce. The rest are V2-11.

## V3 — the data layer (2026-11-30)

Read: `app/data` and `app/models`:
- the providers: Yahoo, Alpaca, Tiingo, the fixtures;
- the bar service and its range planning, the cache;
- resampling, sessions and the NYSE calendar;
- the rate limiter, the backoff and the circuit breaker;
- the bars to the second (A2a) and the quotes and spread (A2b), `trade_rules`;
- the collector;
- the API routes on top of them.

The code review at `high` ran on both paths.

Scripted checks:
- the DST open (13:30 vs 14:30 UTC), half days (closing 18:00 UTC), holidays and the calendar's end;
- regular and extended hours across UTC midnight;
- inclusive `start`/`end`/`until`;
- the seconds grid;
- the breaker over 40 minutes of refreshes;
- a host scan of everything that runs.

**A2b:** V3-1 is in A2a's code, but it changes what the A2b demo shows: the spread under a 5s–30s bar.

The user's choices (2026-11-30): the recommendations, except V3-6 (kept and documented). ADR 0059.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V3-1 | medium (A2b) | `app/data/bar_service.py` (`_intraday_bars`) | 5s–30s bars were blocks counted from the session's first cached second. A cache from 10:47:13 gave bars at :13, :18, … and scrolling back moved them. The spread pane looks a bar's spread up on the clock grid (ADR 0055), so a bar showed two of its five seconds' spread. | The 09:30 grid, on the clock; a bar's time is its block's start (the user's choice). | fixed in `58b8466`; test `test_seconds_bars_sit_on_the_clock_whatever_the_first_cached_second` (:13, :18 before) |
| V3-2 | medium | `app/data/bar_service.py` (`_ensure_seconds`) | A paused call counted as a failure: a 1s chart refreshing every minute re-opened Alpaca's breaker every two minutes, and every Alpaca series was served stale (still paused after 39 minutes in a simulation). | Only a call that reached the provider counts, as in `_fetch`. | fixed in `b19d7be`; test `test_a_paused_1s_refresh_lets_the_breaker_close` |
| V3-3 | low | `app/data/providers/alpaca.py` (`_slice_partials`) | A slice of trades ended at `:59.999Z`; the next starts at the next second. Trades in the last 0.001 s were lost and never refetched. | `_last_ns`. `record-alpaca.ps1` keeps `.999`: its recordings exist and `quote_rules` reads their bounds. | fixed in `5495c4c`; test `test_seconds_are_built_from_pages_of_trades` (the slice's end) |
| V3-4 | low | `app/data/providers/tiingo.py`, `alpaca.py`, `quotes.py`, `seconds.py` | A body that did not parse escaped as `ValueError`/`TypeError`/`KeyError` and answered 500, past the stale cache, the next provider and the breaker. Examples: Tiingo's HTML page, a null price, a missing field. | `providers.base.parses` turns those into a `ProviderError`. | fixed in `3841e6b`; tests `test_tiingo_malformed_responses_are_provider_errors`, `test_malformed_bars_and_trades_are_provider_errors` |
| V3-5 | low | `tests/unit/test_alpaca_safety.py` | The scan missed `strategies/`, `frontend/e2e` (`serve-backend.mjs`), the frontend's configs, and `.js`/`.mjs` files. | Scanned; nothing in them breaks the rule. | fixed in `2910051`; test `test_code_and_scripts_reach_alpaca_market_data_only` (the files reached) |
| V3-6 | low | `app/data/collect.py` | The collector stores the regular 1m, 5m and 1h series only. With Yahoo, the extended hours of a day nobody opened are gone after 30 days (60 for 5m). | Kept (the user's choice): with Alpaca keys they can be downloaded later. | won't fix |
| V3-7 | low | `app/data/bar_service.py` (`series_status`) | The data-quality tab called a 1s series fresh for 900 s; it refreshes every 60 s. | The 1s TTL is the minute TTL. | fixed in `b19d7be`; test `test_the_quality_tab_calls_1s_bars_stale_after_a_minute` |
| V3-8 | low | `app/models/symbols.py` (`parse_session_start`) | `17:75` was accepted as 18:15. | Minutes of 60 or more are rejected. | fixed in `24c1f3b`; test `test_parse_session_start` |
| V3-9 | low | `app/data/bar_service.py` (`_intraday_bars`) | In winter an extended series' oldest UTC day opened with 19:00–20:00 New York of the day before: a lone hour, then a missing session. | Bars before the coverage's first day are dropped; an older chunk brings them back with their session. | fixed in `2c3c413`; test `test_the_oldest_utc_day_drops_the_after_hours_of_the_day_before` |

### The cleanup pipeline's review (2026-11-30)
The ponytail pass replaced V3-2's nested `try` with a flag (`94c5336`). The code review at `high` on `349f41a..HEAD` found two:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V3-R1 | important | `app/data/bar_service.py` (`_ensure_seconds`) | With V3-1's labels, the cache's first second (now − 46 min, any second) cut the first 5s–30s bar short: the block of 20:50:10 held :13–:14 only, and stayed short on the chart after older bars loaded. | The newest half hour starts on the 30 s grid. | fixed in `943f916`; test `test_the_first_seconds_bar_is_whole_whatever_the_time_of_the_request` (200 for 500 before) |
| V3-R2 | nit | `tests/unit/test_alpaca_safety.py` | V3-5's test needed a file in `strategies/`, the user's own folder: removing the last strategy would turn it red. | Every scanned root must exist instead. | fixed in `943f916` |

### Checked and clean
- **The NYSE calendar:**
  - The half days 2026-11-27 and 2026-12-24 close at 18:00 UTC.
  - The DST open is 13:30 vs 14:30 UTC.
  - 2026-07-03's holiday is observed.
  - The calendar is known to 2027-11-30.
  - Alpaca's 1h from 30-minute halves, including the half day.
- **UTC midnight:**
  - `_sip_behind` and `_regular_hours` in winter.
  - Yahoo's UTC-date chunks.
  - Futures and forex sessions by local wall time (`session_start`), with no DST inside a session.
- **Inclusive ranges:** `start`/`end`/`until` by session date; the extended grid on the 09:30 open.
- **Resilience:**
  - The token bucket's debt.
  - The backoff's full jitter on 429 only.
  - The breaker in `_fetch` (skips without counting).
  - Stale-while-error.
  - `OFFLINE=1`: the fixtures only, and no provider window.
- **Alpaca's rule (ADR 0040):**
  - Only `data.alpaca.markets` is named.
  - The keys travel in headers only, and `_scrub` removes them from every error.
  - The recorder asserts no key in a saved body.
  - Nothing reaches the frontend.
- **The cache:** coverage merges (min/max), `replace_all` on a changed adjusted history, and one source per series.
- **A2a and A2b:**
  - `trade_rules`' table (partial/merge flags).
  - The split factors from daily volume.
  - The spread sums per second.
  - A chunk is whole only when its end is past the cut.
  - The spread profile's 23 marks (17 on a half day).

## V5a — the frontend core (2026-11-30)

Read: `src/chart` (`ChartEngine`, the time zone, the series data, the range buttons, the layers), `src/drawings`,
`src/store` (the chart, replay, drawings, history, layout and indicator stores), `src/api` (the client, the bars and
their paging and refresh, the indicator computes, the spread, the analysis queries), and the components that join
them: `ChartArea`, `ChartView`, `useDrawings`, `useChartIndicators`. The code review at `high` ran on these paths.
Checked with throwaway tests: TanStack 5.108's `useQueries` against a changed key, and its duplicate-key warning.

The user's two questions:
- **"Duplicate Queries found" in the E2E log:** V5a-2. Harmless by itself, but tracing it found V5a-1.
- **The spread lookup after V3-1 (ADR 0059):** still right. The backend keys a spread bar by `second // step * step`;
  09:30 New York is a whole multiple of 30 s in epoch seconds, so that is the chart's clock grid, and a 5s–30s bar's
  time is already its block's start. The `floor(t / step) * step` in `ChartArea` is now the identity (V5a-7).

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V5a-1 | medium | `src/api/indicators.ts` (`useIndicatorComputes`) | Indicator lines vanish until their new values arrive whenever their request changes: every minute on a minute or second chart (the refresh moves `end`), on each older page, on a length edit, through a symbol switch. `keepPreviousData` keeps nothing in `useQueries`: a new key gets a new observer, with no previous data (verified). The comments promise the opposite ("editing a length does not blink the line"). | Keep each instance's last values (by uid) while its next ones load, for the same data set only (symbol, interval, adjustment, transform, hours). | fixed in `b8c7335` (the user's choice: the last values per instance); tests `indicatorComputes.test.tsx` (`keeps an instance’s values while its next request on the same data loads`, `never keeps them across data sets or instances`) |
| V5a-2 | low | `src/api/indicators.ts`, `src/components/useChartIndicators.ts` | The E2E log's `[QueriesObserver]: Duplicate Queries found`: every indicator without a request yet (the registry loading, a new data set loading, no bars) has the key `['indicator', null]`, and two identical indicators share one key. TanStack 5.108 pairs duplicates one to one, so no result is wrong: only the warning. | A key of its own per instance. | fixed in `b8c7335`; test `gives every instance a key of its own (no duplicate-query warning)` |
| V5a-3 | low | `src/components/useDrawings.ts` (`useDrawingsSync`) | An edit made while a save is in flight, then a symbol switch within 600 ms: the edit is lost without a word. The flush only marks "save again", and that save runs after the switch unloaded the drawings (no owner). | The flush saves the drawings as they are at the switch (owner, revision, list), after the save in flight. | fixed in `344d30b`; test `saves an edit made during a save when the symbol switches before its debounce (V5a-3)` (MSFT's empty list saved before) |
| V5a-4 | low | `src/chart/visibleRange.ts` (`rangeStart`) | 1D and 5D count UTC dates. In winter with extended hours a session ends at 01:00 UTC: after 19:00 New York, 1D shows only the last after-hours hour. Futures and forex (sessions from 17:00/18:00 New York) lose their first one or two hours, and a Sunday evening counts as a session in 5D. | Count sessions by the exchange's date (`timezone`, and `sessionStart` for sessions over midnight). | fixed in `d1da330` (the user's choice: the exchange's date); tests `counts a US stock's extended session on New York's date, past 00:00 UTC`, `counts a session over midnight from its start, Sunday evening in Monday` |
| V5a-5 | low | `src/components/ChartArea.tsx`; `src/api/analysis.ts` (`useGaps`) | While another symbol loads, the old one's bars stay, but the strategy signals and the forecast are the new symbol's already: on daily bars (the same dates) they are drawn on the old candles. Then the gaps keep the old symbol's zones (`keepPreviousData`) on the new bars, at the old prices, until the new ones arrive. Trades already wait for the chart's own bars (`ownBars`). | Signals and forecast on the chart's own bars only; old gap zones kept only for the same symbol and interval. | fixed in `4543535`; test `draws no signals, forecast or gaps of the next symbol on the bars of the one still shown (V5a-5)` |
| V5a-6 | low | `src/api/bars.ts` (`useBarHistory`) | An older page that loads across a minute refresh is built on the pages from before it (TanStack keeps the pages of the fetch's start): the refreshed newest bars are dropped until the next refresh, a minute later. | Refresh the newest page again once an older page lands after a refresh. | fixed in `f431f3f`; test `barHistory.test.tsx` (`keeps a refresh that lands while an older page loads`) |
| V5a-7 | nit | `src/components/ChartArea.tsx` (`spreadBars`) | The spread lookup's `floor(t / step) * step` is the identity since V3-1 (above). | Look the bar's own time up. | fixed in `efe99a6`; no behaviour change (the identity), `e2e/spread.spec.ts` covers the pane's values |
| V5a-8 | nit | `src/chart/ChartEngine.ts` (`setBars`) | The axis shows seconds when the first two bars are under a minute apart: a 1s–30s chart of a thin symbol whose first two bars are a minute apart shows no seconds. | The smallest step between bars. | fixed in `3fad5d8`; test `shows the seconds for a thin symbol whose first bars are a minute apart (V5a-8)` |
| V0-3 | low | `frontend/src` | (From V0.) One 1.5 MB chunk: the Planner and the Phase 4 screens could load on demand, as the learn drawer does. Only the first load's time. | `lazy()` for the Planner page and the Strategy tab. | fixed in `06022f3` (the user's choice): main chunk 1,538 → 1,305 kB (471 → 403 kB gzipped); tests `loads the planner with its first visit, not with the chart`, `loads the Strategy tab with its first opening, not with the chart` |
| V0-5 | low | `frontend/src` | (From V0.) Checked again without knip (a script: each `export` against every other file, tests included): no dead code. About 25 exports are used only in their own file (`parse*` helpers, constants, `useQuotes`). | Drop those `export`s. | fixed in `17d5275` (the user's choice): 29 values (`parse*`, constants, `useQuotes`); types that describe exported functions stay; no behaviour change, `tsc` and ESLint clean |

### Checked and clean
- **The chart library:** only `src/chart/` imports `lightweight-charts`.
- **Time zones:** bar data is shifted to the display zone only in `chartTimes` (`ChartEngine.setBars`, the compare
  lines). The other users of `zoneOffsetSeconds` format labels (the clock, the bar time, the market hours, the
  calendar view). Offsets per UTC day, per bar on a DST day.
- **Paging:** `prependedCount` keeps the same bars under the mouse; a refresh (a new last bar) is not taken for a
  prepend. `withLatest` cuts the refreshed page at the old page's first bar.
- **Engine lifetime:** `ChartView` disposes the engine and every listener (`dispose` removes the window and container
  listeners); child effects (the bars) run before `ChartArea`'s (gaps, signals, trades), so overlays are set on the
  new bars. The drawing manager removes its listeners and store subscription.
- **Replay:** the interval is locked in the store (buttons, palette, undo); the cursor is a time, stable when older
  pages load; another symbol, a layout or `start` ends it (and a practice with it); the minute refresh is off.
- **Undo/redo:** snapshots; a drawings step waits for its symbol's drawings; opening a layout clears the history.
- **Layouts:** nothing saved before the stored layout is read; one save at a time, a change meanwhile saved after it;
  a 409 saves this window's chart on top of the newer revision; `pagehide` with `keepalive`.
- **Drawings:** blocked until the symbol's drawings load; one save at a time on the revision returned; a 409 reloads.
- **Errors:** a failed first page shows the overlay with Try again; a failed older page only stops paging.

## V5b — the Phase 4 screens (2026-11-30)

Read: the Strategy tab (`StrategyPanel`, `StrategyEditor`, `StrategyBacktest`, `StrategyEvaluate`,
`StrategyWatchlist`), the results panel (`BacktestPanel`), Research and Ideas (`StrategyResearch`, `ResearchView`,
`ResearchArea`, `IdeaCard`), practice (`PracticeControls`, `PracticeResults`, `usePracticeQuery`), the leaderboard
(`LeaderboardBoard`), `strategyStore`, `practiceStore` and their APIs (`backtest`, `evaluate`, `research`, `ideas`,
`leaderboard`, `practice`, `watchlistRuns`). The code review at `high` ran on these paths. Checked with a throwaway
test: TanStack does not run a failed query again when the same key is asked again.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V5b-1 | low | `src/api/backtest.ts` (`useBacktest`), `src/api/evaluate.ts` (`usePosted`) | A backtest, sweep, walk-forward or luck check that failed cannot be run again: its button sends nothing (the same query is the same key, `staleTime: Infinity`, the observer already mounted; verified) and the error stays until a cost, a date or the page changes. A transient failure (a rate limit, the backend restarting) needs a reload. | Drop an errored query of that key before showing it again (the Watchlist section already resets its runs). | fixed in `e79421c` (`retryFailed` before Run, Sweep, Walk-forward, Luck and an idea's buttons); tests `runs a failed backtest again when asked again (V5b-1)`, `runs a failed evaluation again when asked again (V5b-1)` |
| V5b-2 | low | `src/components/StrategyResearch.tsx` | Claude's explanation can bring the previous research back: `onExplained` writes `{ ...research, explanation }` from the render that asked, and Research stays clickable while Claude reads, so a new research that lands first is replaced by the old one. `ResearchView` keeps the old explanation's cost line and error under a new research too. | Add the explanation only to the research it explains; key `ResearchView` by the result. | fixed in `2ae1f30`, and the same in `SavedResearch` (an explanation saved brought back the research it explained); tests `drops an explanation that lands after the research was run again (V5b-2)`, `keeps the research opened since when an explanation is saved (V5b-2)` |
| V5b-3 | low | `src/components/StrategyPanel.tsx` (`onChoose`), `src/components/LeaderboardBoard.tsx` (`open`) | Choosing a saved strategy fetches it with no guard: a slower earlier fetch lands last and puts the earlier strategy in the tab while the select shows the later one. | Ignore an answer for a choice that is no longer the last. | fixed in `ff7cfd0`, and the same in `SavedResearch` (`choose`); tests `drops a saved strategy that arrives after a later choice`, `drops a saved model that arrives after a later one`, `drops a research that arrives after a later choice` (V5b-3) |
| V5b-4 | nit | `src/components/PracticeControls.tsx` (`end`), `src/components/PracticeResults.tsx` (Delete) | End practice stays clickable while its save runs: a double click keeps the practice twice. Delete likewise sends a second delete on the old revision (a 409 message). | Disable the button while the request runs. | fixed in `36ec47a`; test `holds End practice and Delete while their request runs (V5b-4)` |

### Checked and clean
- **Stale results:** the Backtest section shows a result only for the strategy and symbol on screen; the results
  panel says which symbol and interval a run is of, and a trade picked there moves the chart to them first (a replay
  holds it). A new backtest remounts its Research (keyed by the query).
- **Replay and practice:** the results panel cuts the run at the replay's bar only for the run's symbol and interval
  (debounced); a practice only moves forward, ends with its replay (another symbol, a layout, a new start) and asks
  the backend once a pause (debounced cursor).
- **Leaderboard:** each profile's board is keyed by the profile (no draft or row carried over); it polls only while
  a run goes on, any profile's.
- **Watchlist runs:** each click runs again (`resetQueries`), the Evaluate runs once per query (an idea saved once).
- **Empty and error states:** every result view has its loading, error and empty text; Claude off says how to turn
  it on.

## V5c — the planner, the learn drawer and the labs, settings and appearance (2026-11-30)

Read: `src/planner` (the page and its four tabs, the option switch, the saved scenarios, the stores
`plannerStore` and `plannerHomeStore`), the learn drawer and page, the labs (`components/lab`, `api/lab.ts`,
`api/learn.ts`), the settings dialog and the appearance settings with their stores (`settingsStore`, `themeStore`,
`backdropImageStore`). The code review at `high` ran on these paths.

### Findings
| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V5c-1 | low | `src/api/lab.ts` (`useLabs`), `src/components/lab/ComboLab.tsx` | The Combine rules lab's "Edge alone" column reads "—" (its text for no edge) on every rule each time the data source changes, until the new runs land: `keepPreviousData` keeps nothing in `useQueries` (as V5a-1), though the comment says it does. | Keep each rule's last result while its next one loads, as V5a-1. | fixed in `877a9bd`; test `labs.test.tsx` (`keeps each lab's result while its next one loads`) |

### Checked and clean
- **Planner results and the option switch:** the Market and Apartment tabs are keyed by the option on screen and the
  scenario loads, so results never sit under the other option's forms; Withdraw names the option its results are of;
  Compare runs a loaded scenario once its forms and tax tables are in, never alongside a run still going. Every tab
  clears its results on an error ("never an error above the results of an earlier, different plan").
- **Scenarios:** a save on a stale revision fails and refreshes the list; the buttons wait while a request runs.
- **Stored settings:** every persisted store (settings, theme, image, planner) keeps only well-formed values; an
  image too large for `localStorage` is refused with a message, the old one kept.
- **Learn drawer and page:** focus goes to the tab on open and back to the opener on close; a heading is followed
  while the labs above it grow, and the observer and listeners are removed on the next navigation. Loading and error
  states on every page; `useLab` keeps the last result while a slider settles (debounced).
- **Replay exercise:** ends a running replay first (the interval is locked), then switches the symbol and interval,
  adds only the indicators not on yet, and starts the replay.

### The cleanup pipeline's review, V5a to V5c (2026-11-30)
The ponytail pass found the session's diff lean and only moved `useBacktest`'s doc comment back onto it (`8042aa5`).
The code review at `high` on the session's own commits (`4e3f5f0..HEAD`, the merged A3/A4b commits out of scope)
found six:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V5-R1 | important | `src/App.tsx`, `src/components/RightSidebar.tsx` (V0-3), `src/components/ChartArea.tsx` | A chunk loaded on demand that fails (the dev server stopped, say) threw out of `Suspense` with no error boundary above it: React unmounted the whole app. The learn drawer had the same gap since P2. | `LazyBoundary` puts "Could not load this panel: reload the page." in the panel's place. | fixed in `43979d2`; test `LazyBoundary.test.tsx` |
| V5-R2 | nit | `src/api/indicators.ts`, `src/api/lab.ts` (V5a-1, V5c-1) | `newestData` scanned the query cache on every render, data or not. | `placeholderData` as a function: it runs only while an entry has no data. | fixed in `2790c9a`; test `looks for a placeholder only while an instance has no values` |
| V5-R3 | nit | `src/api/lab.ts` (`useLabs`, V5c-1) | Its key `['labs', id, i, request]` stopped sharing `useLab`'s cache: one rule on ran the same lab twice. | The key is `['lab', request]` again; the placeholder is the newest run of the same rule on any source. | fixed in `2790c9a`; test `shares a run with the same lab elsewhere on the page` |
| V5-R4 | nit | `src/components/ChartArea.tsx` (V5a-5) | The strategy signals blinked on a transform or adjustment toggle: they waited for `ownBars`, which is false while the same series reloads. | They wait only for another symbol or interval (`sameSeries`). | fixed in `174ba57`; test `keeps the signals while the same symbol loads with another transform` |
| V5-R5 | nit | `src/components/PracticeResults.tsx` (V5b-4) | One deleting id: a second Delete re-enabled the first one's button while its request ran. | A set of ids. | fixed in `f536e24`; test `keeps each Delete held while its own request runs` |
| V5-R6 | nit | `src/components/ChartArea.tsx` (V5a-4) | 1D/5D clicked before the symbol list arrived counted UTC dates. | They wait for the list (the exchange's time zone). | fixed in `174ba57`; test `counts 1D on the exchange clock once the symbol list is in` |

`simplify` did not run: the fixes are small and local, with no duplication left worth folding.

### For V6 (UX and accessibility, not bugs, not fixed)
Seen while fixing V5; V6's own pass (screens at two widths, keyboard, an automatic accessibility check) comes on top:
- **A practice session's Delete** removes it at once, with no confirmation naming the session.
- **`LazyBoundary`'s message** ("Could not load this panel: reload the page.") has no Reload button; in the chart it
  borrows the older-page pill's place (bottom left).
- **1D and 5D** do nothing, silently, in the moment before the symbol list arrives.
- **The first opening** of the Planner and the Strategy tab shows a bare "Loading…" line (milliseconds locally).

## V6 — UX and accessibility (2026-11-30)

How: every screen at 1440 and 960 px (the chart, the 12 side tabs, the dialogs, settings, the learn index and a learn
page, the planner's four tabs, the Strategy tab with a backtest, the results panel, practice running and ended): 31
screens, 62 screenshots, each scanned by axe-core 4.14.1 (through `@axe-core/playwright`, WCAG 2.1 A and AA tags) on
the E2E backend. Keyboard: a Tab walk of the chart, the planner and the Strategy tab with the focus ring of each stop,
and a focus trap and restore check on five dialogs. Contrast of the text tokens computed for all six themes and four
accents (axe only sees the default Dark and blue). The `ux-audit` skill against `.ux-profile.md`. Phones are out of
scope (the profile). Fonts here are Linux's, not Segoe UI.

### Findings
The user's decisions (2026-11-30): every recommendation; contrast as text tokens; worded buttons named by their word,
abbreviations kept; small text raised to 12 px. A permanent axe scan of every screen now runs in E2E
(`e2e/a11y.spec.ts`, ADR 0063).

| Id | Sev | Where | Finding | Recommendation | Status |
|---|---|---|---|---|---|
| V6-1 | medium | `styles/tokens.css`, every accent-coloured text (links, active tabs, `auto`/`ADJ`, the "Strategy" key, `aria-current` rows of the Volatility and Risk tables, the KaTeX accent, the replay and planner "back" labels) | The accent used as text fails AA 4.5:1: blue 3.9 on the Dark background (2.9 on a hover row, 3.1–3.4 on the soft accent), purple and teal 3.2–4.0 on every dark theme; the amber accent on Light and Paper is 2.3–2.4, and as the focus ring there it misses even the 3:1 for non-text. | A `--color-accent-text` token per theme and accent (a lighter tint on dark themes, a darker one on light), used wherever the accent colours text; fills, borders and the candles stay. The amber accent gets a darker focus ring on Light and Paper. | fixed in `7105bee` and `b37ea24`: `--color-accent-text` (dark themes 50% white, light 30% black, amber on Light and Paper 50%); the focus ring follows it; the learn pages' `	extcolor` symbols mixed 45% with the text colour (rehype step `katexColours.ts`); tests `styles/tokens.test.ts` (every theme × accent), `mixes a coloured symbol with the text colour…`, and the axe E2E |
| V6-2 | low | `styles/tokens.css`, change numbers in the watchlist, legend, results | Up and down as text on the light themes: up 3.6 (Light) and 3.4 (Paper), down 3.9 and 3.7; down on Graphite 4.4. | `--color-up-text` and `--color-down-text`, darker on Light and Paper (and down on Graphite); the candles and fills keep their colours. | fixed in `7105bee`: `--color-up-text`/`--color-down-text` (dark `#61beae`/`#f8929b`, light `#056555`/`#a92630`; they also keep 4.5:1 on the soft accent of the active watchlist row); test `styles/tokens.test.ts` |
| V6-3 | low | `styles/tokens.css`, the selected row of lists (symbol search, command palette) | Muted text on the hover surface: 4.3 (Dark), 4.4 (Midnight), 4.0 (Graphite). | Raise `--color-text-muted` a little on those three themes (5.8 → about 6.3 on the background). | fixed in `7105bee`: muted raised on every theme that missed 4.5:1 on hover or on a selected row (Dark `#9fa2a9`, Midnight `#9aa6ba`, Graphite `#aeaeb3`, Amber `#b49966`, Light `#5c5f68`, Paper `#61594b`); test `styles/tokens.test.ts` |
| V6-4 | low | the primary button's hover (Planner Run, Strategy) | White on the lighter hover blue `#497aff`: 3.8. | Darken on hover instead of lightening. | fixed in `7105bee`: `--color-accent-hover` darkens; the danger buttons too were 3.9 at rest (white on `#f23645`), now `--color-danger` (`--color-down` 80% with black, 5.7) and a darker hover; test `text on the accent and danger buttons keeps 4.5:1, at rest and on hover` |
| V6-5 | medium | `App.tsx` with the planner open | Tab walks through about 70 controls hidden under the planner (the drawing rail, the watchlist, the bottom bar) before it reaches the planner, which is last in the page: the focus disappears for a long stretch. | `inert` on the chart, the rails, the side panel and the bottom bar while the planner is open (the top toolbar stays). | fixed in `4c04795`; test `takes the controls under the planner out of the Tab order (V6-5)` |
| V6-6 | medium | `PracticeResults.tsx` | Delete removes a practice session at once (V5 note). | Decided before the round: a `ConfirmDialog` naming the session (symbol and dates). | fixed in `cf9a5d9`; test `asks before it deletes a session, naming it (V6-6)` |
| V6-7 | low | `planner/PlannerPreset.tsx` ("Delete it", the saved tax tables) | Deletes a saved table at once, no confirmation, no undo. | The same `ConfirmDialog`, naming the table. | fixed in `f3015bc`; test `asks before it deletes a saved table, naming it (V6-7)` |
| V6-8 | low | `LazyBoundary.tsx` | The message "Could not load this panel: reload the page." has no Reload button; for the learn drawer it sits in the older-page pill's place (bottom left), far from where the drawer would be. | A "Reload page" button in the message; the drawer's message in the drawer's place (the right edge). | fixed in `4c04795`; test `says a panel could not load and keeps the rest of the app` (clicks Reload page) |
| V6-9 | info | `App.tsx`, `RightSidebar.tsx` (the first opening of the planner and the Strategy tab) | A bare "Loading…" line, shown for milliseconds locally: a flash. | Show it only after 300 ms (a CSS delay), so a fast load shows nothing. | fixed in `4c04795` (`[data-late]`, visible after 300 ms); `App.test.tsx` checks the attribute |
| V6-10 | info | 1D and 5D before the symbol list arrives (V5 note) | Not silent: the click switches the interval and presses the button at once; only the zoom waits for the list (milliseconds, at start-up), then applies. | No change. | no change |
| V6-11 | low | top toolbar, range buttons, replay bar, planner "back" | Visible text missing from the accessible name (WCAG 2.5.3, for speech input): "Indicators" is named "Add indicator", "Structure" "Market structure", "Replay" "Bar replay", "Planner" "Planner: home vs market", "Alert" "Create alert", "min" "Minute intervals", "1h" "1 hour", "D" "1 day", "5D" "5 days", and others. | Worded buttons take their visible word as the name's start ("Indicators", "Structure", …; the tooltip keeps the longer text). The abbreviations (1h, D, 5D, …) keep the spoken names ("1 hour" reads better than "1h"), excluded from that axe rule with a written reason. | fixed in `36d6ce7`: words are the name (Indicators, Structure, Replay, Planner, Alert), the tooltip keeps the longer text (`IconButton`'s `tooltip`); abbreviations (1h, D, 5D, min, log, ADJ) stay named in words, the axe E2E allows them in writing; test `is named by its visible word, the tooltip keeping the longer label (V6-11)`. The axe scan also found the layout button (`Layout: Unnamed (Saved)`: axe drops a bracketed part): now `Layout: Unnamed, Saved`, `b37ea24` |
| V6-12 | low | `MarketStatus` (the dot in the watchlist and symbol card) | `aria-label` on a `span` with no role: screen readers ignore it, the market state is lost. | `role="img"`. | fixed in `ff14096`; test `names the market state to a screen reader, with the label or as the dot alone (V6-12)`. The axe scan found the same on practice's result span: `role="status"`, `b37ea24` |
| V6-13 | low | the shortcuts dialog's body, wide KaTeX formulas in learn pages | Scrollable regions the keyboard cannot reach (the command palette's list is moved by the arrows from its input: fine). | `tabIndex={0}` with a label on those two. | fixed in `fcddd75` and `b37ea24` (the formula is a `role="group"`: a bare span may not carry a name); tests `lets the keyboard scroll its list (V6-13)`, `lets the keyboard reach a formula wider than the page, and only that one (V6-13)` |
| V6-14 | low | `ResizeHandle.tsx` | The side panel's and the learn drawer's resize handles take the focus but show no ring. | The 2 px `--color-focus` ring. | no change: a false positive. The handle shows a 2 px `--color-focus` line through `::after`; the probe read only `outline` |
| V6-15 | low | `DrawingToolbar` (the tool groups' chevrons), `BottomBar` | Hit targets under the profile's 28 px: the chevrons are 12 × 14 px, the bottom bar's buttons 28 × 24 px. | The chevrons' hit area the height of their tool (32 px), the look unchanged; the bottom bar's buttons 28 px tall. | fixed in `b4656cd`: the bottom bar's buttons 28 px; a chevron's hit strip 10 × 32 px (the rail leaves 10 px beside the tool). CSS only, checked on screenshots |
| V6-16 | low | the SVG charts' tick labels (`ForecastPanel`, `ReliabilityChart` 9 px; `VolatilityCone`, `StatisticsPanel` 10 px; `EquityChart` 11 px), `SyntheticBadge` 10 px, `TradePlanHeat` 11 px, the planner's handles 11 px | Text under the profile's 12 px floor. | Raise them to 12 px (the charts' margins follow). | fixed in `d967a9c` (the coverage chart's rows 10 → 14 so its labels do not overlap). `ReliabilityChart` was a false positive: 9 user units drawn 220 px wide show at about 12.4 px (comment in its CSS). CSS only, checked on screenshots |
| V6-17 | low | `DataQualityPanel.tsx` | A daily series' range shows a clock time: "Mon 24 Dec 2001 02:00 to Fri 20 Nov 2026 02:00" (UTC midnight in the display zone). | Daily and longer series show the date only. | fixed in `a90bf5e`; test `shows a daily series by its dates, with no clock time (V6-17)` |
| V6-18 | low | the Strategy tab | At 960 the profile switch breaks "Long-term" over two lines; the leaderboard's Symbols field is about 70 px ("SPY, QQQ,"); the backtest's From and To date fields are cut ("mm/dd/") at both widths. | A field width that fits a date and a symbol list; the profile buttons without the break. | fixed in `0398267`. CSS only, checked on screenshots |
| V6-19 | info | the side tabs | Opening a tab leaves the focus on its button in the widget bar; the panel comes before the bar, so it is reached with Shift+Tab. | No change (mouse-first; the Esc and the button close it). | no change |
| V6-20 | info | the chart | The chart takes no keyboard focus: panning and zooming need the mouse (typing a ticker, Alt+R and Shift+→ do work). | No change now; a note for later. | no change; a note for later |

### Checked and clean
- **Focus:** every control in the Tab walk shows the 2 px ring; the settings, shortcuts, indicators, learn index and a
  confirmation dialog trap the focus and give it back to their opener on Esc.
- **The profile's bans:** no gradients, glass, glow or emoji; Lucide only; weights 400/500/600 only; transitions on
  tokens; `prefers-reduced-motion` honoured; no "OK", "Submit" or "Proceed".
- **Layout:** no horizontal overflow at 960 (the existing E2E), the side panel floats below 1100 px, the top toolbar
  drops its labels at 960 and keeps the icons with tooltips.
- **Destructive actions** elsewhere: watchlists, strategies, research, ideas, layouts, synthetic symbols and planner
  scenarios already confirm with the object named.

### The cleanup pipeline's review, V6 (2026-11-30)
The ponytail pass found the round's diff lean (most of `ChartArea.tsx`'s diff is the indent under the `inert`
wrapper) and changed nothing. The code review at `high` on `08996f5..HEAD` found five nits, all fixed in `fa65a90`:

| Id | Sev | Where | Finding | Fix | Status |
|---|---|---|---|---|---|
| V6-R1 | nit | `PracticeResults.tsx`, `planner/PlannerPreset.tsx` (V6-6, V6-7) | After a confirmed Delete the focus fell to the page: the dialog gave it back to a Delete button that was held (practice) or gone (the table). | The focus goes to the sessions list and to the table picker. | fixed; the V6-6 and V6-7 tests check the focus |
| V6-R2 | nit | `PracticeResults.tsx` (V6-6) | The confirmation kept the revision from the click; a reload of the list while the dialog was open made the delete fail on a conflict. | The revision is read when the user confirms. | fixed |
| V6-R3 | nit | `StrategyPanel.module.css` (V6-18) | `nowrap` in `1fr` columns: at a large text size the profile row would push out of the panel. | `minmax(0, 1fr)` and an ellipsis. | fixed |
| V6-R4 | nit | `LayoutMenu.tsx` | The comment claimed more than the name does. | The comment says what the space and the comma do. | fixed |
| V6-R5 | nit | `LazyBoundary.test.tsx` | `location` stubbed and never restored. | `vi.unstubAllGlobals()` after each test. | fixed |

`simplify` did not run: the fixes are local, and the shared confirmation is already `ConfirmDialog`.

## V7 — tests and CI (2026-11-30)

How: the backend suite four times (the usual order, then shuffled with seeds 1–3 by a local plugin, under `TZ` UTC,
Asia/Jerusalem, Pacific/Kiritimati and America/Los_Angeles); Vitest four times (the usual order, then
`--sequence.shuffle` with three seeds, the same four zones); the E2E suite three times in a row on a loaded machine.
A static scan of every test for one that asserts nothing or asserts something always true (the AST of the backend
tests; the TypeScript compiler over `src` and `e2e`). Sampled mutations by hand (no new tool): 39 in the backend
(the engine and its costs, the metrics, the mortgage, the withdrawals' tax, RSI, the EMA, the true range, the
sessions) and 9 in the frontend (the display time zone, the market hours, the chart's attribution), each run against
the module's tests, and every survivor again against the whole suite. The CI history of `main` (the jobs, their
steps and their times).

### Measurements
| What | Result |
|---|---|
| Backend, four runs (orders and zones above) | 4,322 passed in each, no failure in any order or zone; 418–480 s |
| Vitest, four runs | 1,072 each; one order-dependent test (V7-2), the same in both shuffled runs that failed |
| E2E, three runs in a row (load average about 7 on 4 cores) | 70 of 70, 70 of 70, then 69 of 70: the learn drawer's a11y scan once (V7-7) |
| E2E in CI, the last 13 runs | 66 passed in each, no test passed only on its retry |
| Mutations, backend | 39 of 39 caught by the whole suite; 34 by the module's own tests, the other 5 only by an end-to-end test (V7-3) |
| Mutations, frontend | 9 of 9 caught (a DST day, midnight as 24, the offset's sign, half-hour zones, the attribution logo, four market-hours rules) |
| Static scan | no test without an assertion; no always-true assert (the two self-comparisons check determinism and a cache on purpose) |
| CI, Windows job | 16–22 min, the critical path: setup 18 s, pyright 42 s, pytest 13 min 19 s (76 %), eslint 55 s, Vitest 106 s |
| CI, Ubuntu job and E2E | 9–14 min; 4.5–5 min |
| Backend locally | 418–480 s without coverage, 595 s with it (4,322 tests; total coverage 97 %) |
| Vitest with `pool: 'vmThreads'` (V0-4) | 58 s against 64–78 s (a loaded machine); one test fails (`location` cannot be redefined in a VM context) |

### Findings
| Id | Sev | Where | Finding | Recommendation | Status |
|---|---|---|---|---|---|
| V7-1 | medium | `.github/workflows/ci.yml` (Windows job); `tests/api/test_planner_scenarios.py:72`; `tests/unit/analysis/test_regime.py:141` | **The Windows CI has been red since 2026-11-30 07:16** (`88da737`, V4), 113 commits: every run of `main` that finished since then failed on Windows, and the rounds closed on the Linux gates. Two Windows-only failures: (1) a scenario nested 5,000 levels deep is a 400 there, not the 422 the test expects: CPython 3.13's C recursion limit is about 3,000 on Windows (10,000 on Linux), so the JSON parser gives up first (the 400 that `88da737` meant for a body past the parser); (2) the regime bootstrap's memory peak is 66.9 MB on Windows against a 64 MB bound (58.6 MB on Linux; 336 MB before the fix it guards). | (1) Test the 422 at 255 and 1,000 levels (both parse everywhere), and the 400 at 100,000 levels on every platform (the behaviour `88da737` promised, untested so far). (2) A 100 MB bound, still a third of the 336 MB it guards. And the process: a round closes on the CI result of its pushed commit, both jobs (CLAUDE.md §9 and §11: your decision). | fixed in `e0b424a` (ADR 0065): the 422 at 255 and 1,000 levels, a new test of the 400 at 100,000 levels, a 100 MB bound; and CLAUDE.md §9 (your decision): a round closes on the CI run of its pushed commit, every job green (`63ec40a`) |
| V7-2 | low | `frontend/src/App.test.tsx:72` | Order-dependent: "loads the planner with its first visit" expects the lazy fallback, but once any earlier test in the file opened the planner, `React.lazy` keeps the loaded module and no fallback shows. It fails in 4 of 6 shuffled orders (seeds 1, 2, 3, 22); passes in the file's own order. | Load `App` (and the store it drives) from fresh modules in that test, so it holds in any order. Shuffle Vitest's order permanently (`sequence.shuffle`, the seed printed on a failure), so an order dependency shows up when it is written. | fixed in `6447816`, `e3448eb` (ADR 0065): the test has a file of its own (`AppLazy.test.tsx`), Vitest shuffles every run (the seed printed); 4 of 4 failing seeds pass |
| V7-3 | low | `app/backtest/engine.py:133,524,527`; `app/planner/withdraw.py` (`_leaves`); `app/data/sessions.py` (`session_offsets`) | Every mutation is caught by the whole suite, but 5 only by an end-to-end test: the backtest's golden model (a sale price allowed below zero, a gap exactly at the stop not taken as a gap, ruin only below zero, the carried loss ignored in a withdrawal's tax) and `test_synthetic`'s 4h and weekly bars (the session offsets in UTC). Their own module's tests pass, so a failure there says *that* the engine differs, not *where*. | A directed test for each (a hand vector at the boundary: a price that slips past zero, a gap open exactly at the stop, equity exactly zero, a carried loss larger than the gain, an exchange's offset in DST). No change to the code or its numbers. | fixed in `433fd75` (ADR 0065): five directed tests, each failing on its mutation |
| V7-4 | low | 9 property tests (`test_holdout.py`, `data/test_intraday.py`, `data/test_adjust_resample.py`, `data/test_models.py`, `analysis/test_transforms.py`) | They run with Hypothesis's default deadline of 200 ms an example; the other 63 set `deadline=None` by hand. On a slow Windows runner a 4h resample over 300 examples can cross it: a `DeadlineExceeded` that is not a bug. Not seen in CI yet. | One Hypothesis profile in `tests/conftest.py` with `deadline=None` for every test. | fixed in `e0b424a` (ADR 0065): a `chartlab` profile with `deadline=None` in `tests/conftest.py` |
| V7-5 | low | `tests/unit/data/test_bar_service_alpaca.py:656` | "calls 1s bars stale after a minute" checks only the stale side: a status that is always stale passes. | Check that the series is fresh before the minute is up. | fixed in `433fd75`: fresh at 30 s, stale at 120 s; an always-stale status now fails it |
| V7-6 | medium | CI | A run takes 16–22 min, set by the Windows job, of which pytest is 13 min. The coverage (`--cov`) runs on both systems and costs about a third of pytest's time (418 s without, about 600 s with); the report is read on Ubuntu only. | (a) No coverage in `test.ps1` (Windows CI and your machine), kept in `test.sh` (Ubuntu): about 4 min less. (b) `pytest-xdist` (a new dev-only tool: your decision): about 3× faster on CI's 4 cores, the scoreboard file written once. | (a) fixed in `6447816` (ADR 0065): `test.ps1` without coverage (595 s with it, 418–480 s without); (b) not taken (your decision) |
| V7-7 | low | `frontend/src/components/LearnPage.tsx:107` (V6-13); `e2e/a11y.spec.ts:72` | A timing flake, and a real a11y gap behind it: a display formula wider than the page is made focusable when the page loads and when the article resizes. KaTeX's fonts load after that first pass, so a formula that widens with them, while the article keeps its size, stays out of the keyboard's reach. axe then reports `scrollable-region-focusable` (`.katex-display:nth-child(13)` in the learn drawer); 1 of 3 local runs, not yet in CI. | Mark the formulas again once `document.fonts.ready` resolves, and observe each formula with the `ResizeObserver`, not only the article. A unit test that widens a formula without resizing the article fails before the fix. | fixed in `792d345`, `e3448eb` (ADR 0065): re-marked on each `loadingdone` of `document.fonts`; observing each formula was dropped (its box does not resize when its content widens); a test that fails without it |
| V7-8 | medium | `app/backtest/engine.py` (`units_for`), `tests/golden/backtest_model.py` | The backtest engine and its golden model disagreed on a case Hypothesis finds now and then: `--hypothesis-seed=1` reproduced it on every run, before this round too (`7251884`); the E0 session met it as well. The cause is in both: whole-unit sizing floors `money / price`, and `v * p / p` can round to just below `v` (3 units at 101.20628148841635 gave 2.9999999999999996, so 2 units), in about 4.6 % of prices. The two sides compute the fill an ulp apart, so they lost the unit on different cases. | A ratio within 1e-12 of a whole number counts as that number, in the engine and the golden model alike (the user left the choice to me, 2026-11-30). A directed test buys 3 units at that price. | fixed |
| V0-4 | low | `frontend/vite.config.ts` | jsdom created once a test file (V0). | Measured: `vmThreads` saves about 10 % of Vitest's 1–2 min and breaks a `location` stub; not worth it. | closed, no change (your decision) |
| V0-6 | low | coverage | The gaps of V0. Since then: `useWatchlistEditor.ts` (44 %), `drawings/render.ts`, `AnimatedBackdrop.tsx`, `forecastLayer.ts` (canvas, E2E only) still have no test file of their own. | Tests for `useWatchlistEditor.ts`: saves in order, each on the revision the last one returned, and a 409 that shows the other window's version (the logic the watchlist's data rests on). The rest stays as is: `scoreboard.py`'s untested half is its command line, which calls Yahoo and Alpaca; the canvas files are drawn in E2E. | fixed in `2eb10e1`: `useWatchlistEditor.test.tsx` (the save queue and its revisions, a 409); each of 4 mutations of the hook fails it |

## V8 — docs and scripts (2026-11-30)

How: `README.md`, `docs/ARCHITECTURE.md` (checked line by line against the code), `docs/ROADMAP.md`, the ADR index and
every ADR's status against the later ADRs that changed it, the relative links of every Markdown file, `CLAUDE.md`
(by hand: no `prompt-audit` tool is available here), and every script in `scripts/` (PowerShell against its bash
twin, error handling, the Smart App Control rule, line endings and encoding). PowerShell itself cannot run here: what
only Windows can show is checked in the Windows CI or listed for the user.

### Findings
| Id | Sev | Where | Finding | Recommendation | Status |
|---|---|---|---|---|---|
| V8-1 | medium | `docs/ARCHITECTURE.md` | Says it "reflects the code at the end of Phase 1" and mostly does: the diagram's routers are 9 of 36; Phase 4 is drawn as a later phase; `app.db` lists 4 of its 12 stores; no `backtest/`, `assistant/`, `planner/` or `macro/` rows, nor `src/planner`; "35 registered specs" (39); §4, given as the full API, misses about 35 endpoints (strategies, backtest, research, ideas, evaluate, watchlist runs, practice, leaderboard, assistant) and `10m`, `extended`; the base intervals miss `1s` (and the spread tables, Alpaca's bucket of 190 a minute); §10 knows neither the Host and Origin check, the ±1e15 numbers nor the 2 GB cap (ADR 0056). The rate limits, lookbacks, refresh tails and live limits it gives are right. | Bring it to the code: the header, the diagram, the module tables, the bases and the cache, the errors, §10. §4 lists the routers and their prefixes, and names the generated OpenAPI (`/api/docs`, `frontend/src/api/openapi.json`) as the full contract, so it cannot fall behind again. | fixed in `20c71af`: refreshed against the code; §4 lists the 36 routers and points to the OpenAPI schema |
| V8-2 | low | `docs/adr/README.md`, ADR status lines | The index lacks ADRs 0050 and 0051. Its status column says "Accepted" for ADRs whose files say "amended" (0001, 0004–0007). The Review 3 ADRs changed earlier decisions that carry no mark: 0053 replaced the 20,000-bar limit of 0036 and 0043 (it says "supersedes") and changed 0037 (a ruin's returns), 0041 and 0047 (the luck window) and 0050 (the trades counted, the walk); 0054 changed 0037 (the CAGR), 0041 and 0044 (a week's year), 0050 (windows at midnight) and 0051 (the opening range); 0057 changed 0019 (a timed deposit); 0058 changed 0011 (a year of intervals) and 0051 (the regular open); 0059 changed 0052 and 0055 (seconds on the clock); 0063 changed 0015 (text tokens). No ADR is replaced whole. | Add 0050 and 0051; the status column and each changed ADR's status line say "Accepted; amended by ADR 00xx (what)". The ADRs' text stays as accepted. | fixed in `12e2777`: 0050 and 0051 listed; 13 ADRs "amended by" the later ones |
| V8-3 | low | `docs/ROADMAP.md:33`; `README.md:7` | Phase A's row in the table still says "planned … A0 is a gate" (its heading was set to done on 2026-11-30); the README's status line (2026-11-29) says Phase A is in progress and names neither Review 3 nor the planned Phase E. | The row: done; the README status as of today. | fixed in `12e2777`: the PA row done; README's status of 2026-11-30 |
| V8-4 | low | `README.md` | The Linux quick start clones `<repo-url>` (the Windows one has the address); the scoreboard command `uv run python -m pytest tests/golden` runs from `backend/` but does not say so. | The address; `cd backend` before the command. | fixed in `12e2777` |
| V8-5 | medium | `scripts/update.ps1`, `scripts/update.sh` | A failed install is not tried again. The libraries are reinstalled only when this pull changed a lock file (or the folder is missing). When `uv sync` or `npm ci` fails (on Windows: a file in `.venv` held open by the collector's task or the antivirus), the next start sees nothing new and runs the old libraries with the new code: an import error at start, or worse, old behaviour, until the user runs `setup.ps1`. | A stamp of the lock files' hash written after each successful install (`backend/.venv/.chartlab-lock`, `frontend/node_modules/.chartlab-lock`); install when it differs. A test that fails first: the CI case "a failed install runs again" (PowerShell) and its bash twin. | fixed in `b319345`, `e3448eb` (ADR 0065): a stamp of the lock files' hashes (`.chartlab-lock`, one format in both shells), written on success only; CI checks the retry in both shells. The first start after the update reinstalls once (no stamp yet) |
| V8-6 | low | `scripts/collect-intraday.ps1` | The scheduled collector's log is hard to read and misses a crash: Windows PowerShell 5.1's `Tee-Object -Append` writes UTF-16 after `Add-Content`'s ANSI header (a mixed file), and a Python traceback goes to stderr, which the hidden task window drops: the log shows only the date line. | Write the log as UTF-8 with stderr merged into it (inside a `Continue` error preference, as 5.1 turns native stderr into errors), and keep the exit code. A Windows CI step runs it once with `OFFLINE=1` and once with a crash, and checks the log. | fixed in `b319345`, `e3448eb` (ADR 0065): a UTF-8 log with stderr, Python in UTF-8 mode; a Windows CI step checks it |
| V8-7 | low | `scripts/lint.ps1` | Ignores a failing step and prints "Done" (its bash twin stops at the first failure). | Name the failed steps and exit 1. | fixed in `b319345`: exits 1 and names the steps to fix by hand |
| V8-8 | low | `CLAUDE.md` (each change only with your approval) | (a) No rule makes a round check the CI of its pushed commit (V7-1 ran red for 113 commits). (b) §9 says one round a session; you ask for two or three (V5a–V5c, V7+V8). (c) §2 lists the phases as R0–R7 and P2–P5; H, J, K, A and Review 3 are missing (it points to `HANDOFF.md` for the current one anyway). (d) §9 gives the round's end twice, in two orders (the pipeline's "run the suite, commit, push" and "End: … commit; run the cleanup pipeline; demo"). (e) "fetch and merge `origin/main` before a push" (a parallel session) is only in `HANDOFF.md`, whose standing rules otherwise repeat CLAUDE.md (language, Git, the pipeline, Smart App Control), read twice each session. | (a) §9 End and §11: the pushed commit's CI green on both jobs, or its failure registered. (b) "One round per session unless the user asks for more." (c) Point to `docs/ROADMAP.md` instead of the list. (d) One ordered list. (e) Move the fetch-and-merge rule into §9 Git and keep in `HANDOFF.md` only what CLAUDE.md does not say (the ADR 0056 API rules). | fixed in `63ec40a` (all approved): (a) the CI check in the end of a round, (b) rounds per session as the user decides, (c) phases in the roadmap, (d) one ordered end of a round, (e) fetch and merge in CLAUDE.md; HANDOFF keeps only the rules CLAUDE.md lacks |

### Checked and clean
- **Smart App Control:** every Python tool runs as `uv run python -m …` (scripts, CI, E2E's backend, `CLAUDE.md`);
  `uv run python <script>` runs the venv's `python.exe`, which the rule allows.
- **PowerShell files:** all CRLF and ASCII only (Windows PowerShell 5.1); the CI parses each one.
- **Twins:** `setup`, `test` (the same 9 gates), `gen-api`, `dev` and `update` (the same move to `main`, the same
  rules) match their bash versions; `dev.ps1`'s wait, error window and stop are sound.
- **Links:** no broken relative link in any Markdown file (the `learn:` and `glossary:` links are the app's own).
- **README:** the feature list matches the app (39 indicators, the data sources, the Claude data rules).
