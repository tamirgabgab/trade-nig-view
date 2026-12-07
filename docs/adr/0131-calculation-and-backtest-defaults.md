# ADR 0131 — Settings › Calculations and Backtests: how a run is measured and what the forms open with (DEF6)

- Status: Accepted (2026-12-07). Round DEF6 of `docs/DEF_PLAN.md` (sections 9 and 10); the user's answers are in
  "Answers (2026-12-07, before DEF6)". Builds on ADR 0013 (VaR), ADR 0036 (strategies), ADR 0070 (a coin's costs),
  ADR 0119 (the settings document and My defaults), ADR 0105 (numbers on screen) and ADR 0129 (a run records the
  limit it used).

## Context
The inventory (2026-12-07) found every value of a run's arithmetic in the code, often copied: the bars a year
measured from the bars, a risk-free rate of 0 with no constant, the sample σ, the VaR levels in three places, 1,000
draws from seed 0 in two, the holdout as 70 % in Ideas and 0.3 in the leaderboard, 30 trades for a leaderboard row,
a capital of 100,000 in twelve places, a coin's 0.25 % commission only in the Strategy form, the spread `off` in the
backend and `quoted` in the form, and the start-up profile `position` in three places.

## Decision
- **One constant per value**, `app/models/calc.py`, and one copy on the screen, `store/calcSettings.ts`, checked
  against `openapi.json` (`calcSettings.test.ts`). An AST test fails on a copy of a gathered name or of the literal
  VaR levels elsewhere in the backend.
- **The document gains `calculations` and `backtests`** (and `my_defaults.trade_plan`), every field with today's
  value as its default and the API's ranges (a 422 outside them). Nothing moved or changed shape, so
  **`SCHEMA_VERSION` stays 3**; a version-3 document from before DEF6 reads whole with today's values (a test).
- **A run carries its `calc`** (`annualisation`, `risk_free_pct`, `sigma`) and its result records it (as DEF5's
  `history_limit`). The screen reads Settings when Run is clicked and sends `calc` only when it is not the default,
  so it is part of the query key: a change applies to new runs only, and a result on screen keeps the values it was
  computed with. A result whose `calc` is not the default says so in one line ("The volatility, Sharpe and Sortino
  computed with …"), under the backtest, the sweep, the walk-forward and research. A run saved before DEF6 is read
  with the defaults, which are what it was computed with, and shows no line.
- **Fixed, whatever Settings says** (answer 13): the leaderboard's rows, the saved models, the paper accounts and
  the agent's evaluation keep the code's constants, so rows stay comparable and an account never moves; except the
  holdout and the minimum trades of a new leaderboard run, which it records with its saved model. An agent's
  definition hash leaves `calc` out at its default, so a definition from before DEF6 keeps its hash.
- **Precision of results** is not a setting (answer 7): a run keeps full floats; the screen rounds through
  `format()` (ADR 0105).

### The defaults that can move a number
Each moves only a run asked after it changes, and each run records what it used.

- **Annualisation** (`measured`; `calendar_365`; `trading_252`). The bars a year $B$ the volatility, the Sharpe and
  the Sortino are scaled by: measured over the run's span in years of 365.25 days (today's); the same times
  $365/365.25$; or 252 trading days (365 for a coin, which trades every day) times the bars a trading day (an
  intraday frame's bars over its sessions; with no sessions, a 6.5-hour day, a coin's 24, over the median gap). The
  engine (a short's borrow, sizing by volatility) and the CAGR keep the measured $B$, so the trades and the equity
  never move.
- **The risk-free rate** $r_f$ (0 %, 0–20 % a year, fixed; no macro series, so Offline is the same). Each bar's
  $r_{f,b} = (1+r_f)^{1/B} - 1$ is taken off the returns of the Sharpe and the Sortino (and the Sortino's target).
  A property test: $r_f = 0$ gives the very same numbers, and $r_f > 0$ lowers the Sharpe of a run.
- **σ in metrics** (sample n−1; population n). A run's metrics only; indicators keep their specs' population σ.
  Property: the population σ is never above the sample σ.
- **The trial count and the Deflated Sharpe stay on the app's convention.** Every run's trial (the backtest, the
  sweep, the walk-forward, the luck check, research, Ideas and the watchlist run) is recorded with the plain Sharpe
  (`plain_metrics`), so the DSR of a symbol never mixes conventions, and a test checks that a run with another
  `calc` records the same trial.
- **VaR levels** (90, 95, 99 %; up to three of 80, 90, 95, 97.5, 99, 99.5 %). The Risk card offers the chosen ones;
  the request sends `level` only when they are not the default. A My default level not among them maps to the
  nearest chosen one.
- **Draws and seed** of the luck check (1,000 from 200 to 10,000; seed 0 to $2^{31}-1$). The same seed gives the
  same result (a test); the result says "Redrawn N times from seed S".
- **The holdout** (30 %, 10–50 %): one constant for the leaderboard and Ideas (Ideas' 70 % in sample was the same
  number). The split never overlaps (a property test with edge examples).
- **The minimum trades** of a leaderboard row (30, 10–200). A stopped leaderboard run resumes only with the same
  holdout and minimum; otherwise Run replaces it, and says so.
- **Capital and costs** of the forms (Strategy, Practice, a new agent): capital 100,000 in the symbol's currency,
  commission 0.05 % (0–5), a coin's 0.25 % (0–5, the forms only), per unit 0 (0–1,000), per fill 0 (0–1,000,000),
  slippage 0 bps (0–1,000), spread `quoted`, auction fills off. A request that names none keeps the backend's own
  (spread `off`, as before): the forms have always sent `quoted`, an API caller never did, and neither moves.
- **A new strategy's sizing** (equity 100 %): a saved strategy and a `SPEC` keep theirs; the Trade plan's sizing
  stays DT4's (`day_trading.sizing`), and the section says so.
- **The start-up profile** (Position; Day, Swing, Long-term, or the last one): Strategy and the shared profile
  (leaderboard, agents). An address always wins, and an open strategy draft keeps its own profile. With "the last
  one", the stored profile is kept as before DEF6.

### The forms
- **The Strategy form follows Settings › Backtests until a cost or the capital is typed** (`settingsTyped`); a draft
  persisted before DEF6 counts as typed only when a cost differs from the app's (the commission only when it was
  typed: it followed the symbol), so a changed form never moves and an untouched one follows. Reset also puts the
  More costs (borrow, range slippage) back. The commission follows the chart's symbol (a coin's or a stock's) while
  it is not typed, also in a form whose capital was typed; such a form keeps which one it holds (`costCoin`), so a
  later change in Settings does not move it, also across a reload.
- **Save as my default** on the Backtest form writes Settings › Backtests itself (one source; a coin writes the
  coin's commission); **Reset to app default** puts the app's back and follows Settings again.
- **The Trade plan's** Account (10,000) and Risk % (1) are a `my_defaults.trade_plan` entry, listed in Settings ›
  My defaults; a new plan opens with it.

## Consequences
- Every number a user can move is in one place on each side, with its range, and a result says what it was
  computed with. The defaults are today's, so nothing on screen moves until a setting is changed
  (`tests/api/test_calc_defaults.py` compares four runs to their responses before DEF6, recorded where they matched to
  the last bit, within the golden tolerance: numpy's SIMD `exp` and `log` differ in the last bits between CPUs).
- The leaderboard and the agents stay on fixed values; changing how they are measured would need its own round.
- The start-up profile is read from this browser's copy of the settings (the profile stores load before the
  settings store can be imported), so a device with nothing stored opens on Position until the document arrives.
