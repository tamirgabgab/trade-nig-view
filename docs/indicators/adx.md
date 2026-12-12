# ADX and DMI (`adx`)

Is the market trending, and which side is pushing? Welles Wilder's Directional Movement Index answers both. **+DI**
measures the up moves, **−DI** the down moves, each as a share of the average bar size. The **ADX** smooths how far
apart they are: it rises in a strong trend, up or down, and falls in a range. It says nothing about direction on its
own.

It describes the trend; it is not evidence of an edge. Wilder (1978) gave it as a filter for trend-following rules,
not as a signal with a published record of its own.

## What it measures
- **Directional movement.** From one bar to the next, the larger of the high's rise $u$ and the low's fall $d$
  counts, if it is positive. The other side counts 0, so each bar adds to one side at most.
- **+DI and −DI.** Each side's movement, smoothed by Wilder's RMA, over the smoothed [true range](learn:atr): the
  share of the typical bar that went up or down.
- **ADX.** The smoothed gap between the two, over their sum: 0 when they balance, toward 100 when one side dominates.

## Formula

$$
u_t = H_t - H_{t-1}, \qquad d_t = L_{t-1} - L_t, \qquad
DM^+_t = \begin{cases} u_t & u_t > d_t,\ u_t > 0 \\ 0 & \text{otherwise} \end{cases}
$$

$$
\textcolor{#089981}{DI^+_t} = 100\,\frac{\mathrm{RMA}_n(DM^+)_t}{\mathrm{RMA}_n(TR)_t}, \qquad
DX_t = \frac{\lvert DI^+_t - DI^-_t \rvert}{DI^+_t + DI^-_t}, \qquad
\textcolor{#FF6D00}{ADX_t} = 100\,\mathrm{RMA}_m(DX)_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H$, $L$ | the bar's high and low | price |
| $DM^+$, $DM^-$ | the up and down movement of a bar ($DM^-$ the same with $d$ and $u$ swapped) | price, 0 or more |
| $TR$ | the true range (none on bar 0) | price |
| $n$ | the DI length | bars (default 14) |
| $m$ | the ADX smoothing | bars (default 14) |
| $DI^\pm$ | the directional indicators | 0–100 |
| $ADX$ | the average directional index | 0–100, usually 10–50 |

## How to read it
- **Under 20** (the lower level): no trend to speak of; a trend rule has little to follow.
- **Over 25** (the upper level): a trend. Which one: +DI over −DI is up, −DI over +DI is down.
- **A rising ADX** says the trend is strengthening, whatever its side; a falling one that it is fading.
- **The warm-up.** The DIs start at bar $n$ (bar 0 has no move), the ADX at bar $n + m - 1$.

## Differences vs TradingView
The same as TradingView's "ADX and DI" (Pine `ta.dmi`): RMA seeded by the SMA of its first values, and a DI that keeps
its last value where the average true range is 0. TA-Lib seeds Wilder's sums differently: its values are the same once
the seeds have faded (a few hundred bars).

## Pitfalls
- **Lag.** Two RMAs in a row: the ADX peaks after the move.
- **Not a direction.** A crash lifts the ADX as much as a rally.

## Sources
- J. W. Wilder, *New Concepts in Technical Trading Systems*, 1978.
- ChartLab: `app/indicators/adx.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
