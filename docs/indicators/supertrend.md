# Supertrend (`supertrend`)

A trailing line a multiple of the [ATR](learn:atr) away from the price. In an up trend it sits below the price, green,
and only rises; in a down trend it sits above, red, and only falls. When the close crosses it, the trend flips and the
line jumps to the other side. Traders use it as a trailing stop and as a trend filter.

It describes the trend; it has no published evidence of an edge of its own. Like every trailing stop, it gives back
part of each move and whipsaws in a range.

## What it measures
- **The bands.** The source (hl2, the bar's midpoint) plus and minus $k$ times the ATR.
- **The ratchet.** The lower band may only rise while the close stays above it, the upper band only fall while the
  close stays below it.
- **The flip.** A close above the upper band starts an up trend (the line is the lower band); a close below the lower
  band starts a down trend.

## Formula

$$
L_t = \begin{cases} x_t - k\,ATR_t & \text{if it is above } L_{t-1} \text{ or } C_{t-1} < L_{t-1} \\
L_{t-1} & \text{otherwise} \end{cases}
$$

$$
U_t = \begin{cases} x_t + k\,ATR_t & \text{if it is below } U_{t-1} \text{ or } C_{t-1} > U_{t-1} \\
U_{t-1} & \text{otherwise} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source | price (default hl2) |
| $ATR$ | Wilder's average true range | price, length 10 by default |
| $k$ | the factor | default 3 |
| $L$, $U$ | the lower and upper bands | price |
| $C$ | the close | price |

The line is $L$ (green) in an up trend and $U$ (red) in a down trend; it breaks where the trend flips.

## How to read it
- **Green under the bars:** an up trend, and the line is where it would end. **Red over the bars:** a down trend.
- **A larger factor** flips less often and later; a smaller one sooner, with more false flips.
- **The first bar** with an ATR (bar $n - 1$) starts as a down trend, as in TradingView.

## Differences vs TradingView
The same as Pine's `ta.supertrend` (ATR by RMA, the same ratchet and flips), drawn as two coloured lines.

## Pitfalls
- **Ranges.** In a sideways market it flips back and forth, each flip a small loss.
- **Gaps.** A stop at the line is not a fill at the line: a gap jumps past it.

## Sources
- ChartLab: `app/indicators/supertrend.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
