# Chaikin Money Flow (`cmf`)

Marc Chaikin's CMF is the money flow volume of the last $n$ bars (see
[Accumulation/Distribution](learn:accdist)) over their volume: the share of that volume that closed near the highs,
from −1 to +1. It describes where the volume traded within the bars; it is not evidence of an edge. Paper only; not
investment advice.

## What it answers
Over the last $n$ bars, on balance, did the volume trade on closes near the highs (CMF above 0) or near the lows
(below 0), and how one-sided was it?

## Formula
$$
\mathrm{CMF}_t = \frac{\sum_{k<n} \mathrm{CLV}_{t-k}\, V_{t-k}}{\sum_{k<n} V_{t-k}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\mathrm{CLV}_t$ | where the close sits in the bar's range (A/D's page), 0 for a bar with no range | −1 to +1 |
| $V_t$ | the bar's volume | shares |
| $n$ | the length | bars (default 20) |
| $\mathrm{CMF}_t$ | Chaikin Money Flow | −1 to +1 |

+1 means every close of the window was on its high. **With no volume in the window** there is no CMF: 0/0 is empty
on the chart, never a made-up 0, and the legend says why.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 20 | the indicator's settings (`app/indicators/cmf.py`) |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $n - 1$ | |

## Worked example
The bars of the A/D page (flows +100, −200, 0, 0, +50; volumes 100, 200, 300, 400, 100), with $n = 2$:

| Bar | Flows of the window | Volume of the window | CMF |
|---|---|---|---|
| 1 | +100 − 200 = −100 | 300 | −0.33 |
| 2 | −200 + 0 = −200 | 500 | −0.40 |
| 3 | 0 + 0 = 0 | 700 | 0.00 |
| 4 | 0 + 50 = 50 | 500 | 0.10 |

## How to read it
In its own pane: the **CMF** (green), with a zero line.

- **Above 0:** the window's volume closed mostly near the highs; **below 0**, near the lows.
- **Far from 0** (beyond about ±0.25 on a daily chart) is one-sided trading; values near ±1 are rare.
- **Unlike A/D** it forgets: only the last $n$ bars count, so its level means something and can be compared with a
  number.

## Limits
- **Gaps are invisible**, as in A/D: only the close within the bar counts.
- **The length.** 20 bars comes from practice, not from a test; tuning it on a backtest is in-sample.
- **Volume quality** and **costs**: as for any volume indicator.

## Where it comes from
- M. Chaikin's Chaikin Money Flow.
- TradingView's built-in "Chaikin Money Flow" (`math.sum(ad, length) / math.sum(volume, length)`). TA-Lib has none.
- ChartLab: `app/indicators/cmf.py`, `docs/LK_PLAN.md` (LK1).
