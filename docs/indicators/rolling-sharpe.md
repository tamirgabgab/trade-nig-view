# Rolling Sharpe Ratio (`rolling_sharpe`)

The Sharpe ratio of holding the symbol over the last $n$ bars: the average return for each unit of its noise,
annualised. It is the [backtest's Sharpe](learn:risk-metrics) seen bar by bar. It describes the window that passed. It
is not evidence of an edge. Paper only; not investment advice.

## What it answers
Did the last quarter's return come smoothly, or was it paid for with large swings?

## Formula
With the simple returns $r_t = C_t / C_{t-1} - 1$ of the last $n$ bars, their mean $\bar r$ and sample deviation $s$:

$$
S_t = \frac{\bar r - r_f}{s}\sqrt{B_t}, \qquad r_f = (1 + R)^{1/B_t} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_t$ | the simple return of bar $t$ | about ±0.02 a day |
| $n$ | the window | bars (default 63) |
| $R$ | the risk-free rate a year | % (default 0) |
| $B_t$ | the bars a year, counted from the chart's own times | about 252 daily, 52 weekly, 1,764 hourly |
| $S_t$ | the line | no unit, mostly −4 to 4 for a quarter |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Window | 63 (at least 2) | the indicator's settings (`app/indicators/rolling_sharpe.py`) |
| Risk-free rate | 0 % a year (0 to 20) | |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $n$ (63) | the first return needs a previous close |

## Worked example
With $n = 2$ and returns of 1 % and 3 %: the mean is 2 % and the sample deviation 1.414 %, so a bar's ratio is 1.414.
With 252 bars a year, $S = 1.414 \cdot \sqrt{252} = 22.4$: two bars say nothing about a year.

## How to read it
In its own pane: the **Sharpe** line (green), with a zero line.

- **Above 0:** the window earned more than the risk-free rate; higher means more smoothly.
- **Below 0:** it earned less.

## Limits
- **Very noisy.** The standard error is about $\sqrt{B/n}$, which is 2 for a quarter of daily bars: a line at 2 is
  not significant. A window of 252 brings it to about 1.
- **Not a forecast.** A high value after a smooth rise often comes just before it ends.
- **Dividends** are in it only when the chart's prices are adjusted for them.
- **Not the backtest's number** of a strategy: here the symbol is always held, with no costs.
- **Intraday, an alert's value can differ a little from the chart's.** The bars a year are measured on the bars that
  were read, and an alert or a watcher reads about 5,000 of them. On 1h and 30m bars of regular hours that is more than a
  year, and the two agree; on 5m bars the scale is off by about 1 % (4 % at most), on 1m bars by 1 to 3 % (11 % at
  most). The sign never changes. On daily and longer bars the two agree.
- **No value** where the returns did not vary, and while a price that is not positive is in the window.

## Where it comes from
- W. F. Sharpe, *The Sharpe Ratio*, The Journal of Portfolio Management, 1994.
- A. W. Lo, *The Statistics of Sharpe Ratios*, Financial Analysts Journal, 2002: the standard error.
- ChartLab: `app/indicators/rolling_sharpe.py`, ADR 0213; the definition of `app/backtest/metrics.py`.
