# Rolling correlation with a benchmark (`corr_vs`)

How closely do the symbol's moves follow the benchmark's? 1: always the same way; 0: unrelated; −1: opposite. The line
is the correlation of daily log returns over a rolling window. The Sectors view's [correlation](learn:correlation)
page explains the statistic; this is the same one, on the chart.

It describes the relationship; it is not evidence of an edge.

## What it measures
Pearson's correlation of the symbol's log returns and the benchmark's, on the same bars, over the last $w$ bars. The
benchmark works as in [rolling beta](learn:beta-vs): Auto is the sector ETF, SPY, or nothing.

## Formula

$$
\textcolor{#7E57C2}{\rho_t} = \frac{\sum_k \tilde y_k \tilde m_k}{\sqrt{\sum_k \tilde y_k^2 \sum_k \tilde m_k^2}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\tilde y$, $\tilde m$ | the two log returns less their window means | per bar |
| $w$ | the window | bars (default 60) |
| $\rho$ | the correlation | −1 to 1 |

## How to read it
- **High and steady:** the symbol mostly moves with the benchmark; its own story is small.
- **A sudden drop:** the relationship broke for a while (news of its own). QB5's correlation breaks alert on this.
- **Diversification:** two holdings with a correlation near 1 are one bet twice.

## Pitfalls
- **Crises.** Correlations rise together when markets fall: diversification is weakest when it is needed.
- **Short windows** swing widely by chance: with 60 bars a value of 0.3 can be noise.

## Sources
- ChartLab: `app/indicators/corr_vs.py`, `app/analysis/sectors.py`, ADR 0150.
