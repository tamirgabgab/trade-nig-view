# Ichimoku Cloud (`ichimoku`)

Goichi Hosoda's *Ichimoku Kinko Hyo*, "the balance chart at one glance": four midpoints of the recent range and the
close, read together, with a **cloud** drawn ahead of the price. It describes the trend and where support may sit; it is
not evidence of an edge. Paper only; not investment advice.

## What it answers
Three questions about the recent bars at once. Which way is the trend, and how far is the price from its balance? Is
the short balance above the longer one? And where is the area, drawn ahead of today, that the price is above or below?

- **Conversion line (Tenkan).** The middle of the last 9 bars' range: the short balance.
- **Base line (Kijun).** The middle of the last 26 bars' range: the medium balance.
- **Leading span A** is the average of the two lines, **leading span B** the middle of the last 52 bars' range. Both
  are drawn 25 bars **ahead**: the band between them is the **cloud**, green where A is above B, red where it is below.
- **Lagging span (Chikou).** The close, drawn 25 bars **back**: it lets the eye compare today's close with the bars of
  25 sessions ago.

## Formula
With the middle of the last $k$ bars' range

$$
M_k(t) = \frac{1}{2}\left(\max_{j<k} H_{t-j} + \min_{j<k} L_{t-j}\right)
$$

$$
\mathrm{Tenkan}_t = M_c(t), \qquad \mathrm{Kijun}_t = M_b(t), \qquad
A_t = \frac{\mathrm{Tenkan}_t + \mathrm{Kijun}_t}{2}, \qquad B_t = M_s(t), \qquad \mathrm{Chikou}_t = C_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H$, $L$, $C$ | the bar's high, low and close | price |
| $M_k(t)$ | the middle of the high-low range of the $k$ bars up to $t$ | price |
| $c$, $b$, $s$ | the conversion, base and span B lengths | bars (9, 26, 52) |
| $A_t$, $B_t$ | the leading spans computed on bar $t$ | price |
| $d$ | the displacement | bars (26) |

**Every value at bar $t$ uses only bars up to $t$.** The shifts are drawing only. The chart draws $A$ and $B$ of bar
$t$ at bar $t + d - 1$ (TradingView's `offset = displacement - 1`), past the last bar too, and the lagging span of bar
$t$ at bar $t - d + 1$. So the cloud under bar $t$ is the spans of bar $t - d + 1$, which the indicator also gives as
**Cloud A** and **Cloud B** (not drawn):

$$
\mathrm{CloudA}_t = A_{t-d+1}, \qquad \mathrm{CloudB}_t = B_{t-d+1}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{CloudA}_t$, $\mathrm{CloudB}_t$ | the cloud drawn under bar $t$, for rules | price |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Conversion line length ($c$) | 9 | the indicator's settings (`app/indicators/ichimoku.py`) |
| Base line length ($b$) | 26 | the indicator's settings |
| Leading span B length ($s$) | 52 | the indicator's settings |
| Displacement ($d$) | 26 (drawn 25 bars ahead and back) | the indicator's settings |
| Warm-up | the cloud under the bar from bar $\max(c, b, s) - 1 + d - 1$ | the slowest output |

## Worked example
Four bars, with $c = 1$, $b = 2$, $s = 3$ and $d = 2$ (drawn one bar ahead and back).

| Bar | H | L | C | Tenkan | Kijun | Span A | Span B | Cloud A | Cloud B |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 10 | 8 | 9 | 9 | | | | | |
| 1 | 12 | 9 | 11 | 10.5 | 10 | 10.25 | | | |
| 2 | 11 | 10 | 10 | 10.5 | 10.5 | 10.5 | 10 | 10.25 | |
| 3 | 13 | 9 | 12 | 11 | 11 | 11 | 11 | 10.5 | 10 |

- **Bar 2:** the Kijun is the middle of bars 1 and 2, $(12 + 9)/2 = 10.5$; span B the middle of bars 0 to 2,
  $(12 + 8)/2 = 10$.
- **Cloud A on bar 2** is span A of bar 1 (10.25): the value the chart draws over bar 2.
- **Bar 3's spans** (11 and 11) are drawn one bar after the last bar: the cloud ahead.

## How to read it
On the price pane: the Conversion line (blue), the Base line (red), the Lagging span (green), the two leading spans and
the cloud between them, ahead of the last bar.

- **Price above the cloud** is read as an up trend, below it as a down trend, inside it as no clear trend. For a rule,
  "close above the cloud" is `close > max(ichimoku().cloud_a, ichimoku().cloud_b)` in an
  [Expression](learn:expression).
- **Tenkan over Kijun** is the short balance over the medium one, the usual "cross" signal.
- **The cloud ahead** is the spans of the last 25 bars: it changes as new bars come, it is not a forecast.
- **Rules cannot read the lagging span.** Where it is drawn, it shows a close that the bar under it did not know yet.

## Limits
- **Lag.** Every line is a midpoint of a window of up to 52 bars: it follows the price, late.
- **Not a forecast.** The cloud ahead holds only the past; drawing it ahead does not make it predictive.
- **Thresholds are conventions.** 9, 26 and 52 come from a six-day trading week of the 1930s, not from a test; a
  backtest that tunes them is in-sample until checked on later data.
- **The first bars of a window.** The chart loads history before the first bar shown, but the 25 bars at the left edge
  of the whole history have no spans drawn over them.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- Goichi Hosoda (pen name Ichimoku Sanjin), *Ichimoku Kinko Hyo*, 1969 (developed from the late 1930s).
- TradingView's built-in "Ichimoku Cloud" script: the defaults and the `displacement - 1` offset.
- ChartLab: `app/indicators/ichimoku.py`, ADR 0177, `docs/XY_PLAN.md` (XY5).
