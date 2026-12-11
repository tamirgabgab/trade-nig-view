# Trade plan

The Trade plan tool answers the question a trader asks before every trade: with this entry, this target and this
stop, held for at most this long, how often does the target come first, and what is the trade worth on average? Draw
it with three clicks (**Forecasting and measurement tools → Trade plan**):
- **The entry:** its bar and price.
- **The target:** its time is the holding time.
- **The stop.**

The **Trade plan** tab shows the numbers. They come from the market's own history, not from a formula; it is a
research tool, not investment advice.

## How the chances are measured

**The paths.** Every bar $s$ in the history before the entry, with $h$ bars after it, gives one path: the next $h$
bars' open, high, low and close as [log returns](glossary:log-return) against $C_s$. Each path is divided by the
[volatility](glossary:volatility) at $s$ and multiplied by today's (Yang–Zhang over a month, the
[Historical Volatility](learn:historical-volatility) engine):

$$
\tilde x_{s,j} = \frac{\hat\sigma_T}{\hat\sigma_s}\,\ln\frac{X_{s+j}}{C_s}, \qquad X \in \{O, H, L, C\},\ j = 1 \dots h
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s$ | a past bar, with $s + h \le T$ | bar index |
| $T$ | the entry's bar | bar index |
| $\hat\sigma_s,\ \hat\sigma_T$ | the per-bar volatility at $s$ and today | log return, about 1–2 % daily |
| $\tilde x_{s,j}$ | the path's bar $j$, at today's volatility | log return |

So a calm stretch's path is stretched and a crash's path shrunk to today's conditions. A path keeps everything
real inside it:
- the gaps;
- the fat tails;
- the bursts of volatility within the path.

Every window is used once: the result is the same every time (no random draws), and on daily stocks there are
thousands of paths.

**The entry.** At the close of the entry bar, the plan starts at once. Any other price is an order that fills only
when a later bar reaches it (a gap through it fills at the open). The tab shows P(fill); every other number is given
the fill.

**The exits.** From the bar after the fill, the first bar whose high reaches the target or whose low reaches the stop
ends the trade.
- **A gap beyond a level** (the open already past it) exits at the open. That is why the "loss when stopped" can be
  worse than −1R.
- **No exit by bar $h$:** the trade ends at that bar's close.

**A bar that touches both.** The bar's high reaches the target and its low the stop: which came first? The tool uses
the **Brownian bridge**: a Brownian motion from the bar's open to its close that touches both levels, with the
variance the bar's own range implies ([Parkinson](learn:historical-volatility)). In units of that volatility, with
the target $a$ above the open, the stop $b$ below it and the close at $x$:

$$
P(\text{target first}) = \frac{U}{U + D}, \qquad
U = \int_0^1 f_a(t)\, g_{a \to -b}(x, 1 - t)\, dt, \qquad
f_a(t) = \sum_{k=-\infty}^{\infty} \frac{a + 2kw}{\sqrt{2\pi t^3}}\, e^{-(a + 2kw)^2 / 2t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a,\ b$ | distance from the open to the target and to the stop | bar volatilities, 0 to 1.7 |
| $x$ | the close against the open | bar volatilities |
| $w = a + b$ | the width of the band | bar volatilities |
| $f_a(t)$ | density of leaving the band through the target at time $t$ (images of the two levels) | per unit time |
| $g_{a \to -b}(x, 1 - t)$ | density of going from the target to the close $x$ in the rest of the bar, touching the stop (reflection) | — |
| $D$ | the same with the stop first | — |

Checked against simulated bridges (1,000 steps, continuity-corrected levels): within 2 points. The tab also shows
the bounds with every such bar given to the stop or to the target. They are within a fraction of a point unless the
levels sit inside a typical bar.

**The fill bar.** A stop touched on the bar that filled the order counts (the price had to pass the entry to reach
it). A target touched on that bar counts only for an order above the close (the price had to rise through the entry
first); otherwise it may have come before the fill and is not counted. This leans to the cautious side.

## Reading the tab

- **Chances.**
  - P(fill), and given the fill: P(target first), P(stop first), P(neither) by bar $h$, the mean bars to the exit.
  - **Expected result:** in R, the planned risk $|{\rm entry} - {\rm stop}|$, and in % of the entry. R is measured
    on the prices: a short's gain is the fall of the price.
- **Loss when stopped:** −1R when the stop fills at its level; below −1R by the gaps through it. A stock that gaps
  a lot (see the overnight share in the Volatility tab) pays more for a stop.
- **Kelly:**
  $$
  f^* \approx \frac{E[R]}{E[R^2]}
  $$
  It is the fraction of the account to risk per trade that maximises the long-run growth, if the odds were exact.
  They are not: real traders use a fraction of it. "0 (no edge)" when the expected result is not positive.
- **Position size:** the account and the risk % (saved on the drawing) give the shares: account × risk % / |entry −
  stop|.
- **Brownian reference:** the textbook gambler's ruin with the history's drift $\mu$ and today's volatility, with no
  time limit:
  $$
  P(\text{target first}) = \frac{1 - e^{-2\mu D/\sigma^2}}{1 - e^{-2\mu (U + D)/\sigma^2}}
  $$

  | Symbol | Meaning | Units / typical range |
  |---|---|---|
  | $U,\ D$ | log distances from the entry to the target and to the stop | log return |
  | $\mu,\ \sigma$ | drift and volatility per bar | log return |

  Without drift it is $D / (U + D)$: a target twice as far as the stop is hit first one time in three. When the paths
  disagree with it, the history has fat tails, gaps, or a drift the formula does not see.
- **Expected R by distance:** the same plan for target and stop distances of 0.25 to 3 times $\sigma\sqrt h$, the
  typical move over the holding time; the drawn plan's cell is outlined. It shows at once whether a wider stop or a
  closer target would have paid better in this market.
- **Calibration out of sample:** at each of the last 500 bars, the 36 plans of the heat map (entered at the close),
  with P(target first) from the paths that had ended by then, against what that bar's own path did.
  - **Reliability diagram:** forecasts in 10 % bins; dots on the diagonal mean "30 % happened 30 % of the time".
  - **Brier score:** the mean squared error of the forecasts, against the one of the base rate (the same probability
    for every plan).
- **What happened:** for a plan drawn in the past, its real outcome (in a replay, only up to the cursor).

## Same time of day and flat-by

A day trade opened at 10:30 lives in a different market from one opened at 15:30: the open's swings, the lunch lull
and the close's rush each have their own volatility, and the trade is flat by the close. **Same time of day**
(intraday bars on the NYSE's sessions, or a coin's UTC days; futures, forex and Tel Aviv keep sessions of their own,
which it does not model yet) reads only the paths that started where this one starts, and ends each at its own
session's flat-by.

**The bar's place.** Session $d$ opens at $O_d$ and closes at $C_d$ (the exchange calendar, early closes included);
with bars $\Delta$ apart, a bar opening at $t$ is the session's bar number

$$
q_t = \operatorname{round}\!\left(\frac{t - O_d}{\Delta}\right).
$$

**The paths.** Every bar $s$ of an earlier session with $|q_s - q_{t_0}| \le k$ starts one path (the entry's bar is
$t_0$; $k = 2$ at first). The path runs to the earlier of $h$ bars and its session's last bar that ends by the
flat-by $F_d$: the close $C_d$, or the earlier of $C_d$ and a time of your own on the exchange's clock. A bar ends at
$\min(t + \Delta, C_d)$. The entry's own horizon is counted the same way from the calendar, never from the bars after
it, so nothing looks ahead. A path still open at flat-by is closed there, wherever the price was.

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $q_t$ | the bar's number from its session's open | bars, 0 to 77 on 5m bars |
| $k$ | how far from the entry's place a path may start | bars, 0 to 20 |
| $F_d$ | session $d$'s flat-by | UTC seconds |

**What it adds.** All history beside the recent window (60 days at first), **Still open at flat-by** (given the
fill) and the price at flat-by of those paths: its 5 %, median and 95 %, from the same paths, as prices and as % from
the entry. With no recent numbers the column says why: too few paths, or none reached the entry. The heat map reads the
same paths; the calibration stays the plain plan's. At least 100 paths are needed: widen $k$ when the tab says there
are too few.

**Worked example.** 5-minute bars, the entry at 10:30 New York: the session opened at 09:30, so $q_{t_0} = 12$. With
$k = 2$ every earlier session gives the bars at 10:20 to 10:40, five paths; 41 sessions in 60 days give 205. With
flat-by at 15:55, the entry's bar ends at 10:35 and the last bar inside ends at 15:55 (it opens at 15:50): 64 bars
are left, so a box 80 bars wide is held for 64. On the day after Thanksgiving the market closes at 13:00 and the same
entry has 28 bars left; a 15:55 of your own is later than that close, so the close comes first.

## Exit rules

The **Exit rules** part of the Plan tab sets the stop by a rule and the target as a multiple of R, then **Apply to
the drawing** moves the drawing's points once. With $s = +1$ long and $-1$ short, the entry $E$ and the symbol's tick
$\delta = 10^{-\text{decimals}}$:

| Rule | Stop before rounding |
|---|---|
| Opening range: mid | $(H + L) / 2$, the range's high and low at the entry (the [Opening Range](learn:opening-range) indicator) |
| Opening range: low / high | $L$ long, $H$ short |
| % from the entry | $E\,(1 - s\,p/100)$ |
| K × ATR(14) | $E - s\,K\,\text{ATR}_{14}$, the [ATR](learn:atr) at the entry's bar |
| From history (MAE/MFE) | $E - s\,\text{MAE}_{p}\,R_0$, the target $E + s\,\text{MFE}_{q}\,R_0$ |

The stop is rounded **away** from the entry, $\lfloor S/\delta \rfloor \delta$ long and $\lceil S/\delta \rceil
\delta$ short, so rounding never tightens it; the target $E + s\,R\,|E - S|$ goes to the nearest tick. **From
history** reads the History tab's last Run of this drawing: the winners' MAE at its percentile (90 at first) and
every firing's MFE at its percentile (50), both in units of that Run's risk $R_0$. They are in-sample: they come from
the same firings the History verdict reads, so they flatter the history they were cut to.

**Refusals.** A plan is not applied while any holds, each with its fix: the stop or the target on the wrong side of
the entry; the target already passed by the last close; the entry's bar ending at or after flat-by (the last bar that
may enter ends before it, as the Plan tab's clock says); a stop or a target from R at or below zero (a short's 20 R
target off a 10 % stop: "not a price", use a smaller R or a nearer stop); an opening range still forming at the entry
(or on daily bars); no ATR yet; and the **spread floor**:

$$
\frac{|E - S|}{E} < m \cdot \text{spread}(t_0),
$$

the full quoted spread measured at that time of day (the symbol's spread table), $m = 3$ at first: a stop inside a
few spreads is taken out by the quotes alone. Without a spread table, or on daily bars, it says "not checked".

**Worked example.** Long at 100.00, tick 0.01, at 10:00 with a quoted spread of 0.04 %; the floor is
$100 \times (1 - 3 \times 0.0004) = 99.88$, and a stop above it is refused.

| Rule | Read | Stop | Target (2R; From history: the MFE) | Verdict |
|---|---|---|---|---|
| % from the entry, 1 % | — | 99.00 | 102.00 | applied |
| K × ATR(14), K = 2 | ATR 0.43 | 99.14 | 101.72 | applied |
| Opening range: mid, 15 min | 99.55 to 100.40 | 99.97 (99.975 rounded down) | 100.06 | refused: inside the spread |
| Opening range: low | 99.55 to 100.40 | 99.55 | 100.90 | applied |
| From history, a Run with the stop at 99.00 | MAE p90 0.62R, MFE p50 1.35R | 99.38 | 101.35 | applied |

A plan, not a guarantee: a gap opens past the stop and fills beyond it, and a rule's stop is not a prediction of
where the price turns.

## Is it right? The checks

On a [random walk](glossary:random-walk) without drift (Brownian bars, the second half mirroring the first, so the
sample has no drift at all), with $h = 60$:

| Target / stop (log) | P(target first) measured | Gambler's ruin | P(neither) |
|---|---|---|---|
| +0.06 / −0.03 | 33.6 % | 33.3 % | 4.0 % |
| +0.03 / −0.03 | 50.0 % | 50.0 % | 0.0 % |
| +0.03 / −0.06 | 62.4 % | 66.7 % | 3.9 % |

The last row is below the formula because 4 % of the plans run out of time first: the formula has no time limit.

Calibration on synthetic stocks (3,000 bars, entry at bar 2,500, seeds 1–3): the Brier score is 0.13–0.18 against
0.20–0.23 for the base rate on `random_walk`, `accumulation` and `shock`. The bins with at least 1,000 forecasts are
off the diagonal by 2–7 points for seeds 1 and 3 and by 16 for seed 2. A random walk's sample drift changes along
its history, and the paths carry the drift of their time. On `shock` the gap bar makes the mean loss when stopped
−1.02R to −1.03R, against −1.00R on the others.

## Pitfalls

- **The drift is the history's.** A stock that rose for ten years gives paths that rise; that is a fact about the
  past, not a promise. Compare with the Brownian reference and read the calibration.
- **Overlapping paths.** Neighbouring windows share most of their bars: 6,000 paths are far fewer independent
  outcomes. The chances are averages over the history, not tight estimates.
- **Volatility scaling.** Today's volatility is estimated, and a regime that never happened in the history cannot be
  rescaled into one.
- **Slippage and costs** are not included, apart from the gaps.
- **Same time of day** reads fewer paths, and the recent window fewer still: a few weeks of one time slot are a
  handful of independent days.
- **Intraday bars:** the paths run across nights and weekends as the bars do; on 1h charts a plan of 20 bars spans
  about three sessions.

## Exercise

1. Draw a long plan on a daily stock: entry at a close, target 2 ATR up, stop 1 ATR down, 20 bars. Read P(target
   first) and the Brownian reference: which is higher, and what does the heat map say about a stop of 1.5 instead of
   1 times σ√h?
2. Replay a past month and draw the same plan at its first bar; step to the end and compare "What happened" with the
   chances the tab gave.

```lab
{"kind": "replay", "symbol": "SPY", "date": "2022-06-01",
 "steps": ["Pick the Trade plan tool and draw a long plan at the cursor bar: entry at the close, target about 4 % up, 20 bars later, stop about 2 % down.",
           "Note P(target first), the expected R and the loss when stopped.",
           "Step forward 20 bars with Shift+Right and read What happened."],
 "reveal": "One outcome is not a test of a probability: if the tab said 35 % and the target came first, a 35 % chance happened; if the stop did, a 65 % one. Mid-2022 fell hard, and the paths carry the history's upward drift, so a long plan's odds may have been too kind then. The test is the calibration diagram, over 18,000 past plans."}
```

Where it is on the screen: the guide's [Trade plan](learn:guide-indicators-and-analysis#trade-plan); the whole
path of a day trade: [Day trading](learn:day-trading).
