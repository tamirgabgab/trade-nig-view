# Paper trading and forward testing

A model chosen on the past has been tested on the past, and a test the choice has seen proves little. The only record
that cannot have been shaped by the choice is the one that comes after it: a model that runs on paper, on the real
clock, with nothing changed on the way. This page says why that record is the evidence, what ChartLab does to keep it
honest, and how long it takes to mean something.

## What it answers

*"My paper account has made money for three months. Is the model good, or was I lucky?"*

Most often the answer is: not enough time has passed to tell. A short record is dominated by luck, and the number of
sessions it needs depends on how good the model claims to be. ChartLab shows the record next to what the model's own
history expected (the band), and says in sessions and months how long the record must run before a good Sharpe ratio
stands out from luck (the minimum track record length). Until then it shows "Not enough yet", not a number.

## Why only forward data counts

Everything before a model was chosen is **[in-sample](glossary:in-sample)** in one way or another:

- **The choice saw it.** A leaderboard walks many configurations and keeps the best; the best of many looks good on the
  data it was picked from (see [Backtesting honestly](learn:backtesting-honestly#overfitting)). The
  [Deflated Sharpe](glossary:deflated-sharpe) corrects for the trials it knows about, not for the ones nobody counted.
- **The holdout is used up.** The [holdout](glossary:holdout) took no part in the choice, but once the model has been
  checked on it, its result there is no longer unseen.
- **The data were final.** A backtest reads every bar as it ended up, with dividends applied and late prints in place. A
  live decision reads the bar as it was at that moment, sometimes provisional (see
  [Backtest vs live](learn:backtest-vs-live)).

A [forward test](glossary:forward-test) has none of these. The bars arrive after the model was frozen, the model decides
on closed bars only, and its decisions are written to an append-only journal as they happen. Running a model like this
for long enough to trust it is **[incubation](glossary:incubation)**. The plan starts the live accounts as early as possible
for that reason: their record only grows with time.

## Pre-registration

An agent's definition is **[frozen by a hash](glossary:pre-registration)** when it starts: the strategies as they were
(each copied whole, with the last day of the data they were chosen on), the symbols, the capital, the costs and the start.
The hash is the SHA-256 of that definition, and the journal's first row keeps it. A started agent cannot be edited, every
run computes the hash again and refuses to go on if anything changed, and a model saved again later does not touch an
account that already runs. A change is a new agent, with a new paper account beside the old one, which stays in the
history.

This is what makes the forward record one question asked once: its **trial count is 1**. The forward Deflated Sharpe
therefore needs no multiple-testing correction. It is also why the app never lets you tweak a running account after a bad
week: the tweak would be a new trial on data the old agent has already shown you.

## A replay window is not evidence

A paper agent can also run on a **replay** window, a stretch of the past. That is for the mechanics (does the agent equal
the backtest, does it ever look ahead) and for known-answer tests on synthetic markets. A window that ends before the last
day of the model's data is in-sample: the model was chosen on it, so the journal and the recommendations mark such bars
**In-sample**. The Track record tab exists only for accounts and forward paper agents; a replay is refused, because
its band would be its own backtest.

## No edge is an answer

When a profile has no model that beats buy-and-hold after costs, or cuts its risk when that is what it is for, the app
does not invent a pick. The Recommendations
tab says **No edge found: hold the index**, and an account refuses a model that was saved with no edge. Most models on
real symbols are expected to land below a Deflated Sharpe of 0.95; finding that out on paper costs nothing, and
finding it out with real money does. The same holds one level down: the [meta-label filter](learn:meta-labeling) says
"No edge found" when it does not beat 1,000 random filters.

The app also recommends only where it validated: the symbols a profile's model was walked forward on, not the rest of the
universe.

## Formula

A forward record is a list of $T$ daily returns, one at each NYSE session's close once its bars are final, taken from the
account's equity in dollars (the trading, not the dollar's move). Two formulas turn it into statements about luck. The
first is the chance that the true Sharpe ratio is above a threshold $SR^*$; with $SR^* = 0$ and one trial it is the
**forward Deflated Sharpe**:

$$
\mathrm{PSR}(SR^*) = \Phi\!\left(\frac{(\widehat{SR} - SR^*)\sqrt{T-1}}{\sqrt{1 - \gamma_3\,\widehat{SR} + \tfrac{\gamma_4 - 1}{4}\,\widehat{SR}^2}}\right), \qquad \mathrm{DSR}_{\text{forward}} = \mathrm{PSR}(0)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\widehat{SR}$ | the record's Sharpe ratio per session: mean of the returns over their standard deviation (not annualised; the annual one is $\sqrt{252}\,\widehat{SR}$) | about 0.03 to 0.15 |
| $SR^*$ | the threshold the true Sharpe must beat; 0 for the forward record | per session |
| $T$ | the number of daily returns in the record | sessions, 60 to a few thousand |
| $\gamma_3$, $\gamma_4$ | the returns' skewness and kurtosis (3 for a normal distribution, not the excess) | $\gamma_3$ near 0, $\gamma_4$ 3 to 10 |
| $\Phi$ | the standard normal distribution function | 0 to 1 |

The second formula inverts the first. It is the number of returns a Sharpe ratio of this size and shape needs for the
chance above to reach 95 %: the **[minimum track record length](glossary:mintrl)** of Bailey and López de Prado.

$$
\mathrm{MinTRL} = 1 + \Big[1 - \gamma_3\,\widehat{SR} + \tfrac{\gamma_4 - 1}{4}\,\widehat{SR}^2\Big]\left(\frac{z_{1-\alpha}}{\widehat{SR} - SR^*}\right)^{2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{MinTRL}$ | the returns needed; infinite when $\widehat{SR} \le SR^*$ (no length is enough) | sessions |
| $z_{1-\alpha}$ | the normal quantile of the confidence, $\Phi^{-1}(0.95) = 1.645$ | 1.645 |
| $\widehat{SR}$, $SR^*$, $\gamma_3$, $\gamma_4$ | as above | |

For daily returns the bracket is within a few percent of 1, so $\mathrm{MinTRL} \approx (z_{1-\alpha} / \widehat{SR})^2$
sessions. In years it is about $2.71 / SR_{\text{annual}}^2$: halve the Sharpe ratio and the record must be four times as
long.

The Track record tab uses the second formula twice and adds two small ones: how many months are left, and the Sharpe ratio
over a sliding quarter:

$$
\text{months left} = \frac{\max\!\big(0,\ \mathrm{MinTRL}_{\text{oos}} - T\big)}{21}, \qquad SR^{63}_t = \sqrt{252}\;\frac{\bar r_t}{s_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{MinTRL}_{\text{oos}}$ | MinTRL (against 0) of the model's own out-of-sample and holdout daily returns: the sessions its claimed Sharpe needs | sessions |
| $T$ | the sessions the forward record has so far | sessions |
| 21 | sessions in a month | sessions |
| $\bar r_t$, $s_t$ | mean and standard deviation (divisor $n - 1$) of the 63 returns ending at session $t$ | per session |
| $SR^{63}_t$ | the rolling Sharpe ratio, annualised | about -3 to 4 |

Last, the band. Take the model's out-of-sample and holdout daily returns, draw 1,000 paths of $T$ returns from them in
blocks of 21 sessions on average (a stationary block bootstrap, fixed seed), and compare the record's growth $G_T$ with
three lines: the 5 %, 50 % and 95 % points of the paths at each session, and a **simultaneous lower band** that 95 % of
the paths never cross at any session.

$$
G_T = \prod_{j=1}^{T}\,(1 + r_j), \qquad \text{state} = \begin{cases} \text{below} & G_T < L_T \\ \text{above} & G_T > U_T \\ \text{inside} & \text{otherwise} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $G_T$ | the growth of 1 over the record's $T$ final sessions | about 0.7 to 2 |
| $r_j$ | the record's daily return at session $j$ | per session |
| $L_T$ | the simultaneous lower band at session $T$ | growth of 1 |
| $U_T$ | the 95 % point of the paths at session $T$ | growth of 1 |

## Worked example

A model's out-of-sample Sharpe ratio is 1.0 a year, with a normal shape ($\gamma_3 = 0$, $\gamma_4 = 3$). Per session
that is $\widehat{SR} = 1/\sqrt{252} = 0.0630$. From the app's own function:

- MinTRL $= 1 + (1 + 0.5 \cdot 0.0630^2)\,(1.645 / 0.0630)^2 = 684.1$ sessions: **2.71 years**, or 32.6 months of 21
  sessions. This is the "about 2.7 years of daily returns at 95 %" for a Sharpe ratio of 1. A Sharpe ratio of 0.5 needs
  10.8 years, a Sharpe ratio of 2 needs 0.69 years.
- After 6 months (126 sessions) the tab says "about 26.6 more months": $(684.1 - 126)/21$.
- A record whose Sharpe ratio is exactly 1.0 has a forward Deflated Sharpe of 0.76 after 126 sessions, 0.84 after 252 and
  0.95 only after 684: PSR reaches the 95 % line where MinTRL says it will.
- Now a lucky half year: 126 sessions with a Sharpe ratio of 2.0. Its forward Deflated Sharpe is 0.92, and its **own**
  MinTRL is 172.8 sessions (8.2 months). The tab shows both numbers: the model's (32.6 months) and the record's (8.2).
  The record's own number is small because the record is lucky; if its Sharpe falls back to the model's 1.0 it will need
  the 32.6.
- A rolling Sharpe over 63 sessions is a noisy number. Even when the true Sharpe ratio is 0, its standard deviation is
  about $\sqrt{252/62} \approx 2$ in annual units, so a line that wanders between -2 and 2 is expected.

## How to read it

### The band

- **Inside:** the record is within what the model's history made likely. That is no evidence against the model, and no
  proof of it. Early on the band is wide and almost everything is inside.
- **Below:** the last final session is under the simultaneous lower band. If the edge were as the history showed, 95 % of
  records would never get there. The tab's label becomes "Track record (below the band)", and a note appears once when it
  crosses and once when it comes back. An account with [the stop rule](learn:guide-agents#the-stop-rule) is paused: it
  sells, and buys nothing until you resume it. Without the rule it runs on as before.
- **From 60 sessions on.** One band has a false alarm rate of 5 % over its whole record. The app draws the band again
  every day, for the record's new length, so a healthy account falls below it more often: in about 13 % of first years
  when it is checked from the first day, and in about 3 % when it is checked from 60 sessions. A shorter record is not
  judged.
- **Above:** better than 95 % of the paths. A note in the tab only. A record far above its band is as likely to be
  luck as skill.

### The statistics

| Statistic | Shown from | What it says |
|---|---|---|
| Forward Sharpe and Deflated Sharpe (one trial) | 60 daily returns | the chance the true Sharpe is above 0; 95 % is the usual bar |
| The same on the excess over buy-and-hold | 60 daily returns | whether the model beat holding the same symbols; the better question |
| Track record: months needed, and about N more | the model's out-of-sample record | how long the model's claimed Sharpe needs; the "N more" assumes the record will earn that Sharpe from now on |
| Track record: its own record needs | 60 daily returns | the same for the record's own Sharpe; small when the record is lucky |
| Closed trades: share won, average win and loss | 20 trades | the shape of the edge |
| Rolling Sharpe, 63 sessions | 63 daily returns | a drift, against the model's out-of-sample Sharpe as a dashed line |
| Forecast calibration | 100 independent outcomes (a bin: 10) | whether "60 %" happens about 60 % of the time |
| You and the model | 5 practice sessions | whether you beat buy-and-hold and the strategy on its symbols |
| Compare with | 60 common sessions | the chance that one forward record is better than another |

Below its threshold a statistic says "Not enough yet (12 of 60 daily returns)". It never shows a number it cannot stand
behind. For where to click, see [Track record](learn:guide-agents#track-record).

### Two MinTRLs

The leaderboard's evidence on a recommendation also has a MinTRL, but against the best Sharpe expected from the
model's trials, not against 0 (see [Reading a recommendation](learn:reading-a-recommendation)). The Track record tab's
is against 0 on one trial, because the forward record is one trial. They answer different questions and are not comparable.

## Where it comes from

- **Probabilistic Sharpe ratio and MinTRL:** Bailey and López de Prado, *The Sharpe Ratio Efficient Frontier* (2012). The
  Deflated Sharpe is the same probability with the threshold raised to the best Sharpe expected from $N$ trials without
  skill (Bailey and López de Prado, *The Deflated Sharpe Ratio*, 2014). With one trial the threshold is 0.
- **The band's bootstrap:** the stationary bootstrap of Politis and Romano (1994), blocks of 21 sessions on average, 1,000
  draws from a fixed seed. The simultaneous band ranks each path by its lowest rank over all sessions and takes the
  value that at most 5 % of the paths cross.
- **Pre-registration and the journal:** `docs/PHASE5_PLAN.md` (design principles 1 to 7) and the frame of the agent in ADR
  0086; the accounts in ADR 0090; the Track record tab in ADR 0095.
- **The 2.7 years:** MinTRL for an annual Sharpe of 1, normal returns, 95 %, computed by the app's `min_track_record`.

## Limits

- **It is slow.** A good model (Sharpe 1) needs 2.7 years; a modest one (Sharpe 0.5) needs 10.8. The phase is much better
  at catching a broken model than at proving a good one. A lost edge is caught after months, not days.
- **One path.** A forward record is one draw of the market. A model can look right for three years and fail in the fourth
  when the regime changes.
- **The formulas assume returns that do not depend on each other.** They correct for skew and fat tails, not for serial
  correlation. A strategy whose returns trend or revert at the daily scale makes the Sharpe estimate less certain than
  PSR says.
- **Pre-registration protects one agent.** The forward Deflated Sharpe counts one trial for the record in front of you.
  It cannot know that you started ten agents and are looking at the best one: then the count is ten again.
- **The band is drawn from the model's own history.** The model was chosen on it, so the band's middle is what the record
  promised, not what is likely. The band also ignores the risk limits (they cut entries the history did not) and shows
  risk parity at equal weights. A model saved before the band existed is walked again on its profile's default choices,
  and the tab says so.
- **Paper is not real.** Fills follow the engine's rules on bars, nothing moves the price, and the Day and Swing profiles
  decide on provisional bars. See [Backtest vs live](learn:backtest-vs-live) and [risk limits](learn:risk-limits).
- **Not financial advice.** A record, even a long one, is a statement about the past.
