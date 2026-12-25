# Glossary

Short definitions of the terms used across the app and its learn pages. Hover a term with a dotted underline, in a
page or in the app's headers and cards, to see its first paragraph; a click opens it here. The links under an entry
open the page that explains it in full.

## A

### Active share

Half the sum of the absolute differences between a portfolio's weights and its benchmark's: 0 % is the same portfolio,
100 % shares nothing with it. The ETF lab measures it against the ETF's style weights, which stand in for its holdings.

See [Against an ETF](learn:constrained-portfolios#against-an-etf).

### Adjusted price

A price scaled so that dividends do not show up as drops. The ADJ toggle multiplies each bar's open, high and low by
its adjusted close over its close and uses the adjusted close. The provider has already removed splits.

Adjusted history depends on the download date: the adjusted close of an old bar includes every dividend paid after
it. Volume is not changed. See [Adjusted prices](learn:adjusted-prices).

## B

### Backtest

A simulation of a trading rule over past data, with entries, exits, position sizing and costs, that gives an equity
curve. The labs in these pages are event studies, not backtests; the Strategy tab runs backtests.

See [Backtesting honestly](learn:backtesting-honestly) for what a backtest can and cannot show.

See [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing) for why a good result on
one sample is weak evidence.

### Bar

One interval of trading summarised as open, high, low, close and volume. A daily bar is labelled with its session
date; an intraday bar with its start time in UTC, which the chart shows in the display time zone.

See [Bars and sessions](learn:bars-and-sessions).

### Baseline

In an event study, the forward returns after every bar of the sample, not only after the signal bars. The edge is
measured against the baseline's mean, so a rising market does not make every rule look good.

### Beats the index

One of the two roles a leaderboard run gives its models before it starts: the model's account needs a higher return a year
than holding the same symbols in equal parts, out of sample and again on the holdout. The other role is to
[cut the risk](glossary:cuts-risk).

See [The leaderboard](learn:guide-strategies#the-leaderboard).

### Brier score

The mean squared difference between a forecast probability and what happened, 1 or 0. Lower is better: 0 is perfect,
and always saying 50 % scores 0.25. A forecast is useful only when it scores below always saying the base rate, how
often the event happens at all.

See [Brier and the constant](learn:odds#brier-and-the-constant).

## C

### Confidence interval

The 95 % interval of an edge: the edge plus or minus 1.96 standard errors. If it excludes zero, the rule differed from
an average bar on this sample. It ignores the baseline's own error and every other rule you tried.

See [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing).

### Confirmation

A second, different measurement checked on the bar where a trigger fires, asking whether it agrees, for example MACD
above zero when the RSI crosses up. It removes some triggers and helps only if it measures something the trigger does
not.

See [Three roles: filter, trigger, confirmation](learn:combinations#three-roles-filter-trigger-confirmation).

### Crossover

The bar on which one series moves from at or below another to above it (crosses above), or from at or above it to
below it (crosses below). It is true on that one bar only, which makes it a natural trigger.

See [Moving Average Cross](learn:ma-cross) and [MACD](learn:macd).

### Cuts risk

One of the two roles a leaderboard run gives its models before it starts: the model's account needs a higher Sharpe than
holding the same symbols **and** a deepest fall of at most a set share of holding's, 50 % at first. It is not expected
to return more than holding. The other role is to [beat the index](glossary:beats-the-index).

See [The leaderboard](learn:guide-strategies#the-leaderboard).

## D

### Death cross

A fast moving average crossing below a slow one, read as a turn to a downtrend; classically the 50-day average below
the 200-day. The MA Cross indicator marks it for any pair, by default 9 and 21 bars. It arrives late by construction.

See [Moving Average Cross](learn:ma-cross#why-it-works).

### Deflated Sharpe

The probability that a strategy's true Sharpe ratio is above the best one expected by chance among all the variants
tried on the same rules and symbol, given the run's length, skew and fat tails. Below 95 %, the result may be luck.

See [Overfitting](learn:backtesting-honestly#overfitting).

### Divergence

Price and an indicator disagreeing: price makes a higher high while the indicator, such as RSI, MACD or OBV, makes a
lower high (bearish), or a lower low against a higher indicator low (bullish). On pure noise they are common and
carry no edge.

See [RSI](learn:rsi#why-it-works) and [On Balance Volume](learn:obv).

### Drift

The average change of the log price per bar: the trend part of a return. The random walk scenario has a drift of 0.03
% per bar and the uptrend 0.15 %. Over a few bars the drift is tiny next to the noise.

## E

### Edge

In an event study, the mean forward log return over the horizon after the signal bars minus the mean after every bar
of the same sample. A positive edge means the signal was followed by better than average returns on this sample.
The labs and the pages show it, its interval and the two means as a percent change, $(e^{x} - 1) \cdot 100$ of the
log value $x$.

It is one rule on one sample: not a backtest (no costs, no exits) and not investment advice. See
[Combining indicators](learn:combinations).

### Event study

A measurement of what the close did a fixed number of bars after each bar where a condition was true, compared with
what it did after any bar. It reports the edge, the hit rates, a 95 % interval and the two distributions.

At most one signal counts per horizon plus one bars, so the counted forward windows do not overlap. See
[Guided exercises](learn:guided-exercises).

### Events per parameter (EPV)

The events of the rarer class (trades won, or trades lost, whichever is fewer) per parameter a model fits. Too
few, and a model learns its sample's noise. The meta-label filter fits no model below 50 such events, a linear one
below an EPV of 10 and a smoother one above it. See [Meta-labeling](learn:meta-labeling).

### Expectation band

The range a forward record would fall in if the model's past evidence held: the models' own out-of-sample and
holdout daily returns drawn again many times in blocks (a block bootstrap), as many sessions as the record has run.
A record below its band suggests the edge is gone; inside it, the record says little yet. See
[Paper trading and forward testing](learn:paper-trading).

### Expected shortfall (ES)

The average loss in the cases where it is larger than the [value at risk](glossary:value-at-risk-var), over the same
horizon and at the same confidence; also called CVaR. It says how bad the rare losses are, which the VaR does not.

See [Value at Risk and Expected Shortfall](learn:value-at-risk).

## F

### Failure log

The list of every rule that fell, one line for each rule, side and role: at which stage, why, when, and after how many
runs. A run of a board erases the last run's rows, and the log keeps what they said, so a rule tried many times cannot
pass for a new one.

See [The failure log](learn:guide-agents#the-failure-log).

### Filter

In signal processing, a rule that turns an input series into a smoother or otherwise shaped output. A moving average
is a causal low-pass filter: it uses only the current and past bars. Not to be confused with a trend filter.

The Filter view of a linear indicator shows its measured impulse, step and frequency response. See
[Lag and noise](learn:lag-and-noise).

### FIR filter

A finite impulse response filter: its output is a weighted sum of a fixed number of recent bars, so a spike leaves the
output once it is older than the window. SMA, WMA, ALMA, LSMA, SWMA and HMA are FIR filters.

See [Simple Moving Average](learn:sma#kernel-lag-and-noise).

### Forward test

Running a fixed model on data that arrives after it was chosen, on the real clock, with nothing changed on the way.
Its result is out of sample by construction, and its trial count is one. See
[Paper trading and forward testing](learn:paper-trading).

### Frequency response

How a linear filter treats a cycle of each period: its gain, how much of the cycle survives (in decibels), and its
delay. The Filter view plots it for periods from 2 to 200 bars, measured by running the real indicator code.

See [Lag and noise](learn:lag-and-noise).

## G

### Gap

A jump between two bars. A full gap up: the bar's low is above the previous bar's high (a gap down: its high is
below the previous low). An optional partial gap: the open jumps past the previous close while the ranges
overlap.

Gaps smaller than the minimum size, in percent of the previous close, are not shown. See [Gaps](learn:gaps).

### Gap fill

A gap is filled when a later bar trades back across its whole zone: for a gap up, a low at or below the zone's
bottom; for a gap down, a high at or above its top. Until then the zone stays open.

See [Gaps](learn:gaps).

### Golden cross

A fast moving average crossing above a slow one, read as a turn to an uptrend; classically the 50-day average above
the 200-day. The MA Cross indicator marks it for any pair, by default 9 and 21 bars. It arrives late by construction.

See [Moving Average Cross](learn:ma-cross#why-it-works).

### Group delay

How many bars late a filter passes a cycle of a given period. A symmetric kernel such as the SMA delays every period
by the same amount; at very long periods the group delay of any filter equals its lag.

See [Lag and noise](learn:lag-and-noise).

## H

### Half-life

How long a mean-reverting series takes, on average, to close half of its distance from its mean. The Residuals tab gives
it in days for a stock's residual; a series that does not drift back has none.

See [Residual mean reversion](learn:residual-mean-reversion).

### Hit rate

The share of forward returns above zero, after the signal bars and, for comparison, after every bar. A hit rate above
one half says little alone: compare it with the baseline's hit rate and look at the edge.

### Holdout

The last part of the history (30 % of the symbols' common history), kept out of every choice and run once at the
end. Once a model has been checked on it, its result there is no longer unseen. See
[Backtesting honestly](learn:backtesting-honestly).

### Horizon

How many bars ahead an event study measures the forward return, from the signal bar's close to the close that many
bars later. A longer horizon catches slower effects but leaves fewer non-overlapping signals.

## I

### IIR filter

An infinite impulse response filter: a recursive filter whose output feeds back into itself, so a spike decays but
never fully leaves. EMA, RMA, DEMA, TEMA, ZLEMA and T3 are IIR filters.

See [Exponential Moving Average](learn:ema).

### Idle cash

The part of an account that is not invested. It earns one fixed rate, the risk-free rate of Settings › Calculations (2 % a
year at first), and the Sharpe ratio counts only the return above that rate, so the interest alone never makes a rule
look good.

See [How the numbers are computed](learn:guide-strategies#how-the-numbers-are-computed).

### Impulse response

The output of a linear filter when its input is a single unit spike on flat data. Its values are the filter's weights,
the kernel; lag, noise reduction and frequency response all follow from it.

See [Lag and noise](learn:lag-and-noise).

### In-sample

The data a choice was made on. A result on it flatters the choice; only data after it (out of sample) tests it. See
[Paper trading and forward testing](learn:paper-trading).

### Incubation

A period in which a chosen model runs on paper before anyone trusts it: long enough for its record to tell its edge
from luck. See [Paper trading and forward testing](learn:paper-trading).

## K

### Kelly fraction

The fraction of the equity in each trade that grows it fastest in the long run: about the mean return of a trade over
its variance. Where a stop defines the risk, as in the Trade plan, it is the fraction of the account to risk: the mean
result in R over the mean squared result. Betting more grows it slower and with deeper drawdowns; most traders use a
quarter to a half of it.

The size check reads it at the low end of the hit rate's interval and takes a share of that, half at first. See
[Position sizing](learn:position-sizing#the-kelly-fraction) and
[Kelly from the lower bound](learn:trade-sizing#kelly-from-the-lower-bound).

### Kernel

The weights a linear filter puts on the current and past bars, equal to its impulse response. An SMA weights its bars
equally, a WMA linearly, an EMA with weights that shrink by a constant factor per bar.

See [Simple Moving Average](learn:sma#kernel-lag-and-noise).

### Kill switch

A limit on the fall from an account's peak: once crossed, every position is closed at the next open and the account
stops for good. See [Risk limits and the kill switch](learn:risk-limits).

## L

### Lag

How many bars a filter's line trails the price on a steady trend: the centre of mass of its weights. An SMA or an EMA
lags about half its length; less lag usually means less noise reduction.

See [Lag and noise](learn:lag-and-noise).

### Log return

The natural logarithm of the ratio of two prices, for example the close a horizon ahead over today's close. Log
returns add up over time and are close to percentage returns for small moves; the labs show them times 100 as
percent.

### Lookahead

Using data from after a bar to compute that bar's value, which makes signals look better than they could have been.
Every indicator here is tested to give the same value at a bar whether or not later bars exist.

See [Lookahead and replay](learn:lookahead-and-replay).

## M

### Mean reversion

The tendency of a price to move back towards an average after moving away from it. The range scenario is
mean-reverting by construction: there, trend-following rules tend to lose and rules that fade extremes can gain.

See [Combining indicators](learn:combinations).

### Meta-labeling

A second model that decides whether to take the first model's trade, not which side to take: it learns, from the
first model's past trades, the chance that a trade earns after costs. See [Meta-labeling](learn:meta-labeling).

### MFE and MAE

The maximum favourable and the maximum adverse excursion: the furthest the price went in a position's favour, and
against it, while the position was held.

Setup history gives them in R; the trades of a backtest and the Events tab, as a percent of the entry price. See
[MAE and MFE](learn:setup-history#mae-and-mfe).

### MinTRL

The minimum track record length: how many returns a record needs before its Sharpe ratio stands above a threshold
at a given confidence, given the returns' skewness and kurtosis (Bailey and López de Prado). See
[Paper trading and forward testing](learn:paper-trading).

### Momentum

The tendency of a recent move to continue, and the indicators that measure the speed of a move, such as the MACD
histogram or the RSI. On a random walk, momentum has no predictive value.

See [MACD](learn:macd) and [RSI](learn:rsi).

### Moving average

The average of the last bars of a series, recomputed on every bar: it smooths noise at the cost of lag. The types
differ in their weights: simple, exponential, weighted, Wilder's, volume-weighted and adaptive.

See [Moving Average, any type](learn:moving-average) and [Simple Moving Average](learn:sma).

### Multiple testing

Trying many rules, parameters, scenarios or symbols and keeping the best one. With enough tries a large edge and a
t-statistic above 2 turn up by chance, about one test in twenty, so the best result overstates the truth.

See [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing).

## N

### Noise reduction factor

How much a linear filter shrinks the variance of white noise: the sum of its squared weights. An SMA of length n has
a factor of one over n, so its noise standard deviation falls by the square root of n.

See [Simple Moving Average](learn:sma#kernel-lag-and-noise) and [Lag and noise](learn:lag-and-noise).

## O

### OHLC

Open, high, low and close: the first, highest, lowest and last traded prices of a bar. Most indicators use the close;
true range, the Stochastic and pivots also use the high and the low.

See [Bars and sessions](learn:bars-and-sessions).

### Oscillator

An indicator drawn in its own pane that moves within a fixed range or around zero instead of following the price:
the RSI and the Stochastic between 0 and 100, the MACD around zero.

See [RSI](learn:rsi), [Stochastic](learn:stochastic) and [MACD](learn:macd).

### Overbought

An oscillator reading in its upper zone, RSI above 70 or Stochastic above 80: the recent move was unusually one-sided
upwards. In a strong trend it can last for weeks, so it is not a sell signal by itself.

See [RSI](learn:rsi#how-to-read-it).

### Overfitting

Tuning a rule's parameters until it fits the noise of one sample. It looks excellent there and fails on new data;
check a setting on other seeds, scenarios and symbols before trusting it.

See [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing).

### Oversold

An oscillator reading in its lower zone, RSI below 30 or Stochastic below 20: the recent move was unusually one-sided
downwards. In a strong downtrend it can last for weeks, so it is not a buy signal by itself.

See [RSI](learn:rsi#how-to-read-it) and [Stochastic](learn:stochastic).

## P

### Paper trading

Trading with virtual money on real prices: every order and fill is a record, and no order reaches a broker. See
[Paper trading and forward testing](learn:paper-trading).

### Pivot point

In the Pivots indicator, a bar whose high is strictly above the highs of a set number of bars before and after it (a
pivot high), or whose low is strictly below theirs (a pivot low). It is confirmed only when those later bars exist.

These are swing points (fractals), not the floor-trader pivot levels computed from the previous high, low and close.
In replay a pivot appears as many bars late as its right side is long. See [Pivots](learn:pivots).

### Position size

How much of the equity one trade puts in: a share of the equity, fixed money or units, a fixed risk at the stop, or a
volatility target. The same rules at another size end with another return and another drawdown.

See [Position sizing](learn:position-sizing).

### Pre-registration

Fixing a test's rules before its data arrives. An agent's definition is frozen by a hash when it starts; any change
starts a new agent, so the forward record answers one question only. See
[Paper trading and forward testing](learn:paper-trading).

### Probabilistic Sharpe ratio

The chance that a record's true Sharpe ratio is above a threshold, given its length, skewness and kurtosis. The
[Deflated Sharpe](glossary:deflated-sharpe) is the same with the threshold raised for the number of trials; a forward
record has one trial.

### Probability of backtest overfitting (PBO)

How often the configuration that was best on one half of the bars ranks below the median on the other half, over every
way to split the bars' 10 blocks in two. Near 0 % the choice carries over; near 50 % it is luck.

See [Overfitting](learn:backtesting-honestly#overfitting).

### Provisional bar

A bar that may still change: today's bar before the final data arrives, filled in from another source. A decision on
it is marked so. See [Backtest vs live](learn:backtest-vs-live).

### Purge and embargo

Gaps between a model's training trades and the trades it is tested on: a training trade whose outcome was not yet
known when the test begins is left out (purge), and so are the trades right after a test window (embargo). Without
them, overlapping trades leak the test's answers into the training. See [Meta-labeling](learn:meta-labeling).

## Q

### q-value

A p-value corrected for all the tests run together: the smallest false discovery rate, the share of the findings that
are chance, at which this one still counts as a finding. Of those kept at a q of 10 % or less, at most about one in ten
is expected to be chance.

See [Benjamini-Hochberg and Benjamini-Yekutieli](learn:multiple-testing#benjamini-hochberg-and-benjamini-yekutieli).

### QLIKE

The score of a variance forecast against the variance that followed: 0 is perfect and lower is better. A forecast that
is too low costs more than one that is too high by the same factor.

See [Historical Volatility](learn:historical-volatility#why-it-works).

## R

### R squared

The share of the variance that a model explains: 1 is all of it, 0 is no better than the plain reference it is measured
against, such as the average or an unchanged price. Below 0 it is worse than that reference, as often happens out of
sample.

See [Against an ETF](learn:constrained-portfolios#against-an-etf) and
[Is it any good? The validation](learn:forecasting#is-it-any-good-the-validation).

### Random walk

A price whose steps are independent of the past, so no rule built on past prices predicts the next step beyond the
drift. The random walk scenario is the null hypothesis: any edge measured there is chance.

See [Simple Moving Average](learn:sma#why-it-works).

### Real rate

The Bank of Israel rate deflated by the inflation over the last 12 months whose CPI was already published that day,
$(1 + i)/(1 + \pi) - 1$. Above zero, cash at the policy rate keeps its buying power.

See [The real rate, and what was known when](learn:real-rate).

### Reconciliation

Comparing what a live paper account recorded as it happened with a fresh run of the same model on the final data,
and naming the reason for each difference. See [Backtest vs live](learn:backtest-vs-live).

### Replay

Bar replay: the chart hides every bar after a cursor and you step or play forward bar by bar, seeing indicators,
pivots and gaps only as they were known at that bar.

See [Lookahead and replay](learn:lookahead-and-replay) and [Guided exercises](learn:guided-exercises).

### Resistance

A price zone where rises have tended to stop, such as earlier highs, a pivot high or the previous period's high. It
is a zone rather than an exact line, and it breaks; test it instead of assuming it.

See [Pivots](learn:pivots) and [Previous Period High/Low/Close](learn:previous-hlc).

### Risk parity

Weights that give each holding the same share of the risk instead of the same share of the money: a calm symbol
gets more capital than a wild one. See [Risk limits and the kill switch](learn:risk-limits).

### RMA

Wilder's moving average: an exponential average whose smoothing factor is one over the length, seeded with the simple
average of the first values. It is the smoothing inside the RSI and the ATR; the SMMA indicator draws it.

See [Smoothed Moving Average](learn:smma).

### Robustness check

Six ways to break a result before it is believed: double costs, orders a bar late, shifted numbers, a later start, the
record without its best quarter, and shuffled prices. The first five ask that at least a set share of the Sharpe is left,
50 % at first; the last asks that the result beats 95 % of the shuffled copies.

It only lowers trust: six passes do not prove a rule. See [The robustness check](learn:trend-portfolio#the-robustness-check).

## S

### s-score

How far a stock's cumulative residual, the part of its return that SPY and its sector ETF do not explain, is from its
mean, in its own standard deviations: about −3 to 3. A low one says that the stock fell more than they explain, not that
it is cheap.

See [Residual mean reversion](learn:residual-mean-reversion).

### Scenario

A synthetic market model the labs generate: random walk, uptrend, range, reversal, shock, volatility regime or
accumulation. Each one tests a rule in a market whose properties are known exactly.

### Seed

The number that starts the random generator of a synthetic scenario: the same seed always gives the same bars. The
widgets start with seed 1, and the new-sample button draws another seed, so the quoted numbers change.

### Session

One trading day of an exchange, identified by its session date, the date of its daily bar. Every intraday bar belongs
to a session, and VWAP restarts at each session's first bar. A futures session can start the evening before.

See [Bars and sessions](learn:bars-and-sessions) and [VWAP](learn:vwap).

### Signal

A condition on prices or indicators that is true on some bars, for example RSI below 30 or the close crossing above
an average. The labs measure what the price did after the bars where it was true.

### Slippage

The distance between the price a model assumed and the price a fill got, against the trade. A backtest assumes it;
a live record measures it. See [Backtest vs live](learn:backtest-vs-live).

### Smoothing factor

The weight an exponential average gives to the newest bar; the rest goes to its previous value. The EMA uses two over
length plus one, the RMA one over length. A larger factor means a faster, noisier line.

See [Exponential Moving Average](learn:ema) and [Smoothed Moving Average](learn:smma).

### Standard deviation

The typical distance of values from their mean: the square root of the mean squared deviation. Bollinger Bands use
the population form, dividing by the count; the event-study statistics divide by the count minus one.

See [Bollinger Bands](learn:bollinger-bands).

### Standard error

The uncertainty of a mean estimated from a sample: the sample's standard deviation divided by the square root of its
size. In the labs it is the standard error of the mean forward return after the signal.

### Step response

The output of a filter when its input jumps from one constant level to another. It shows how many bars the line needs
to catch up and whether it overshoots; the Filter view measures it on the real code.

See [Lag and noise](learn:lag-and-noise).

### Stop rule

A rule set before a paper account opens: from 60 sessions on, an account that falls below its
[expectation band](glossary:expectation-band) is paused, and buys nothing until you resume or retire it. It catches a bot
that loses, not one that merely has no edge.

See [The stop rule](learn:guide-agents#the-stop-rule).

### Support

A price zone where falls have tended to stop, such as earlier lows, a pivot low or the previous period's low. It is a
zone rather than an exact line, and it breaks; test it instead of assuming it.

See [Pivots](learn:pivots) and [Previous Period High/Low/Close](learn:previous-hlc).

## T

### Survivorship bias

Testing only on symbols that still exist today: the delisted and bankrupt ones are missing, so a strategy looks better
than it would have been. Compare with buy-and-hold of the same symbols, which shares the survivor's luck.

See [Survivorship](learn:backtesting-honestly#survivorship).

### t-statistic

The edge divided by its standard error: how many standard errors the edge lies from zero. A size above about 2 looks
significant, but among many tried rules about one in twenty gets there by chance.

See [Overfitting and multiple testing](learn:combinations#overfitting-and-multiple-testing).

### Tracking error

The standard deviation, a year, of the difference between a portfolio's return and its benchmark's. The lower it is, the
closer the portfolio follows the benchmark.

See [Against an ETF](learn:constrained-portfolios#against-an-etf).

### Trend filter

A condition that stays true for long stretches and selects the market regime, for example the close above its
200-bar SMA. It removes a large share of the bars; a trigger then times entries inside the regime.

See [Three roles: filter, trigger, confirmation](learn:combinations#three-roles-filter-trigger-confirmation).

### Trend portfolio

One account of many assets. On each rebalance day every asset gets a share by its trend score, the part of the measured
times over which it returned more than cash, and by its calm, the inverse of its recent volatility; the rest stays in
cash.

See [A trend portfolio, and is a model robust?](learn:trend-portfolio).

### Trigger

A one-bar event that times an entry, usually a cross, for example the RSI crossing above 30. It is rare by
construction; with a trend filter and a confirmation it forms a rule.

See [Three roles: filter, trigger, confirmation](learn:combinations#three-roles-filter-trigger-confirmation).

### True range

A bar's range including any gap from the previous close: the largest of high minus low, the distance from the
previous close to the high and the distance from it to the low. On the first bar it is high minus low.

The ATR is its moving average. See [Average True Range](learn:atr).

## V

### Value at risk (VaR)

A loss that is exceeded only rarely over a horizon: at 95 %, about 1 time in 20, so for a one-day VaR on about 1 day in
20. It says nothing about how bad the loss is beyond it; the [expected shortfall](glossary:expected-shortfall-es) does.

See [Value at Risk and Expected Shortfall](learn:value-at-risk).

### Volatility

How much prices move per bar, usually the standard deviation of returns. The ATR measures it in price units and
Bollinger Bands set their width from it. The volatility regime scenario jumps from calm to wild half-way.

See [Average True Range](learn:atr) and [Bollinger Bands](learn:bollinger-bands).

### Volume

The number of shares or contracts traded during a bar. It is split-adjusted and not changed by dividend adjustment. In
the synthetic scenarios it carries direction only in accumulation; elsewhere it grows with the size of the move.

See [On Balance Volume](learn:obv) and [Volume SMA](learn:volume-sma).

## W

### Walk-forward

Choosing a strategy's numbers on the years before each window, then trading the window with them, and stitching the
windows: nothing the choice saw is in the result. The Evaluate section runs it.

See [Overfitting](learn:backtesting-honestly#overfitting).

### Warm-up

The first bars of the data, before an indicator has enough history for its first value. The output there is NaN and
the chart draws nothing: no value is invented. A 20-bar SMA first appears on the 20th bar.

See [Warm-up](learn:warm-up).

### Whipsaw

A signal that reverses soon after it fires, such as a golden cross followed a few bars later by a death cross. It is
common when a trend signal runs in a sideways market.

See [Moving Average Cross](learn:ma-cross).
