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
| V0-1 | medium | V4 | `app/main.py` (lifespan) | The app's lifespan never calls `close_stores`: 6,282 sqlite `ResourceWarning`s in one test run (connections left to the garbage collector). Only `openapi_export` and `test_synthetic` close them. | open |
| V0-2 | low | V2 | `app/analysis/forecast.py`, `app/indicators/hv.py` | `RuntimeWarning`s (divide / invalid value) in the tests: either expected and silenced locally, or a bug. | open |
| V0-3 | low | V5a | `frontend/src` | One 1.5 MB chunk over Vite's 500 kB warning: the Planner, the learn pages (KaTeX) and the Phase 4 screens could load on demand. A local app, so first-load time is the only cost. | open |
| V0-4 | low | V7 | `frontend/vite.config.ts` | jsdom is created 134 times, 37 % of the Vitest time (69 s of tracked time); `pool: 'vmThreads'` keeps per-file isolation and creates it once a worker. | open |
| V0-5 | low | V5a | `frontend/src` (knip) | Unused exports (hooks and `parse*` helpers) and many exported types used only in their own file; one false positive (an unused file that is an entry). | open |
| V0-6 | low | V7 | coverage | Backend: `app/data/scoreboard.py` 46 %, `app/analysis/risk.py` 90 %, `app/data/quality.py` and `collect.py` 91 %, the leaderboard (api and core) 92 %, `app/api/evaluate.py` 94 %. Frontend: `drawings/render.ts` 1 %, `components/AnimatedBackdrop.tsx` 3 %, `chart/forecastLayer.ts` 14 % (canvas code, covered by e2e only), `useWatchlistEditor.ts` 44 %, `DrawingSettingsPanel.tsx` 54 %, `StrategyPanel.tsx` 69 %, `ChartEngine.ts` 73 %. | open |
| V0-7 | info | — | `HANDOFF.md` | 2,906 lines, read at the start of every session. Shortening it and moving the old logs to `docs/history/` waits for the user (open decision 4). | decision |

## V1a — the backtest core (2026-11-29)

Read: `app/backtest` (engine, costs, sizing, metrics, evaluation, portfolio, research, leaderboard, families,
python_loader), `app/api` (backtest, evaluate, research, ideas, watchlist runs, practice, leaderboard, trials,
strategies) and their ADRs (0036–0051). Each finding below was reproduced with a script unless it says otherwise.

### Findings
| Id | Sev | Where | Finding | Proposed fix | Status |
|---|---|---|---|---|---|
| V1a-1 | high | `app/api/strategies.py:35,281`; `app/data/bar_service.py` `_window` | `HISTORY_LIMIT = 20_000` keeps only the newest 20,000 bars on **every** strategy path (backtest, signals, evaluate, research, ideas, leaderboard). With Alpaca's 5m bars since 2016 (157,248 bars in 8 years) a Day run sees 0.99 years: the Day leaderboard gets 6 windows and a 0.30-year holdout, against ADR 0051 ("since 2016"); its `LONG`/`WARM` cut (`backtest/leaderboard.py:55,257`) never runs in production; 1h (Swing) reaches the limit in 2027. The comment ("Yahoo keeps ~2 years of hours") predates Alpaca. The tests build `IndicatorSource` directly and miss it. | A limit per interval (or none for intraday, with the leaderboard's `LONG` cut doing its job); measure the memory on 10–20 symbols. | fixed in `707c5b5`: 250,000 bars per interval (ADR 0053); test `test_a_long_intraday_history_is_loaded_whole_and_cut_before_each_span` (20,000 bars loaded before, 31,200 after) |
| V1a-2 | high | `app/api/research.py:157-191` (`_luck`) | The luck check shuffles the **whole** daily history but both the real run and the copies trade from `start`: each copy's window holds blocks of other years, with another drift, so "beat X % of the shuffled copies" measures the window against the rest of the history. Repro: a skill-free "always long" on a walk with a drift in its last third, started at bar 2,000 of 3,000: `better_than = 1.0`; from bar 0: 0.28. The same mismatch for W1/M1 when the daily history is over 20,000 bars. | Keep the bars before `start` as they are (warm-up) and permute blocks only inside the traded window, from the last close before it. | fixed in `707c5b5`: a copy shuffles the days traded only (ADR 0053); test `test_the_luck_check_shuffles_only_the_days_traded` (the copies spread by 0.88 before, under 0.05 after) |
| V1a-3 | medium | `app/backtest/engine.py:487-498`; `metrics.py:76-80`; `evaluation.py:44-49` | A ruin (a short gapping through its stop) leaves the equity **negative** (repro: −50,175 on 100,000, a −150 % return, max drawdown below −100 %). `metrics.compute` and `evaluation.bar_returns` (PSR, DSR, bootstraps) computed the returns in two places. *Corrected while fixing:* they differ only for an equity ruined at exactly 0 (the metrics read 0/0 as `NaN`, no volatility; the DSR read 0); after a negative ruin both read 0, since the curve is flat. | Either floor the equity at 0 (limited liability: the account is closed) or keep the debt and define the returns once for both. Changes numbers: an ADR. | fixed in `707c5b5`: the debt kept, one `metrics.bar_returns` for the metrics and the DSR (ADR 0053); test `test_an_equity_ruined_at_exactly_zero_has_its_returns` (no volatility before) |
| V1a-4 | medium | `app/api/leaderboard.py:298,325`; `backtest/leaderboard.py:245`; `engine.py:543-546` | `MIN_TRADES` (30) counts the forced close at the end of every window (`reason == "end"`). Long-term, 10 symbols, defaults: `weekly_breakout` counts 60 trades of which 49 are `end` (11 real exits) and passes the threshold. | Count only `reason != "end"` (plus one for a position still open at the end of the last window). | fixed in `707c5b5`: `holdout.decided` counts the strategy's own exits (ADR 0053); test `test_a_close_at_a_windows_end_is_not_counted_among_the_trades` (12 trades counted before, 6 after) |
| V1a-5 | medium | `app/backtest/sizing.py:28-45`; `backtest/leaderboard.py:189-212`; `api/research.py`; `api/watchlist_runs.py:117-121` | `har_volatility` refits `lstsq` every 20 bars over all rows so far (about n²: 1.25 s at 20k bars) and its `lru_cache(maxsize=8)` misses: on 9+ leaderboard symbols (points outer, symbols inner) it is recomputed at every point (8 symbols: 2.4 s a symbol; 9: 7.3 s); every luck copy is a new frame (about 73 s for a volatility-sized research); a watchlist run with risk parity or volatility sizing computes it once or twice per symbol. | An incremental fit (running XᵀX, Xᵀy; a 4×4 solve at each refit; results move by ~1e-12, stated in an ADR), and reuse `market.vol` in `_portfolio`. | fixed in `707c5b5`: running sums on centred columns, 1e-12 against the old loop (ADR 0053), the leaderboard walks the symbols outer (code-review: a cache of 32 would keep 32 frames of up to 250,000 bars alive), `market.vol` in the watchlist; tests `test_each_windows_forecast_is_computed_once_over_many_symbols` (108 computations of 54 frames before), `test_a_volatility_sized_risk_parity_reads_the_forecast_the_run_sized_by`, `test_the_forecast_matches_its_golden_model`; 20,000 bars 0.08 s (1.2–1.8 s before) |
| V1a-6 | low | `app/backtest/families.py:367-373`; `app/indicators/opening_range.py:33-35` | `opening_range_breakout` uses `crosses_above`, but the range is `NaN` on its own last bar, so a close above the range on the **first** bar after it never fires (30 of 250 test sessions; in 5 of them no long entry at all that session). | Publish the range on its last bar (still causal), or test `gt` on the first bar after it. Changes the indicator's values: the user decides. | decision |
| V1a-7 | low | `app/backtest/leaderboard.py:81-96` | The windows and the holdout begin at raw calendar seconds, so on intraday bars some begin mid-session (e.g. 2025-06-03 19:00 UTC): an exit and a new entry inside one day, and the daily trade cap restarts mid-session. No leak. | Round `begin` and the holdout's start down to midnight UTC. | open |
| V1a-8 | low | `app/backtest/metrics.py:87`; `market.py:109` | The CAGR divides `N` bar returns (from the capital, B3) by the years from the first bar's time to the last, which span `N − 1` bars: one bar too few years. 0.02 % on 25 years of days, 2 % on one year of weeks (a walk-forward window). | `years` over `N` bars (one bar's length added), or the span from the first bar's open. Changes numbers: an ADR. | decision |
| V1a-9 | low | `app/api/research.py:64,195-207` | `/research/run` inherits `cursor` from `BacktestRequest` and ignores it (uses every bar after the cursor). The frontend never sends it today. Not reproduced (no caller). | Reject `cursor` there, or cut at it as `/backtest` does. | open |
| V1a-10 | low | `app/api/research.py:96`; `backtest/research.py:474-475` | The cost sweep changes only the commission; slippage, per-unit, per-fill and borrow stay. "It was not profitable even without costs" is then wrong when other costs are set. | "even without commission (the other costs kept)" when any is set. | open |
| V1a-11 | low | `app/backtest/research.py:160`; `api/research.py:233` | Year and month rows key a weekly bar by its first trading day, so the week of Mon 2024-12-30 (closing Fri 2025-01-03) closes 2024. Up to 4 trading days at each boundary, in the strategy and buy-and-hold alike. Not reproduced (from the code). | Key a W1 bar by its last daily date. | open |
| V1a-12 | low | `app/api/evaluate.py:301-302,322-350` | When no point of a sweep has the metric (all `None`, score −inf), the first point is still saved as an idea, "the best Sharpe of the N points". | No idea when the best score is not finite (a warning instead). | open |
| V1a-13 | low | `app/backtest/signals.py:79` (`align_context`) | A monthly (or weekly) context bar is used from the first decision bar whose *time* is after its period, so on weekly decision bars a month becomes known up to a week late. Safe (no lookahead), only late. Not reproduced (from the code). | Use the decision bar's close time against the period's end. | open |
| V1a-14 | low | `tests/unit/test_evaluation.py` | PBO has three directed tests and no independent model (all `C(10,5)` splits enumerated in a scalar loop); the bootstraps are tested as reproducible and bounded only (no check of their mean, or of the stationary bootstrap's mean block length). | A golden PBO and distribution checks for the bootstraps. | open |
| V1a-15 | info | `app/api/evaluate.py:524`; `api/trials.py`; `api/leaderboard.py:582` | Design question, conservative: a walk-forward records each (point, window) as its own trial, and the leaderboard each (configuration, window). The DSR's N then counts overlapping in-sample windows, and V mixes the windows' regimes, so the DSR deflates more than Bailey and López de Prado's model (the only choice made on out-of-sample data is between rows). Documented in ADR 0047. | Count a configuration once per run (its Sharpe over the windows), or keep the conservative count. | decision |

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
