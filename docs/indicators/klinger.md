# Klinger Oscillator (`klinger`)

Stephen Klinger's oscillator compares a fast and a slow average of volume signed by the direction of the typical
price. ChartLab computes TradingView's version, a simplification of Klinger's own "volume force". It describes on
which side the volume has traded lately; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Has the volume lately leaned more to rising bars (above 0) or to falling bars (below 0) than over the longer past,
and did that lean just turn (the line crossing its signal)?

## Formula
$$
s_t = \begin{cases} +V_t & p_t \ge p_{t-1} \\ -V_t & p_t < p_{t-1} \end{cases}, \qquad
\mathrm{KVO}_t = \mathrm{EMA}_f(s)_t - \mathrm{EMA}_s(s)_t, \qquad
\mathrm{Signal}_t = \mathrm{EMA}_g(\mathrm{KVO})_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p_t$ | the typical price $(H_t + L_t + C_t)/3$ | price |
| $V_t$ | the bar's volume | shares |
| $s_t$ | the signed volume; an unchanged typical price counts as a rise | shares |
| $\mathrm{EMA}_n$ | the exponential average, $\alpha = 2/(n+1)$, seeded by the SMA of its first $n$ values | shares |
| $f$, $s$, $g$ | the fast, slow and signal lengths | bars (defaults 34, 55, 13) |
| $\mathrm{KVO}_t$, $\mathrm{Signal}_t$ | the oscillator and its signal line | shares, around 0 |

## Defaults

| Setting | Default | Where |
|---|---|---|
| Fast length ($f$) | 34 | the indicator's settings (`app/indicators/klinger.py`) |
| Slow length ($s$) | 55 | |
| Signal length ($g$) | 13 | |
| Level | 0 | drawn in the pane |
| Warm-up | KVO from bar $\max(f, s)$, the signal from bar $\max(f, s) + g - 1$ | bar 0 has no change |

## Worked example
Typical prices rising over bars 1 to 3 and falling on bar 4, volumes 200, 300, 400, 100 there, with $f = 1$,
$s = 2$ and $g = 1$:

| Bar | $s_t$ | EMA 2 | KVO |
|---|---|---|---|
| 1 | +200 | | |
| 2 | +300 | (200 + 300)/2 = 250 | 50 |
| 3 | +400 | 250 + ⅔ (400 − 250) = 350 | 50 |
| 4 | −100 | 350 + ⅔ (−100 − 350) = 50 | −150 |

## How to read it
In its own pane: the **KVO** (blue) and its **Signal** (green), with a zero line.

- **KVO above 0:** recent volume leaned to rising bars more than the longer average did; **below 0**, to falling.
- **KVO crossing its signal** is the usual trigger; as an expression it is
  `cross_above(klinger(34, 55, 13).kvo, klinger(34, 55, 13).signal)`.
- Its scale is shares, so compare a symbol's KVO only with its own past.

## Limits
- **TradingView's version, not Klinger's.** Klinger's 1997 volume force also weighs each bar by its range and a
  cumulative measurement of the trend; TradingView's built-in, and ChartLab, sign the plain volume.
- **The first bar.** Bar 0 has no change, so ChartLab leaves it out; TradingView counts it as −V. The difference fades
  within a few dozen bars.
- **Every bar's whole volume** counts with the sign of a tiny change, as in [OBV](learn:obv).
- **Costs.** Judge any rule built on it after costs and slippage.

## Where it comes from
- S. Klinger, "Identifying Trends with Volume Analysis", *Technical Analysis of Stocks & Commodities*, 1997.
- TradingView's built-in "Klinger Oscillator" (`sv = ta.change(hlc3) >= 0 ? volume : -volume`, EMAs 34 and 55, signal
  13). TA-Lib has none.
- ChartLab: `app/indicators/klinger.py`, `docs/LK_PLAN.md` (LK1).
