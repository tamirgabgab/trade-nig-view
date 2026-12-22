# TRIX (`trix`)

Jack Hutson's TRIX is the one-bar change of an [EMA](learn:ema) taken three times. The triple smoothing removes most
of the bar-to-bar noise, so what is left is the trend's slope. ChartLab computes it as TradingView does, on the log
of the close, so it reads as a smoothed return per bar in basis points. It describes the trend; it is not evidence of
an edge. Paper only; not investment advice.

## What it answers
Is the smoothed trend rising (above 0) or falling (below 0), and is it speeding up or slowing down?

## Formula
$$
T_t = \mathrm{EMA}_n(\mathrm{EMA}_n(\mathrm{EMA}_n(\ln C)))_t, \qquad \mathrm{TRIX}_t = 10\,000\,(T_t - T_{t-1})
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the close | price |
| $n$ | the length of each EMA | bars (default 18) |
| $T_t$ | the triple EMA of the log close | log price |
| $\mathrm{TRIX}_t$ | the change of $T$ | about basis points a bar, around 0 |

A change of a log is a return: $10\,000\,\Delta\ln C \approx 100 \times$ the percent change. **TA-Lib's `TRIX`** is
the percent change of a triple EMA of the price itself: the same shape, other numbers. A close at or below 0 has no
log, so no TRIX.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 18 | the indicator's settings (`app/indicators/trix.py`) |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $3n - 2$ | three EMAs, then one change |

## Worked example
With $n = 1$ every EMA is the value itself, so TRIX is $10\,000\,\Delta\ln C$. Closes 100 then 101:
$10\,000 \times \ln(101/100) = 99.50$, about 100 times the 1 % move. With $n = 18$ the same move is spread over many
bars and the line moves far less.

## How to read it
In its own pane: the **TRIX** line (red), with a zero line.

- **Above 0:** the smoothed trend is rising; **below 0**, falling.
- **Crossing 0** is a turn of the smoothed trend, late by design.
- **Its own peaks** mark where the trend stopped speeding up.

## Limits
- **Late.** Three EMAs of 18 bars lag by many bars; it confirms trends, it does not catch turns.
- **The length** sets how late; tuning it on a backtest is in-sample.

## Where it comes from
- J. K. Hutson, "Good TRIX", *Technical Analysis of Stocks & Commodities*, 1983.
- TradingView's built-in "TRIX" (`10000 * ta.change(ta.ema(ta.ema(ta.ema(math.log(close), n), n), n))`). TA-Lib's
  `TRIX` uses the price, not its log.
- ChartLab: `app/indicators/trix.py`, `docs/LK_PLAN.md` (LK3).
