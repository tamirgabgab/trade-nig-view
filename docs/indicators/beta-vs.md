# Rolling beta against a benchmark (`beta_vs`)

How much does the symbol move for each 1 % of the benchmark's move? A beta of 1.5 against SPY: on average 1.5 % for
each 1 %. The line is the beta over a rolling window, so you see it change.

It describes the relationship; it is not evidence of an edge, and not investment advice. The low-beta anomaly
(low-beta stocks earn more per unit of risk than the CAPM predicts) is a result across stocks, not a rule on one
chart.

## What it answers
How strongly does this symbol amplify or damp its benchmark's moves, lately? The line is the least-squares slope of
the symbol's daily [log returns](glossary:log-return) on the benchmark's, over the last $w$ bars, with an intercept.
The benchmark is a setting: **Auto** takes a US stock's sector ETF (the [residual](learn:residual-mean-reversion)
s-score's), SPY for any other symbol in dollars, and nothing for a symbol in shekels, a crypto or SPY itself until
you choose one.

## Formula

$$
\textcolor{#2962FF}{\beta_t} = \frac{\sum_k \tilde y_k \tilde m_k}{\sum_k \tilde m_k^2}, \qquad
\tilde y = y - \bar y, \quad \tilde m = m - \bar m, \qquad
y_t = \ln \frac{P_t}{P_{t-1}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y$, $m$ | the symbol's and the benchmark's log returns on the same bars | per bar |
| $\bar y$, $\bar m$ | their means over the window | per bar |
| $P$ | the close (the benchmark's close on the same bar for $m$) | price |
| $w$ | the window: the sums run over the last $w$ returns | bars (default 60) |
| $\beta$ | the beta | about 0–2 for stocks against SPY |

A value is missing where a return in the window is missing (the benchmark has no bar there) or where the benchmark
did not move. Beta is the [correlation](learn:corr-vs) times the ratio of the two volatilities,
$\beta = \rho\,\sigma_y/\sigma_m$.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Benchmark | Auto (sector ETF, else SPY) | the indicator's settings; any trading-universe symbol |
| Window, bars | 60 (at least 2) | the indicator's settings |
| Levels | 0 and 1 | the pane's dashed lines |
| Warm-up | $w$ bars (bar 0 has no return) | |
| The ranking's beta | against SPY over 60 days, whatever the chart's benchmark | Agents › Ranking (QB8) |

## Worked example
A window of four daily log returns, in %: the symbol $y = (2, -1, 3, 0)$, the benchmark $m = (1, -1, 2, 0)$. The
means are 1 and 0.5, so

$$
\tilde y = (1, -2, 2, -1), \qquad \tilde m = (0.5, -1.5, 1.5, -0.5)
$$

$$
\beta = \frac{0.5 + 3 + 3 + 0.5}{0.25 + 2.25 + 2.25 + 0.25} = \frac{7}{5} = 1.4
$$

On these four days the symbol moved 1.4 % for each 1 % of the benchmark. The correlation of the same window is 0.99
(see [rolling correlation](learn:corr-vs)), so here the beta reflects a symbol that follows the benchmark closely and
swings more.

## How to read it
- **1:** moves with the benchmark. **Above 1:** amplifies it. **0:** unrelated (or a hedge near 0). **Below 0:**
  tends to move against it.
- **Look at the [correlation](learn:corr-vs) too.** A high beta with a low correlation is a volatile symbol, not one
  that follows the benchmark.
- **A gap** means the benchmark has no bar there, or its bars are not loaded. Nothing is filled. On daily and
  longer bars both symbols are read on the periods both have, by date (weekly: the ISO week; monthly: the month):
  a crypto against SPY has values on SPY's trading days only, its return running from one to the next (Friday to
  Monday), and TA35 on the days both trade, each at its own close (QB-D11). The window counts those common bars.
- **In the paper agent's ranking** (Agents › Ranking, QB8) the feature "Beta vs SPY, 60 days" is this beta against
  SPY. Its direction was set before the data from the low-beta evidence below: "lower ranks higher (set in advance)",
  then its own test at the board's horizon (10 days by default): "alone: passes at 10 days", "alone: q … at 10 days",
  or "alone: its IC at 10 days runs against the direction set". The Odds tab's sources do not read it.

## Evidence
The line is a measurement; on one chart it is not a rule with a record. The evidence about beta is across stocks:
- **Frazzini and Pedersen (2014), "Betting against beta".** High-beta assets had low alpha: in US equities, in 20
  international equity markets, in bonds and in futures. A portfolio long low-beta assets
  (levered up) and short high-beta ones (levered down) earned a positive alpha. A later replication (Herculano 2024)
  cites the alpha as about 55 bp a month; that figure is quoted there, not checked in the original.
- **The critique.** Novy-Marx and Velikov (2018, working paper; checked from a secondary source) report that much of
  that alpha comes from micro and nano caps, which suggests less of it is open to someone trading large, liquid
  stocks.

## Decay
For the line, decay means whether a beta measured today holds next quarter. There is no study of that in ChartLab's
sources: betas move with leverage, business mix and the market's regime, and a 60-bar estimate is noisy.

For the low-beta anomaly, there is no specific study of its decay after 2014 in ChartLab's sources. Across 97
published predictors, returns were on average 26 % lower out of sample and 58 % lower after publication (McLean and
Pontiff 2016), and the average anomaly nets about 4 bp a month after costs and decay (Chen and Velikov 2023). Expect
less than the paper's numbers.

## Limits
- **The window.** 60 bars react fast but are noisy; a year (252) is steadier.
- **Different hours.** A Tel Aviv share against SPY on daily bars compares closes hours apart, which can understate
  the beta.
- **One regime.** A beta from a calm window says little about the next market fall.
- **Long-short, levered.** Betting against beta is a levered long-short portfolio across many stocks; a long-only
  tilt toward low-beta stocks is not the same trade.

## Where it comes from
- A. Frazzini and L. H. Pedersen, *Betting against beta*, Journal of Financial Economics 111(1), 2014.
- R. Novy-Marx and M. Velikov, *Betting against betting against beta*, working paper, 2018.
- R. D. McLean and J. Pontiff, *Does academic research destroy stock return predictability?*, Journal of Finance
  71(1), 2016.
- A. Y. Chen and M. Velikov, *Zeroing in on the expected returns of anomalies*, Journal of Financial and Quantitative
  Analysis 58(3), 2023.
- ChartLab: `app/indicators/beta_vs.py`, `app/indicators/benchmark.py`, ADR 0152; the ranking: ADR 0155.
