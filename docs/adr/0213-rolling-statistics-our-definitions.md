# ADR 0213 — Rolling statistics: our definitions

- Status: Accepted (2026-12-21); amended by ADR 0246
- Round: LK4 (`docs/LK_PLAN.md`); the user's answers are under "Answers (2026-12-21, before LK4)". Additions only: no
  existing number, id or default moved. No new dependency.

## Context
LK1 to LK3's indicators have a public reference (TradingView's built-ins, TA-Lib). A rolling skewness, kurtosis,
autocorrelation, volatility of volatility, Sharpe ratio and drawdown have none: neither Pine nor TA-Lib has them, and
each can be estimated in several ways that give different numbers. The choice is written here and in each module's
docstring.

## Decisions
- **Returns:** log returns for the shape, the autocorrelation and the volatility of volatility, as Historical
  Volatility; simple returns for the Sharpe ratio, as the backtest's.
- **`skew`, `kurtosis`:** the adjusted sample estimators $G_1$ and $G_2$ (excess), as Excel's `SKEW` and `KURT` and
  pandas. The probabilistic Sharpe (`app.backtest.evaluation`) keeps its own population moments, as its paper has them.
- **`autocorr`:** Pearson over $n$ pairs, each side about its own mean (`sectors.rolling_correlation`, the function of
  `corr_vs`), with a band of $\pm 1.96/\sqrt n$ as two lines that follow the window and that rules can read.
- **`vol_of_vol`:** the population deviation of the 21-bar volatility over its mean, in %. Relative, so symbols
  compare; on a bar's volatility, so the measured bars a year do not add their own movement.
- **`rolling_sharpe`:** the backtest's definition: the sample deviation, the risk-free rate a year turned into a rate a
  bar, times $\sqrt{B_t}$ with $B_t$ the bars a year measured from the chart's times (`hv.bars_per_year`).
- **`drawdown`:** from the highest close of the last $n$ bars (252). It is $100\,(R - 1)$ of `high_52w`'s nearness and
  calls the same function; it is its own indicator because a loss from the peak is read, and alerted on, in %.
- **A window that did not move has no value.** A deviation of the returns of at most $10^{-12}$ (`core.FLAT`) is the
  rounding of a constant return, about $10^{-16}$, not a spread; dividing by it would make up a value.
- **The second reference is pandas,** an outside implementation of the same estimators, at `rtol=1e-7`: its rolling
  sums are updated bar by bar and their rounding adds up. The golden scalar models hold at `rtol=1e-9`.

## Alternatives
- **The peak of all of history** for the drawdown: its value would depend on how much history is loaded, and watchers
  refuse such an indicator (`UNBOUNDED`), as they do OBV.
- **Population estimators** for the shape: 2.5 % smaller at 63 bars for the skewness, biased to 0 in short windows, and
  with no outside reference to check against directly.

## Consequences
- The estimators are noisy at 63 bars; each learn page gives the standard error and says so.
- An intraday watcher reads a tail that can be shorter than a year, so its Sharpe's $B_t$ is measured on that tail, as
  Historical Volatility's already is: on 1-minute bars the scale can be off by about a quarter. (Since ADR 0246 it reads
  5,000 bars: at most 7 % on 1-minute bars, and nothing on 30-minute and 1-hour ones.)
- `sectors.rolling_correlation` works in blocks, as `core.stdev`: a window of thousands on a long intraday chart took
  gigabytes. Its numbers are the same bit for bit.

## Answers (2026-12-21, before LK4)
All as recommended: the returns by the app's existing convention (log, simple for the Sharpe); bias-corrected skewness
and kurtosis; a yearly Sharpe with the risk-free rate as an input, 0 by default; the drawdown from the peak of the last
252 bars; a relative volatility of volatility; 63 bars for all the others; a 95 % band on the autocorrelation.
