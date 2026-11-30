# Forecast: P(up) and expected return (`forecast`)

The [forecast](learn:forecasting)'s answer as a line on the chart: at each bar, the probability that the close is higher $h$ bars
later, and the expected return. The model is refitted every few bars on what was known then, so the line never uses
the future and can feed a rule ("enter when P(up) is above 55 %").

## What it measures
"Given the last bars' gaps, returns, wicks and volatility, how often did a bar like this one end higher $h$ bars
later?" It is the share of the model's scenarios that end up, read from the same fit the Forecast tab draws as a fan.
Near 50 % the model sees nothing; far from it, it sees a pattern in the past that it expects to repeat.

```lab
{"kind": "param", "indicator": "forecast", "vary": "horizon", "min": 1, "max": 20, "scenario": "uptrend"}
```

## Formula

$$
\textcolor{#2962FF}{P^{up}_t} = \frac{100}{J}\sum_{j=1}^{J} \mathbf{1}\big[\mu_t + e_j > 0\big], \qquad \textcolor{#FF9800}{E_t} = 100\, s_t \Big(\mu_t + \frac{1}{J}\sum_{j=1}^{J} e_j\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\textcolor{#2962FF}{P^{up}_t}$ | the share of the scenarios whose close $h$ bars later is above $C_t$ | %, 20 to 80 |
| $\textcolor{#FF9800}{E_t}$ | the scenarios' mean log return over the horizon | %, a few tenths |
| $\mu_t$ | the model's location of the scaled return at bar $t$ (ridge regression on the last bars' features) | scaled units |
| $s_t$ | the HAR forecast of the horizon's range: the scale | log return |
| $e_j$ | the fit's residuals of the scaled return, one per training bar | scaled units |
| $J$ | the training bars of the fit | up to the window, default 500 |

The fit is the Forecast tab's model C (ridge regression of the scaled targets, a HAR model of the range for the
scale), refitted at the first bar $T$ of each session, week or month on the training bars whose outcome is known at
$T$ ($s + h \le T$):

$$
\hat\beta_T = \arg\min_\beta \sum_{s \le T - h} \big(z_s - x_s^\top \beta\big)^2 + \alpha \lVert\beta\rVert^2
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T$ | a refit origin: the first bar of a session, week or month | bar |
| $z_s$ | the scaled return target of training bar $s$ | scaled units |
| $x_s$ | its features: the gaps, returns and wicks of the last 3 bars and the HAR range terms | standardised |
| $\alpha$ | the ridge penalty | 100 |

The bars from $T$ to the next origin are forecast with that fit and their own features: every value uses bars up to
its own only.

## Defaults
| Param | Default | Why |
|---|---|---|
| Horizon, bars | 5 | A week of daily bars (the Position profile's short horizon) |
| Refit every | Month | About 21 daily bars: often enough to follow the market, few enough fits to be fast; a calendar origin, so a value does not depend on where the chart starts |
| Training bars | 500 | Two years of daily bars, the Forecast tab's default window |

## Warm-up
The first value is at the first refit origin with 60 training bars whose outcome is known: about $82 + h$ bars, then
on to the next month's first bar at the defaults. From there every bar has a value.

## How to read it
- **Above 50 %**: the model expects a rise; the further, the more often such bars rose in its window.
- **The expected return** says how much: a P(up) of 60 % with an expected return of $+0.02$ % is a coin that is barely
  bent; a rule should require it to beat the costs.
- **Steps at the refits**: the line can jump at a refit origin, when the fit changes.
- **On a trending market** the model learns the drift: P(up) sits above 50 % for long stretches. That is the drift,
  not a timing signal.

## Why it works
It works where the past bars carry information about the next ones: a drift, momentum, or a volatility pattern. On a
[random walk](glossary:random-walk) they carry none, and the line wanders around 50 % (its average over the 1000 bars runs from 45.9 to
54.9 % on seeds 1–5: noise). Crossing a threshold is then an event like any other:

```lab
{"kind": "combo", "scenario": "reversal", "horizon": 5, "on": [1],
 "rules": [
  {"label": "P(up) crosses above 60 %", "left": {"indicator": {"id": "forecast", "params": {}}, "output": "p_up"},
   "op": "crosses_above", "right": {"value": 60}},
  {"label": "P(up) crosses below 40 %", "left": {"indicator": {"id": "forecast", "params": {}}, "output": "p_up"},
   "op": "crosses_below", "right": {"value": 40}}
 ]}
```

The edge (the mean 5-bar log return after the signal, minus that of every bar, as a percent change like the lab) with
its 95 % interval, seed 1, 1000 daily bars, the defaults:

| Scenario | P(up) crosses above 60 % | P(up) crosses below 40 % |
|---|---|---|
| Reversal | $+0.03$ % ($-0.63$ to $+0.69$, n = 71) | $-0.79$ % ($-1.77$ to $+0.19$, n = 33) |
| Random walk | $-1.30$ % ($-2.77$ to $+0.19$, n = 25) | $-0.09$ % ($-0.89$ to $+0.71$, n = 57) |
| Range | $+0.12$ % ($-0.85$ to $+1.09$, n = 41) | $-0.82$ % ($-1.55$ to $-0.07$, n = 46) |
| Uptrend | $-0.09$ % ($-0.72$ to $+0.55$, n = 73) | $+0.13$ % ($-1.03$ to $+1.31$, n = 14) |

Over seeds 1–5, only one cell keeps its sign: on the reversal, a fall below 40 % is followed by a fall on every seed
($-0.32$ to $-2.31$ %, its interval below 0 on two), where the persistent drift turns down. The rise above 60 % has no
consistent edge anywhere, and on the uptrend the model's P(up) averages 56 to 65 % (the drift), so its crossings add
nothing. A forecast is only as good as the pattern it finds; the leaderboard's forecast families test it out of sample,
after costs. One rule on synthetic samples, no costs: not a [backtest](glossary:backtest), and not investment advice.

## Combine with
- **A trend filter** (the price above a long average): take the forecast's longs only in the trend's direction.
- **The expected return against the costs**: require $E_t$ above twice the cost of a fill, or the edge pays the broker.
- **Market regime**: a trending regime is where a drift-learning model has something to learn.

## Differences vs TradingView
- TradingView has no forecast indicator; this is the app's own Forecast tab (Phase 3) as a line, refitted on a fixed
  schedule instead of auto-tuned (the auto-tuning compares windows on a whole history, which a causal line cannot
  repeat at every bar).

## Pitfalls
- **The training window shapes the answer**: 500 bars of a bull market teach the model a drift up.
- **P(up) is not an edge.** A 55 % chance of a tiny rise and a 45 % chance of a large fall loses money; read the
  expected return beside it.
- **The horizon and the rule's exit must match**: a 5-bar forecast says nothing about a trade held for 50 bars.
- **Cost of the line**: each refit fits a regression; on years of 5-minute bars, refit once a session or a week.

## Exercise
1. In the lab above, switch between the reversal, the range and the random walk: which crossing has an edge, and on
   how many of seeds 1–5?
2. Vary the horizon from 1 to 20 on the uptrend: how does the average P(up) move with it?
3. In the Strategy tab, write "P(up) crosses above 60" with "expected return > 0.1" as a long entry and a 5-bar time
   stop, and backtest it on SPY with and without 2 bps of slippage.
