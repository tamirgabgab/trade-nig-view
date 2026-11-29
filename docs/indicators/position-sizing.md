# Position sizing

The rules decide *when* to trade; the size decides *how much*. Two strategies with the same entries and exits can end
far apart: one sized to lose 1 % of the equity at its stop, the other all-in. This page explains the sizes the Strategy
tab offers (a share of the equity, fixed units or money, a fixed risk at the stop, a volatility target, a VaR cap), the
Kelly fraction that says how much would grow the equity fastest, and why to use less than it.

## What it answers
*"The rules are right more often than not. How much of my equity should one trade risk?"*

Too small and a good edge earns little; too large and a run of losses that the edge would have survived empties the
account first. The size is also where the costs and the volatility of a symbol meet the equity: the same 1 % move is
a different loss at 20 % of the equity than at 100 %.

## The sizes in the app
At each entry, with the equity $E$ (the cash: the engine is flat when it enters) and the fill price $p$ after slippage,
the money put in is

$$
M = \begin{cases}
E\,v/100 & \text{a share of the equity} \\
v & \text{fixed money} \\
v\,p & \text{fixed units} \\
\dfrac{E\,v/100}{d}\,p & \text{a fixed risk at the stop} \\[6pt]
\dfrac{E\,v/100}{\sigma} & \text{a volatility target}
\end{cases}
\qquad\text{then}\qquad M \le E
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E$ | the equity at the entry | currency |
| $v$ | the size's value in the strategy | %, money or units |
| $p$ | the fill price | price |
| $d$ | the stop's distance from the fill | price |
| $\sigma$ | the HAR forecast of the symbol's volatility a year, at the bar before the entry | 0.1 to 0.6 |
| $M$ | the money in the trade, never more than $E$ (no leverage); whole shares for stocks and ETFs | currency |

A size that cannot be computed (no stop level yet, no forecast yet) opens nothing, and the backtest counts it.

## A fixed risk at the stop
With a stop $d$ below the fill, $E\,v/100$ is the amount lost if the stop is hit: the units are
$\frac{E\,v/100}{d}$, so a wide stop means a small position and a tight stop a large one, the loss at the stop the same.
The loss can be larger: a gap through the stop fills at the open, beyond it, and slippage adds to every fill. A trade
whose size would pass the equity is capped there, and then risks less than $v$ %.

## A volatility target
Sizing by $\frac{1}{\sigma}$ puts the same expected volatility in every trade: a calm symbol gets more money, a wild
one less. The forecast is the HAR model of the volatility page, refitted on what was known at each bar (see
[Historical volatility](learn:historical-volatility)), so the size never uses the future.

```lab
{"kind": "volatility", "scenario": "volatility_regime"}
```

## The Kelly fraction
For a trade whose return has mean $\mu$ and variance $\sigma^2$ (per trade, small returns), betting a fraction $f$ of
the equity grows it at about

$$
g(f) = f\,\mu - \tfrac{1}{2}\,f^2\,\sigma^2, \qquad f^* = \frac{\mu}{\sigma^2}, \qquad g(f^*) = \frac{\mu^2}{2\sigma^2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mu$ | the mean return of a trade | 0.1 % to 2 % |
| $\sigma$ | the standard deviation of a trade's return | 2 % to 10 % |
| $f$ | the fraction of the equity in each trade | 0 to 1 (more is leverage) |
| $g(f)$ | the growth rate of the log equity a trade | |
| $f^*$ | the Kelly fraction: the fastest growth | often above 1 |

At $f = f^*/2$ (half Kelly) the growth is $\tfrac{3}{4}$ of the maximum with half the volatility. Above $2f^*$ the
growth is negative: betting too much loses money even with an edge.

## Why less than Kelly
- **The edge is estimated.** $\mu$ comes from past trades, with an error as large as itself on a few dozen trades.
  Sizing on an overestimate is sizing above Kelly, where growth falls fast.
- **Drawdowns.** In continuous time, at a fraction $k$ of Kelly the chance of ever falling to a share $x$ of the equity
  it started with is $x^{2/k - 1}$: at full Kelly ($k=1$) one chance in two of halving, at half Kelly
  ($k=\tfrac12$) one in eight.
- **Fat tails and gaps.** A trade can lose more than its stop; the variance underestimates rare large losses.
- **The app has no leverage.** When $f^*$ is above 1, the cap is the equity itself.

A common practice is a quarter to a half of the Kelly fraction, and a fixed risk at the stop of 0.5 % to 2 %.

## The VaR cap
An optional cap limits a trade to a share of the equity at risk on a bad day: the one-bar 99 % [value at risk](learn:value-at-risk)
over the 250 returns before the entry. A position worth $M$ loses more than $M\cdot\text{VaR}$ on one day in a hundred,
so the cap keeps $M \le \frac{E\,k/100}{\text{VaR}}$.

```lab
{"kind": "risk", "scenario": "volatility_regime"}
```

## Pitfalls
- **Sizing on the backtest's own win rate.** It is in-sample; the Kelly fraction from it is too large.
- **Ignoring the gap.** A stop is a price you hope to get, not a promise.
- **Comparing strategies at different sizes.** Compare them at the same risk: the net annual return scales with the
  size, the Sharpe ratio does not.

## Exercise
1. In the Strategy tab, run a backtest at 100 % of the equity, then at 50 %: how did the net annual return and the
   deepest drawdown change, and the Sharpe ratio?
2. Switch to a fixed risk of 1 % at a 3 ATR stop: how many entries had no size, and why?
