# Volatility of Volatility (`vol_of_vol`)

The [volatility](learn:historical-volatility) of a stock is not constant, and this line says how unsteady it was. It
is a share of the volatility's own level, so a calm utility and a wild small company are read on one scale. It
describes the window that passed. It is not evidence of an edge. Paper only; not investment advice.

## What it answers
Can I trust the recent volatility as a guide to size and stops, or was it jumping about?

## Formula
$$
\sigma_t = \mathrm{stdev}_v(r)_t, \qquad
\mathrm{VoV}_t = 100\,\frac{\mathrm{stdev}_n(\sigma)_t}{\mathrm{SMA}_n(\sigma)_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r_t$ | the log return $\ln(C_t / C_{t-1})$ | about ±0.02 a day |
| $v$ | the volatility's window | bars (default 21) |
| $\sigma_t$ | the volatility of the last $v$ bars, a bar's | about 0.01 to 0.03 a day |
| $n$ | the window of volatilities | bars (default 63) |
| $\mathrm{VoV}_t$ | the line | %, mostly 10 to 60 |

Both deviations are Pine's `ta.stdev` (population).

## Defaults

| Setting | Default | Where |
|---|---|---|
| Volatility window ($v$) | 21 (at least 2) | the indicator's settings (`app/indicators/vol_of_vol.py`) |
| Window ($n$) | 63 (at least 2) | |
| Warm-up | from bar $v + n - 1$ (83) | |

## Worked example
With $v = n = 2$ and returns of 2, 2 and 6 %: the two volatilities are 0 % and 2 %, their mean 1 % and their deviation
1 %, so the VoV is 100 %.

## How to read it
In its own pane: the **VoV %** line (orange).

- **Low:** the volatility stayed near one level, high or low. Its recent value is a fair guide.
- **High or rising:** the regime is changing. A size or a stop set by last month's volatility is likely off.

## Limits
- **Slow.** Neighbouring volatilities share all but one of their bars, and one large day stays in the line for about
  $v + n$ bars.
- **No side:** the volatility falling back to calm raises it just as a storm does.
- **Compare it with its own past** rather than with a fixed level: it depends on both windows.
- **No value** where the price did not move at all, and while a price that is not positive is in the windows.

## Where it comes from
- A coefficient of variation of the rolling volatility. It is not the Cboe's VVIX, which is read off option prices.
- In Pine: `v = ta.stdev(math.log(close / close[1]), 21)`, then `100 * ta.stdev(v, 63) / ta.sma(v, 63)`.
- ChartLab: `app/indicators/vol_of_vol.py`, ADR 0213.
