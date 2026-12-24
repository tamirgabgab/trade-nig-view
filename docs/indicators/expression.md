# Expression (`expr`)

One line drawn from a formula you write, such as `mean(rsi(14), 50)` or
`sma(20) > sma(50) and rising(sma(50), 5)`. **Expression** draws it in its own pane; **Expression (on price)** (`expr_price`) draws it
on the price scale, for a formula whose values are prices (`(high + low) / 2`, `highest(high, 20) * 0.98`). The same
formulas are a [watcher](learn:watchers)'s or a screen's rows (Alerts, Screener), a follow-up's exit condition, an
[event study](learn:event-study)'s condition and the [research agent](learn:research-agent)'s atoms (NT3, ADR 0166),
so the line on the chart shows on every bar what a rule will read. The path from a formula to a rule, and the ways to
see one: [Rules and logic](learn:rules-and-logic).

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
| `a then b within n` | `b` now, and `a` on one of the $n$ bars before it (never the same bar); chains left to right |
| `a then b within m to n` | the same with `a` between $m$ and $n$ bars before |
| `a then b within n while g` | the same, and `g` true on every bar from `a`'s to `b`'s, both included |
| `within(c, n)`, `count(c, n)` | `c` true at least once, and on how many, of the last $n$ bars (this one included) |
| `bars_since(c)`, `bars_since(c, n)` | bars since `c` was last true (0 is now), looking back 100 bars or $n$ |
| `held(c, n)` | `c` true on each of the last $n$ bars |
| `at_least(k, a, b, ...)` | $k$ or more of 2 to 20 conditions true |
| `score(a, w, b, v, ...)` | a number: the sum of the weights whose condition is true (1 to 20 pairs, a weight from −1000 to 1000) |
| `schmitt(x, on, off)`, `schmitt(x, on, off, n)` | true once $x$ is past `on`, until it is past `off` (two written numbers), looking back 100 bars or $n$ |
| `latch(set, reset)`, `latch(set, reset, n)` | true from `set` until `reset`; a last `"set"` or `"toggle"` says what a bar with both does (`"reset"` when left out) |
| `toggle(c, reset)` | turns over on every bar where `c` is true, false again on `reset` |
| `value_when(c, x)` | $x$ on the last bar where `c` was true (a number or a truth) |
| `highest_since(c, x)`, `lowest_since(c, x)` | the largest and the smallest $x$ from that bar to this one |
| `count_since(c, reset)` | on how many bars after the last `reset` `c` was true |
| `rose(c)`, `fell(c)` | `c` is true and was false a bar ago; the mirror |
| `if(c, a, b)` | $a_t$ where `c` is true, $b_t$ where it is false (two numbers or two truths) |
| `percentile_rank(x, n)` | the percent of the $n$ values before $t$ that are at most $x_t$ (Pine's `ta.percentrank`) |
| `sign(x)`, `clip(x, lo, hi)` | 1, 0 or −1; $\min(\max(x, lo), hi)$ |
| `hour`, `minute` (intraday bars), `weekday` (Monday = 1), `month` | the bar's time on its exchange |
| `days_to("holiday")`, `days_to("early_close")` | calendar days to the NYSE's next holiday or early close |
| `$trend` | a saved expression, written out when the formula is saved |

**Precedence**, lowest first: `then … within n while g`, `or`, `and`, `not`, a comparison, `+ -`, `* /`, a unary minus, `**` (right to left:
`2 ** 3 ** 2` is `2 ** 9`), then `.name`. A comparison does not chain: `a < b < c` is an error, write `a < b and b < c`.
Parentheses group as usual. After a sequence they are needed: `a then b within 5 and c` is an error, write
`(a then b within 5) and c`. What follows `while` takes its own `and`: `a then b within 5 while c and d` asks for both
all the way.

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

Over time (LK6), with the truth $c$ and the bars before the first one undecided:

| | One bar is true | None is true, one is undecided | All are false |
|---|---|---|---|
| `within(c, n)` | true | undecided | false |
| `count(c, n)` | the count, or undecided if any bar is | undecided | 0 |
| `bars_since(c, n)` | the bars since the last true one, or undecided if an undecided bar is nearer | undecided | undecided |

`held(c, n)` is the mirror of `within`: one false bar makes it false, all true make it true, else undecided.

Compared with a written number, `bars_since` is decided whenever it can be: when `c` is false on all of the last 100
bars, `bars_since(c) > 50` is true and `bars_since(c) < 10` false, though the number itself is empty. Only a number
beyond its reach stays undecided (`bars_since(c) > 150`: write `bars_since(c, 200) > 150`). Everywhere else, as in
`bars_since(a) < bars_since(b)` or `min(bars_since(a), 9)`, the empty number stays undecided; `within(c, n)` and
`not within(c, n)` are decided there as soon as the bars are.

`a then b within n` is `b` and `within` of `a`'s $n$ earlier bars. `if` is undecided where its condition is, even when
both sides agree. `clip` is undecided where `lo` is above `hi`.

### Gates and memory
With the conditions $c_i$ and the weights $w_i$ (LK7, ADR 0217):

$$
\text{score}_t = \sum_i w_i\, c_{i,t}, \qquad \text{at\_least}(k)_t = \Big[\sum_i c_{i,t} \ge k\Big]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c_{i,t}$ | condition $i$ at bar $t$, 1 true or 0 false | 0 or 1, or undecided |
| $w_i$ | its weight, a number written in the formula | −1000 to 1000 |
| $k$ | how many conditions must be true | 1 to their number (at most 20) |

The score is rounded to 9 decimals and has no value while a condition is undecided. A gate is decided as soon as the
undecided conditions cannot change it: `at_least(2, a, b, c)` is true once two are true, and `score(...) >= 2.5` once
the lowest sum still possible reaches 2.5, or false once the highest does not. This holds for `score(...)` itself
against a written number; elsewhere (`score(...) * 2`) its empty value stays undecided.

`schmitt(x, on, off)` with `on < off` turns true when $x < on$ and false when $x > off$; with `on > off`, true when
$x > on$ and false when $x < off$. Between the two it keeps what the last bar outside them said. That bar is looked for
in the last 100 bars ($n$ with a fourth number): with none there, or with an undecided bar nearer, it is undecided.

### Memory and events
The last bar on which $c$ was true, looking back 100 bars ($n$ with a last number, 250 at most), is its **event** $e$
(LK11, ADR 0230):

$$
\text{value\_when}_t = x_e, \qquad \text{highest\_since}_t = \max(x_e, \dots, x_t), \qquad
\text{count\_since}_t = \sum_{e < i \le t} c_i
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $e$ | the event's bar: `c`'s last true one (`reset`'s, for `count_since`) | $t - n < e \le t$ |
| $x_e$ | the value on it | $x$'s units |

With no event in those bars, or with an undecided bar after it, the value is undecided. It is never "false": the chart
and a watcher, which reads only the last bars, say the same.

The four flip-flops of digital logic, clocked by the bars:

| Flip-flop | Text | On a bar with |
|---|---|---|
| SR | `latch(set, reset)` | `set`: true. `reset`: false. Neither: as before. Both: false |
| JK | `latch(j, k, "toggle")` | the same, and both turn the state over |
| T | `toggle(t, reset)` | `t`: turned over. `reset`: false, also with `t` |
| D, with an enable | `value_when(enable, d)` | `enable`: `d` of this bar. Without it: as before |

`latch(set, reset, "set")` lets the set win on a bar with both. A `toggle` has a reset because its state is the parity
of the events counted from somewhere. A plain D flip-flop is `lag(x, 1)`.

`latch` against `schmitt`: a Schmitt trigger is a latch on one number and its two levels; a latch takes any two
conditions, such as a breakout and the cross of an average.

**A sequence with a range and a guard.** With $m$ to $n$ bars and the guard $g$,

$$
\text{then}_t = b_t \wedge \bigvee_{i=m}^{n} \left( a_{t-i} \wedge g_{t-i} \wedge \dots \wedge g_t \right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a_t, b_t, g_t$ | the first step, the second and the guard at bar $t$ | 0 or 1, or undecided |
| $m, n$ | the fewest and the most bars from the first step to the second | $1 \le m \le n \le 250$; $m = 1$ in `within n` |

### Look-back
$L$, the bars a value at $t$ reads ($t$ included): an indicator's warm-up plus one; `lag`, `change`, `pct`, `rising`
and `falling` add $k$ or $n$, a window (`within`, `count`, `bars_since`, `held`, `schmitt` and the memories too) $n - 1$, a cross or an edge
one, `percentile_rank` and the first side and the guard of `then` $n$; an operator takes its operands' largest. The first value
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
| `count(rising(close, 1), 4)` | 3 | up on bars 2, 3 and 5, down on bar 4 |
| `count(rising(close, 1), 5)` | undecided | bar 1 has no bar before it |
| `within(close < 12, 2)` | 1 (true) | 11 on the bar before |
| `bars_since(close == 12)` | 2 | bar 3 |
| `falling(close, 1) then rising(close, 1) within 2` | 1 (true) | up now, and down on bar 4 |
| `rising(close, 1) then falling(close, 1) within 4` | 0 (false) | not down now |
| `held(close > 10, 4)` | 1 (true) | 11, 12, 11 and 13 |
| `at_least(2, close > 12, rising(close, 1), close > lag(close, 5))` | 1 (true) | two are true, whatever the undecided third is |
| `score(close > 12, 2, falling(close, 1), 1)` | 2 | the first is true (2), the second is not |
| `score(close > 12, 2, close > lag(close, 5), 1) >= 2` | 1 (true) | 2 is reached without the undecided one |
| `schmitt(close, 12, 14)` | 1 (true) | 13 is between the two, and bar 4 (11) was under 12 |
| `schmitt(close, 13, 11)` | 0 (false) | 13 is not over 13, and bar 1 (10) was under 11 |
| `latch(close == 12, close == 10)` | 1 (true) | set on bar 3, no reset since |
| `latch(close > 12, rising(close, 1))` | 0 (false) | both are true now, and the reset wins |
| `latch(close > 12, rising(close, 1), "toggle")` | 1 (true) | reset on bar 3, turned over now |
| `toggle(rising(close, 1), close == 10)` | 1 (true) | turned over on bars 2, 3 and 5 |
| `count_since(rising(close, 1), close == 10)` | 3 | the same three bars |
| `value_when(close == 12, high)` | bar 3's high | the last close of 12 |
| `highest_since(close == 12, close)` | 13 | of 12, 11 and 13 |
| `rose(close > 12)` | 1 (true) | 13 now, 11 a bar ago |
| `close == 11 then close == 13 within 2 to 3` | 1 (true) | bar 2 is three bars back (bar 4, one back, is too near) |
| `close == 10 then close == 13 within 4 while close != 11` | 0 (false) | bars 2 and 4 are 11 |
| `percentile_rank(close, 4)` | 100 | 10, 11, 12 and 11 are all at most 13 |
| `if(close > 12, high, low)` | the bar's high | 13 > 12 |
| `clip(close, 0, 12)` | 12 | 13 is above the highest allowed |

A watcher on `close > 12 and close > lag(close, 5)` would not fire on this bar, and would not count it as false either.

## How to read it

Read a true/false line as the rule's verdict on every closed bar: a step from 0 to 1 is where a watcher with the same
formula fires; a gap is where it can neither fire nor re-arm. A window of $n$ bars lags by about $(n - 1) / 2$ bars,
and a comparison of two smoothed lines flips later than the prices it reads.

The [Logic analyzer](learn:guide-chart#the-logic-analyzer) opens the line into its parts (LK9): one lane of 1 and 0 for
the whole formula and one for each condition its `and`, `or`, `not`, `at_least` and `score` join, so the part that turned it
is seen on the bar where it turned.

A sequence is true on its last step's bar, not on the first one's. It stays true while the last step does, so end it
with an event (`cross_above`) rather than a state (`close > sma(20)`) when one firing per sequence is wanted.

## Limits

At most 500 characters, 20 levels of nesting and 200 parts (saved expressions written out), and the windows along any
path add up to at most 250 bars. An error says where (the column) and what is allowed. Only these names exist: no
Python, no files, nothing else is reachable from a formula; the text is read character by character, never run.
Refused inside a formula: an indicator that reads the whole history (OBV, the anchored VWAP), one confirmed bars
later, one anchored to a time or to the regular open, an intraday-only one on daily bars, one that reads other symbols
or daily bars, and the Expression indicators themselves.

## Where it comes from

The language is ChartLab's own (NT3, ADR 0166; time and sequence LK6, ADR 0215; gates and
the Schmitt trigger LK7, ADR 0217; memory and events LK11, ADR 0230): its own tokenizer and parser into a closed set of nodes, compiled to numpy over
the registry's indicators, so one implementation serves the chart, the screener, the watchers, the follow-ups, the
event study and the agent. The three-valued logic is Kleene's, the same as the screener's rows (LP9). The golden tests
compare every function with a plain loop on every bar.
