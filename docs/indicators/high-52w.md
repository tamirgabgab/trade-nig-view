# Nearness to the 52-week high (`high_52w`)

The price as a share of its highest close of the last year. 100 % is a new high; 80 % is 20 % below it.

**The evidence.** George and Hwang (2004) found that US stocks near their 52-week high outperformed those far from it
over the next 6–12 months (1963–2001), and that this nearness explains much of the momentum profit. Their reading:
investors anchor on the high and are slow to push a stock through it. It has held in other markets, weaker in recent
years and after costs. As with momentum, the evidence is a ranking across stocks, not a rule on one chart.

## What it measures
Today's close over the highest close (or high) of the last $n$ bars, today included.

## Formula

$$
\textcolor{#00897B}{R_t} = \frac{C_t}{\max_{0 \le k < n} X_{t-k}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the close | price |
| $X$ | the closes (default, as in the paper) or the bars' highs | price |
| $n$ | the window | bars (default 252, a year of daily bars) |
| $R$ | the nearness | fraction, shown in % (at most 100 % with closes) |

## How to read it
- **Near 100 %:** the symbol trades at or near its yearly high: in the paper, the stronger group.
- **Highs instead of closes** (the `High of` setting) matches the "52-week high" quotes show; with it, the value can
  sit a little under 100 % even on a new closing high.
- **The lengths are in bars of the chart**; the evidence is on daily closes. Warm-up: $n - 1$ bars.

## Where ChartLab uses it
A feature for DT11's odds stack and for QB8's ranking (ADR 0150), tested there before it is used.

## Pitfalls
- **Survivorship.** Stocks that collapsed and were delisted are missing from today's universe.
- **Not a timing signal.** A stock can sit near its high for months, or fall from it the next day.

## Sources
- T. George and C.-Y. Hwang, *The 52-week high and momentum investing*, Journal of Finance 59(5), 2004.
- ChartLab: `app/indicators/high_52w.py`, ADR 0150.
