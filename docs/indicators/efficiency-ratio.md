# Efficiency Ratio (`efficiency_ratio`)

Perry Kaufman's Efficiency Ratio is the net move of the last $n$ bars over the path the price walked to make it: 1
when every bar moved the same way, near 0 when the moves cancelled out. It is the ratio inside
[KAMA](learn:kama), shown on its own. It describes how directional the window was, not which way; it is not
evidence of an edge. Paper only; not investment advice.

## What it answers
Of all the ground the price walked over the last $n$ bars, how much was net progress?

## Formula
$$
\mathrm{ER}_t = \frac{\lvert x_t - x_{t-n} \rvert}{\sum_{i<n} \lvert x_{t-i} - x_{t-i-1} \rvert}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | the source (default the close) | price |
| $n$ | the length | bars (default 10) |
| $\mathrm{ER}_t$ | the Efficiency Ratio | 0 to 1 |

The net move can never be longer than the path, so ER stays between 0 and 1. It has **no direction**: a straight
fall is 1, like a straight rise. **A fully flat window** (no move at all) has no ER: 0/0 is empty on the chart,
never a made-up number. (KAMA's own smoothing treats that window as 1, so it keeps its last value; the indicator on
its own shows nothing.)

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 10 | the indicator's settings (`app/indicators/efficiency_ratio.py`) |
| Source | close | |
| Warm-up | from bar $n$ | |

## Worked example
Closes 10, 11, 10.5, 12, 13.5 with $n = 3$:

| Bar | Net move | Path | ER |
|---|---|---|---|
| 3 | 12 − 10 = 2 | 1 + 0.5 + 1.5 = 3 | 0.67 |
| 4 | 13.5 − 11 = 2.5 | 0.5 + 1.5 + 1.5 = 3.5 | 0.71 |

## How to read it
In its own pane: the **ER** line (orange), from 0 to 1.

- **Near 1:** the window moved in a straight line; trend-following rules have had a clean trend.
- **Near 0:** the moves cancelled out; the price went nowhere for all its movement.
- **Compared across symbols** it is fair: it has no units.

## Limits
- **No direction.** Read the price, or the sign of $x_t - x_{t-n}$, for that.
- **Short windows are noisy**: with $n = 1$ it is always 1 (or empty).
- **The length** changes the reading; tuning it on a backtest is in-sample.

## Where it comes from
- P. J. Kaufman, *Smarter Trading* (1995) and *Trading Systems and Methods*.
- TradingView has no built-in Efficiency Ratio; its KAMA uses the same ratio inside. TA-Lib has none (only KAMA).
- ChartLab: `app/indicators/efficiency_ratio.py`, `docs/LK_PLAN.md` (LK2).
