# Realized volatility

The volatility a day actually had, measured from its 5-minute bars instead of guessed from its open, high, low
and close; and a forecast of the next days' volatility built on it (HAR-RV).

## What it answers

*"How much did the price really move today, and how much is it likely to move over the next day, week or month?"*

A daily bar holds four prices. The [OHLC estimators](learn:historical-volatility) turn those four into a
variance, each with its own assumption about the path between them. A day's 78 five-minute bars hold the path
itself: summing their squared returns measures the day's variance far more precisely, and a more precise
measurement of yesterday makes a better forecast of tomorrow.

## Formula

### The realized variance of a day

$$
RV_d = o_d^2 + \sum_{i=1}^{n} r_i^2, \qquad
o_d = \ln\frac{O_1}{C^-}, \quad r_1 = \ln\frac{C_1}{O_1}, \quad r_i = \ln\frac{C_i}{C_{i-1}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $d$ | a trading day (a regular session, 09:30 to 16:00 New York) | day index |
| $n$ | the 5-minute bars of the session | 78 on a full day, 42 on a half day |
| $O_i, C_i$ | the open and the close of bar $i$ | dollars |
| $C^-$ | the close of the last 5-minute bar of the session before | dollars |
| $o_d$ | the overnight return: from the close before to today's first open | a log return, about $\pm 0.005$ |
| $r_i$ | the return of bar $i$ (the first from its own open, the others close to close) | a log return, about $\pm 0.001$ |
| $RV_d$ | the realized variance of the day, the night included | about $10^{-4}$: a daily volatility of 1 % |

The returns add up to the day's close-to-close return, so $RV_d$ is the variance of **one daily bar**: the same
unit as the OHLC estimators. Its square root is the day's volatility; times $\sqrt{N}$ (the daily bars in a year,
about 252) it is a volatility a year.

### Which days count

$$
\text{bars} \ge \lceil 0.9\,N_d \rceil, \qquad N_d = \frac{\text{close} - \text{open}}{5\ \text{min}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $N_d$ | the 5-minute slots of the session in the exchange calendar | 78, or 42 on a half day |
| bars | the 5-minute bars the session has between its open and its close | at most $N_d$ |

A day counts only when it is complete: at least 90 % of its slots, its first bar in the first two slots, its last
bar in the last two, and the session before with its closing bar (so the night is one night). Any other day has
**no value**: a session still trading, a day with missing bars, a day not downloaded yet. Nothing is filled in.

### The volatility of a window

$$
\hat\sigma_{t,h} = \sqrt{\frac{1}{h} \sum_{k=0}^{h-1} RV_{t-k}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $t$ | the last day of the window | day index |
| $h$ | the days in the window | 5 (a week), 21 (a month), 63 (a quarter) |
| $\hat\sigma_{t,h}$ | the per-day realized volatility over the window | about 0.01 |

A window that holds a day without a value has none either.

### The HAR-RV forecast

$$
\ln \overline{RV}_{t+1..t+h} = c + b_d \ln RV_t + b_w \ln \overline{RV}^{(5)}_t + b_m \ln \overline{RV}^{(22)}_t + e_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\overline{RV}_{t+1..t+h}$ | the mean realized variance of the next $h$ days: what is forecast | about $10^{-4}$ |
| $\overline{RV}^{(m)}_t$ | the mean of the last $m$ days up to $t$ | about $10^{-4}$ |
| $c, b_d, b_w, b_m$ | the intercept and the weights of the last day, week and month, by least squares | $b_d + b_w + b_m$ a little under 1 |
| $e_t$ | what the regression leaves over | a log ratio, about $\pm 0.5$ |

The regression is fitted only on pairs whose outcome was already known on the day of the forecast, and only with
at least 60 pairs and 30 outcomes that do not overlap ($30\,h$ days). The forecast of the mean variance is
$\exp(\hat y)$ times the mean of $\exp(e)$; the 10 to 90 % band adds the 10th and 90th percentiles of $e$.

### The score

$$
\mathrm{QLIKE} = \frac{y}{f} - \ln\frac{y}{f} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $f$ | a forecast of the mean variance of the next $h$ days | about $10^{-4}$ |
| $y$ | the realized variance those days then had | about $10^{-4}$ |
| QLIKE | the loss: 0 for a perfect forecast, larger the further off | 0.05 to 0.5 |

Each forecast is made walk-forward (refitted every 20 days on the past only) and scored against the realized
variance that followed, next to the naive forecast "the next $h$ days as the last $h$".

## Worked example

A session of four bars for the sake of the arithmetic. Yesterday's last close was 101. Today opens at 102, and its
bars close at 103, 102, 104 and 103.

$$
RV = \ln^2\tfrac{102}{101} + \ln^2\tfrac{103}{102} + \ln^2\tfrac{102}{103} + \ln^2\tfrac{104}{102} + \ln^2\tfrac{103}{104}
   = 0.000758
$$

The square root is 2.75 % for the day. The close-to-close return is only $\ln(103/101) = 1.96\,\%$: the price went
up, down, up and down again, and a daily bar that sees just the two closes misses most of that movement. The four
OHLC prices of the day (102, 104, 102, 103) see more of it than the closes alone, and less than the bars do.

## How to read it

- **Where it is offered.** The Volatility tab (the estimator "Realized (5m bars)"), the Risk and Trade plan tabs
  ("Volatility by"), and a strategy's volatility-target size ("Volatility forecast"). Every default stays what it
  was: nothing changes until it is chosen.
- **Two ways to use it in Risk and Trade plan.** "Realized, a month" is the direct swap for Yang-Zhang over a
  month: the same window, a better measurement. The month is counted at each bar from the bar rate up to it, as
  Yang-Zhang's, so a later bar moves no earlier value (ADR 0146). "HAR-RV forecast, the next day" looks forward: it reacts within a
  day to a jump in volatility and decays as the regression learned volatility decays.
- **The last complete session.** While a session trades it has no realized variance. The value a tool reads is
  yesterday's then, and the Volatility tab's heading shows that date.
- **In the scores table** the forecasts are scored against the realized variance of the next horizon, and the
  column "vs 5m realised" shows each OHLC estimator's bias against it (0.9 = it reads 10 % low).
- **When it cannot be computed** the tool says why and shows no number: a symbol without 5m bars (Tel Aviv shares,
  futures, currencies), an interval other than daily, or too short a history. A backtest sized by the forecast
  opens nothing then, counts the entries and says why; a study around it (a sweep, a walk-forward, a research)
  is refused with the same reason. Nothing falls back to another estimator.

## Where it comes from

The sum of squared intraday returns as a measurement of the day's variance is Andersen and Bollerslev's (1998);
it converges to the true variance of the day as the bars get shorter. Five minutes is the usual compromise:
shorter bars pick up the bounce between the bid and the ask and overstate the variance. The HAR model
(heterogeneous autoregression) is Corsi's (2009): three horizons of traders, a day, a week and a month, each
adding its own persistence. It is a plain regression, and it forecasts about as well as far heavier models.
QLIKE as the loss that ranks variance forecasts correctly even against a noisy outcome is Patton's (2011).

## Limits

- **US stocks and ETFs only.** It needs regular 5-minute bars on the NYSE calendar: Alpaca's consolidated tape,
  which the backfill queue downloads back to 2016. Tel Aviv shares, indices, futures and currencies have none.
- **Daily bars only.** The value is per daily bar. A Day or Swing strategy cannot size by it yet.
- **The history is short for long horizons.** Ten years are about 2,700 days: enough to fit a week, a month and a
  quarter ahead, not half a year or a year (30 outcomes that do not overlap).
- **A missing day costs a month.** A day without a value blanks every weekly and monthly mean that holds it, so
  the forecast is silent for up to 22 days after it. Rare on the consolidated tape; it is the price of never
  filling a hole.
- **The night is one squared return.** A sizeable part of a stock's variance happens overnight, and it is measured
  from a single move, so $RV$ is noisier than its intraday part alone.
- **Adjusted as the chart is.** With ADJ on (the default) the bars are dividend-adjusted and an ex-dividend
  night holds no drop; with ADJ off it does. The same holds for the OHLC estimators, so the two are compared on
  the same prices.
- **Not advice.** A better measurement of the past is still the past.
