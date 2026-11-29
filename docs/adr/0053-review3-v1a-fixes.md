# ADR 0053 — Review 3, V1a fixes: the whole history, the luck window, a ruin's returns, the trades counted, a faster forecast

- Status: Accepted (2026-11-29)

## Context
Review 3 (`docs/REVIEW3.md`) found five issues in the backtester, V1a-1 to V1a-5. Four of them change numbers or
what a run reads, so the user chose each fix (2026-11-29):
- **V1a-1:** the whole history everywhere, with a cap.
- **V1a-2:** shuffle only the days traded (no open choice: the check was wrong).
- **V1a-3:** keep a ruin's debt, and define the returns once.
- **V1a-4:** count only real exits.
- **V1a-5:** a forecast built once per symbol and window in a leaderboard, and an incremental fit, its tolerance
  stated here.

## Decision
- **V1a-1, the history loaded.**
  - **The limit:** `HISTORY_LIMIT` (`app/api/strategies.py`) goes from 20,000 to **250,000 bars per interval** on
    every strategy path: backtest, signals, evaluate, research, ideas and the leaderboard.
  - **Why 250,000:** it holds a century of days, and Alpaca's 5m bars since 2016 (about 19,700 a year) until
    mid-2028. After that a load keeps its newest 250,000 bars.
  - **What it bounds:** the memory of a leaderboard of up to 20 symbols.
  - **Long histories in the leaderboard:** the leaderboard's own cut (`LONG = 20,000`, `WARM = 5,000`) now runs. A
    longer history trades each span from 5,000 bars before it.
  - **Supersedes:** the "20,000 at most" of ADR 0036 and ADR 0043.
- **V1a-2, the luck check's copies.**
  - **What a copy shuffles:** only the days the run traded. The days before the run's first bar are kept as they are,
    as a warm-up (`shuffled(..., first)`).
  - **Where it starts:** the copy starts from the last real close before the first day traded.
  - **Effect:** a copy compares the strategy with the same days in another order, not with blocks of other years
    that have another drift.
- **V1a-3, a ruin.**
  - **The debt is kept:** an equity can still end below 0 (a short gapping through its stop) and stays flat after
    the ruin.
  - **One returns function:** `metrics.bar_returns` returns 0 for every bar after an equity at 0 or below. The
    metrics, the PSR, the DSR and the bootstraps all read it, so they all see one series.
  - **The only number that moves:** an equity ruined at exactly 0. Before, the metrics read its returns as `NaN`
    (no volatility), while the DSR read them as 0.
- **V1a-4, the trades a minimum counts.**
  - **The rule:** `holdout.decided` counts the trades the strategy's own rules closed. That is an exit, a stop, a
    target, a time stop or a session's end.
  - **Not counted:** a close at the end of a walk-forward window (`end`), because it only cuts the stitched run there.
  - **The leaderboard's minimum** (30) and its row's `trades` read this count.
  - **A walk-forward's warning** reads this count too, plus one trade if a position is still open at the last bar:
    its last window ends there, as a backtest's does.
- **V1a-5, the HAR forecast that volatility sizing reads (`sizing.har_volatility`).**
  - **The fit:** each refit solves the same least squares as `har_fit` from running sums $X^\top X$ and $X^\top y$,
    because a refit only adds rows. Each refit is then a 4×4 solve plus one pass for the smearing term, not a fresh
    `lstsq` over every row so far.
  - **Conditioning:** the feature columns are centred at the first usable row, so $X^\top X$ stays well conditioned.
    This moves neither the slopes nor the fitted values. When the condition number of $X^\top X$ is still 1e4 or
    more (nearly collinear features), the refit falls back to the least squares on the rows themselves, as `har_fit`:
    the solve's error is about the condition number times the machine epsilon. No synthetic scenario reaches it.
  - **Tolerance:** **`rtol = 1e-12`** against the old loop, which is kept as the test's golden model. The measured
    worst case is 1.1e-13, over every synthetic scenario, daily and hourly.
  - **The leaderboard's walk:** it runs the symbols outer and the points inner (it was the reverse). The forecast a
    volatility sizing reads is then built once per symbol and window, from the cache of 8 frames. Before, from 9
    symbols on, every point rebuilt every symbol's forecast. The choice, the scores and the trials are unchanged: each
    symbol's Sharpes are recorded in the same order.
  - **No larger cache:** a cache keeps its frames alive between requests, and a frame can now hold 250,000 bars.
  - **The watchlist:** a watchlist's risk parity reads the forecast its volatility sizing already computed
    (`market.vol`). A watchlist can hold up to 200 symbols, far more than the cache.

## Consequences
- **Runtime of a Day leaderboard:** on eight years of 5m bars it now walks the whole span, not the newest year. ADR
  0051 had assumed the whole span. Measured on ten symbols and 20 points, one family:
  - **Time:** 140 s, against 13 s on the newest year.
  - **Memory:** 519 MB at its peak.
- **Speed of the forecast:**
  - On 20,000 bars it takes 0.08 s, against 1.2–1.8 s before.
  - On 157,000 bars it takes about 3.6 s. The smearing pass remains of order n² and is cached once per frame.
  - A volatility-sized luck check computes the forecast for each of its 50 copies, so it gains the same factor.
- **What moves:**
  - A backtest's numbers on a history longer than 20,000 bars. Before, they were computed on the newest 20,000 only.
  - A luck check's share.
  - A leaderboard row's trade count, and each symbol's (a new `trades` field; a row saved before shows its old count).
  - A walk-forward's "too few trades" warning.
  - Volatility-sized runs, by under 1e-12 relative.
- **What does not move:**
  - No indicator.
  - No default.
  - No golden model of an indicator.
