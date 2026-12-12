# Rolling beta against a benchmark (`beta_vs`)

How much does the symbol move for each 1 % of the benchmark's move? A beta of 1.5 against SPY: on average 1.5 % for
each 1 %. The line is the beta over a rolling window, so you see it change.

It describes the relationship; it is not evidence of an edge. The low-beta anomaly (low-beta stocks earn more per unit
of risk than the CAPM predicts) is a cross-section result, not a rule on one chart.

## What it measures
The least-squares slope of the symbol's daily log returns on the benchmark's, over the last $w$ bars, with an
intercept. The benchmark is a setting: **Auto** takes a US stock's sector ETF (the [residual](learn:residual-mean-reversion)
s-score's), SPY for any other symbol in dollars, and nothing for a symbol in shekels, a crypto or SPY itself until you
choose one.

## Formula

$$
\textcolor{#2962FF}{\beta_t} = \frac{\sum_k \tilde y_k \tilde m_k}{\sum_k \tilde m_k^2}, \qquad
\tilde y = y - \bar y, \quad \tilde m = m - \bar m
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $y$, $m$ | the symbol's and the benchmark's log returns on the same bars | per bar |
| $w$ | the window | bars (default 60) |
| $\beta$ | the beta | about 0–2 for stocks against SPY |

## How to read it
- **1:** moves with the benchmark. **Above 1:** amplifies it. **0:** unrelated (or a hedge near 0).
- **Look at the [correlation](learn:corr-vs) too.** Beta is the correlation times the ratio of volatilities: a high beta
  with a low correlation is a volatile symbol, not one that follows the benchmark.
- **A gap** means the benchmark has no bar there, or its bars are not loaded. Nothing is filled.

## Where ChartLab uses it
A feature for DT11's odds stack and for QB8's ranking (ADR 0152).

## Pitfalls
- **The window.** 60 bars react fast but are noisy; a year (252) is steadier.
- **Different hours.** A Tel Aviv share against SPY on daily bars compares closes hours apart.

## Sources
- ChartLab: `app/indicators/beta_vs.py`, `app/indicators/benchmark.py`, ADR 0152.
