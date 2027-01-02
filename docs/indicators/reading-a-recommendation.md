# Reading a recommendation

A recommendation is what a saved model would do on a symbol at its last closed bar, written as an order a person could
place, with the numbers that say how much to trust it. This page is about what each number says and what it does not.
The guide's [Reading a recommendation](learn:guide-agents#reading-a-recommendation) covers where each one is on the
card.

## What it answers

*"The recommendation says buy 38 shares, with a Deflated Sharpe of 0.66. How much of that should I believe?"*

A recommendation is **the model's decision**, not a forecast that the trade will make money. Everything on it is the
output of code that already exists in ChartLab: the same engine that backtests the model sizes the position and places
the exits, the same forecast indicator gives the chance up, and the evidence is what the model's leaderboard run knew
when it was saved. Nothing is added to make the recommendation sound surer than the evidence. A recommendation with
weak evidence still shows its order; the weakness is in the evidence block, and you have to read it.

## Formula

Three numbers on a recommendation are computed, not read off a chart. The **size** follows the model's sizing rule.
Here is the common one, a fixed risk at the stop, as the engine computes it for stocks (whole shares):

$$
n = \left\lfloor \min\!\left(\frac{q}{100}\cdot\frac{C}{d},\ \frac{C}{P}\right) \right\rfloor, \qquad \text{value} = n\,P, \qquad \text{at risk} = n\,d
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | the units the entry buys (or sells short); no unit means "No size" | shares |
| $q$ | the share of the capital the model risks at its stop | % of $C$, set by the model |
| $C$ | the capital the recommendation is sized on: a fifth of the Recommendations tab's capital | dollars |
| $d$ | the distance from the entry price to the stop, a multiple of the ATR the bar before | price units |
| $P$ | the entry's reference price: a priced order's price, or the last close for a market order | price |
| value, at risk | the position's worth at $P$, and what it loses if the stop fills at its level | dollars |

Other sizing rules (a share of the equity, a fixed amount, a number of units, a volatility target) fill the same three
fields; see [Position sizing](learn:position-sizing). The **expected value after costs** puts the forecast's expected
return against what the trade still has to pay:

$$
EV = s\,E + 100\,k\,\ln(1 - c)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $EV$ | the expected value after costs | %, a log return |
| $s$ | the side the recommendation leaves the position on: 1 long, -1 short, 0 flat | -1, 0, 1 |
| $E$ | the forecast's expected return over its horizon | %, a log return, a few tenths |
| $c$ | a fill's proportional cost, the commission plus the slippage; the Recommendations tab's default is 0.05 % a fill | fraction, 0.0005 |
| $k$ | the fills still to pay: 2 for an entry and its exit, 3 for a reversal, 1 for a close or the exit of a position held | 1 to 3 |

The **Deflated Sharpe** is the chance that the model's true out-of-sample Sharpe ratio is above the best one expected from
$N$ configurations with no skill. It is the probabilistic Sharpe ratio $\mathrm{PSR}$ of
[Paper trading and forward testing](learn:paper-trading#formula) with the threshold $SR_0$ raised for the trials:

$$
\mathrm{DSR} = \mathrm{PSR}(SR_0), \qquad SR_0 = \sqrt{V}\left((1-\gamma)\,\Phi^{-1}\!\left(1-\tfrac{1}{N}\right) + \gamma\,\Phi^{-1}\!\left(1-\tfrac{1}{N e}\right)\right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{PSR}(x)$ | the chance the true Sharpe is above $x$, given the record's length, skewness and kurtosis | 0 to 1 |
| $SR_0$ | the best Sharpe ratio expected among $N$ trials with no skill; 0 for one trial | per bar |
| $N$ | the configurations of the same rules ever run on the same symbol, in every session | 1 to thousands |
| $V$ | the variance of those trials' Sharpe ratios, per bar | |
| $\gamma$ | Euler's constant | 0.5772 |
| $\Phi^{-1}$ | the inverse of the standard normal distribution function | |

The recommendation's **track record** line is the minimum track record length of the same page, with $SR_0$ as the threshold: the
returns the model's Sharpe ratio needs to stand above the best of its trials at 95 %.

## Worked example

A Position-profile model's recommendations at the default capital of $100,000. The one for a symbol "ABC" says:
**Buy · limit**, at 228.40 or lower, valid for the day.

- **Size.** A fifth of the capital: $C = 20{,}000$. The model risks 1 % at a stop of 2 ATR, with the ATR at 2.60, so
  $d = 5.20$ and the stop is 228.40 - 5.20 = 223.20. A target at 3 ATR is 236.20. The units are the smaller of
  $0.01 \cdot 20000 / 5.20 = 38.46$ and $20000 / 228.40 = 87.57$, rounded down: $n = 38$ shares. Value 38 x 228.40 = 8,679.20. At risk
  38 x 5.20 = 197.60, which is 0.99 % of $C$ and not the whole 1 %, because shares are whole.
- **Expected value.** The forecast, at the Position horizon of 5 bars, says a chance up of 57 % and an expected return of
  +0.62 %. For a long entry $k = 2$: $EV = 0.62 + 100 \cdot 2 \cdot \ln(1 - 0.0005) = +0.52\,\%$. The same forecast on a
  short would give $-0.62 - 0.10 = -0.72\,\%$; on a position already held ($k = 1$) it gives $+0.57\,\%$. An expected
  return of +0.05 % gives -0.05 %: the costs eat it.
- **A close.** It leaves no position ($s = 0$), so the forecast drops out and what is left is one fill's cost, $-0.05\,\%$.
  The list and the recommendation call it by its name, **Fee** and **Fee to get out**: it says what closing costs, not
  what the trade is expected to lose.
- **Evidence, one trial.** The model's out-of-sample Sharpe ratio is 1.5 over 3 years (756 daily bars). Had it been the
  only configuration tried, its Deflated Sharpe would be 0.995.
- **Evidence, 100 trials.** Suppose 100 configurations of the same rules were run on the symbol, their annual Sharpe
  ratios varying with variance 0.25. Then $SR_0$ is 1.27 a year, and the same 1.5 gives a Deflated Sharpe of **0.66**.
  Its minimum track record against $SR_0$ is 12,434 bars, 49.3 years: "3.0 years; needs 49.3 years". Had the Sharpe
  ratio been 2.0, the Deflated Sharpe would be 0.90 and the record needed 5.1 years. The trial count does most of the
  damage, as it should.

## How to read it

### The action and the order

- **Buy, Sell short, Reverse, Close, Hold:** what the model decided at the last close. Reverse closes the position held at
  the next open, then enters the other side. Hold places nothing; Close is a market order at the next open.
- **Type:** market (the next open), limit (a buy at or below its price), stop (a buy at or above it: a breakout),
  stop-limit (a stop that fills only up to its limit, so it may not fill), limit on the open or on the close (filled in
  the auction when its price is at the limit or better). [How orders fill](learn:guide-strategies#how-orders-fill) has
  the rules. A limit fills only when the bar trades **through** its price; a touch is not a fill.
- **Valid:** a market order is for the next open; a priced order rests for the day, for a number of bars, or until
  cancelled, as the model's entry says. "Waiting" marks one placed at an earlier close and still resting.
- **It does not say** that the order will fill. A limit that the price never reaches is a missed trade; the backtest
  counts those, the recommendation cannot know. A cap of trades per period is checked when the order fills, so a
  recommendation can say buy while the cap is full.

### The exits

The stop, the first and second target (with the share the first closes), the trailing stop's level now, the price that
moves the stop to the entry (break-even) and the time stop in bars. For a new entry they are worked out from its
reference price, and for a market order that is the last close, so they **move with the real fill**. "None set" means
the model exits on its rules only. A stop is not a guarantee: a stop fills at the worse of its level and the open, so
a gap costs more than the distance shown. Between two closes only an account (or a backtest) applies the exits; if you
act on a recommendation outside the app, you have to place them yourself.

### The size

"Capital (a fifth)" is the tab's capital shared by its five recommendations. Units, value and at risk follow the
formula above. This is **what that capital buys now**, not what a run that compounded since the symbol's first bar
would hold, and not your portfolio, your cash or your other positions. **At risk** is the loss at the stop's level,
not the worst loss. "No size" means the capital buys no unit, or a number the sizing needs is not known yet (the
volatility forecast, the VaR under a VaR cap, the stop for a size by risk).

### The held position

Side, since when, at what price, and the change since: the last close against the entry price, by the side (a short
gains when the price falls). It says where the position stands, not what it will do.

### The forecast

- **Horizon:** the profile's own, in bars: Position 5, Long-term 4, Swing 7, Day 12. Chance and return are about that far
  ahead and no further.
- **Chance up:** the share of the model's scenarios whose close one horizon later is above today's close
  ([Forecast probability](learn:forecast-probability)). Near 50 % the model sees nothing. On a trending market it sits
  above 50 % for long stretches, which is the drift and not a timing signal. It is not a frequency you can bank: the
  calibration line under the recommendations says whether, in the past, 60 % came true about 60 % of the time, from 100 independent
  outcomes.
- **Expected return:** the scenarios' mean log return over the horizon, in percent. A chance up of 57 % with an expected
  return of +0.05 % is a coin that is barely bent.

### Expected value after costs

It says whether the expected move **covers the round trip's costs**. It does not say the trade will profit: it is a
mean of a forecast, the forecast is a model fitted on the past, and the costs are the default commission with no
slippage (an account prices a fill with its profile's own costs). It ignores the chance up, the stop and the target. A
**Close** recommendation shows only the cost of closing ($s = 0$, $k = 1$: -0.05 %). The list is ordered by this
number within what needs an action and what is held; evidence is shown but does not reorder, so a higher expected
value is not a better-supported trade.

### The context

- **Regime:** the variance-ratio test over a year of returns ([Market regime](learn:market-regime)). Trending means a $z$
  of 2.49 or more, mean-reverting -2.49 or less. "Random walk" is the verdict when the test finds nothing, which is most of
  the time: no evidence either way, not proof of a random walk.
- **Volatility percentile:** the rank, 0 to 100, of today's variance among the last year's ([Historical
  volatility](learn:historical-volatility)). It says how restless the symbol is compared with itself.
- **News:** the headlines on the last closed bar, "unusual" at 3 or more and 3 times the usual ([News](learn:news)). A count
  only, never a sentiment.

The context is shown beside the order; it changes no number above, unless the model's own rules use that indicator.

### The evidence

- **Deflated Sharpe over N trials:** the formula above, out of sample, on the symbol. Below 0.95 the Sharpe may be what
  $N$ tries produce by luck. More tries of the same rules lower it, by design.
- **Track record:** the out-of-sample record in years, and the years its Sharpe needs to stand above its trials' best at
  95 % (MinTRL against $SR_0$). "No length is enough" means the Sharpe is not above that best, a Deflated Sharpe of at
  most 0.5.
- **Holdout, a year:** the model's net annual return on the holdout against buy-and-hold's over the same bars. A holdout
  return below holding's says that holding the symbol would have done better there. The holdout has been looked at, so
  it is no longer unseen.
- **Forward record:** the symbol's closed trades in the profile's live account on this model, such as "3 trades
  closed, 2 won, +4.10 % net". It is the only forward line on the recommendation and a record, not yet evidence, until
  the account's **Track record** says it has enough ([Paper trading and forward testing](learn:paper-trading)).
- "Saved before its evidence was kept": none of the above exists for this model; save it again from the leaderboard.

### The badges and no recommendation

- **In-sample:** the recommendation's bar lies within the data the model was chosen and checked on. It appears on
  recommendations as of a past day. The recommendation is what the model would have done then, not a test of it.
- **Bar not final yet:** the last bar is provisional and may still change when the final data arrive. See
  [Backtest vs live](learn:backtest-vs-live).
- **No edge found: hold the index:** the model does not beat buy-and-hold (or does not cut risk, when it was run for
  that), so it gives no recommendation, and the tab shows the rule, where the model failed it and its evidence instead.
  That is an answer, not a gap. It must pass **both** out of sample and on the holdout: a model that passes one of them
  is still "no edge".

### The filter line and the Why

- **Meta-label filter:** "Take (P(earn) 61 %, GAM, EPV 14.2); shown only". A second model's estimate that this trade
  earns after costs ([Meta-labeling](learn:meta-labeling)). It takes the trade when $p\,W - (1-p)\,L > 0$. It is
  **shown only**: no recommendation or account changes with it. "Not enough yet" means too few past trades to fit a
  model. It is absent on a past day's recommendations.
- **Why:** Claude's explanation of the card, on demand ([Why](learn:guide-agents#why)). It is sent the card's numbers as
  facts, never the symbol, a date, the holdout or the filter's line, and writes each number as a placeholder the app fills in;
  an answer with a stray number is refused. It can say what the card says and what speaks against it. It knows nothing the
  card does not, and **it changes nothing**.

## Where it comes from

- **The recommendation:** ADR 0089 (the order, the size and exits from the engine's `position_at`, the expected value,
  the list's order); the forecast of [Forecast probability](learn:forecast-probability); the context from the
  registered indicators.
- **The evidence:** the leaderboard's Deflated Sharpe and minimum track record (Bailey and López de Prado, 2012 and 2014;
  ADR 0047 and 0089); the forward record of ADR 0095.
- **The filter line and the Why:** ADR 0097 and ADR 0098.
- The rounds are in `docs/PHASE5_PLAN.md`.

## Limits

- **A recommendation is the output of a model chosen on the past.** Its evidence is the model's past record after the
  trial count, and everything in
  [What a backtest does not tell you](learn:guide-strategies#what-a-backtest-does-not-tell-you) holds.
- **The Deflated Sharpe knows only the trials the app counted.** Configurations you ran in your head, or on paper
  elsewhere, are not in $N$.
- **The costs are the engine's.** The Recommendations tab's default is 0.05 % a fill and no slippage; no taxes; no
  broker's fee. A real order can fill at another price, in part, or not at all.
- **The size is a fifth of the tab's capital,** not a plan for your money. The limits and a split of the capital are
  on the **Capital split** card ([risk limits](learn:risk-limits)).
- **The forecast is a model too.** The chance up and the expected return come from a ridge fit on the past, refitted on a
  calendar; on a market where the past carries nothing, they wander around 50 % and 0.
- **A good-looking recommendation is a hypothesis to test forward,** and the forward test takes months
  ([Paper trading and forward testing](learn:paper-trading)). Not financial advice.
