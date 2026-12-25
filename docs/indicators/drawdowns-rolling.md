# Drawdowns and rolling statistics

The results panel's **Risk over time** tab (XY1, ADR 0172) shows what a backtest's single numbers hide. The **max
drawdown** is one figure for the whole run; the tab lists the five deepest periods under water, each with its start,
trough and recovery, of the strategy and of buy-and-hold. The **Sharpe** and the **volatility** are one figure each
too; the tab draws them over a rolling window of sessions, beside buy-and-hold's, with the strategy's **beta** to the
symbol. Overview's drawdown strip shades the same five periods.

## What it answers

*"How deep did this strategy fall, for how long, and did it get back? Was its Sharpe steady, or did one good year
carry a run that has faded since? Did it take less risk than holding the symbol, or the same risk at a different
time?"*

## Formula

**Drawdown periods.** On the curve from the capital, $C_0$ is the capital and $C_k$ the equity after bar $k$, with
its running peak and drawdown

$$
M_k = \max_{j \le k} C_j, \qquad D_k = \frac{C_k}{M_k} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_k$ | the equity after bar $k$; $C_0$ the capital | money |
| $M_k$ | the highest equity so far, the capital included | money |
| $D_k$ | the drawdown at point $k$ | fraction, 0 down to −1 (below after a ruin) |
| $k$, $j$ | points of the curve: 0 the capital, $k$ after bar $k$ | — |

A **period** is a run of points with $D_k < 0$. Its **start** is the peak before the run (the last point at
$D = 0$), its **trough** the lowest point of the run (the first one if the lowest repeats), its **recovery** the
first point back at $D = 0$, or *not yet* when the run reaches the last bar, and its **depth** is $D$ at the trough.
The deepest period's depth is the Performance tab's max drawdown, and the longest run its bars under water: the same
curve and the same peaks.

The **days** of a period count the sessions of the symbol's calendar (NYSE, TASE, every weekday, or every day for a
coin) after one point's day up to another's: **Down** from the start to the trough, **To recover** from the trough to
the recovery, **Total** from the start to the recovery or to the last bar. The tooltip of each count gives the
calendar days between the same two days. A point's day is its bar's session day; the capital's is the first bar's.

**Rolling statistics.** Each session's return is read on the equity at its last bar, so an hourly run rolls over
days, not hours. With $r_s$ the return of session $s$, $w$ the window, $B$ the sessions a year and $\rho$ the
risk-free rate a year (Settings › Calculations):

$$
\bar r_s = \frac{1}{w} \sum_{i=0}^{w-1} r_{s-i}, \qquad
\sigma_s = \sqrt{\frac{1}{w - \delta} \sum_{i=0}^{w-1} \left(r_{s-i} - \bar r_s\right)^2}, \qquad
r_f = (1 + \rho)^{1/B} - 1
$$

$$
\text{Sharpe}_s = \frac{\bar r_s - r_f}{\sigma_s}\sqrt{B}, \qquad
\text{Volatility}_s = \sigma_s \sqrt{B}, \qquad
\beta_s = \frac{\operatorname{cov}_w\!\left(\ell^{\,y}, \ell^{\,m}\right)}{\operatorname{var}_w\!\left(\ell^{\,m}\right)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_s$ | the session's return: its last equity against the session before's (the capital for the first) | fraction |
| $w$ | the window: 63, 126 or 252 sessions | sessions |
| $\bar r_s$, $\sigma_s$ | the window's mean and standard deviation, ending at session $s$ | fraction |
| $\delta$ | 1 for the sample deviation, 0 for the population one (Settings › Calculations › Sigma) | 0 or 1 |
| $B$ | sessions a year: 252, or 365 for a coin | sessions |
| $\rho$, $r_f$ | the risk-free rate, a year and a session | fraction |
| $\ell^{\,y}$, $\ell^{\,m}$ | the log returns of the strategy's and of buy-and-hold's session equity | fraction |
| $\beta_s$ | the strategy's beta to the symbol over the window | about 0 to 1 for a long strategy |

A window whose returns do not move ($\sigma_s = 0$) has no Sharpe and draws a gap; so does the beta after a ruin
(a log return needs an equity above 0). The first $w - 1$ sessions are the warm-up and draw nothing.

## Defaults

| Setting | Default | Why |
|---|---|---|
| Periods listed | the 5 deepest, deepest first | the ones that decide whether a strategy can be lived with |
| Window | 63 sessions, with 126 and 252 on the tab | about a quarter: long enough to mean something, short enough to move |
| Returns | a session's, at its last bar | the same unit for 5-minute, hourly and daily runs |
| Sessions a year | 252, or 365 for a coin | a coin trades every day |
| Sigma and risk-free rate | Settings › Calculations (sample, 2%) | as every Sharpe of the app; Agents' rolling Sharpe keeps its own 63 sessions, on the returns above its idle cash's interest |
| Beta's benchmark | the symbol itself, the run's buy-and-hold | what the strategy is measured against everywhere else |
| Weekly and monthly bars | periods yes, rolling statistics no | their bars are not sessions |

## Worked example

A run of nine daily bars from a capital of 100, on 2–12 January 2024 (NYSE: 2, 3, 4, 5, 8, 9, 10, 11 and 12),
ending at

| Bar | 2 Jan | 3 Jan | 4 Jan | 5 Jan | 8 Jan | 9 Jan | 10 Jan | 11 Jan | 12 Jan |
|---|---|---|---|---|---|---|---|---|---|
| Equity | 110 | 99 | 88 | 104 | 121 | 115 | 121 | 126 | 113.4 |
| Drawdown | 0 | −10% | −20% | −5.45% | 0 | −4.96% | 0 | 0 | −10% |

Three periods are under water, listed deepest first:

| Start | Trough | Recovery | Depth | Down | To recover | Total |
|---|---|---|---|---|---|---|
| 02/01/2024 | 04/01/2024 | 08/01/2024 | −20.00% | 2 | 2 | 4 |
| 11/01/2024 | 12/01/2024 | not yet | −10.00% | 1 | not yet | 1 |
| 08/01/2024 | 09/01/2024 | 10/01/2024 | −4.96% | 1 | 1 | 2 |

The first period falls from 110 to 88, $88 / 110 - 1 = -20\%$, and is back above 110 on 8 January. Its *To recover*
is 2 sessions (5 and 8 January) but its tooltip says 4 calendar days, a weekend between. The third is
$115 / 121 - 1 = -4.96\%$. The last is still open: $113.4 / 126 - 1 = -10\%$, *not yet* recovered.

For the rolling Sharpe, take a window of 3 sessions with returns 1%, −0.5% and 2% (a 3-session window only to keep
the arithmetic short). The mean is $\bar r = 0.8333\%$ and the sample deviation $\sigma = 1.2583\%$, so

$$
\text{Sharpe} = \frac{0.008333}{0.012583}\sqrt{252} = 10.51, \qquad \text{Volatility} = 0.012583\sqrt{252} = 19.97\%
$$

With the population deviation ($\delta = 0$) the Sharpe is 12.88; with a risk-free rate of 4% a year,
$r_f = 1.04^{1/252} - 1 = 0.0156\%$ a session and the Sharpe is 10.32. Three good sessions make a huge Sharpe: a
short window is a magnifying glass, which is why the tab starts at 63.

## How to read it

- **Depth and length together.** A −15% period recovered in a month and a −15% period still open after two years
  are not the same risk, though the max drawdown says the same for both.
- **Against buy-and-hold.** A strategy whose deepest periods are shallower than holding's has bought its smaller
  return with less pain; one that is as deep has not.
- **A Sharpe that slopes down** over the run is an edge that faded: the full run's Sharpe is still carried by the
  early years. A Sharpe that only beats buy-and-hold's in one stretch is that stretch's luck until shown otherwise.
- **The beta** of a strategy in the market part of the time is between 0 and 1; a beta near 1 in a window means it
  was simply holding the symbol then.

## Limits

- **The five deepest only**: the table hides the shallow periods, and the CSV file has the same five.
- **A window is not a test**: a rolling Sharpe that crosses zero now and then is noise for most strategies. The
  Evaluate section's luck check tells skill from luck; this tab only shows when it happened.
- **Overlapping windows** share most of their sessions, so neighbouring values move together; do not count them as
  independent evidence ([overlapping windows](learn:overlapping-windows)).
- **Before a calendar's known range** (the NYSE's starts in 1990), a period's trading days are the run's own bar
  days, which a gap in the data would undercount. A weekly or monthly run counts the symbol's daily bar days
  instead, and before its first daily bar every weekday, holidays included (about 261 a year against 252).
- **Sessions with no trade** still count: a strategy out of the market has a flat equity, returns of 0, and a lower
  volatility for it.

Not investment advice.

## Where it comes from

- `app.backtest.drawdowns` (the periods), `app.backtest.rolling` (the Sharpe and the volatility, shared with Agents'
  rolling Sharpe), `app.indicators.benchmark.rolling_beta` (the beta, as the Beta vs indicator), and
  `app/api/backtest.py` (the response's `drawdowns` and `rolling`); `frontend/src/components/RiskOverTime.tsx`.
- ADR 0172 (XY1); `docs/XY_PLAN.md`, "Answers (2026-12-17, before XY1)".
- Magdon-Ismail, M. and Atiya, A. (2004), "Maximum drawdown", *Risk Magazine* 17(10), for the drawdown's definition.
- The worked example's periods and Sharpe are checked by `backend/tests/unit/test_backtest_report.py`.
- Where it is on the screen: the guide's [results panel](learn:guide-strategies#the-results-panel).
