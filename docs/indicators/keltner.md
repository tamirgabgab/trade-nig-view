# Keltner Channels and the squeeze (`keltner`)

A channel around an EMA, as wide as a multiple of the [ATR](learn:atr). Bars outside it are large for the recent
trend. The **squeeze** marks, in the chart's background, the bars where the [Bollinger Bands](learn:bollinger-bands)
sit entirely inside the channel: the closes' spread is unusually small against the bars' range. Quiet markets tend to
be followed by larger moves; the squeeze does not say in which direction.

It describes the range and the volatility. John Carter's TTM Squeeze made the comparison popular; there is no
published evidence of an edge after costs.

## What it measures
- **The basis.** An EMA (or an SMA) of the source, 20 bars by default.
- **The width.** The multiplier times the range: Wilder's ATR (default, 10 bars), the true range itself, or the RMA of
  high minus low.
- **The squeeze.** Both Bollinger Bands (20 bars, 2 standard deviations, by default) strictly inside the channel.

## Formula

$$
\textcolor{#2962FF}{U_t} = B_t + k\,R_t, \qquad \textcolor{#2962FF}{L_t} = B_t - k\,R_t
$$

$$
Q_t = 1 \iff \mathrm{SMA}_b(x)_t + s\,\sigma_t < U_t \ \text{ and } \ \mathrm{SMA}_b(x)_t - s\,\sigma_t > L_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B$ | the basis, an EMA (or SMA) of the source | price, length 20 |
| $R$ | the range: ATR (default), true range, or RMA of high minus low | price |
| $k$ | the multiplier | default 2 |
| $x$ | the source | price (default close) |
| $b$, $s$ | the Bollinger Bands' length and multiplier | 20 bars, 2 |
| $\sigma$ | the population standard deviation of the source over $b$ bars | price |
| $Q$ | the squeeze (shaded) | 1 or 0 |

## How to read it
- **A close outside the channel** is a large move for the current trend's range.
- **The shaded bars** are the squeeze. When the shading ends, the bands have widened past the channel: the quiet
  spell is over.
- **The comparison is against the channel you see.** TTM's squeeze uses a narrower channel (1.5 ATR): with the default
  2, more bars count as a squeeze. Set the multiplier to 1.5 for TTM's.

## Differences vs TradingView
The channel is TradingView's "Keltner Channels" (EMA 20, ×2, ATR 10, the same three band styles). TradingView's script
has no squeeze; it is ChartLab's, against the channel on the screen.

## Pitfalls
- **No direction.** The squeeze says a move may come, not which way.
- **Thresholds.** Whether a bar is a squeeze depends on both multipliers: compare settings before trusting a count.

## Sources
- C. Keltner, *How to Make Money in Commodities*, 1960; L. Bradford Raschke's ATR version.
- J. Carter, *Mastering the Trade*, 2005 (the squeeze).
- ChartLab: `app/indicators/keltner.py`, ADR 0152, `docs/QB_PLAN.md` (QB6).
