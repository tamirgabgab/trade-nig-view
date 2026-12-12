# Relative volume by time of day (`rvol`)

Is this bar busy for this time of day? Volume follows a U shape through the session: heavy at the open and the close,
light at midday. A raw volume of 100,000 can be quiet at 09:30 and loud at 12:30. RVOL compares each bar with the
same time of day in the previous sessions, so 2 means twice the usual for that minute.

It describes volume; it is not evidence of an edge. Day traders read a high RVOL as interest (news, a breakout) and
a low one as a move nobody joins.

## What it measures
The bar's volume over the mean volume of the last $N$ bars that opened at the same wall-clock time, in the exchange's
time zone, before this one: the same minute of the previous $N$ sessions. Today's own bars are not in the baseline.

## Formula

$$
\textcolor{#26A69A}{\mathrm{RVOL}_t} = \frac{V_t}{\frac1N \sum_{j=1}^{N} V_{t_j}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the bar's volume | shares |
| $t_1, \ldots, t_N$ | the last $N$ earlier bars at the same time of day | bars |
| $N$ | the sessions | default 20 |
| $\mathrm{RVOL}$ | relative volume | 1 = usual; often 0.3–5 |

## How to read it
- **Over 1** (the level): busier than usual for this time. Over 2 to 3 is unusual.
- **Daylight saving time** does not shift the baseline: the time of day is the exchange's wall clock.
- **Half-days and empty minutes** have no bar: the baseline then reaches back to earlier sessions until it has $N$
  bars.
- **On daily bars** every bar is its own slot: RVOL is the day's volume over the mean of the previous $N$ days.
- **Warm-up:** $N$ sessions (on intraday bars, each time of day needs its own $N$ earlier bars).

## Differences vs TradingView
TradingView's "Relative Volume at Time" compares the volume accumulated since the open; ChartLab's compares each bar
on its own (the user's choice, ADR 0150).

## Pitfalls
- **Thin history.** Minute bars reach back only as far as the data source keeps them; with fewer than $N$ sessions
  loaded the line is empty.
- **Events.** An index rebalance or an expiry day lifts every symbol's RVOL at once.

## Sources
- ChartLab: `app/indicators/rvol.py`, ADR 0150, `docs/QB_PLAN.md` (QB6).
