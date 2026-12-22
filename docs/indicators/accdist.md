# Accumulation/Distribution (`accdist`)

Marc Chaikin's A/D line is a running total of volume in which each bar's volume is weighted by where its close sits
in the bar's range: a close on the high adds the whole volume, a close on the low takes it all away. Like
[OBV](learn:obv), only its shape means something. It describes where the volume traded within the bars; it is not
evidence of an edge. Paper only; not investment advice.

## What it answers
Over the last weeks, did the bars tend to close near their highs or near their lows, weighted by how much traded?
A rising line says closes near the highs on heavy volume ("accumulation"); a falling one, near the lows.

## Formula
With the close location value $\mathrm{CLV}_t$:

$$
\mathrm{CLV}_t = \frac{(C_t - L_t) - (H_t - C_t)}{H_t - L_t}, \qquad
\mathrm{AD}_t = \sum_{i \le t} \mathrm{CLV}_i\, V_i
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $H_t$, $L_t$, $C_t$ | the bar's high, low and close | price |
| $V_t$ | the bar's volume | shares |
| $\mathrm{CLV}_t$ | where the close sits in the range: −1 on the low, 0 in the middle, +1 on the high | −1 to +1 |
| $\mathrm{CLV}_t V_t$ | the bar's money flow volume | shares |
| $\mathrm{AD}_t$ | the A/D line | shares, any sign |

A bar with no range ($H_t = L_t$) adds nothing. The sum starts with bar 0's own flow, as TradingView's `ta.accdist`
and TA-Lib's `AD`.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Inputs | none | `app/indicators/accdist.py` |
| History | always the whole loaded history | so the line does not move when older bars load |
| Warm-up | none (from bar 0) | |

## Worked example
Five bars, volumes 100, 200, 300, 400, 100:

| Bar | $H$ | $L$ | $C$ | $\mathrm{CLV}$ | Flow | A/D |
|---|---|---|---|---|---|---|
| 0 | 11 | 9 | 11 | +1 | +100 | 100 |
| 1 | 12 | 10 | 10 | −1 | −200 | −100 |
| 2 | 12 | 10 | 11 | 0 | 0 | −100 |
| 3 | 13 | 13 | 13 | (no range) 0 | 0 | −100 |
| 4 | 14 | 10 | 13 | +0.5 | +50 | −50 |

## How to read it
In its own pane: the **A/D** line (olive).

- **Slope, not level.** Starting the history a bar later subtracts a constant from every value, so compare the line
  with its own past ("higher than 20 bars ago"), never with a number or another symbol's A/D.
- **A divergence**, the price making a new low while A/D does not, is read as buying inside the bars.
- **Against OBV.** OBV signs the whole volume by the close-to-close change; A/D by the close within the bar. A gap
  up that closes on its low moves OBV up and A/D down.

## Limits
- **Gaps are invisible.** A bar that gaps up 5 % and closes on its low counts as selling.
- **Volume quality.** One venue's volume, or a block trade, moves it.
- **Not in alerts.** A watcher, an expression and the event study read a tail of the history, where a running sum
  has another level, so they refuse A/D (as OBV); compare it on the chart, or use CMF or the Chaikin Oscillator.
- **No volume** (an index, a currency pair): every flow is 0, the line stays at 0 and the legend says why.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- M. Chaikin's Accumulation/Distribution line, 1970s.
- TradingView's `ta.accdist` and built-in "Accumulation/Distribution"; TA-Lib's `AD` (it matches on every bar).
- ChartLab: `app/indicators/accdist.py`, `docs/LK_PLAN.md` (LK1).
