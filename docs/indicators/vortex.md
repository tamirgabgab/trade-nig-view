# Vortex Indicator (`vortex`)

Botes and Siepman's Vortex Indicator measures the up and down "vortex movement" of each bar (from the previous low
to today's high, and from the previous high to today's low) as a share of the true range. VI+ above VI− is an up
trend. It describes the recent bars; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Over the last $n$ bars, was the upward reach (highs above earlier lows) bigger than the downward reach (lows below
earlier highs), and by how much compared with the bars' ranges?

## Formula
$$
\mathrm{VI}^{+}_t = \frac{\sum_{i<n} \lvert H_{t-i} - L_{t-i-1} \rvert}{\sum_{i<n} \mathrm{TR}_{t-i}}, \qquad
\mathrm{VI}^{-}_t = \frac{\sum_{i<n} \lvert L_{t-i} - H_{t-i-1} \rvert}{\sum_{i<n} \mathrm{TR}_{t-i}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H_t, L_t$ | the bar's high and low | price |
| $\mathrm{TR}_t$ | the true range ([ATR](learn:atr)'s page) | price |
| $n$ | the length | bars (default 14) |
| $\mathrm{VI}^{\pm}_t$ | the two vortex lines | ratio, around 1 (never below 0) |

Each sum needs the bar before, so the first value is at bar $n$. **A window with no true range** has no value:
empty, never a made-up number.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 14 | the indicator's settings (`app/indicators/vortex.py`) |
| Warm-up | from bar $n$ | |

## Worked example
The five bars of the [Choppiness Index](learn:choppiness) page, with $n = 3$. The up movements of bars 1 to 4 are
3, 2.5, 2.5, 2.5; the down movements 1, 1.5, 1, 1; the true ranges 2, 2, 1.5, 2.

| Bar | Up sum | Down sum | TR sum | VI+ | VI− |
|---|---|---|---|---|---|
| 3 | 8 | 3.5 | 5.5 | 1.45 | 0.64 |
| 4 | 7.5 | 3.5 | 5.5 | 1.36 | 0.64 |

## How to read it
In its own pane: **VI+** (blue) and **VI−** (pink).

- **VI+ above VI−:** the highs have been reaching above the earlier lows more than the lows below the earlier highs,
  an up trend; the reverse is a down trend.
- **The cross** of the two lines is the classic signal; the wider the gap, the stronger the trend.
- **Both near 1** with frequent crosses is a market with no trend.

## Limits
- **Crosses whipsaw** in a range, as any crossover does.
- **The length.** 14 comes from the original article; tuning it on a backtest is in-sample.
- **A gap** counts whole in the true range, and in the movements it adds to the larger one what it takes from the
  smaller, so the two lines of a gappy symbol sum to less.

## Where it comes from
- E. Botes and D. Siepman, "The Vortex Indicator", *Technical Analysis of Stocks & Commodities*, January 2010.
- TradingView's built-in "Vortex Indicator". TA-Lib has none.
- ChartLab: `app/indicators/vortex.py`, `docs/LK_PLAN.md` (LK2).
