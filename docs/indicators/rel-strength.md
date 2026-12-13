# Relative strength against a benchmark (`rel_strength`)

The symbol's price over the benchmark's. A rising line: the symbol is beating the benchmark; a falling one: it is
lagging, even if both rise. The Sectors view's [relative strength](learn:relative-strength) shows the same ratio from
a start date; on the chart it is the plain ratio, so its values do not depend on where the loaded history starts.

It describes relative performance; it is not a rule and not investment advice. Relative strength over the past year
is a form of [momentum](learn:momentum-12-1), which has published evidence across stocks; the line on one chart has
none of its own.

## What it answers
Is this symbol doing better or worse than its benchmark, and by how much lately?
- **The ratio** (default): $P/B$ on the same bars.
- **Its slope** (`Show` = Its slope): the change of the least-squares line through the ratio's logarithm over the last
  $w$ bars, in %: how much the symbol gained on the benchmark over the window, by the fitted line.

The benchmark works as in [rolling beta](learn:beta-vs): **Auto** is a US stock's sector ETF, SPY for any other
symbol in dollars, and nothing for a symbol in shekels, a crypto or SPY itself until you choose one.

## Formula

$$
\textcolor{#F57C00}{RS_t} = \frac{P_t}{B_t}, \qquad
T_t = e^{\,b_t (w-1)} - 1, \qquad
b_t = \frac{\sum_k (k - \bar k)\,\ln RS_{t-w+1+k}}{\sum_k (k - \bar k)^2}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$, $B$ | the symbol's and the benchmark's close on the same bar | price |
| $w$ | the slope's window | bars (default 63) |
| $k$ | the bar's place in the window, $0 \ldots w-1$ | bars |
| $b$ | the slope of $\ln RS$ a bar | per bar |
| $T$ | the slope over the window | fraction, shown in % |

A value is missing where either close is not positive or the benchmark has no bar. The slope spans $w - 1$ steps,
from the window's first bar to its last.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Benchmark | Auto (sector ETF, else SPY) | the indicator's settings; any trading-universe symbol |
| Show | The ratio (or Its slope) | the indicator's settings |
| Slope window, bars | 63 (at least 2), about a quarter of daily bars | the indicator's settings |
| Warm-up | none for the ratio; $w - 1$ bars for the slope | |

## Worked example
The symbol closes at 150 and the benchmark at 500: $RS = 150 / 500 = 0.3$.

For the slope, take a window of $w = 3$ bars in which the ratio starts at 0.3 and rises 1 % a bar. Its logarithm
rises by $\ln 1.01$ each bar, a straight line, so

$$
b = \ln 1.01, \qquad T = e^{2 \ln 1.01} - 1 = 1.01^2 - 1 = 2.01\%
$$

The slope reads 2.01 %: two steps of 1 %, compounded. It is not 3 %, because three bars hold two steps.

## How to read it
- **The ratio's level means little** (it depends on the two prices); its direction is what counts.
- **The slope above 0:** the symbol is gaining on the benchmark over the window. **Below 0:** it is losing ground.
- **A small ratio** (a cheap stock against a dear benchmark) shows with the pane's two decimals; read the slope then.
- **A gap** means the benchmark has no bar there, or its bars are not loaded. Nothing is filled. On daily and
  longer bars both symbols are read on the periods both have, by date (weekly: the ISO week; monthly: the month):
  a crypto against SPY has values on SPY's trading days only, its return running from one to the next (Friday to
  Monday), and TA35 on the days both trade, each at its own close (QB-D11). The window counts those common bars.
- **Where ChartLab uses it:** on the chart and in strategies, as any indicator. The paper agent's ranking (QB8) and
  the Odds tab's sources do not read it; the ranking reads the [12-1 momentum](learn:momentum-12-1) instead.

## Evidence
There is no direct study of a single stock's relative-strength line as a trading rule in ChartLab's sources.

What is studied is relative strength across stocks. The ratio's change over a window splits into the symbol's own
return and the benchmark's:

$$
\ln \frac{RS_t}{RS_{t-n}} = \ln \frac{P_t}{P_{t-n}} - \ln \frac{B_t}{B_{t-n}}
$$

The benchmark's part ($n$ bars back) is the same for every stock measured against it, so ranking such stocks by
their relative strength is ranking them by their own past return. That is the momentum of Jegadeesh and Titman
(1993): past winners over 3 to 12 months kept beating past losers over the next 3 to 12 months in US stocks
(1965–1989), about 1 % a month for the 6-month formation and 6-month holding strategy (that size is from a
secondary summary of the paper). George and Hwang (2004)
found that nearness to the [52-week high](learn:high-52w) explains a large part of that momentum (US, 1963–2001).
Both are long-short results across many stocks, not a timing rule on one chart.

## Decay
There is no study of the decay of a relative-strength line. For momentum, Jegadeesh and Titman (2001) found that it
continued in the 1990s, after their paper, and reversed 4 to 5 years out. Across 97 published predictors, returns
were on average 26 % lower out of sample and 58 % lower after publication (McLean and Pontiff 2016). Momentum also
crashes: Daniel and Moskowitz (2016) found that it crashes in panic states, after market falls and in high
volatility (1932, and March to May 2009).

## Limits
- **Dividends.** Unadjusted prices leave out dividends: a high-yield stock looks weaker than it is.
- **Survivorship** when comparing many stocks: today's winners are the ones still listed
  ([survivorship bias](glossary:survivorship-bias)).
- **Not a long-short portfolio.** The published evidence ranks hundreds of stocks and holds winners against losers; one
  symbol's rising line is one draw from that.
- **Costs.** Momentum turns over its holdings often, and costs take much of an anomaly's return: the average
  published anomaly nets about 4 bp a month after costs and decay (Chen and Velikov 2023).

## Where it comes from
- N. Jegadeesh and S. Titman, *Returns to buying winners and selling losers*, Journal of Finance 48(1), 1993.
- N. Jegadeesh and S. Titman, *Profitability of momentum strategies: an evaluation of alternative explanations*,
  Journal of Finance 56(2), 2001.
- T. George and C.-Y. Hwang, *The 52-week high and momentum investing*, Journal of Finance 59(5), 2004.
- K. Daniel and T. Moskowitz, *Momentum crashes*, Journal of Financial Economics 122(2), 2016.
- R. D. McLean and J. Pontiff, *Does academic research destroy stock return predictability?*, Journal of Finance
  71(1), 2016.
- A. Y. Chen and M. Velikov, *Zeroing in on the expected returns of anomalies*, Journal of Financial and Quantitative
  Analysis 58(3), 2023.
- ChartLab: `app/indicators/rel_strength.py`, `app/indicators/benchmark.py`, `app/analysis/sectors.py`, ADR 0152.
