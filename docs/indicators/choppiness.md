# Choppiness Index (`chop`)

E. W. Dreiss's Choppiness Index compares the path the price travelled over $n$ bars (the sum of the true ranges)
with the ground it covered (the window's high-low span): near 100 the market went back and forth, near 0 it moved in
one direction. It describes the window's shape, not its direction; it is not evidence of an edge. Paper only; not
investment advice.

## What it answers
Over the last $n$ bars, was the market trending (low) or chopping sideways (high)?

## Formula
$$
\mathrm{CHOP}_t = 100\,\frac{\log_{10}\!\left(\sum_{i<n} \mathrm{TR}_{t-i} \,/\, (H^{\max}_n - L^{\min}_n)\right)}{\log_{10} n}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{TR}_t$ | the true range ([ATR](learn:atr)'s page); bar 0's is its high minus its low | price |
| $H^{\max}_n, L^{\min}_n$ | the highest high and lowest low of the last $n$ bars | price |
| $n$ | the length | bars (default 14, at least 2) |
| $\mathrm{CHOP}_t$ | the Choppiness Index | usually 0 to 100 |

A window that moves one way with no overlap sums its true ranges to its span: CHOP is 0. A window whose $n$ bars
each span the whole range sums to $n$ times the span: CHOP is 100. A gap from a close outside the window can push
it above 100: a little as a rule, to 155 after a gap of 40 % in a quiet window. **A window with no range** (every high equal to every low) has no CHOP: empty, never a
made-up number.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 14 | the indicator's settings (`app/indicators/chop.py`) |
| Levels | 61.8 and 38.2, the band between them shaded | drawn in the pane |
| Warm-up | from bar $n - 1$ | |

## Worked example
Five bars (high, low, close): (11, 9, 10), (12, 10, 11), (12.5, 10.5, 12), (13, 11.5, 12), (14, 12, 13.5), with
$n = 3$. The true ranges are 2, 2, 2, 1.5 and 2.

| Bar | Sum of TR | Span | Ratio | CHOP |
|---|---|---|---|---|
| 2 | 6 | 12.5 − 9 = 3.5 | 1.71 | 49.06 |
| 3 | 5.5 | 13 − 10 = 3 | 1.83 | 55.17 |
| 4 | 5.5 | 14 − 10.5 = 3.5 | 1.57 | 41.14 |

## How to read it
In its own pane: the **CHOP** line (blue), with the levels 61.8 and 38.2 and the band between them shaded.

- **Above 61.8:** the window was choppy; trend-following rules have had little to follow.
- **Below 38.2:** the window trended; it says nothing about which way.
- **A fall from above 61.8** is the market leaving a range; a rise from below 38.2 is a trend losing its way.

## Limits
- **No direction.** Pair it with the price or a trend indicator to know which way.
- **The levels are Fibonacci numbers by tradition**, not tested thresholds.
- **The length** changes the reading a lot; tuning it on a backtest is in-sample.

## Where it comes from
- E. W. Dreiss's Choppiness Index.
- TradingView's built-in "Choppiness Index" (`100 * log10(sum(atr(1), length) / (highest(length) -
  lowest(length))) / log10(length)`). TA-Lib has none.
- ChartLab: `app/indicators/chop.py`, `docs/LK_PLAN.md` (LK2).
