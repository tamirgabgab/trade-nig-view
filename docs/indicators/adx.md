# ADX and DMI (`adx`)

Welles Wilder's Directional Movement Index says how strong the trend is (the **ADX**) and which side leads (**+DI**
for the up moves, **−DI** for the down moves). It describes the trend; it is not evidence of an edge. Paper only; not
investment advice.

## What it answers
Two questions about the recent bars. Is there a trend worth following, or a range? And if there is a trend, is it the
up moves or the down moves that dominate? The ADX answers the first: it rises in a strong trend, up or down, and falls
in a range, and says nothing about direction on its own. The two DIs answer the second, each as a share of the
average bar size. Wilder (1978) gave it as a filter for trend-following rules, not as a signal with a published
record of its own.

- **Directional movement.** From one bar to the next, the larger of the high's rise $u$ and the low's fall $d$
  counts, if it is positive. The other side counts 0, so each bar adds to one side at most.
- **+DI and −DI.** Each side's movement, smoothed by Wilder's [RMA](glossary:rma), over the smoothed
  [true range](learn:atr): the share of the typical bar that went up or down.
- **ADX.** The smoothed gap between the two, over their sum: 0 when they balance, toward 100 when one side dominates.

## Formula

$$
u_t = H_t - H_{t-1}, \qquad d_t = L_{t-1} - L_t, \qquad
DM^+_t = \begin{cases} u_t & u_t > d_t,\ u_t > 0 \\ 0 & \text{otherwise} \end{cases}, \qquad
DM^-_t = \begin{cases} d_t & d_t > u_t,\ d_t > 0 \\ 0 & \text{otherwise} \end{cases}
$$

$$
\textcolor{#089981}{DI^+_t} = 100\,\frac{\mathrm{RMA}_n(DM^+)_t}{\mathrm{RMA}_n(TR)_t}, \qquad
DX_t = \frac{\lvert DI^+_t - DI^-_t \rvert}{DI^+_t + DI^-_t}, \qquad
\textcolor{#FF6D00}{ADX_t} = 100\,\mathrm{RMA}_m(DX)_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H$, $L$ | the bar's high and low | price |
| $u$, $d$ | the high's rise and the low's fall from the previous bar | price, any sign |
| $DM^+$, $DM^-$ | the up and down movement of a bar | price, 0 or more |
| $TR$ | the true range (none on bar 0) | price |
| $n$ | the DI length | bars (default 14) |
| $m$ | the ADX smoothing | bars (default 14) |
| $DI^\pm$ | the directional indicators ($DI^-$ the same with $DM^-$) | 0–100 |
| $DX$ | the directional index, the DIs' gap over their sum (0 where both are 0) | 0–1 |
| $ADX$ | the average directional index | 0–100, usually 10–50 |

Wilder's RMA is an EMA with weight $1/n$, seeded by the simple average of its first $n$ values:

$$
\mathrm{RMA}_n(x)_t = \mathrm{RMA}_n(x)_{t-1} + \frac{x_t - \mathrm{RMA}_n(x)_{t-1}}{n}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the series smoothed ($DM^\pm$, $TR$ or $DX$) | its own units |
| $n$ | the length (for the ADX, $m$) | bars |

Where the average true range is 0 (a run of bars with no range), each DI keeps its last value.

## Defaults

| Setting | Default | Where |
|---|---|---|
| ADX smoothing ($m$) | 14 | the indicator's settings (`app/indicators/adx.py`) |
| DI length ($n$) | 14 | the indicator's settings |
| Levels | 20 and 25 | drawn in the pane |
| Warm-up | the DIs from bar $n$, the ADX from bar $n + m - 1$ | bar 0 has no move |

## Worked example
Five bars, with $n = m = 2$ so the numbers stay small.

| Bar | H | L | C | $u$ | $d$ | $DM^+$ | $DM^-$ | $TR$ |
|---|---|---|---|---|---|---|---|---|
| 0 | 10 | 9 | 9.5 | | | | | |
| 1 | 11 | 9.5 | 10.5 | 1 | −0.5 | 1 | 0 | 1.5 |
| 2 | 11.5 | 10 | 11 | 0.5 | −0.5 | 0.5 | 0 | 1.5 |
| 3 | 11.2 | 10.2 | 10.4 | −0.3 | −0.2 | 0 | 0 | 1 |
| 4 | 10.75 | 9.6 | 9.8 | −0.45 | 0.6 | 0 | 0.6 | 1.15 |

- **Bar 2** (the RMA's seed, the mean of bars 1 and 2): $DM^+$ 0.75, $DM^-$ 0, $TR$ 1.5. So
  $DI^+ = 100 \times 0.75 / 1.5 = 50$, $DI^- = 0$, $DX = 1$.
- **Bar 3:** $DM^+ = (0.75 + 0)/2 = 0.375$, $TR = (1.5 + 1)/2 = 1.25$. $DI^+ = 30$, $DI^- = 0$, $DX = 1$. The ADX
  starts here, at bar $n + m - 1 = 3$: $100 \times (1 + 1)/2 = 100$.
- **Bar 4:** $DM^+ = 0.375/2$, $DM^- = 0.6/2 = 0.3$, $TR = (1.25 + 1.15)/2 = 1.2$. $DI^+ = 15.63$, $DI^- = 25$,
  $DX = 9.375 / 40.625 = 3/13$ (0.23), and $ADX = 100 \times (1 + 3/13)/2 = 61.54$.

The down bar flipped the DIs (−DI now over +DI), but the ADX only fell from 100 to 61.54: it lags.

## How to read it
The pane shows three lines: **ADX** (orange), **+DI** (green) and **-DI** (red), with the levels 20 and 25.

- **Under 20** (the lower level): no trend to speak of; a trend rule has little to follow.
- **Over 25** (the upper level): a trend. Which one: +DI over −DI is up, −DI over +DI is down.
- **A rising ADX** says the trend is strengthening, whatever its side; a falling one that it is fading.
- **The warm-up.** The DIs start at bar $n$ (bar 0 has no move), the ADX at bar $n + m - 1$.

### Differences vs TradingView
The same as TradingView's "ADX and DI" (Pine `ta.dmi`): RMA seeded by the SMA of its first values, and a DI that keeps
its last value where the average true range is 0. TA-Lib seeds Wilder's sums differently: its values are the same once
the seeds have faded (a few hundred bars).

## Evidence
There is no published evidence that the ADX, or a rule built on it, earns a profit after costs. Wilder (1978)
proposed it from trading experience, without a statistical test.

The general evidence on technical rules is the nearest guide. Brock, Lakonishok and LeBaron (1992) found that simple
moving-average and trading-range rules beat buy-and-hold on the Dow Jones index from 1897 to 1986. Sullivan,
Timmermann and White (1999) widened those 26 rules into a much larger set, tested them on 100 years of the Dow with a
correction for data snooping, and found that the rules lost their power after the mid-1980s. Neither study tested
the ADX.

## Decay
There is no study of the ADX's decay after publication. For published predictors in general, McLean and Pontiff
(2016) found returns 26% lower out of sample and 58% lower after publication, over 97 predictors in US stocks. Chen
and Velikov (2023) found that the average anomaly nets about 4 basis points a month after costs and decay. For
technical rules, Sullivan, Timmermann and White (1999) found the loss of power after the mid-1980s. Expect a trend
filter to help less than an old backtest says.

## Limits
- **Lag.** Two RMAs in a row: the ADX peaks after the move.
- **Not a direction.** A crash lifts the ADX as much as a rally.
- **Thresholds are conventions.** 20 and 25 come from practice, not from a test; a backtest that tunes them is
  [in-sample](glossary:in-sample) until checked on later data.
- **Costs.** A filter changes how often a rule trades; judge it after costs and slippage, not on gross returns.

## Where it comes from
- J. W. Wilder, *New Concepts in Technical Trading Systems*, 1978 (the DMI, the ADX and the RMA).
- W. Brock, J. Lakonishok and B. LeBaron, "Simple technical trading rules and the stochastic properties of stock
  returns", *Journal of Finance* 47(5), 1992.
- R. Sullivan, A. Timmermann and H. White, "Data-snooping, technical trading rule performance, and the bootstrap",
  *Journal of Finance* 54(5), 1999.
- R. D. McLean and J. Pontiff, "Does academic research destroy stock return predictability?", *Journal of Finance*
  71(1), 2016.
- A. Y. Chen and M. Velikov, "Zeroing in on the expected returns of anomalies", *Journal of Financial and
  Quantitative Analysis* 58(3), 2023.
- ChartLab: `app/indicators/adx.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
