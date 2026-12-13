# Nearness to the 52-week high (`high_52w`)

The price as a share of its highest close of the last year. 100 % is a new high; 80 % is 20 % below it. Stocks near
their 52-week high have, on average, done better than stocks far from it (George and Hwang 2004).

As with momentum, the evidence is a ranking across stocks, not a rule on one chart. It is paper only and not
investment advice.

## What it answers
How close is the symbol to its highest price of the past year? The line is today's close over the highest close (or
high) of the last $n$ bars, today included.

## Formula

$$
\textcolor{#00897B}{R_t} = \frac{C_t}{\max_{0 \le k < n} X_{t-k}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the close | price |
| $X$ | the closes (default, as in the paper) or the bars' highs | price |
| $n$ | the window | bars (default 252, a year of daily bars) |
| $k$ | bars back from today, $0 \ldots n-1$ | bars |
| $R$ | the nearness | fraction, shown in % (at most 100 % with closes) |

A value is missing where the high is not positive.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Window, bars | 252 | the indicator's settings |
| High of | Closes (or Highs) | the indicator's settings |
| Level | 1 (100 %) | the pane's dashed line |
| Warm-up | $n - 1$ bars | |
| The ranking's nearness | the defaults: closes, 252 trading days | Agents › Ranking (QB8) |

## Worked example
Daily bars. The highest close of the last 252 bars was 120, and today's close is 102:

$$
R = \frac{102}{120} = 0.85
$$

The line reads 85 %: the symbol is 15 % below its yearly high.

With **High of** = Highs: suppose today's close is 121, a new closing high, but an intraday high in the window was
122.40. Then $R = 121 / 122.40$: the line reads 98.86 %, not 100 %.

## How to read it
- **Near 100 %:** the symbol trades at or near its yearly high: in the paper, the stronger group.
- **Highs instead of closes** (the `High of` setting) matches the "52-week high" quotes show; with it, the value can
  sit a little under 100 % even on a new closing high.
- **The lengths are in bars of the chart**; the evidence is on daily closes.
- **In the paper agent's ranking** (Agents › Ranking, QB8) the feature "52-week high nearness (QB6)" is this line on
  daily closes. Its direction was set before the data: "higher ranks higher (set in advance)", then its own test at
  the board's horizon (10 days by default): "alone: passes at 10 days", "alone: q … at 10 days", or "alone: its IC at
  10 days runs against the direction set". Many stocks sit at exactly 100 % on the same day; the ranking gives them
  the mean of their ranks. The Odds tab's sources do not read it.

## Evidence
George and Hwang (2004), on US stocks from 1963 to 2001, found that stocks near their 52-week high outperformed
those far from it over the following months, and that this nearness explains a large part of the momentum profit of
Jegadeesh and Titman (1993). Unlike plain momentum, its gains did not reverse in the long run. Their reading:
investors anchor on the high and are slow to push a stock through it.

This is a long-short ranking across many stocks. ChartLab's sources hold no checked figure for its size per month,
so none is given here.

## Decay
There is no study of this signal's decay after 2004 in ChartLab's sources. In general, across 97 published
predictors, returns were on average 26 % lower out of sample and 58 % lower after publication (McLean and Pontiff
2016), and the average anomaly nets about 4 bp a month after costs and decay (Chen and Velikov 2023). It is close
kin to momentum, so momentum's crashes in panic states (Daniel and Moskowitz 2016) are a fair warning too.

## Limits
- **Survivorship.** Stocks that collapsed and were delisted are missing from today's universe
  ([survivorship bias](glossary:survivorship-bias)).
- **Not a timing signal.** A stock can sit near its high for months, or fall from it the next day.
- **Long-short vs long-only.** The paper compares the stocks nearest their high with those farthest from it; a
  long-only list of the nearest keeps the market's risk.
- **Costs.** A ranking is rebalanced, and costs take much of an anomaly's return (the average nets about 4 bp a
  month, Chen and Velikov 2023).

## Where it comes from
- T. George and C.-Y. Hwang, *The 52-week high and momentum investing*, Journal of Finance 59(5), 2004.
- N. Jegadeesh and S. Titman, *Returns to buying winners and selling losers*, Journal of Finance 48(1), 1993.
- K. Daniel and T. Moskowitz, *Momentum crashes*, Journal of Financial Economics 122(2), 2016.
- R. D. McLean and J. Pontiff, *Does academic research destroy stock return predictability?*, Journal of Finance
  71(1), 2016.
- A. Y. Chen and M. Velikov, *Zeroing in on the expected returns of anomalies*, Journal of Financial and Quantitative
  Analysis 58(3), 2023.
- ChartLab: `app/indicators/high_52w.py`, ADR 0152; the ranking: ADR 0155.
