# Price (`price`)

One field of each bar, drawn as a line over the chart: only the highs, only the lows, only the opens, or an average
of the fields. The simplest indicator there is: it does nothing to the price but choose which part of the bar to show.

## What it measures
A candle carries four prices; a line chart shows one of them, the close. The question this indicator answers is
"what does the series of highs (or lows, or opens) look like on its own?" Add it twice, once with `high` and once
with `low`, and the chart shows the range of every bar as two lines; add it with `hl2` and the line runs through the
middle of every bar. With the chart type set to Line or Area and their own source (the Chart type menu), the chart
itself draws the same field, and the compared symbols follow it.

## Formula
For bar $t$ with open $O_t$, high $H_t$, low $L_t$ and close $C_t$:

$$
y_t = x_t, \qquad x \in \left\{O,\ H,\ L,\ C,\ \tfrac{H+L}{2},\ \tfrac{H+L+C}{3},\ \tfrac{O+H+L+C}{4},\
\tfrac{H+L+2C}{4}\right\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y_t$ | the line's value at bar $t$ (`price`) | price |
| $x_t$ | the chosen source of bar $t$ | price |
| $O_t,\ H_t,\ L_t,\ C_t$ | open, high, low and close of bar $t$ | price |

The averaged sources have the names Pine gives them: `hl2` (the median price), `hlc3` (the typical price), `ohlc4`
(the average price) and `hlcc4` (the weighted close).

## Defaults
| Param | Default | Why |
|---|---|---|
| Source | Close | The price a line chart shows |

## Warm-up
None: the value at bar $t$ is bar $t$'s own field, from the first bar on.

## How to read it
- **High and low together:** two lines that frame every bar. The high line never falls below the low line, so the
  gap between them is the bar's range: a widening gap is a widening range (more volatility).
- **The open against the close:** a close line above the open line is an up day; long stretches of one above the
  other show a trend inside the sessions, not only between them.
- **An average source:** `hlc3` and `ohlc4` move less from bar to bar than the close, because one extreme print
  moves them by a third or a quarter of its size.

## Why it works
It is not a signal and makes no forecast: it is a view of the data. Its use is to see a part of the bar that the
candles hide behind the bodies, and to feed the conditions of a strategy or an alert a source other than the close
("the low crosses below the moving average").

## Combine with
- **A moving average of the same source:** a [SMA](learn:sma) with Source = High over the Price line with Source =
  High smooths the highs.
- **Compare:** the Line chart's source applies to every compared symbol, so "the highs of AAPL and MSFT" is the
  Line chart with Source = High and MSFT compared.

## Differences vs TradingView
TradingView has no "Price" indicator; a Pine script `plot(high)` draws the same line. The averaged sources follow
Pine's definitions exactly.

## Pitfalls
- On a Line or Area chart with the same source the indicator draws over the chart's own line: one of the two is
  enough.
- With ADJ on, older values are dividend-adjusted, like the bars (see [Adjusted prices](learn:adjusted-prices)).
- On a Heikin Ashi chart it reads the Heikin Ashi bars, like every indicator there: its high is not the traded
  high.

## Exercise
1. On AAPL 1D add Price twice, Source = High and Source = Low. Find a week where the two lines move apart: what
   happened to the candles there?
2. Set the chart type to Line with Source = Open, then compare MSFT: which of the two opens higher relative to the
   start of the range?
