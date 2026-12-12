# 12-1 momentum (`momentum_12_1`)

The return from a year ago to a month ago, leaving out the last month. Stocks that rose most over that span have,
on average, kept rising over the next months, and those that fell most kept falling. This is the momentum anomaly,
one of the best documented in finance.

On one symbol the line is a feature, not a strategy: the anomaly is a ranking across stocks, winners against losers.
It is paper only and not investment advice.

## What it answers
How much did the symbol gain from a year ago to a month ago? It is the price a month ago over the price a year ago,
minus 1. The last month is skipped because a stock's last-month return tends to reverse (Jegadeesh 1990), which would
blur the signal.

## Formula

$$
\textcolor{#7E57C2}{M_t} = \frac{P_{t-s}}{P_{t-n}} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | the close | price |
| $n$ | the lookback | bars (default 252, a year of daily bars) |
| $s$ | the skip | bars (default 21, a month) |
| $M$ | the 12-1 return | fraction, shown in % (about −50 % to +100 %) |

A value is missing where either price is not positive. A skip longer than the lookback is allowed: the return then
runs the other way, and nothing is made up.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Lookback, bars | 252 (at least 2) | the indicator's settings |
| Skip, bars | 21 (0 and up; 0 is the plain 12-month return) | the indicator's settings |
| Level | 0 | the pane's dashed line |
| Warm-up | $\max(n, s)$ bars | |
| The ranking's momentum | the defaults, 252 and 21 trading days | Agents › Ranking (QB8) |

## Worked example
Daily bars. The close 252 bars ago was 88, the close 21 bars ago was 110, and today's close is 100:

$$
M = \frac{110}{88} - 1 = 1.25 - 1 = 0.25
$$

The line reads 25 %. Today's 100 does not enter: the fall from 110 to 100 over the last month is the part the skip
leaves out.

## How to read it
- **Above 0:** the symbol rose from a year ago to a month ago. Rank it against other symbols: momentum is relative.
- **The lengths are in bars of the chart.** The evidence is on daily (or monthly) closes. On weekly bars set 52 and 4.
- **In the paper agent's ranking** (Agents › Ranking, QB8) the feature "12-1 momentum (QB6)" is this line on daily
  bars. Its direction was set before the data: "higher ranks higher (set in advance)", then its own test at the
  board's horizon (10 days by default): "alone: passes at 10 days", "alone: q … at 10 days", or "alone: its IC at 10
  days runs against the direction set". The ranking is tested net of costs and under the false discovery rate before
  it ranks anything. The Odds tab's sources do not read it.

## Evidence
- **Jegadeesh and Titman (1993).** Opening a long in the past 3 to 12 months' winners and a short in the losers, and
  holding 3 to 12 months, earned significant returns in US stocks from 1965 to 1989. The strategy that ranks on 6
  months and holds 6 months earned about 1 % a month (that size is from a secondary summary of the paper).
- **Jegadeesh and Titman (2001).** Momentum continued in the 1990s, after the first paper, and the winners' edge
  reversed 4 to 5 years out.
- **Carhart (1997)** made the 12-1 return a standard factor in performance studies.
- **George and Hwang (2004)** found that nearness to the [52-week high](learn:high-52w) explains a large part of
  momentum's profit, in US stocks from 1963 to 2001.

All of this is long-short, across many stocks.

## Decay
Momentum did not vanish after its publication: Jegadeesh and Titman (2001) found it in the decade after their
paper. In general, across 97 published predictors, returns were on average 26 % lower out of
sample and 58 % lower after publication (McLean and Pontiff 2016), and the average anomaly nets about 4 bp a month
after costs and decay (Chen and Velikov 2023).

**Momentum crashes.** Daniel and Moskowitz (2016) found that momentum crashes in panic states: after market falls,
in high volatility, when the losers rebound sharply. Their examples are 1932 and March to May 2009. The strategy can
lose months of gains in weeks.

## Limits
- **Survivorship.** A universe of today's stocks leaves out the losers that disappeared
  ([survivorship bias](glossary:survivorship-bias)).
- **Costs.** Momentum turns over its holdings often, and costs take much of an anomaly's return (the average nets
  about 4 bp a month, Chen and Velikov 2023).
- **Long-short vs long-only.** The published returns hold winners against losers. A long-only list of winners keeps
  the market's risk and only part of the spread.
- **One symbol.** A high 12-1 return on one chart is not a forecast for that stock; the evidence is an average across
  many.

## Where it comes from
- N. Jegadeesh, *Evidence of predictable behavior of security returns*, Journal of Finance 45(3), 1990.
- N. Jegadeesh and S. Titman, *Returns to buying winners and selling losers*, Journal of Finance 48(1), 1993.
- N. Jegadeesh and S. Titman, *Profitability of momentum strategies: an evaluation of alternative explanations*,
  Journal of Finance 56(2), 2001.
- M. Carhart, *On persistence in mutual fund performance*, Journal of Finance 52(1), 1997.
- T. George and C.-Y. Hwang, *The 52-week high and momentum investing*, Journal of Finance 59(5), 2004.
- K. Daniel and T. Moskowitz, *Momentum crashes*, Journal of Financial Economics 122(2), 2016.
- R. D. McLean and J. Pontiff, *Does academic research destroy stock return predictability?*, Journal of Finance
  71(1), 2016.
- A. Y. Chen and M. Velikov, *Zeroing in on the expected returns of anomalies*, Journal of Financial and Quantitative
  Analysis 58(3), 2023.
- ChartLab: `app/indicators/momentum.py`, ADR 0152; the ranking: ADR 0155.
