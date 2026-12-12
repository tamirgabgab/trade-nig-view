# Relative strength against a benchmark (`rel_strength`)

The symbol's price over the benchmark's. A rising line: the symbol is beating the benchmark; a falling one: it is
lagging, even if both rise. The Sectors view's [relative strength](learn:relative-strength) shows the same ratio from
a start date; on the chart it is the plain ratio, so its values do not depend on where the loaded history starts.

It describes relative performance. Relative strength over the past year is a form of [momentum](learn:momentum-12-1),
which has published evidence; the line itself is not a rule.

## What it measures
- **The ratio** (default): $P/B$ on the same bars.
- **Its slope** (`Show` = Its slope): the change of the least-squares line through the ratio's logarithm over the last
  $w$ bars, in %: how much the symbol gained on the benchmark over the window, by the fitted line.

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
| $b$ | the slope of $\ln RS$ a bar | per bar |
| $T$ | the slope over the window | fraction, shown in % |

## How to read it
- **The ratio's level means little** (it depends on the two prices); its direction is what counts.
- **The slope above 0:** the symbol is gaining on the benchmark over the window.
- **A small ratio** (a cheap stock against a dear benchmark) shows with the chart's two decimals; read the slope then.

## Pitfalls
- **Dividends.** Unadjusted prices leave out dividends: a high-yield stock looks weaker than it is.
- **Survivorship** when comparing many stocks: today's winners are the ones still listed.

## Sources
- ChartLab: `app/indicators/rel_strength.py`, `app/analysis/sectors.py`, ADR 0152.
