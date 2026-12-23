# The follow-up: was the alert right?

Every firing of an alert or a [watcher](learn:watchers) can open a **shadow trade** (NT4, ADR 0167): a paper trade
that enters after the firing, runs to its horizon, stop, target or exit condition, and is priced with the
backtester's costs. While it runs, Telegram gets its check-ins and its exit; when enough trades have closed, the
watcher has a **record**: the mean net return with its interval, the share of winners, the mean R, beside the same
symbols' buy-and-hold and a random entry. The trades and records are in the Alerts tab ›
[Follow-ups](learn:guide-chart#follow-ups). Paper only: nothing is sent to any account, and no message says buy or
sell.

## What it answers

*"When this watcher fired in the past weeks, what would one unit have made after costs, and is that better than
holding the symbol or entering on any bar?"*

## Formula

**Entry.** The first price after the firing, never the firing bar's close: a firing on closed bar $f$ enters at the
next bar's open, $E = O_{f+1}$; a price alert at the next trade the live feed brings.

**Levels.** A stop $d_S$ and a target $d_T$, each a percent of the entry ($E\,v/100$) or a multiple of ATR 14 at the
firing bar, as oriented log ratios to the entry:

$$
x_T = s\ln\frac{E + s\,d_T}{E}, \qquad x_S = s\ln\frac{E - s\,d_S}{E}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E$ | the entry price | the symbol's currency |
| $s$ | the side: $+1$ long, $-1$ short | ±1 |
| $d_T$, $d_S$ | the target's and the stop's distance from the entry | price |
| $x_T$, $x_S$ | the levels as log ratios; $+\infty$ without a target, $-\infty$ without a stop | about −0.2 to 0.2 |

**Exit.** The first bar reaching a level; a bar opening beyond one exits at its open (a gap); a bar touching both is
the stop (the backtester's conservative rule). Else the horizon's close ($h$ bars counting the entry's, or $h$
sessions), or the next open after the exit condition turns true at a close (the watcher's rule turning false, an
exit expression, a strategy's exit signal). No exit yet: *open*, marked at the last close.

**Returns** of one unit, at the exit price $X$:

$$
g = \frac{s\,(X - E)}{E}, \qquad
n = \frac{s\,(X' - E') - c\,(E' + X')}{E}, \qquad
E' = E\,(1 + s\,(\varepsilon + h_{in})), \quad X' = X\,(1 - s\,(\varepsilon + h_{out}))
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $g$, $n$ | the gross and the net return of one unit | a fraction, about −0.2 to 0.2 |
| $X$ | the exit price | the symbol's currency |
| $c$ | the commission, a fraction of each fill's value | 0.0005 (0.05 %) |
| $\varepsilon$ | the slippage, against each fill | 0 by default |
| $h_{in}$, $h_{out}$ | half the spread, the entry's on both sides: measured at the entry's bar, else the assumed one | 0.0002 for a US symbol |

With a stop, $R = g / u$ and $R_{net} = n / u$, where $u = 1 - e^{x_S}$ (long; $e^{-x_S} - 1$ short) is the planned
risk of one unit bought at 1. A dividend with its ex-date inside the trade adds $s\,D/E$ to both returns (a short
pays it).

**Check-ins** at delays after the firing, in trading time: minutes or hours of the symbol's sessions (an hour left at
the close goes on at the next open), a day the close of the $k$-th session opening after the firing, a week five
sessions. A coin's clock never stops.

**The record**, on a watcher's closed trades (one open trade at a time per watcher and symbol, so they never
overlap): the count, the mean net with its bootstrap interval, the winners' share (net > 0) with its Wilson interval,
the mean R with a stop, and the share reaching the target first with both levels. Beside it, the same symbols'
buy-and-hold over the same windows, and the random bar: every bar of the trades' span entered alone through the same
plan and costs.

## Defaults

| Setting | Default | Why |
|---|---|---|
| A trade per firing | on, long, 10 bars, no stop, no target, no exit condition | the plainest question: what came after |
| Check-ins | 1h, 1d, 1w | early, the next close, a week on |
| The record's fewest trades | 20 | under it only the count is shown ("too few") |
| Half a spread a side, assumed | US 0.02 %, TASE 0.10 %, a coin 0.05 % | where Alpaca measures none: daily bars, TASE, and an entry outside the regular hours |
| Benchmark | US SPY, TASE ^TA125.TA, a coin BTC-USD | the market the symbol trades in |
| Closed trades kept | forever (0 days) | the record needs them |
| Money amounts in messages | on | one unit's profit, after the returns |

## Worked example

A long on a US stock: the firing bar closes, the next bar opens at $E = 100.00$, the stop is 5 % and the target
10 %. So the stop is at 95.00 and the target at 110.00, and the planned risk of a unit is $u = 1 - 0.95 = 0.05$.
Neither level is reached, and the horizon's last close is $X = 104.00$:

| | Value |
|---|---|
| Gross $g$ | (104.00 − 100.00) / 100.00 = 4.00 % |
| Entry and exit with half a spread | 100.02 and 103.98 |
| Net $n$ (the commission of 0.05 % on each fill) | 3.86 % |
| $R$ and $R_{net}$ | 0.80 R and 0.77 R |

The check-in after a day reports the price and the gross return so far against SPY over the same time; the exit
reports the net and the R.

## How to read it

A record above its random bar and its buy-and-hold, with an interval that excludes zero, says the firings picked
better entries than chance on those symbols, in that period, after these costs. Twenty trades is a thin sample, so
the interval is wide. A watcher made from the [event study](learn:event-study) or the
[research agent](learn:research-agent) shows the study's interval beside its live record, and a record that falls
out of it is flagged for review.

Check-ins and the exit go through the Telegram outbox as the **Follow-up** channel (Settings › Notifications), count
toward the daily cap, and wait out the quiet hours. A row muted on the watch board sends none of them, and its trade
still runs. A research-universe watcher's trades send only their exit.

## Limits

- A fill inside a bar (a price alert's trade) cannot know what of the bar came before it: on that bar the
  favourable extreme is the fill or the close, whichever is further.
- One unit, no sizing and no compounding: the record compares entries, not account growth.
- A stop and a target on the same bar count as the stop, so the record leans pessimistic.
- A deleted alert takes its trades with it.

## Where it comes from

The entry, the levels, the walk to the exit and the costs are the backtester's and the setup history's (DT1), not a
copy: the same functions run. The bootstrap interval and the Wilson interval are the app's own (`bootstrap_mean`,
`wilson`), and the random bar is DT1's.
