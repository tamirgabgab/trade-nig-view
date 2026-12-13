# Rolling correlation with a benchmark (`corr_vs`)

How closely do the symbol's moves follow the benchmark's? 1: always the same way; 0: unrelated; −1: opposite. The line
is the correlation of daily log returns over a rolling window. The Sectors view's [correlation](learn:correlation)
page explains the statistic; this is the same one, on the chart.

It describes the relationship; it is not evidence of an edge, and not investment advice.

## What it answers
Does this symbol mostly move with its benchmark, or does it have a story of its own? The line is Pearson's
correlation of the symbol's [log returns](glossary:log-return) and the benchmark's, on the same bars, over the last
$w$ bars. The benchmark works as in [rolling beta](learn:beta-vs): **Auto** is a US stock's sector ETF, SPY for any
other symbol in dollars, and nothing for a symbol in shekels, a crypto or SPY itself until you choose one.

## Formula

$$
\textcolor{#7E57C2}{\rho_t} = \frac{\sum_k \tilde y_k \tilde m_k}{\sqrt{\sum_k \tilde y_k^2 \sum_k \tilde m_k^2}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\tilde y$, $\tilde m$ | the symbol's and the benchmark's log returns less their window means | per bar |
| $w$ | the window | bars (default 60) |
| $\rho$ | the correlation | −1 to 1 |

The sums run over the last $w$ returns (population sums: the $1/w$ cancels). A value is missing where a return in the
window is missing (the benchmark has no bar there) or where either series did not move.

Beta and correlation share a numerator. With $\sigma$ the standard deviation of each series in the window:

$$
\beta = \rho \, \frac{\sigma_y}{\sigma_m}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\beta$ | the [rolling beta](learn:beta-vs) over the same window | about 0–2 for stocks against SPY |
| $\sigma_y$, $\sigma_m$ | the symbol's and the benchmark's standard deviation of log returns in the window | per bar, about 0.01–0.03 for stocks |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Benchmark | Auto (sector ETF, else SPY) | the indicator's settings; any trading-universe symbol |
| Window, bars | 60 (at least 2) | the indicator's settings |
| Levels | −1, 0, 1 | the pane's dashed lines |
| Warm-up | $w$ bars (bar 0 has no return) | |

## Worked example
A window of four daily log returns, in %: the symbol $y = (2, -1, 3, 0)$, the benchmark $m = (1, -1, 2, 0)$. The
means are 1 and 0.5, so

$$
\tilde y = (1, -2, 2, -1), \qquad \tilde m = (0.5, -1.5, 1.5, -0.5)
$$

$$
\sum \tilde y \tilde m = 0.5 + 3 + 3 + 0.5 = 7, \quad \sum \tilde y^2 = 10, \quad \sum \tilde m^2 = 5, \qquad
\rho = \frac{7}{\sqrt{10 \cdot 5}} = 0.99
$$

The two moved almost in step. The beta of the same window is $7 / 5 = 1.4$, and indeed
$0.99 \cdot \sqrt{10/5} = 1.4$: the symbol swings 1.4 times as much and the same way.

## How to read it
- **High and steady:** the symbol mostly moves with the benchmark; its own story is small.
- **A sudden drop:** the relationship broke for a while (news of its own). QB5's correlation breaks alert on this
  (Sectors › Relations).
- **Diversification:** two holdings with a correlation near 1 are one bet twice.
- **Read it with the [beta](learn:beta-vs).** A high beta with a low correlation is a volatile symbol, not one that
  follows the benchmark.
- **A gap** means the benchmark has no bar there, or its bars are not loaded. Nothing is filled. On daily and
  longer bars both symbols are read on the periods both have, by date (weekly: the ISO week; monthly: the month):
  a crypto against SPY has values on SPY's trading days only, its return running from one to the next (Friday to
  Monday), and TA35 on the days both trade, each at its own close (QB-D11). The window counts those common bars.
- **Where ChartLab uses it:** on the chart and in strategies, as any indicator. The paper agent's ranking (QB8) and
  the Odds tab's sources do not read it.

## Evidence
A correlation is a statistic, not a signal: there is no published evidence that the line, on one symbol, earns
anything. The research on correlations is about how well they can be estimated. Laloux et al. (1999) found most
eigenvalues of the S&P 500's correlation matrix inside the band that pure noise would give. Plerou et al. (1999),
on the 1,000 largest US stocks in 1994–1995, found the same: only a few of the largest eigenvalues stand out. Many
correlations measured over a short window are therefore mostly noise; a single pair over 60 bars is noisy too.

## Decay
For a statistic, decay means whether the value measured today still holds next month. There is no study of that for
this line in ChartLab's sources. Two things limit it: the sampling noise above, and regimes. A correlation measured
in a calm market says little about the next market fall.

## Limits
- **Crises.** Correlations rise together when markets fall: diversification is weakest when it is needed.
- **Short windows** swing widely by chance. With 60 bars a measured 0.3 has a 95 % interval of about 0.05 to 0.51
  (Fisher's z, if the returns were independent and normal); real returns, with fat tails, are noisier still.
- **Different hours.** A Tel Aviv share against SPY on daily bars compares closes hours apart, which lowers the
  correlation.
- **Linear only.** Pearson's correlation misses a relationship that is not a straight line.

## Where it comes from
- L. Laloux, P. Cizeau, J.-P. Bouchaud and M. Potters, *Noise dressing of financial correlation matrices*, Physical
  Review Letters 83, 1999.
- V. Plerou, P. Gopikrishnan, B. Rosenow, L. A. N. Amaral and H. E. Stanley, *Universal and nonuniversal properties
  of cross correlations in financial time series*, Physical Review Letters 83, 1999.
- ChartLab: `app/indicators/corr_vs.py`, `app/indicators/benchmark.py`, `app/analysis/sectors.py`, ADR 0152.
