# ADR 0051 — Swing and Day families, the opening range and forecast indicators, Claude's families (B7b)

- Status: Accepted (2026-11-29)

## Context
B7b of `docs/PHASE4_PLAN.md` completes the leaderboard of ADR 0050. The user's answers before B7 (2026-11-29):
- Day and Swing run on Alpaca's SIP bars since 2016 (5m and 1h), backfilled by the existing command.
- An `opening_range` indicator (full harness) makes the opening-range breakout a rules family.
- A causal forecast indicator (P(up) and the expected move, refitted on the past only) gives each profile a forecast
  family.
- A button asks Claude for up to three more families, walked like the built-in ones and counted; Claude never sees
  the holdout.

## Decision
- **`opening_range`**:
  - **Values:** the high and the low of each session's bars that start within its first `minutes` (30 by default),
    given to the session's later bars only (version 2, ADR 0054: from the range's own last bar, known at its close).
  - **The range's own bars** are `NaN`: their range is not known until it has closed (its last bar's close, since
    ADR 0054).
  - **Daily bars** have no session, so no value.
  - **Tests:** a scalar golden model on the hourly fixtures, hand vectors on 5-minute bars, and hypothesis properties
    (no lookahead, high over low).
  - **The registry's no-gap rule:** it exempts the indicator by name (`SESSION_GAPS`), since it is empty again at each
    session's start by design.
- **`forecast`**:
  - **Model:** Phase 3's model C (ridge regression of the scaled OHLC targets, a HAR scale), refitted at the first bar
    of each session, week or month (`refit`) on the last `window` training bars whose `horizon`-bar outcome is known
    then.
  - **Forecasting:** every bar until the next refit is forecast with that fit and its own features.
  - **Outputs:** `p_up` is the share of the residual scenarios that end higher, in %. `expected` is their mean return,
    in %.
  - **Calendar origins:** keep a value independent of where the computed bars start, which is the chart's lookback
    contract (an index-based schedule broke it). Its lookback is the whole history: a month of minute bars is
    thousands of bars, and a fit needs its period's first bar and the training bars before it.
  - **Golden:** Phase 3's own path, origin by origin, with the refit origins found independently (a scalar loop over
    session days, ISO weeks and months). The model's mathematics keeps its F1 golden tests.
  - **Hand vector:** a constant growth $r$ (no gap, no wick) gives P(up) 100 and an expected return of exactly
    $100\,h\,r$ %.
  - **Category:** "oscillators", so the frontend needs no change for a new category.
- **Families** (`app/backtest/families.py`):
  - **Swing (hourly bars):** pullback in a daily trend; band reversion outside trends (the daily regime); hourly
    channel breakout.
  - **Day (5-minute bars, flat at the close):** opening-range breakout; reversion to VWAP; a momentum burst with the
    daily trend.
  - **A forecast family per profile:** long when P(up) and the expected return pass the axes' thresholds, out when
    P(up) crosses 50 % or after the horizon. The short side's thresholds are fixed (P(up) under 40 %, below -0.1 %),
    since an axis moves one number.
- **Long histories:** histories longer than 20,000 bars (years of minute bars) are traded from 5,000 bars before each
  span instead of from their first bar.
  - **Why it is safe:** the market's ATR and session flags have converged, and a test shows the cut run's equity and
    trials equal the uncut run's.
  - **Why it matters:** building the market over 200,000 bars at every in-sample run would take hours. Daily histories
    are never cut, so B7a's numbers do not move.
- **Claude's families** (`app/assistant/families.py`, `POST /leaderboard/{profile}/propose`):
  - **What Claude gets:** one structured-output call with one repair round. It sees the profile and its interval, the
    families already on the leaderboard (their names and descriptions) and the user's optional goal. It sees no
    symbol, no date, no bar and no result.
  - **The answer:** rules only. Each family's axes are its first two numbers that move, stepped by B4's -50 % to
    +50 %. The trade cap and the short side's numbers are left out: the long-only variant has no short side.
    Every point of both sides must build, or the answer goes back to Claude.
  - **Checks:** the count asked for, the profile, a name not yet taken, and at least one number to tune.
  - **Storage:** a family is kept for the profile (`<profile>:claude` in the leaderboard store), with its axes as
    they were walked. Two proposals at once are merged. A finished run is marked to resume, so Run walks the new
    families only and deflates every row again by the new count. A run that ends with a family added while it ran
    is left to resume too.
  - **Removal:** `DELETE /leaderboard/{profile}/families/{id}` takes a family and its rows off. Its trials stay
    counted, since they were tried.
- **One run at a time:** `GET` says which profile is running, and every profile's Run, Save, Ask Claude and Remove
  wait for it, with a note.
- **The UI:**
  - **Claude's part:** the count, the model and the effort, the cost, and Claude's families with Remove.
  - **A note on Day and Swing:** they read Alpaca's bars, so the backfill (`collect-intraday.ps1 -Backfill 2016-01-01`
    and the symbols) comes first.

## Consequences
- **On synthetic sessions:**
  - The opening range and the forecast show no consistent edge: the scenarios have no intraday structure. Their learn
    pages say so, with the numbers.
  - On generated 5-minute bars with a planted intraday momentum, the breakout's out-of-sample Sharpe is far above 0 and
    the reversion's far below. Without the momentum, the breakout loses its edge to the costs.
- **Runtime:** a Day run on ten symbols of eight years of 5-minute bars is tens of minutes (a background job).
- **The forecast family:**
  - It is the slowest to compute (a regression each refit). Its indicator is computed once a symbol, since every point
    shares its parameters.
  - Day refits it every session, the others every week or month.
- **Claude's families widen the trials:** every point counts in the profile's DSR, like the built-in families. More
  families make the leaderboard stricter.
