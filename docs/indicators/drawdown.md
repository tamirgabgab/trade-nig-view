# Drawdown from the Peak (`drawdown`)

How far the price is below its highest close of the last year. It is what a holder who bought at the top has lost so
far. It describes where the price is, not where it goes. It is not evidence of an edge. Paper only; not investment
advice.

## What it answers
How deep is the fall from the last peak, and has it been recovered?

## Formula
$$
D_t = 100\left(\frac{C_t}{\max_{0 \le k < n} C_{t-k}} - 1\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$ | the close | price |
| $n$ | how far back the peak is searched, the current bar included | bars (default 252) |
| $D_t$ | the drawdown | %, 0 at a new high; under −100 only for a price below 0 |

It is the [nearness to the 52-week high](learn:high-52w) of closes read from the top: 95 % of the high is a drawdown of
−5 %.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Peak of the last | 252 bars | the indicator's settings (`app/indicators/drawdown.py`) |
| Levels | 0, −10, −20 | drawn in the pane: a new high, a correction, a bear market by the usual names |
| Warm-up | from bar $n - 1$ (251) | |

## Worked example
Closes 100, 120, 90, 60, 66 with $n = 4$: on the last bar the peak of the last four is 120, so
$D = 100\,(66/120 - 1) = -45$ %. With $n = 2$ the peak is 66 itself and the drawdown is 0.

## How to read it
In its own pane: the **Drawdown %** line (red), at 0 or below it.

- **At 0:** the highest close of the window is today's.
- **Falling:** the loss from the peak grows. **Rising:** it is being recovered.
- **In an alert:** `drawdown(252) < -20`, or crossing −10.

## Limits
- **The peak is forgotten after $n$ bars.** In a fall longer than a year the line rises although the price did not:
  the old peak left the window. Set a longer window for that. The peak of all of history is not offered, because the
  value would depend on how much history is loaded, and an alert could not read it.
- **Closes only:** the fall inside a bar, from its high to its low, is not in it.
- **Dividends** are in it only when the chart's prices are adjusted for them.

## Where it comes from
- The drawdown of the [backtest's metrics](learn:risk-metrics), on the price and over a window.
- ChartLab: `app/indicators/drawdown.py` (over `high_52w`'s nearness), ADR 0213.
