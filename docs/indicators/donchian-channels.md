# Donchian Channels (`donchian`)

The highest high and the lowest low of the last $n$ bars, and the line halfway between them. The channel is the range
price has traded in lately; a close beyond it is a **breakout**, the oldest rule of trend following (Richard
Donchian's four-week rule, the Turtle traders' 20 and 55 days).

## What it measures
The extent of the recent range, in price: "has price just done something it has not done in $n$ bars?" Unlike the
Envelope or Bollinger Bands the channel is not centred on an average and has no width parameter: it is the range
itself, so it widens at once on a new extreme and narrows only when the extreme leaves the window.

```lab
{"kind": "param", "indicator": "donchian", "vary": "length", "min": 5, "max": 100, "scenario": "reversal"}
```

## Formula

$$
\textcolor{#2962FF}{U_t} = \max_{0 \le k < n} H_{t-k}, \qquad \textcolor{#2962FF}{L_t} = \min_{0 \le k < n} L^{\text{low}}_{t-k}, \qquad \textcolor{#FF6D00}{B_t} = \frac{\textcolor{#2962FF}{U_t} + \textcolor{#2962FF}{L_t}}{2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\textcolor{#2962FF}{U_t}$, $\textcolor{#2962FF}{L_t}$ | the upper and lower channel: the highest high and the lowest low of the window | price |
| $\textcolor{#FF6D00}{B_t}$ | the basis: the middle of the channel | price |
| $H_t$, $L^{\text{low}}_t$ | bar $t$'s high and low | price |
| $n$ | the window, the current bar included | bars, default 20 |

The window includes bar $t$ itself, so $C_t \le H_t \le U_t$ always: the close can never be above its own bar's
upper channel. A breakout compares the close with the channel of the bars **before** it,

$$
C_t > \textcolor{#2962FF}{U_{t-1}} = \max_{1 \le k \le n} H_{t-k}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$ | bar $t$'s close | price |
| $U_{t-1}$ | the upper channel one bar ago: the highest high of the $n$ bars before $t$ | price |

In the rule editor that is the upper output with **Bars back** set to 1.

## Defaults
| Param | Default | Why |
|---|---|---|
| Length | 20 | TradingView default; about a month of daily bars (Donchian's four weeks) |

## Warm-up
First valid bar index $n-1$ (19 at the default): all three lines start together, once the window is full.

## How to read it
- **A new high or low**: the channel steps outward on the bar that makes it and stays there for $n$ bars, then drops
  back when that bar leaves the window. The lines are flat most of the time and move in steps.
- **A close above the upper channel of the bar before**: price is higher than at any point of the last $n$ bars. Whether
  that is a trend starting or a range about to snap back depends on the market (next section).
- **The width** $U_t - L_t$ is a volatility measure in price units: a narrow channel after a wide one is a market that
  has gone quiet.
- **The basis** is not an average of prices but the middle of the range; in a steady trend price runs near one channel
  and far from the basis.
- **The length** sets what counts as an extreme: 20 days is a month's range, 55 a quarter's, 52 weeks a year's.

## Why it works
A breakout rule assumes that moves **persist**: a market at a new high is more likely to go on up than an average bar.
On a [random walk](glossary:random-walk) the future does not depend on the past range, so there is no [edge](glossary:edge). With a persistent
[drift](glossary:drift) (the reversal [scenario](glossary:scenario): $\pm 0.25$ % a bar for long stretches) a new high happens while the drift is up,
and the drift goes on: **follow the breakout**. Around a fixed level ([mean reversion](glossary:mean-reversion), the range scenario) a new high is
a stretch from the level, and price returns: **fade it**.

```lab
{"kind": "combo", "scenario": "reversal", "horizon": 10, "on": [0],
 "rules": [
  {"label": "Close crosses above the 20-bar upper channel (one bar ago)", "left": {"price": "close"}, "op": "crosses_above",
   "right": {"indicator": {"id": "donchian", "params": {"length": 20}}, "output": "upper", "ago": 1}},
  {"label": "Close crosses below the 20-bar lower channel (one bar ago)", "left": {"price": "close"}, "op": "crosses_below",
   "right": {"indicator": {"id": "donchian", "params": {"length": 20}}, "output": "lower", "ago": 1}}
 ]}
```

The edge (the mean 10-bar log return after the signal, minus that of every bar, as a percent change like the lab) with
its 95 % interval, seed 1, 1000 bars:

| Scenario | Close above the upper channel | Close below the lower channel |
|---|---|---|
| Reversal | $+1.80$ % ($+0.29$ to $+3.33$, n = 26) | $-1.64$ % ($-3.10$ to $-0.16$, n = 29) |
| Range | $-3.11$ % ($-4.61$ to $-1.58$, n = 21) | $+2.33$ % ($+0.70$ to $+3.98$, n = 22) |
| Random walk | $+0.94$ % ($-0.82$ to $+2.74$, n = 18) | $+0.79$ % ($-0.66$ to $+2.27$, n = 33) |
| Uptrend | $-0.21$ % ($-1.51$ to $+1.11$, n = 35) | $-1.09$ % ($-3.56$ to $+1.43$, n = 15) |

On the reversal the breakout's edge is positive on all of seeds 1–5 ($+0.99$ to $+3.00$ %), on the range negative on
all of them ($-1.09$ to $-3.53$ %). The uptrend has a constant drift: every bar rises on average, so a new high adds
nothing to it (the edge is measured against all bars). One rule on synthetic samples, no costs: not a
[backtest](glossary:backtest), and not investment advice.

## Combine with
- **A longer trend filter** (the close above SMA 200, or a weekly average): take only the breakouts in the direction of
  the larger trend, the usual way to cut the false starts in a range.
- **ATR** for the stop and the size: a channel breakout says when, the ATR how far a normal move goes (the Turtles
  sized every trade by it).
- **A shorter exit channel**: in at a 20-bar high, out at a 10-bar low (two Donchian indicators of different lengths),
  so a trade is not stopped out by the first pullback of a trend.

## Differences vs TradingView
- The same lines and default as TradingView's Donchian Channels (length 20, the current bar in the window).
- TradingView adds an **Offset** that shifts the plot; here the rules use **Bars back** on the operand instead, which
  is the same thing for a rule and keeps the chart's lines where the values belong.

## Pitfalls
- **"Close above the upper channel" never fires** without Bars back 1: the window includes the bar itself.
- **A breakout costs twice**: it buys at a new high, often after a gap, so the fill is worse than the signal's close.
  Test it with slippage.
- **Most breakouts fail in a range.** The edge lives in the minority that start trends; a breakout system usually has a
  hit rate under 50 % and wins by its large trades.
- **The channel has no lag in the usual sense** but a fixed memory: an old extreme holds the line for exactly $n$ bars,
  then the line jumps.

## Exercise
1. In the lab above, switch the scenario between reversal, range and random walk: in which does the breakout rule have
   an edge, and in which the opposite rule?
2. Vary the length from 10 to 55 on the reversal scenario: how do the number of signals and the edge change?
3. In the Strategy tab, write "close crosses above the Donchian upper (Bars back 1)" as a long entry with "close
   crosses below the Donchian lower (Bars back 1)" of a 10-bar channel as its exit, and backtest it on SPY with 2 bps
   of slippage.
