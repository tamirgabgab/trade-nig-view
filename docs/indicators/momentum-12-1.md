# 12-1 momentum (`momentum_12_1`)

The return from a year ago to a month ago, leaving out the last month. Stocks that rose most over that span have,
on average, kept rising over the next months, and those that fell most kept falling. This is the momentum anomaly,
one of the best documented in finance.

**The evidence.** Jegadeesh and Titman (1993) found that buying the past 3–12 months' winners and selling the losers
earned about 1 % a month in US stocks from 1965 to 1989; Carhart (1997) made the 12-1 return a standard factor. It
has held in many markets and decades, but it is far weaker after costs for a retail trader, and it suffers rare deep
crashes (2009: the losers rebounded). On one symbol the line is a feature, not a strategy: the anomaly is a
cross-section, winners against losers.

## What it measures
The price a month ago over the price a year ago, minus 1. The last month is skipped because a stock's last-month
return tends to reverse (Jegadeesh 1990), which would blur the signal.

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

## How to read it
- **Above 0:** the symbol rose from a year ago to a month ago. Rank it against other symbols: momentum is relative.
- **The lengths are in bars of the chart.** The evidence is on daily (or monthly) closes. On weekly bars set 52 and 4.
- **Warm-up:** $n$ bars.

## Where ChartLab uses it
A feature for DT11's odds stack and for QB8's ranking across symbols (ADR 0150). QB8 tests it first, net of costs and
under the false discovery rate, before using it.

## Pitfalls
- **Momentum crashes.** After a deep fall the losers can rebound sharply, and the strategy loses months of gains in
  weeks.
- **Survivorship.** A universe of today's stocks leaves out the losers that disappeared.

## Sources
- N. Jegadeesh and S. Titman, *Returns to buying winners and selling losers*, Journal of Finance 48(1), 1993.
- M. Carhart, *On persistence in mutual fund performance*, Journal of Finance 52(1), 1997.
- K. Daniel and T. Moskowitz, *Momentum crashes*, Journal of Financial Economics 122(2), 2016.
- ChartLab: `app/indicators/momentum.py`, ADR 0150.
