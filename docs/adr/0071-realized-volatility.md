# ADR 0071 — Realized volatility from the 5m bars and a HAR-RV forecast, a choice in each tool (E6)

- Status: Accepted (2026-12-01)

## Context
The volatility engine (ADR 0011) measures a daily bar's variance from its four prices; the tools built on it
(the volatility forecast, VaR and ES, the trade plan's chances, a strategy's volatility-target size) all read
one of its estimators. E1's backfill queue (ADR 0066) now holds the SIP 5m bars of every US symbol back to 2016,
which measure a day's variance from the path itself. E6 of `docs/SECTORS_PLAN.md` adds the realized variance and
a HAR-RV forecast as a new estimator next to the OHLC ones, with nothing new asked of Alpaca. The user chose
(2026-12-01): a selector in each tool, every default unchanged; in VaR, ES and the trade plan two options, the
realized volatility of the last month and the HAR-RV forecast of the next day; a clear message and no number
when the estimator cannot be computed, never a fall-back to another estimator; and no line on the chart in this
round.

## Decision
- **The realized variance of a session** (`app/analysis/realized.py`, formulas in its docstring):
  $RV_d = o_d^2 + \sum_i r_i^2$, the squared 5m close-to-close log returns of the regular session (the first from
  its own open) plus the squared overnight return from the last 5m close of the session before. The returns
  telescope to the day's close-to-close return, so $RV_d$ is the variance of one daily bar: the OHLC estimators'
  unit. Computed from the 5m bars alone (their open and close), adjusted as the tool's own bars are (the
  chart's ADJ; a backtest's bars are dividend-adjusted), so an ex-dividend night holds the dividend's drop only
  with ADJ off, as in the OHLC estimators.
- **A session counts only when it is complete:** at least $\lceil 0.9 N \rceil$ of its $N$ slots in the exchange
  calendar, the first bar in the first two slots, the last in the last two, and the calendar's session before
  with its closing bar (so the night is one night). Every other day is `NaN`: a session still trading, missing
  bars, bars not downloaded.
  - **A half day** sums its own 42 bars and is not scaled: it is the variance that day had.
  - **Bars outside `[open, close)`** are not read.
- **A `NaN` day stays a hole.** The weekly and monthly means and the targets that hold it are `NaN`, so the
  forecast is silent for up to 22 days after a broken day. Rare on the consolidated tape, and the price of never
  filling a value in.
- **HAR-RV in logs, three regressors** (Corsi 2009): $\ln \overline{RV}_{t+1..t+h}$ on $\ln RV_t$, the log mean
  of the last 5 days and of the last 22, a direct regression per horizon. It runs on the engine's own fit, band,
  walk-forward check and thresholds (`har_fit`, `har_forecast`, `walk_forward`; 60 pairs and 30 non-overlapping
  outcomes), so the two forecasts differ in their inputs and nothing else. The mean forecast carries the smearing
  factor. A variance that does not move leaves the regression without rank; the fit is then the least-squares
  solution of least norm (found by Hypothesis, stated in the docstring).
- **The value known at a bar** is the bar's own, or the bar before's when the bar has none (one bar back at
  most): the last complete session. The Volatility tab then shows the cone of the session before, and says its
  date.
- **Where it is chosen, every default as it was:**
  - **The Volatility tab:** `estimator=realized_5m` on `GET /api/volatility`: the cone of $RV$ (windows are
    means of $RV$), the HAR-RV forecast per horizon with its walk-forward coverage and QLIKE against the naive
    forecast, and the scores table against **the realized variance of the next horizon** (the OHLC estimators,
    `realized_5m` and `har_rv`; the bias column is against the 5m realized variance).
  - **VaR, ES and the trade plan:** `volatility=yang_zhang | realized_5m | har_rv` on `GET /api/risk` and
    `GET /api/trade-plan`: the unit volatility $\sigma_t$ is Yang-Zhang over a month (the default), the root of
    the mean $RV$ of the last month (the same window), or the root of the walk-forward HAR-RV forecast of the
    next day (refitted every 20 bars). `risk.report` and `trade_plan.plan` take the series as an argument and
    are otherwise untouched.
  - **A strategy's size:** `sizing.forecast = har | har_rv`, saved with the strategy; `har_rv` is the
    walk-forward HAR-RV forecast a week ahead (the horizon of the OHLC one), a year's volatility by the run's own
    bars a year. It reaches the engine as `Settings.realized` (one request's source: a symbol's 5m bars are read
    once), through `engine_settings`, on every path but the leaderboard, whose families size by the OHLC
    forecast. A watchlist's risk parity and a research's volatility terciles read the forecast the run sized
    by, as they did.
- **The new ids are new.** `realized_5m` and `har_rv` are not in `hv.ESTIMATORS`: the HV indicator, the learn
  lab and the default scores table are as they were (`realized` stays the 1h row's id).
- **When it cannot be computed** (`RealizedUnavailableError`, a 422 `realized_unavailable`; too short a
  history is the tools' own `not_enough_history`): an interval other than daily; a symbol off the NYSE calendar
  (Tel Aviv, futures, currencies); a symbol no provider has 5m bars for; no complete session. A provider that
  failed is still a 503. A backtest sized by `har_rv` opens nothing there: the entries are counted as unsized
  and `volatility_note` (the run's, and each symbol's row of a watchlist run) says why.
- **A study around one run is refused, not run empty.** A sweep, a walk-forward, the luck check, a research and
  a practice have no note of their own, and each of their runs would open nothing: with a `har_rv` size on a
  symbol or an interval without the forecast they answer the 422 with the reason. An idea of Claude's sized that
  way is saved with that reason as its error, as any idea that cannot run.
  - **A research's other symbols** are read from the cache only, their 5m bars too (the user's rule of
    2026-11-28: a research's watchlist never downloads); one without them is a row with the reason and no scores.
  - **A research's shuffled copies** keep the dates and reorder the days, so a date's 5m bars are not its day's:
    with a `har_rv` size the copies are not run, and the research says so.
  - **The leaderboard reads no 5m bars**: a family Claude proposes with `sizing.forecast` other than `har` fails
    the app's checks and is sent back; the guide Claude reads says when `har_rv` may be used at all.
- **A missing day is named.** When the last month holds a day without a value, the message names the day ("the
  5m bars of 2026-11-17 are missing or incomplete...") instead of calling thousands of sessions too few.
- **Replay and dated runs** cut the 5m bars at the frame's last day, so a cursor reads nothing after it; a
  trade plan made at a past bar reads the 5m bars up to that bar only.
- **The keys of the stored trials do not move.** `structure_key` hashes the strategy's JSON, and a new field
  with a default would have changed every key, so a rerun of a tried configuration would have counted as a new
  trial and moved its Deflated Sharpe. The default forecast is left out of both hashes; a test pins keys computed
  before E6.

## Verified
- **No existing number moved.** 64 responses were captured before the first change (the cone by all five
  estimators, VaR and ES, the trade plan, backtests with and without a volatility size and a VaR cap, a research,
  watchlist runs, `hv` and `hv_percentile` and other indicators on four intervals, the bars, the registry) on
  three symbols, and compared after: every existing value is identical; the only difference is the new key
  `volatility_note` (null).
- **Like a DUT:** hand vectors of the variance, the completeness rule's every edge and the holes; a golden scalar
  model of the variance, the window, the known value and the walk-forward forecast (the regression from its
  normal equations on centred columns by Gaussian elimination, a different route from the least squares) on
  every day of three data sets on the real NYSE calendar with its half days, `rtol=1e-9, atol=1e-12`; Hypothesis
  properties (the golden model on generated sessions with missing bars and bars out of hours; no lookahead of the
  variance and of the forecast; non-negative; free of the price's unit; at least the day's own move by
  Cauchy-Schwarz); the forecast scored by QLIKE against the realized variance, below the naive forecast's on a
  variance that clusters; the API on a universe of its own, with each tool's replay cut checked exactly.
- **Amended 2026-12-01 (a flaky property test, the user's decision).** The no-lookahead property failed about
  one CI run in two: a bar's forecast was a BLAS product of its block of up to 20 rows, which rounds differently
  for 1 row and for 20, so a cut series could differ from the whole one in the last place (no lookahead). The
  forecast is now computed column by column, elementwise, so a bar's value does not depend on how many bars
  follow it, and the check stays exact equality. Measured on 600 generated series: no NaN moved, and the largest
  change is 51 units in the last place of the forecast (about 1e-14 relative, from the exponent). The same test's
  guard for the golden model checked the conditioning of the whole sample, while the first fit window can still
  be constant (no pivot in the golden elimination); it now checks the first fit window, and since the centred
  scatter matrix only grows as rows are added, every later window then has full rank as well.

## Consequences
- + A better measurement of each day, and a forecast that reacts within a day, for the tools that want it; the
  comparison with the OHLC estimators is in the scores table.
- − **US stocks and ETFs on daily bars only.** A Day or Swing strategy cannot size by it; Tel Aviv, indices,
  futures and currencies have no 5m tape.
- − **Ten years fit a week, a month and a quarter ahead**, not half a year or a year (30 non-overlapping
  outcomes): those horizons show the cone and no forecast.
- − Each request that asks for it reads the symbol's whole 5m history (about 210,000 bars over ten years).
- − **Not run on real data here:** every number was computed on synthetic 5m bars. The first run on the SIP bars
  is the user's (the demo checklist).

## Alternatives considered
- **Adding the estimator to `hv.ESTIMATORS`.** One list for everything, but the HV indicator's options and the
  default scores table would have changed, and a pure indicator cannot read 5m bars.
- **Filling a missing day** (the last value, or the day's OHLC estimate). A made-up value in a regression's
  regressors and targets; rejected.
- **A new sizing kind instead of a field.** Stable keys for free, but it is the same rule with another forecast,
  and the user asked for a choice inside the volatility size.
- **HAR in levels.** The original form; logs keep the forecast positive and match the engine's own HAR.
- **An intraday size from yesterday's daily forecast.** Sound (the size reads a volatility a year), but outside
  this round.
