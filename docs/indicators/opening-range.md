# Opening Range (`opening_range`)

The high and low of each [session](glossary:session)'s first minutes. Day traders mark them every morning: a close above the opening
range's high is the "opening-range breakout", a close back inside it a failed one. Intraday only: on daily and longer
bars there is no session open to measure from.

## What it measures
Where the market settled in its first minutes, when the overnight news is priced and the volume is highest: "has
price left the range it opened in?" The lines appear at the close of the range's last bar (a value earlier would use
bars that have not finished yet), then stay flat until the session ends.

```lab
{"kind": "param", "indicator": "opening_range", "vary": "minutes", "min": 60, "max": 240, "scenario": "reversal", "interval": "1h"}
```

## Formula

$$
\textcolor{#089981}{H^{OR}_t} = \max_{\substack{T_0 \le \tau_k < T_0 + 60m \\ k \le c}} H_k, \qquad \textcolor{#F23645}{L^{OR}_t} = \min_{\substack{T_0 \le \tau_k < T_0 + 60m \\ k \le c}} L_k \qquad (t \ge c), \qquad c = \min\{k : \tau_k + \ell_k \ge T_0 + 60m\}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\textcolor{#089981}{H^{OR}_t}$, $\textcolor{#F23645}{L^{OR}_t}$ | the opening range's high and low, given to the session's bars from $c$ on | price |
| $c$ | the bar that closes the range: the first whose end reaches $T_0 + 60m$ | bar |
| $\ell_k$ | the bar length known at bar $k$: the shortest step between two bars of one session so far (0 before any) | time |
| $T_0$ | the start time of the session's first bar | time |
| $\tau_k$ | the start time of bar $k$ | time |
| $H_k$, $L_k$ | bar $k$'s high and low | price |
| $m$ | the range's length | minutes, default 30 |

The range bars are those that **start** before $T_0 + 60m$, so a bar longer than the range (a 1h bar for a 30-minute
range) is the range on its own. The range is known at the close of its last bar, so that bar gets it, and a close above
it on the very next bar crosses it; the range's earlier bars get no value. The bar length comes only from bars already
seen: on the data's first bar it is not known yet, and with a bar missing at the range's end, the first bar after the
range closes it (its value then covers the range's bars only). Until two bars of one session have been one bar
apart (a gap in the data's first session), the length is too long, and the range closes one bar early, without its
last bar.

## Defaults
| Param | Default | Why |
|---|---|---|
| Minutes | 30 | The most common opening range in the literature (15, 30 and 60 are all in use) |

## Warm-up
None across sessions: each session starts afresh. Within a session, the first value is on the range's last bar (the
sixth 5-minute bar at the default, 9:55 New York, known at its close at 10:00).

## How to read it
- **A close above the high**: price has left the morning's range upward, the classic long breakout; below the low, the
  short one.
- **A close back inside**: the breakout failed; many day traders exit there.
- **The width** $H^{OR} - L^{OR}$ is the morning's volatility: a narrow range on a quiet morning breaks out more often
  and by more relative to it.
- **The length** sets what "the open" is: 5 minutes is the first auction's noise, 60 minutes most of the morning's
  volume.

## Why it works
The argument for the breakout: the first minutes discover the day's price after the overnight news; leaving that range
means the news (or the order flow) is not done. It needs intraday structure: momentum within the day. The synthetic
scenarios here have none: their hourly sessions follow the daily dynamics, with no pattern within a day.

```lab
{"kind": "combo", "scenario": "reversal", "interval": "1h", "horizon": 7, "on": [0],
 "rules": [
  {"label": "Close crosses above the 60-minute opening range's high", "left": {"price": "close"}, "op": "crosses_above",
   "right": {"indicator": {"id": "opening_range", "params": {"minutes": 60}}, "output": "high"}},
  {"label": "Close crosses below the 60-minute opening range's low", "left": {"price": "close"}, "op": "crosses_below",
   "right": {"indicator": {"id": "opening_range", "params": {"minutes": 60}}, "output": "low"}}
 ]}
```

The edge (the mean 7-bar log return after the signal, one session ahead, minus that of every bar, as a percent change
like the lab) with its 95 % interval, seed 1, 1000 hourly bars:

| Scenario | Close above the range's high | Close below the range's low |
|---|---|---|
| Reversal | $+0.15$ % ($-0.71$ to $+1.01$, n = 60) | $-0.40$ % ($-1.35$ to $+0.56$, n = 62) |
| Range | $-0.59$ % ($-1.43$ to $+0.25$, n = 63) | $+0.36$ % ($-0.40$ to $+1.11$, n = 63) |
| Random walk | $-0.11$ % ($-1.11$ to $+0.90$, n = 60) | $+0.04$ % ($-0.89$ to $+0.98$, n = 60) |

Every interval contains 0. Over seeds 1–5 the random walk's signs change from seed to seed (the breakout's edge runs
from $-0.29$ to $+0.22$ %); on the range scenario breakouts fail on every seed (above the high: $-0.68$ to $-0.14$ %,
below the low: $+0.27$ to $+0.72$ %), as a market that reverts to its range should, each interval still containing 0.
That is the honest result: on bars without intraday momentum, the opening range is just another level. Whether real markets have it is a question for real 5-minute bars (the Day leaderboard, on
Alpaca's history). One rule on synthetic samples, no costs: not a [backtest](glossary:backtest), and not investment advice.

## Combine with
- **VWAP**: a breakout above the range's high with price above VWAP has the session's average buyer in profit; below
  VWAP it is a weaker move.
- **The previous day's high and low** (Previous HLC): a range that opens above yesterday's high is a gap; its breakout
  continues the gap.
- **A time filter** (Calendar): breakouts late in the day have little session left to run.

## Differences vs TradingView
- TradingView has no built-in opening range indicator (community scripts differ in the session they use). Here the
  session is the bar's trading session as the data provider stamps it (regular hours by default), and the range is the
  bars that start within its first minutes.

## Pitfalls
- **A value on the range's own bars** would read the future: the high of a 30-minute range is not known at 9:45. It is
  known at the close of the 9:55 bar, so that bar is the first to get it.
- **Daily bars** have no opening range (every value is empty); use 1m to 30m bars.
- **Extended hours**: with pre-market bars in the data, the "session open" moves to 4:00 New York. Use regular hours for
  the classic range.
- **Costs**: a day trader's breakout pays the spread and slippage twice a day; small edges vanish after them.

## Exercise
1. In the lab above, vary the minutes on the reversal scenario: how do the number of breakouts and their edge change?
2. Switch the scenario to range and random walk: is the breakout's edge ever outside its interval on seeds 1–5?
3. In the Strategy tab (Day profile, 5m bars), write "close crosses above the opening range's high" as a long entry with
   a time exit, and backtest it with 3 bps of slippage on a symbol with Alpaca history.
