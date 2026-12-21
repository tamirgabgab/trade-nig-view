# Rolling Kurtosis (`kurtosis`)

Kurtosis says how much of the recent [volatility](learn:historical-volatility) came from a few large moves. When it is
high, most days were quiet and a few were very large, and a rule built on $\sigma$ alone expects fewer large days than
there are. It describes the window that passed. It is not evidence of an edge. Paper only; not investment advice.

## What it answers
Are this stock's moves of the last quarter spread evenly, or did a few days make most of them?

## Formula
With the log returns $r_t = \ln(C_t / C_{t-1})$ of the last $n$ bars and their central moments
$m_p = \frac{1}{n}\sum (r - \bar r)^p$:

$$
g_2 = \frac{m_4}{m_2^2} - 3, \qquad G_2 = \frac{n-1}{(n-2)(n-3)}\big[(n+1)\,g_2 + 6\big]
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_t$ | the log return of bar $t$ | about ±0.02 a day |
| $n$ | the window | bars (default 63) |
| $g_2$ | the window's own kurtosis above a normal distribution's 3 | no unit |
| $G_2$ | the line: $g_2$ corrected for the bias of a sample | no unit, mostly −1 to 10 |

$G_2$ is what Excel's `KURT` and pandas' `kurt` give.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Window | 63 (at least 4) | the indicator's settings (`app/indicators/kurtosis.py`) |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $n$ (63) | the first return needs a previous close |

## Worked example
With $n = 5$ and returns of 1, 2, 3, 4 and 5 %: the deviations are −2, −1, 0, 1 and 2, so $m_2 = 2$, $m_4 = 6.8$ and
$g_2 = 6.8/4 - 3 = -1.3$. Then $G_2 = \frac{4}{3 \cdot 2}(6 \cdot (-1.3) + 6) = -1.2$, as `=KURT(1,2,3,4,5)` in Excel.

## How to read it
In its own pane: the **Excess kurtosis** line (pink), with a zero line.

- **Around 0:** the moves are spread as a normal distribution's.
- **Well above 0 (say 3 and more):** a few days made most of the variance. A stop or a size set by $\sigma$ meets
  larger days than it expects.
- **Below 0:** the moves are of similar sizes, with no large day.

## Limits
- **One bar can decide it.** A single large move in a window of $n$ takes the line up to $n$ itself (63), and the line
  falls back on the day that bar leaves the window.
- **Very noisy.** For normal returns its standard error is about $\sqrt{24/n}$, 0.62 for 63 bars.
- **No side.** A crash and a jump up look the same; the side is in the [skewness](learn:rolling-skewness).
- **No value** where the returns did not vary, and while a price that is not positive is in the window.

## Where it comes from
- D. N. Joanes and C. A. Gill, *Comparing measures of sample skewness and kurtosis*, The Statistician, 1998.
- TradingView has no built-in for it and TA-Lib has none; ChartLab checks it against pandas.
- ChartLab: `app/indicators/kurtosis.py`, ADR 0213.
