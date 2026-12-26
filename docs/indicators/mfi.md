# Money Flow Index (`mfi`)

Gene Quong and Avrum Soudack's MFI is an [RSI](learn:rsi) of the typical price weighted by volume: rises on heavy
volume count more than rises on thin volume. It goes from 0 to 100. It describes where the money flowed; it is not
evidence of an edge. Paper only; not investment advice.

## What it answers
Over the last bars, did more money trade on the bars that rose or on the bars that fell? A value near 100 says almost
all of it traded on rises; near 0, on falls.

## Formula
With the typical price $p_t = (H_t + L_t + C_t)/3$ and the bar's money flow $p_t V_t$, over the last $n$ bars:

$$
P_t = \sum_{k<n} [p_{t-k} > p_{t-k-1}]\,p_{t-k} V_{t-k}, \qquad
N_t = \sum_{k<n} [p_{t-k} < p_{t-k-1}]\,p_{t-k} V_{t-k}, \qquad
\mathrm{MFI}_t = 100 - \frac{100}{1 + P_t / N_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p_t$ | the typical price | price |
| $V_t$ | the bar's volume | shares |
| $P_t$, $N_t$ | the money flow on the rising and on the falling bars of the window | money |
| $[\cdot]$ | 1 when the condition holds, else 0 | — |
| $n$ | the length | bars (default 14) |
| $\mathrm{MFI}_t$ | the index | 0–100 |

A bar whose typical price did not change counts on neither side. With no falling flow and some rising flow the MFI is
100. **With no flow at all** (a symbol without volume, or no change in the window) there is no MFI: the chart leaves it
empty and the legend says why, never 0 or 50.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 14 | the indicator's settings (`app/indicators/mfi.py`) |
| Source | hlc3 (fixed, as TradingView) | |
| Levels | 80, 50, 20, the band between 20 and 80 shaded | drawn in the pane |
| Warm-up | from bar $n$ | bar 0 has no change |

## Worked example
Typical prices 10, 11, 10, 10, 12 and volumes 1, 1, 2, 3, 1, with $n = 2$.

| Bar | $p$ | $V$ | Side | Flow | $P$ | $N$ | MFI |
|---|---|---|---|---|---|---|---|
| 0 | 10 | 1 | | | | | |
| 1 | 11 | 1 | up | 11 | | | |
| 2 | 10 | 2 | down | 20 | 11 | 20 | $100 - 100/(1 + 11/20) = 35.48$ |
| 3 | 10 | 3 | none | | 0 | 20 | 0 |
| 4 | 12 | 1 | up | 12 | 12 | 0 | 100 |

## How to read it
In its own pane: the **MFI** (purple), with the levels 80, 50 and 20.

- **Over 80:** most of the recent money traded on rises; **under 20**, on falls.
- **A divergence**, the price making a new high while the MFI does not, is read as buying that is drying up.
- **On an index or a currency pair without volume** the pane stays empty with the note "No volume on …".

## Limits
- **Volume quality.** One venue's volume, or a day with a block trade, moves it; it is only as good as the volume.
- **Rounding.** Two typical prices equal in cents can differ in the last bit of a float; such a bar counts as a tiny
  rise, as in TradingView.
- **A price below zero.** The flow is the price times the volume, so a negative typical price makes a negative flow,
  which can take the MFI of the windows that hold it out of 0 to 100, as TradingView's. ChartLab drops a bar with a
  price at or below zero: crude oil's front future has no bar here on 2020-04-20 and 2020-04-21, so its MFI of the
  14 bars after them is not TradingView's.
- **Conventions.** 14 bars and 80/20 come from practice, not from a test; tuning them on a backtest is in-sample.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- G. Quong and A. Soudack, "Volume-Weighted RSI: Money Flow", *Technical Analysis of Stocks & Commodities*, 1989.
- TradingView's `ta.mfi` and built-in "Money Flow Index" script; TA-Lib's `MFI`.
- ChartLab: `app/indicators/mfi.py`, ADR 0177, `docs/XY_PLAN.md` (XY6).
