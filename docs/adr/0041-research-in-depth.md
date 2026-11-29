# ADR 0041 — Research in depth on a backtest (C2)

- Status: Accepted (2026-11-28)

## Context
A backtest gives one number per metric. The user wants to know whether it holds (`docs/PHASE4_PLAN.md`, C2): by
year, at other costs, with the strategy's numbers moved, on other symbols, by market regime, and against luck, with
a summary that never promises, Claude's reading as an option, and research saved to reopen. The user's answers
before C2 (2026-11-28): a Research button after a backtest; each number moved by ±10 %, ±25 % and ±50 %, one at a
time, all counted; 50 shuffled copies; the watchlist open in the app, cached bars only; Claude's reading in English;
costs 0, the backtest's, twice and four times it; a research list of its own; the Day profile without a luck check.

## Decision
- **One run, shared** (`app/backtest/runs.py`): the engine from a first bar and the metrics of the strategy and of
  buy-and-hold, taken out of `POST /api/backtest` (its answers are unchanged), so the research runs it many times
  without HTTP. `evaluate` keeps its indicator source, which now also keeps the outputs it computed on the decision
  bars (handed out as copies): the variations recompute only the indicator they move (a heavy
  `regime` filter: 11.7 s to 7.1 s). `BarService.cache_only()` is the same service without its
  providers: it serves the cache and never downloads.
- **`POST /api/research/run`** (`app/api/research.py`), the backtest request plus the watchlist's symbols:
  - **Years:** the run's equity at each year's last close against the previous year's (the capital for the first
    year), for the strategy and buy-and-hold; trades by the year they were entered; no return after a ruin.
  - **Costs:** the same signals at 0, 1, 2 and 4 times the cost (of 0.05 % for a run without costs); the break-even cost by linear interpolation where the
    total return reaches zero (0: not profitable even without commission, the other costs kept since ADR 0054; none:
    profitable at the highest).
  - **Variations** (`app/backtest/research.py`): every number of the strategy (an indicator's `int` or `float`
    parameter that applies, a threshold of `gt`, `lt` or a cross, an exit level, the time stop, the trade cap, a
    Python file's parameters) moved by each step, rounded for integers, clamped to its range; a value already tried is
    not run again; a value an indicator rejects is not counted. `eq` and `in` (the calendar) and zero thresholds are not
    moved.
  - **Watchlist:** the same strategy on each other symbol, from cached bars; a symbol without them is listed as skipped.
  - **Regimes:** each trade under the `regime` indicator (Variance Ratio test, 252 bars; the Regime tab's labels:
    trend, random, reversion) at the bar its entry was decided on (the one before the fill, or its own for a fill
    at its close: what was known), with the share of the bars in each regime.
  - **Luck:** the strategy on 50 shuffled copies of the symbol's daily bars (ADR 0034: 21-day blocks, seeds 0 to 49,
    so the same request gives the same copies), resampled to the decision interval and its context; the share of
    copies whose total return is below the run's (ties count half). Minute bars (the Day profile) have no copies yet:
    a note says so.
  - **Summary:** fixed sentences from the numbers (the past tense, no promise), ending with the note that walk-forward
    testing and the corrections for the variations tried come with B4.
- **`POST /api/research/explain`:** Claude's reading in English (the model and effort chosen in the tab), from the
  rules and the research's numbers (the fifty copies' returns left out: the share says it); plain text, at most about
  250 words, no prediction and no advice. The Claude helpers of C1 moved to `app/assistant/claude.py` (models,
  errors, the call, tokens and cost) and serve both.
- **Saved research** (`DocumentStore("research")`, `GET/PUT/DELETE /api/research/{name}`, `GET /api/research`): the
  request (with a copy of the strategy), the result and Claude's reading, reopened without running again.
- **In the tab:** "Research" under a backtest's results; the summary, tables by year, cost, variations (all listed
  under a disclosure), watchlist and regime, the luck check as a histogram (one series in the accent colour, ten bins,
  this run marked, a tooltip per bin and the same counts as a table), "Explain in words", "Save research"; and "Saved
  research" to reopen or delete one (a reading made later is saved with it).
- **Tests:** hand vectors for the years, the break-even cost, the variations (rounding, clamping, a value tried once,
  a switched-off parameter, a Python file), the regimes and the luck share; a calibration test (on random walks the
  real order is one more shuffle, so the luck share is uniform: mean near 1/2, no pile at either end); the API on the
  e2e universe (the run equals the backtest, the years chain, costs, variations, a watchlist with a cached, an
  uncached and an unknown symbol, regimes, 50 copies, reproducible), the Day note, saving, and the explanation through
  a mocked transport; Vitest and an E2E.

## Consequences
- + A result can be judged against its costs, its neighbours, other symbols, regimes and luck in one click, and kept.
- + Every variation is counted and shown, the input B4's Deflated Sharpe needs.
- − Tens of runs: seconds on daily bars (about 1 to 7 s measured), more for a Python file (its lookahead check runs
  each time).
- − The luck check keeps patterns shorter than 21 days and breaks longer ones: a long-trend strategy looks better
  against the copies than a short-term one. The tab says what the copies are.
- − Watchlist symbols never opened in the app are skipped (no download); a synthetic shuffled copy in the watchlist
  still reads its source's daily bars, which may refresh them.
