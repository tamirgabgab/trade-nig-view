# Rolling Skewness (`skew`)

Skewness says which side of the recent moves has the longer tail. Two stocks can have the same average return and the
same [volatility](learn:historical-volatility) while one climbs slowly and falls in jumps, and the other does the
opposite; the skewness tells them apart. It describes the window that passed. It is not evidence of an edge. Paper
only; not investment advice.

## What it answers
Over the last quarter, were the surprises falls or rises?

## Formula
With the log returns $r_t = \ln(C_t / C_{t-1})$ of the last $n$ bars and their central moments
$m_p = \frac{1}{n}\sum (r - \bar r)^p$:

$$
g_1 = \frac{m_3}{m_2^{3/2}}, \qquad G_1 = \frac{\sqrt{n(n-1)}}{n-2}\,g_1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_t$ | the log return of bar $t$ | about ±0.02 a day |
| $n$ | the window | bars (default 63) |
| $g_1$ | the window's own skewness | no unit |
| $G_1$ | the line: $g_1$ corrected for the bias of a sample | no unit, mostly −2 to 2 |

$G_1$ is what Excel's `SKEW` and pandas' `skew` give.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Window | 63 (at least 3) | the indicator's settings (`app/indicators/skew.py`) |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $n$ (63) | the first return needs a previous close |

## Worked example
With $n = 3$ and returns of 1 %, 1 % and 4 %: the mean is 2 %, the deviations −1, −1 and 2, so $m_2 = 2$, $m_3 = 2$
and $g_1 = 2 / 2^{1.5} = 0.707$. The correction is $\sqrt{6} / 1 = 2.449$, and $G_1 = 1.73$.

## How to read it
In its own pane: the **Skew** line (purple), with a zero line.

- **Below 0:** the falls were sharper than the rises. Many calm days up and a few hard ones down.
- **Above 0:** the rises were sharper: a jump on earnings, a takeover.
- **Around 0:** the two sides look alike.

## Limits
- **One bar can decide it.** A single large move in a window of $n$ takes the line up to $\pm\sqrt n$ (7.9 for 63),
  and the line drops back on the day that bar leaves the window, with nothing new in the market.
- **Noisy.** For normal returns its standard error is about $\sqrt{6/n}$, 0.31 for 63 bars: a value within ±0.6 says
  little.
- **No value** where the returns did not vary, and while a price that is not positive is in the window.

## Where it comes from
- The adjusted Fisher–Pearson coefficient: D. N. Joanes and C. A. Gill, *Comparing measures of sample skewness and
  kurtosis*, The Statistician, 1998.
- TradingView has no built-in for it and TA-Lib has none; ChartLab checks it against pandas.
- ChartLab: `app/indicators/skew.py`, ADR 0213.
