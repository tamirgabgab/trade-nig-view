# Setup history

The Trade plan's **History** tab asks the question that comes before any plan: when this setup fired in the past,
did trading it to this drawing's target and stop pay, **after costs**, and did it pay more than entering on any bar
at random? It plays every past firing of a setup to the drawing's exits, counts the targets and the stops, and
reads the hit rate against the rate that breaks even. It is a research tool, not investment advice, and nothing
it does places an order.

## The setups

- **Opening-range breakout** (intraday bars): the first close of a session above the high of its first N minutes
  (long) or below their low (short). One firing a session at most.
- **A close crossing a level:** the close moves from below a price to at or above it (long), or the reverse (short).
- **A strategy's entries:** a saved rules strategy or a Python file from the Strategy tab; its long entries for a
  long drawing, its short entries for a short one. Its own exits are ignored: every setup is played to the same
  exits, so the setups are compared on their entries alone. The strategy runs with its parameters' defaults.

The side is the drawing's: long when the target is above the entry.

## How a firing is played

**The levels.** The drawing's target and stop are distances from its entry in units of the entry bar's
[volatility](glossary:volatility) (Yang–Zhang over a month, as the Plan tab). A past firing at bar $f$ keeps the
distances in its own volatility:

$$
T_f = E_f\, e^{s\, k_T \hat\sigma_f}, \qquad S_f = E_f\, e^{-s\, k_S \hat\sigma_f}, \qquad
k_T = \frac{|\ln(T/E)|}{\hat\sigma_0}, \quad k_S = \frac{|\ln(S/E)|}{\hat\sigma_0}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E_f$ | the entry: the open of the bar after the firing | price |
| $s$ | +1 long, −1 short | — |
| $k_T,\ k_S$ | the drawing's target and stop distances | volatilities, 0.5–4 |
| $\hat\sigma_f,\ \hat\sigma_0$ | the per-bar volatility at the firing and at the drawing's entry | log return, about 1–2 % daily |
| $T,\ S,\ E$ | the drawing's target, stop and entry | price |

**The entry** is the next bar's open, the first price anyone could trade after seeing the close that fired. On
intraday bars there is no entry into the next session and none in the session's last 15 minutes (by the exchange's
calendar, early closes included).

**The exit.** From the entry bar on, the first bar whose high reaches the target or whose low reaches the stop:
- **A gap** beyond a level (the open already past it) exits at the open.
- **No exit by bar $f + h$** ($h$ the drawing's holding time): the close of that bar, "neither". Intraday, the
  session's close comes first if it is sooner.
- **A bar that touches both levels:** the bars cannot tell which came first. The verdict counts it as the stop (the
  cautious side); beside it the tab shows the hit rate and the mean with each such bar split by the Brownian bridge
  of the [Trade plan](learn:trade-plan).

**Overlaps.** A firing counts only once the previous counted one has exited. Firings that overlap share their bars,
so counting them all would count the same luck many times and make the interval too narrow.

## R gross and net

Every result is in R, the planned risk: $R = (X - E)/(E - S)$ for a long, mirrored for a short. **Gross** is the
prices as they were; **net** pays the costs of the backtest engine on both fills:

$$
\tilde E = E\,(1 + s\,(\beta + \eta_{in})), \quad \tilde X = X\,(1 - s\,(\beta + \eta_{out})), \quad
R_{net} = \frac{s(\tilde X - \tilde E) - c\,(\tilde E + \tilde X)}{|E - S|}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\beta$ | the slippage | fraction, 0–0.001 (0–10 bps) |
| $\eta_{in},\ \eta_{out}$ | half the measured spread at the entry's and the exit's time (intraday, once the symbol's table is ready) | fraction, about 0.0001 |
| $c$ | the commission on each fill | fraction, 0.0005 (0.05 %) by default |
| $X$ | the exit price | price |

Daily bars pay no spread: their fills are the auctions. When the symbol's spread table is not ready, the tab says
the spread was not charged.

## The break-even and the verdict

A setup pays when its hit rate beats the rate at which the wins pay for the losses, net:

$$
p^* = \frac{|\bar L|}{\bar W + |\bar L|}, \qquad \hat p = \frac{n_T}{n_T + n_S}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar W$ | the mean net R of the target exits (none yet: of what the target would have paid) | R, about 1–3 |
| $\bar L$ | the mean net R of the stop exits, two-level bars included | R, about −1.0 to −1.2 |
| $n_T,\ n_S$ | the target and the stop exits ("neither" is left out of both) | count |
| $p^*,\ \hat p$ | the break-even and the hit rate | fraction |

The hit rate's [Wilson interval](glossary:confidence-interval) at the confidence of Settings › Day trading (95 % by
default) decides: above the break-even, below it, or cannot tell. When the target pays nothing after costs, no hit
rate breaks even and the verdict says so.

**Many tries.** Every new configuration you Run on a symbol is counted, and the interval is widened by Šidák for
all of them: with $m$ configurations each interval is taken at $(1 - \alpha)^{1/m}$. Trying twenty setups and
keeping the best is how chance passes for an edge; the widening makes the best of twenty face the bar twenty tests
deserve. The same configuration run again counts once.

**Against a random bar.** The same exits and costs played from every eligible bar give the baseline: what the
drawing would have earned with no setup at all. The lift is the setup's mean net R minus the baseline's, with
$t = \text{lift} / (s_{net}/\sqrt n)$.

### A computed example

A long drawing with the target 2σ up and the stop 1σ down, σ = 1 %, entry 100, commission 0.05 % a fill, no
slippage or spread:
- **Gross:** a target pays $(e^{0.02} - 1)/(1 - e^{-0.01}) = 2.03R$ and a stop −1R, so $p^* = 1/3.03 = 33.0\%$.
- **Net:** the commission takes 0.10R from the win and adds 0.10R to the loss, $\bar W = 1.93R$, $\bar L = -1.10R$,
  so $p^* = 1.10/3.03 = 36.3\%$. Costs of 0.05 % a side moved the bar by 3.3 points.
- **40 firings, 16 targets:** $\hat p = 40\%$, Wilson 95 % from 26.3 % to 55.4 %. The break-even is inside:
  cannot tell. At 400 firings (35.3 %–44.9 %) still not.
- **1,000 firings at 40 %:** 37.0 %–43.1 %, above 36.3 %: it beats its break-even. If it was the best of 10
  configurations tried, the interval is 35.8 %–44.4 % and the answer is again "cannot tell".

## MAE and MFE

The **maximum adverse excursion** is how far against the trade the price went before the exit, in R; the **maximum
favourable excursion** how far in its favour. The tab gives their quartiles and the 90th percentile for all the
firings, the winners and the losers. Winners that rarely went beyond −0.5R suggest a tighter stop would have kept
them; losers whose MFE often passed +1R suggest the target is far.

## The split by regime

Each firing is placed by the [Market Regime](learn:market-regime) at its bar (trend, random, reversion) and by the
[HV percentile](learn:historical-volatility) (below 50 or from 50). A cell shows its mean net R and its lift over the random
bars of the same cell once it has enough firings (20 by default). Six cells cut the sample six ways: a cell that
stands out is a question for more data, not an answer.

## Limits

- **Survivorship.** The symbols in the app are the ones that exist and matter today. Their past includes their rise
  and not the companies that fell out of the index, so a long setup's history looks better than the market's was.
- **The recent window** (60 days intraday, a year daily) is small: read it as a check on whether the setup still
  behaves, not as a second test.
- **One bar, one price.** Fills at the next open assume you could trade it; a thin open or a halt says otherwise.
- **A short's borrow** is not charged.
- **A strategy's reach:** it is computed on its newest 250,000 bars (about two and a half years of 1-minute
  bars), so on a longer history its firings start later than the random bars they are compared to.
- **Parameters:** a strategy runs with its defaults; searching its parameters here would be trying many
  configurations without counting them.

## Exercise

1. Draw a long plan on a daily chart (target about 2 ATR up, stop 1 ATR down, 20 bars). In History choose "Close
   crosses a level" at a round number below the price and Run. Read the hit rate, the break-even and the lift.
2. Set the commission to 0 and Run again: how many points did the costs move the break-even? Then note how the
   count of configurations tried changed, and what that did to the interval.
