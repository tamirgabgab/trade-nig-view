# Rate of Change (`roc`)

The Rate of Change is the percent move of the price over the last bars: today's close against the close $n$ bars ago.
It is the plainest momentum measure. It describes a move; it is not evidence of an edge. Paper only; not investment
advice.

## What it answers
How much did the price move, in percent, over the last $n$ bars? Positive above 0, negative below.

## Formula

$$
\mathrm{ROC}_t = 100\left(\frac{x_t}{x_{t-n}} - 1\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | the source, the close by default | price |
| $n$ | the length | bars (default 9) |
| $\mathrm{ROC}_t$ | the change in percent | \%, around 0 |

TradingView writes it $100\,(x_t - x_{t-n})/x_{t-n}$, the same number to the last bit or two. A zero price $n$ bars
ago gives no ROC. The [Expression](learn:expression) function `pct(x, k)` is the same function: `roc(9)` and
`pct(close, 9)` give the same numbers.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 9 | the indicator's settings (`app/indicators/roc.py`) |
| Source | close | the indicator's settings |
| Levels | 0 | drawn in the pane |
| Warm-up | from bar $n$ | the first price to compare with |

## Worked example
Closes 10, 11, 12 and 9.9, with $n = 2$.

| Bar | Close | $n$ bars ago | ROC |
|---|---|---|---|
| 2 | 12 | 10 | $100 \times (12/10 - 1) = 20$ |
| 3 | 9.9 | 11 | $100 \times (9.9/11 - 1) = -10$ |

## How to read it
In its own pane: the **ROC** (blue) around a 0 line.

- **Above 0:** the price is higher than $n$ bars ago; below, lower.
- **Rising ROC** says the move is speeding up, falling ROC that it is slowing, whatever its sign.
- The [12-1 momentum](learn:momentum-12-1) is a different measure: a year's return that skips the last month, as a
  fraction, for ranking stocks.

## Limits
- **Two prices only.** It reads the price now and $n$ bars ago and nothing between: one odd bar at either end moves it.
- **Not comparable across symbols** without scaling by their volatility: 5% is a lot for a utility, little for a coin.
- **Conventions.** The length 9 is TradingView's default, not a tested value; tuning it on a backtest is in-sample.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- A standard momentum measure, with no single author.
- TradingView's built-in "Rate Of Change" script; TA-Lib's `ROC`.
- ChartLab: `app/indicators/roc.py` (with `core.pct_change`), ADR 0177, `docs/XY_PLAN.md` (XY6).
