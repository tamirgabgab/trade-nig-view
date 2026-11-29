# ADR 0050 — The leaderboard of each profile and its final models (B7a)

- Status: Accepted (2026-11-29)

## Context
B7 of `docs/PHASE4_PLAN.md`: the final models, one validated set per profile. The user split it (2026-11-29): B7a,
the leaderboard, its UI, saving v1 and the synthetic tests, with the Position and Long-term families (full daily
history); B7b, Swing and Day on Alpaca's bars, forecast-driven rules and families Claude proposes. The user's answers
before B7 are in the plan: built-in rules families with a Donchian indicator for breakouts; a fixed, editable set of
symbols per profile; rank by the median out-of-sample Deflated Sharpe, with the count of symbols that beat
buy-and-hold; a final holdout of the last 30 %; a background job that resumes; every family of the profile in one
trial count; default costs and walk-forward windows per profile; each family long only and long and short; the best
saved as v1 even when it does not beat buy-and-hold (marked); 30 out-of-sample trades to be ranked; v1 keeps the
numbers checked on the holdout.

## Decision
- **Donchian Channels** (`donchian`, ADR-free: a standard indicator with the full harness): the highest high and the
  lowest low of the last N bars, the current bar included as TradingView; a breakout reads it one bar ago.
- **The families** (`app/backtest/families.py`): rules strategies with one or two numbers to tune, each grid at most
  100 points (B4's walk-forward cap). Position: moving-average trend with the weekly trend, channel breakout, pullback
  in a trend (15 % volatility target, 3 ATR stop). Long-term: weekly trend, weekly moving-average cross, weekly channel
  breakout, the monthly average (all the equity). The long-only variant drops the short side.
- **The walk** (`app/backtest/leaderboard.py`):
  - **Holdout:** one date for every symbol, at 70 % of the span from the set's earliest bar to its last. A per-symbol
    split would let one symbol's later bars choose numbers that are then checked on another symbol's holdout over the
    same calendar time. A symbol that has joined stays flat in a window it cannot take part in (a gap in its bars), so
  its stitched curve covers every bar from its first out-of-sample one.
  - **Windows:** calendar spans of the profile's years (Long-term 10 in, 3 out; Position 4 and 1; Swing 1 and 0.25;
    Day 0.25 and 1/12, editable) from the earliest bar to the holdout. A symbol takes part once its history covers the
    in-sample span (a month of slack).
  - **The choice is joint:** in each window, the point with the best **median** in-sample annual Sharpe over the taking
    part symbols trades all of them out of sample, so the model is one strategy with one set of numbers. The windows
    stitch as B4's, from the equity each symbol's earlier windows left.
- **The rows** (`app/api/leaderboard.py`):
  - **Trials:** every in-sample run of every point in every window is a configuration tried on that symbol. It is
    recorded in B4's counter of its rules and in a profile counter (`leaderboard:<profile>`) that every family of the
    profile shares (the conservative count).
  - **Deflated Sharpe:** each symbol's stitched out-of-sample returns keep their moments, and every row is deflated
    again at the end of the run by the final count. Otherwise the first family would be judged against fewer trials
    than the last.
  - **Rank:** by the median DSR over the symbols, ties by the median out-of-sample Sharpe. A row needs 30
    out-of-sample trades over all the symbols; otherwise it shows "Not enough trades" and is not ranked.
  - **Buy-and-hold:** beside each row, the symbols where it beat buy-and-hold after costs (net annual return), the
    worst drawdown and the median returns.
- **The holdout** is run for the top row at the end of the run, and for any row when it is saved: the last window's
  point traded from the holdout's first bar of each symbol (signals on all bars, causal), against buy-and-hold over the
  same bars.
- **The job:** `POST /leaderboard/{profile}/run` stores the choices and the run's last day (yesterday) and starts a
  thread (one leaderboard at a time). Each family and side is saved when it finishes. `stop` sets a flag checked after
  each window. Run with the same choices on an unfinished run resumes with its last day, its holdout and exactly the
  symbols that loaded when it started (a run whose symbol no longer loads fails, asking for a fresh run); other
  choices or a finished run start afresh. However the job ends (done, stopped, failed), every row is deflated again
  by the final count, so a stopped run ranks fairly too; its progress is kept. The symbols are upper-cased and each
  taken once. The run's document is written on top of the revision each writer read: a Save that read before a new
  Run wrote gets a 409 instead of overwriting it. `GET` gives the families, the defaults, the run (ranked) with its progress, and the
  saved models. The app stops the job before closing the stores.
- **Save as vN:** the row's model is saved as the strategy "<Profile> — vN" (N one more than the highest saved), with
  a description of its numbers, its out-of-sample and holdout results and the data's last day. When it does not beat
  buy-and-hold on more than half the symbols, both out of sample and on the holdout, the name says "(does not beat
  buy-and-hold)". It is not saved as an Idea: an Idea belongs to one symbol, a model to a set.
- **The UI:** a Leaderboard section in the Research area with:
  - the profile, its families and the editable choices;
  - Run or Resume, Stop, and a progress bar while the job runs (polled);
  - a narrow table (rank, family, DSR, beat, trades) that fits the tab;
  - the chosen row in full (by default the top row): its numbers, out-of-sample summary, holdout and symbols, with
    Save as vN;
  - the saved models, which open in the tab.

## Consequences
- **The DSR is strict.** The trial variance includes every family, so one family far from the others (one against the
  edge) raises the bar for all. On the synthetic reversal scenario (a persistent drift), the trend families reach a
  DSR near 1 and beat buy-and-hold on every symbol. On random walks no row reaches 0.95 and none beats buy-and-hold on
  most symbols. Real symbols will mostly land below 0.95. The page says why and links to "Backtesting honestly".
- **Few symbols, few trades.** With short histories most rows say "Not enough trades". That is the honest answer, not
  a failure.
- **Cost:** a Position run on ten symbols of 25 to 45 years is minutes (about a second a family and side on three
  symbols of ten years); Long-term on weekly bars is seconds.
- **B7b** adds Swing and Day (Alpaca bars), the opening range and forecast indicators, forecast families and Claude's
  families on the same leaderboard.
