# Expression (`expr`)

One line drawn from a formula you write, such as `mean(rsi(14), 50)` or
`sma(20) > sma(50) and rising(sma(50), 5)`. **Expression** draws it in its own pane; **Expression (on price)** (`expr_price`) draws it
on the price scale, for a formula whose values are prices (`(high + low) / 2`, `highest(high, 20) * 0.98`). The same
formulas are a [watcher](learn:watchers)'s or a screen's rows (Alerts, Screener), a follow-up's exit condition, an
[event study](learn:event-study)'s condition and the [research agent](learn:research-agent)'s atoms (NT3, ADR 0166),
so the line on the chart shows on every bar what a rule will read.

## What it answers

*"What does this combination of indicators read on every bar, and when exactly is my rule true, false or not yet
decidable?"* Whatever the formula says. Every indicator inside it is the registry's own (the one the chart, the
backtester and the watchers use): `ema(close, 20)` in an expression is the EMA line, value for value. A true/false
formula is drawn as 1 (true) and 0 (false), with a gap where it cannot be decided yet (a value it reads is still
warming up).

## Formula

### The language
| Write | Meaning |
|---|---|
| `open`, `high`, `low`, `close`, `volume`, `hl2`, `hlc3`, `ohlc4`, `hlcc4` | the bar's prices, volume and sources |
| `sma(20)`, `ema(close, 50)`, `bb(20, 2).upper`, `ma(20, ma_type="ema")` | any indicator by its id, parameters by position or by name; `.name` picks an output |
| `1.5`, `true`, `false`, `"ema"` | a number, a truth, a text (a choice parameter's value, at most 32 characters) |
| `+ - * / **`, `< <= > >= == !=`, `and or not` | arithmetic, comparisons, three-valued logic |
| `lag(x, k)`, `change(x, k)`, `pct(x, k)` | $x_{t-k}$, $x_t - x_{t-k}$, $100\,(x_t / x_{t-k} - 1)$ |
| `mean(x, n)`, `std(x, n)`, `zscore(x, n)` | the window's mean, population standard deviation, $(x_t - \mu_t) / \sigma_t$ |
| `highest(x, n)`, `lowest(x, n)`, `slope(x, n)` | the window's maximum, minimum, least-squares slope per bar |
| `abs`, `log`, `sqrt`, `min(a, b, ...)`, `max(a, b, ...)` | bar by bar (`min` and `max` of 2 to 8) |
| `rising(x, n)`, `falling(x, n)` | $x_t > x_{t-n}$, $x_t < x_{t-n}$ |
| `cross_above(a, b)`, `cross_below(a, b)` | $a_t > b_t$ and $a_{t-1} \le b_{t-1}$ (and the mirror) |
| `hour`, `minute` (intraday bars), `weekday` (Monday = 1), `month` | the bar's time on its exchange |
| `days_to("holiday")`, `days_to("early_close")` | calendar days to the NYSE's next holiday or early close |
| `$trend` | a saved expression, written out when the formula is saved |

**Precedence**, lowest first: `or`, `and`, `not`, a comparison, `+ -`, `* /`, a unary minus, `**` (right to left:
`2 ** 3 ** 2` is `2 ** 9`), then `.name`. A comparison does not chain: `a < b < c` is an error, write `a < b and b < c`.
Parentheses group as usual.

**Parameters.** `sma(20)` is `sma(close, 20)`. By position, a number takes the next numeric parameter in the
registry's order, a text the next choice, `true`/`false` the next switch and a source's name the source; by name,
`ma(20, ma_type="ema")`. An indicator with several outputs needs `.name`.

$$
\textcolor{#FF9800}{\text{slope}_t} = \frac{\sum_{j=0}^{n-1} (j - \bar j)\, x_{t-n+1+j}}{\sum_{j=0}^{n-1} (j - \bar j)^2},
\qquad \bar j = \frac{n - 1}{2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | the value inside the function at bar $t$ | its own |
| $n$ | the window, a whole number written in the formula | 1 to 250 ($n \ge 2$ for `slope`) |
| $k$ | bars back | 0 to 250 ($k \ge 1$ for `pct`) |
| $\mu_t, \sigma_t$ | the window's mean and population standard deviation | $x$'s units |

### Three-valued logic
A missing value (a warm-up, a division by zero, the log of a negative number, `pct` over a zero) is **undecided**, never
made up, and spreads through arithmetic, functions and comparisons. Logic decides it as Kleene's:

| `a` | `b` | `a and b` | `a or b` |
|---|---|---|---|
| true | undecided | undecided | true |
| false | undecided | false | undecided |
| undecided | undecided | undecided | undecided |

`not` undecided is undecided. `a == b` is true within $10^{-9}$ (the rule engine's tolerance). `zscore` is undecided
when $\sigma_t$ is at most $10^{-12}$ of $|\mu_t|$.

### Look-back
$L$, the bars a value at $t$ reads ($t$ included): an indicator's warm-up plus one; `lag`, `change`, `pct`, `rising`
and `falling` add $k$ or $n$, a window $n - 1$, a cross one; an operator takes its operands' largest. The first value
appears after $L$ bars, shown by the check under the field. Bar $t$ reads bars $\le t$ only.

## Defaults
| Param | Default | Why |
|---|---|---|
| Expression | `close` | A valid formula to start from |
| Calendar | By exchange | `days_to` reads the NYSE's calendar for US symbols |
| Time zone | By exchange | `hour` and `minute` on the symbol's own clock |

## Worked example

Five daily closes: 10, 11, 12, 11 and 13. On the last bar:

| Formula | Value | Why |
|---|---|---|
| `mean(close, 3)` | 12 | (12 + 11 + 13) / 3 |
| `std(close, 3)` | 0.82 | $\sqrt{(0 + 1 + 1) / 3}$, population |
| `zscore(close, 3)` | 1.22 | (13 − 12) / 0.82 |
| `slope(close, 3)` | 0.50 | $(-1 \cdot 12 + 0 \cdot 11 + 1 \cdot 13) / 2$ |
| `rising(close, 2)` | 1 (true) | 13 > 12 |
| `cross_above(close, mean(close, 3))` | 1 (true) | 13 > 12 now, and 11 ≤ 11.33 a bar ago |
| `close > lag(close, 5)` | undecided | five bars back is before the first bar |
| `close > 12 or close > lag(close, 5)` | 1 (true) | true or undecided is true |
| `close > 14 and close > lag(close, 5)` | 0 (false) | false and undecided is false |
| `close > 12 and close > lag(close, 5)` | undecided | true and undecided is undecided |

A watcher on the last formula would not fire on this bar, and would not count it as false either.

## How to read it

Read a true/false line as the rule's verdict on every closed bar: a step from 0 to 1 is where a watcher with the same
formula fires; a gap is where it can neither fire nor re-arm. A window of $n$ bars lags by about $(n - 1) / 2$ bars,
and a comparison of two smoothed lines flips later than the prices it reads.

## Limits

At most 500 characters, 20 levels of nesting and 200 parts (saved expressions written out), and the windows along any
path add up to at most 250 bars. An error says where (the column) and what is allowed. Only these names exist: no
Python, no files, nothing else is reachable from a formula; the text is read character by character, never run.
Refused inside a formula: an indicator that reads the whole history (OBV, the anchored VWAP), one confirmed bars
later, one anchored to a time or to the regular open, an intraday-only one on daily bars, one that reads other symbols
or daily bars, and the Expression indicators themselves.

## Where it comes from

The language is ChartLab's own (NT3): its own tokenizer and parser into a closed set of nodes, compiled to numpy over
the registry's indicators, so one implementation serves the chart, the screener, the watchers, the follow-ups, the
event study and the agent. The three-valued logic is Kleene's, the same as the screener's rows (LP9). The golden tests
compare every function with a plain loop on every bar.
