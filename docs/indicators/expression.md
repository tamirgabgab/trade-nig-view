# Expression (`expr`)

One line drawn from a formula you write, such as `mean(rsi(14), 50)` or
`sma(20) > sma(50) and rising(sma(50), 5)`. **Expression** draws it in its own pane; **Expression (on price)** (`expr_price`) draws it
on the price scale, for a formula whose values are prices (`(high + low) / 2`, `highest(high, 20) * 0.98`). The same
formulas are a watcher's or a screen's rows (Alerts, Screener), so the line on the chart shows on every bar what a rule
will read.

## What it measures
Whatever the formula says. Every indicator inside it is the registry's own (the one the chart, the backtester and the
watchers use): `ema(close, 20)` in an expression is the EMA line, value for value. A true/false formula is drawn as 1
(true) and 0 (false), with a gap where it cannot be decided yet (a value it reads is still warming up).

## The language
| Write | Meaning |
|---|---|
| `open`, `high`, `low`, `close`, `volume`, `hl2`, `hlc3`, `ohlc4`, `hlcc4` | the bar's prices, volume and sources |
| `sma(20)`, `ema(close, 50)`, `bb(20, 2).upper`, `ma(20, ma_type="ema")` | any indicator by its id, parameters by position or by name; `.name` picks an output |
| `+ - * / **`, `< <= > >= == !=`, `and or not` | arithmetic, comparisons, three-valued logic |
| `lag(x, k)`, `change(x, k)`, `pct(x, k)` | $x_{t-k}$, $x_t - x_{t-k}$, $100\,(x_t / x_{t-k} - 1)$ |
| `mean(x, n)`, `std(x, n)`, `zscore(x, n)` | the window's mean, population standard deviation, $(x_t - \mu_t) / \sigma_t$ |
| `highest(x, n)`, `lowest(x, n)`, `slope(x, n)` | the window's maximum, minimum, least-squares slope per bar |
| `abs`, `log`, `sqrt`, `min(a, b, ...)`, `max(a, b, ...)` | bar by bar |
| `rising(x, n)`, `falling(x, n)` | $x_t > x_{t-n}$, $x_t < x_{t-n}$ |
| `cross_above(a, b)`, `cross_below(a, b)` | $a_t > b_t$ and $a_{t-1} \le b_{t-1}$ (and the mirror) |
| `hour`, `minute` (intraday bars), `weekday` (Monday = 1), `month` | the bar's time on its exchange |
| `days_to("holiday")`, `days_to("early_close")` | calendar days to the NYSE's next holiday or early close |
| `$trend` | a saved expression, written out when the formula is saved |

$$
\textcolor{#FF9800}{\text{slope}_t} = \frac{\sum_{j=0}^{n-1} (j - \bar j)\, x_{t-n+1+j}}{\sum_{j=0}^{n-1} (j - \bar j)^2},
\qquad \bar j = \frac{n - 1}{2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | the value inside the function at bar $t$ | its own |
| $n$ | the window, a whole number written in the formula | 1 to 250 ($n \ge 2$ for `slope`) |
| $k$ | bars back | 0 to 250 |
| $\mu_t, \sigma_t$ | the window's mean and population standard deviation | $x$'s units |

`a and b` is false when either is false, true when both are true, and undecided otherwise; `a or b` the mirror. A
missing value (a warm-up, a division by zero, the log of a negative number) is undecided, never made up.

## Limits
At most 500 characters, 20 levels of nesting and 200 parts, and the windows along any path add up to at most 250
bars. An error says where (the column) and what is allowed. Only these names exist: no Python, no files, nothing
else is reachable from a formula.

## Kernel, lag and noise
As its parts: a window of $n$ bars lags by about $(n - 1) / 2$ bars; a comparison of two smoothed lines flips later than
the prices it reads. The first value appears after the formula's look-back (the bars it reads, the current one
included), shown by the check under the field.

## Defaults
| Param | Default | Why |
|---|---|---|
| Expression | `close` | A valid formula to start from |
| Calendar | By exchange | `days_to` reads the NYSE's calendar for US symbols |
| Time zone | By exchange | `hour` and `minute` on the symbol's own clock |
