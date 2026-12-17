# Commodity Channel Index (`cci`)

Donald Lambert's CCI says how far the price is from its recent average, in units of its typical distance from that
average. Lambert scaled it so that most values fall between −100 and +100. It describes a stretch; it is not evidence
of an edge. Paper only; not investment advice.

## What it answers
Is the price unusually far above or below its average of the last bars, given how far it usually strays? A value
beyond ±100 says the move is wide for this market's recent behaviour.

## Formula
With the source $x$ (hlc3 by default) over the last $n$ bars:

$$
\mu_t = \frac{1}{n} \sum_{k<n} x_{t-k}, \qquad
\mathrm{MD}_t = \frac{1}{n} \sum_{k<n} \lvert x_{t-k} - \mu_t \rvert, \qquad
\mathrm{CCI}_t = \frac{x_t - \mu_t}{0.015\,\mathrm{MD}_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source: $(H + L + C)/3$ by default | price |
| $n$ | the length | bars (default 20) |
| $\mu_t$ | the average of the window | price |
| $\mathrm{MD}_t$ | the mean absolute deviation from it (not the standard deviation) | price |
| $0.015$ | Lambert's constant | — |
| $\mathrm{CCI}_t$ | the index | usually −200 to +200 |

A window where every value is the same has no deviation, and no CCI. The **CCI-based MA** is an average of the CCI
(SMA 5 by default, as TradingView), its type and length in the settings, or **None**.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 20 | the indicator's settings (`app/indicators/cci.py`) |
| Source | hlc3 | the indicator's settings |
| Smoothing | SMA, length 5 | the indicator's settings |
| Levels | +100, 0, −100, the band between ±100 shaded | drawn in the pane |
| Warm-up | the CCI from bar $n - 1$, its average after its own length | |

## Worked example
Closes 1, 2, 3, 4, 8 and 8 as the source, with $n = 3$.

| Bar | Window | $\mu$ | $\mathrm{MD}$ | CCI |
|---|---|---|---|---|
| 2 | 1, 2, 3 | 2 | 2/3 | $(3 - 2)/(0.015 \times 2/3) = 100$ |
| 3 | 2, 3, 4 | 3 | 2/3 | 100 |
| 4 | 3, 4, 8 | 5 | 2 | $(8 - 5)/(0.015 \times 2) = 100$ |
| 5 | 4, 8, 8 | 20/3 | 16/9 | $(4/3)/(0.015 \times 16/9) = 50$ |

The mean deviation is not the standard deviation: on the window 0, 0, 3 the CCI is 100, where the standard
deviation ($\sqrt{2}$) would give 94.28.

## How to read it
In its own pane: the **CCI** (blue) and its **CCI-based MA** (yellow), with the levels +100, 0 and −100.

- **Over +100:** the price is far above its average for this market; **under −100**, far below.
- **Back inside the band** after a stretch is read as the move fading.
- **Crossing 0** says the price crossed its average of the window.

## Limits
- **Unbounded.** Values of ±300 happen; ±100 is a scale, not a wall.
- **Not a reversal signal by itself.** A strong trend can stay over +100 for weeks.
- **Conventions.** 20 bars and ±100 come from Lambert's practice, not from a test; tuning them on a backtest is
  in-sample.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- D. R. Lambert, "Commodity Channel Index: Tool for Trading Cyclic Trends", *Commodities*, 1980.
- TradingView's `ta.cci` (the mean deviation `ta.dev`) and built-in "Commodity Channel Index" script; TA-Lib's `CCI`.
- ChartLab: `app/indicators/cci.py`, ADR 0176, `docs/XY_PLAN.md` (XY6).
