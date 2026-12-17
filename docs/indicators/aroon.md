# Aroon (`aroon`)

Tushar Chande's Aroon ("dawn's early light" in Sanskrit) says how recent the highest high and the lowest low of the
last bars are. A new high today gives Aroon Up 100; a high about to leave the window gives 0. It describes the trend's
age; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Is the market still making new highs (or new lows), or did the last one happen long ago? A trend that keeps making
fresh extremes keeps its line near 100; a range lets both lines drift down.

## Formula
Over the last $n + 1$ bars, with $a_t$ the bars since the highest high and $b_t$ the bars since the lowest low:

$$
\mathrm{Up}_t = 100\,\frac{n - a_t}{n}, \qquad \mathrm{Down}_t = 100\,\frac{n - b_t}{n}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | the length | bars (default 14) |
| $a_t$ | bars back to the highest high of bars $t - n$ to $t$ (the newest on a tie) | 0 to $n$ |
| $b_t$ | bars back to the lowest low of the same bars (the newest on a tie) | 0 to $n$ |
| $\mathrm{Up}_t$, $\mathrm{Down}_t$ | Aroon Up and Aroon Down | 0–100, in steps of $100/n$ |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 14 (a window of 15 bars) | the indicator's settings (`app/indicators/aroon.py`) |
| Levels | none | |
| Warm-up | from bar $n$ | the window needs $n + 1$ bars |

## Worked example
Five bars with $n = 2$ (windows of 3 bars).

| Bar | High | Low | Bars since the high | Up | Bars since the low | Down |
|---|---|---|---|---|---|---|
| 0 | 1 | 5 | | | | |
| 1 | 3 | 4 | | | | |
| 2 | 2 | 4 | 1 | 50 | 0 | 100 |
| 3 | 2 | 6 | 2 | 0 | 1 | 50 |
| 4 | 1 | 7 | 1 | 50 | 2 | 0 |

- **Bar 2:** the high 3 is one bar old, $100 \times (2 - 1)/2 = 50$; the low 4 is on bars 1 and 2, and the newer
  counts, so Down is 100.
- **Bar 4:** bars 2 and 3 tie at the high 2; the newer, one bar old, gives 50.

## How to read it
In its own pane: **Aroon Up** (orange) and **Aroon Down** (blue), from 0 to 100.

- **Up near 100, Down near 0:** new highs keep coming; an up trend.
- **Down near 100, Up near 0:** the mirror, a down trend.
- **Both low:** no recent extreme on either side; a range.
- **Up crossing over Down** is the usual signal that the new highs have become more recent than the new lows.

## Limits
- **Steps.** It moves in steps of $100/n$ and only says *when* the extreme was, not how far the price went.
- **Ties.** On equal highs ChartLab counts the newer bar, as TA-Lib does; TradingView's tie is not documented.
- **Conventions.** The length 14 comes from practice, not from a test; tuning it on a backtest is in-sample.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- T. S. Chande introduced Aroon in 1995 (*Technical Analysis of Stocks & Commodities*).
- TA-Lib's `AROON` (the second reference of the tests) and TradingView's built-in "Aroon" script.
- ChartLab: `app/indicators/aroon.py`, ADR 0177, `docs/XY_PLAN.md` (XY5).
