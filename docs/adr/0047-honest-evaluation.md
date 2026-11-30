# ADR 0047 — Honest evaluation: sweeps, walk-forward, the luck check and the trials of each set of rules (B4)

- Status: Accepted (2026-11-29)

## Context
B4 of `docs/PHASE4_PLAN.md`: a parameter sweep with the flatness of its best point, walk-forward optimisation that
stitches the out-of-sample windows, luck against skill (bootstraps of trades and returns, the Deflated Sharpe Ratio
for the variants tried, the probability of backtest overfitting by CSCV), breakdowns by volatility, and a check that
the tool itself is calibrated on random walks. The count of variants tried must be tracked automatically. The user's
answers before B4 (2026-11-29) are in the plan: an Evaluate section under the backtest with its results as tabs of
B2's panel, the chosen point saved as an Idea with its trial count; the user picks each number's range and step (400
points at most); the metric chosen (Sharpe by default; net annual return, Calmar, net profit); rolling windows of 3
years in sample and 1 out (anchored on request, the lengths editable); a persistent trial counter per set of rules
and symbol counting sweep and walk-forward points, C2's variations and C3's ideas; PBO by CSCV with 10 blocks; a
bootstrap of the trades and of the returns, 1,000 draws each; C3's 70/30 split stays and its cards get a
Walk-forward button; "the same rules" is their structure without the numbers (a Python file by its name); a
volatility-tercile table in C2's research; walk-forward capped at 100 points, every point of every window counted.

## Decision
- **The statistics** (`app/backtest/evaluation.py`, pure): bar returns from the capital (0 after a ruin); the per-bar
  Sharpe, skew and kurtosis; PSR(:math:`SR^*`) and the Deflated Sharpe (Bailey and López de Prado) with the expected
  best Sharpe of :math:`N` trials whose per-bar Sharpes vary by :math:`V` (`statistics.NormalDist`, no scipy);
  PBO by CSCV (the bars in 10 blocks in order, every half as in-sample, the in-sample best's out-of-sample rank
  :math:`\omega`, :math:`\lambda = \ln(\omega/(1-\omega))`, PBO the share with :math:`\lambda < 0`; ties share
  their ranks, and a rank at the median is no evidence either way; per-block sums make the 252 combinations cheap); the trade bootstrap (with replacement) and the
  stationary block bootstrap of the bar returns (Politis and Romano, blocks of a month on average, wrapping), 1,000
  draws in chunks of 100 from seed 0: the 5/50/95 % points of the net annual return, the total return and the
  deepest drawdown, and the share that lost money.
- **The trials** (`app/api/trials.py`, `DocumentStore("trials")`): one document per (rules without their numbers,
  symbol) — `research.structure_key` nulls every number a variation moves (a zero threshold too) and reduces the
  size to its kind (and whether it is capped), after filling in the defaults (the indicators' and the file's
  parameters, the trade cap): one configuration however it was written; a Python file keeps its name. Each configuration (`structure_key`'s full hash and the
  interval) is stored with its annual Sharpe; a configuration counts once (a walk-forward's once in each window, as
  the user asked: every point of every window). Written by `/api/backtest`, C2's research (the run and each
  variation), C3's in-sample runs of each idea, every sweep point and every walk-forward window's points; read back
  as the count and the population variance of the Sharpes (per bar: divided by the bars a year) for the DSR.
  A revision conflict is retried until the save goes through (each conflict is another request's save).
- **`/api/evaluate/numbers`**: the numbers a sweep may move (C2's `numbers`, with their path in the strategy's JSON).
- **`/api/evaluate/sweep`**: one or two axes (min, max, step; integers rounded and de-duplicated; inside the number's
  range; 400 points at most), every point on the same bars as the backtest; a point that cannot run is a cell with
  its error. The answer: each cell's metrics, the best by the chosen metric (an undefined one is :math:`-\infty`, a
  CAGR beyond any number :math:`+\infty`; the first of equal ones), its grid neighbours' mean, PBO on the cells'
  bar returns (the points that traded alike count once; two and 40 bars at least), and the best cell's DSR among
  the trials.
- **`/api/evaluate/walk-forward`**: windows by time from the first bar traded: the out-of-sample spans follow each
  other from `in_sample_years` after it, each two bars at least (a shorter one joins the one before), the last up to
  the last bar; 200 windows at most. Each point's signals are computed once on the whole history (a value at bar
  :math:`t` uses bars up to :math:`t`: B0's rule) and cut at the window. In each window every point trades the
  in-sample span on the bars before the split only (`frame.take`), the best by the metric trades the next span from
  the equity the windows before it left; a position still open at a window's end closes there (it pays its exit; the
  next window starts flat). A point that cannot run on a window's in-sample bars is not tried there; a chosen
  point that cannot trade out of sample is a 422 naming the window. After a ruin the remaining windows hold the last
  equity (their rows have no out-of-sample metrics). A rolling window keeps two bars in sample after a gap. The stitched curve's metrics
  are computed over the out-of-sample bars from the capital, against buy-and-hold from the first out-of-sample bar;
  the efficiency is the stitched annual return over the chosen points' mean in-sample annual return (none when that
  is not positive). Without axes, the first two numbers that move (not the trade cap) at −50, −25, 0, +25 and +50 %
  (an idea card's button uses this). 100 points at most.
- **`/api/evaluate/luck`**: the backtest, each trade's P&L over the equity at the close before its entry, the bar
  returns in blocks of :math:`\mathrm{round}(B/12)` bars, PSR(0) and the DSR among the trials.
- **Ideas from B4**: the sweep's best point and the walk-forward's last chosen point are saved as ideas (`source`
  `sweep` or `walk_forward`, the trials and the DSR when saved). A sweep's idea has no split (`first`, `last` and
  one outcome: the whole range); a walk-forward's has a split at its first out-of-sample day and one outcome: the
  stitched windows. Their warnings come from a fixed template (no held-out bars, a DSR under 95 %, PBO over 50 %,
  a peak among its neighbours; too few trades, trailing buy-and-hold, an efficiency under 50 %). `Idea.strategy`
  may now be a Python strategy.
- **C2's research** adds the trades by the tercile of the HAR volatility forecast (B3's) at the bar each entry was
  decided on; the terciles are those of the forecasts of the bars traded (a description of the past, not a rule).
  Rows by label share one helper with the regimes. The summary and Claude's prompt point to the Evaluate section.
- **The frontend**: an Evaluate section under the backtest (the number, a second one, from, to, step, the metric,
  the windows, anchored; buttons Sweep, Walk-forward and Luck & skill; the count of points shown, the buttons off
  over the caps). The results open as tabs of the results panel (Sweep: a heat map, green above zero and red below,
  the best outlined; Walk-forward: the stitched equity against buy-and-hold, the metrics and the windows; Luck: the
  two bootstraps), the panel's tab kept in the store. Each evaluation runs once per query and is kept for the
  session (running it again would save the idea again). The panel opens without a backtest (an idea's walk-forward).

## Consequences
- Every number the app shows for a strategy can be read against how many were tried on the same rules and symbol,
  across sessions, so the correction is never forgotten; deleting an idea does not delete its trials.
- The walk-forward's windows are checked against `/api/backtest` (an independent route through the engine): each
  in-sample point's metrics, the chosen point, its out-of-sample metrics and buy-and-hold's; a run cut at a window's
  end gives the same windows (nothing later reaches a choice). Mutations (the whole history in sample, no equity
  carried, the worst point chosen) fail the tests.
- The calibration test (`tests/unit/test_evaluation.py`): random signals on random walks after costs centre on a
  zero Sharpe, PSR rejects about 5 % of them, and the best of ten passes the naive test far more often than the DSR.
- The DSR is conservative by design: with hundreds of trials a modest Sharpe reads as luck. A walk-forward's
  windows add their points to the same count.
- **The DSR is a lower bound** (Review 3 V1a-15; the user kept the count, 2026-11-29).
  - **Why:** a walk-forward records each (point, window) as its own trial, and the leaderboard each (configuration,
    window).
    - Rolling in-sample spans overlap (3 years in, 1 out: a bar sits in up to three), so $N$ counts more trials than
      the independent ones Bailey and López de Prado's $SR_0$ assumes.
    - $V$ mixes the windows' regimes: a configuration's Sharpe moves between windows because the market did, not
      only because the configurations differ.
  - **The effect:** both raise $SR_0$. A row that passes the DSR passes the model; one that fails may still have
    skill.
  - **The declined alternative:** counting a configuration once per run, with its Sharpe over the windows. The only
    choice made on out-of-sample data is between rows, and a lower bound errs on the safe side.
- Closing at each window's end adds a round trip a window; a strategy holding for years is judged window by window.
