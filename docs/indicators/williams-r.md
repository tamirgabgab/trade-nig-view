# Williams %R (`willr`)

Larry Williams' %R says where the close sits in the high-low range of the last bars, from −100 (at the lowest low) to
0 (at the highest high). It is the [Stochastic](learn:stochastic)'s raw %K moved down by 100. It describes a position in
a range; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Is today's close near the top of the recent range or near its bottom? Near 0, the close is at the highs; near −100,
at the lows.

## Formula
Over the last $n$ bars:

$$
\%R_t = 100\,\frac{x_t - HH_t}{HH_t - LL_t}, \qquad
HH_t = \max_{k<n} H_{t-k}, \qquad LL_t = \min_{k<n} L_{t-k}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_t$ | the source, the close by default | price |
| $H$, $L$ | the bar's high and low | price |
| $HH_t$, $LL_t$ | the highest high and the lowest low of the window | price |
| $n$ | the length | bars (default 14) |
| $\%R_t$ | the index | −100 to 0 |

A window whose high equals its low has no range and no %R.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 14 | the indicator's settings (`app/indicators/willr.py`) |
| Source | close | the indicator's settings |
| Levels | −20, −50, −80, the band between −80 and −20 shaded | drawn in the pane |
| Warm-up | from bar $n - 1$ | |

## Worked example
Six bars with $n = 2$.

| Bar | H | L | C | $HH$ | $LL$ | %R |
|---|---|---|---|---|---|---|
| 0 | 10 | 8 | 9 | | | |
| 1 | 12 | 9 | 12 | 12 | 8 | $100 \times (12 - 12)/4 = 0$ |
| 2 | 12 | 10 | 11 | 12 | 9 | $100 \times (11 - 12)/3 = -33.33$ |
| 3 | 11 | 11 | 11 | 12 | 10 | $100 \times (11 - 12)/2 = -50$ |
| 4 | 11 | 11 | 11 | 11 | 11 | no range |
| 5 | 11 | 10 | 10 | 11 | 10 | $100 \times (10 - 11)/1 = -100$ |

## How to read it
In its own pane: the **%R** (purple), with the levels −20, −50 and −80.

- **Over −20:** the close is near the top of the range; **under −80**, near the bottom.
- **Leaving the zone** (falling back under −20, or rising over −80) is the usual signal, more than being in it.
- **In a strong trend** it can stay near 0 (or −100) for a long time.

## Limits
- **Fast and noisy.** It has no smoothing; a single bar can move it from one end to the other.
- **The sign.** TradingView's convention, −100 to 0; some books use 0 to 100 with the scale reversed.
- **Conventions.** 14 bars and −20/−80 come from practice, not from a test; tuning them on a backtest is in-sample.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- L. R. Williams, *How I Made One Million Dollars Last Year Trading Commodities*, 1973.
- TradingView's built-in "Williams Percent Range" script; TA-Lib's `WILLR`.
- ChartLab: `app/indicators/willr.py`, ADR 0176, `docs/XY_PLAN.md` (XY6).
