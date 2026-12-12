# Anchored VWAP (`avwap`)

The volume-weighted average price from a bar you choose: an earnings day, a breakout, a low. It is the average price
paid by everyone who traded since then. Above it, the buyers since the anchor are on average in profit; below it,
they are under water. Traders watch it as support or resistance. Brian Shannon popularised it.

It describes where volume traded; it is not evidence of an edge.

## What it measures
The sum of price times volume since the anchor, over the volume since the anchor: the same average as
[VWAP](learn:vwap), which starts again at every session, but from one bar you pick.

## Formula

$$
\textcolor{#E91E63}{\mathrm{AVWAP}_t} = \frac{\sum_{i=a}^{t} p_i V_i}{\sum_{i=a}^{t} V_i}, \qquad t \ge a
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $a$ | the anchor's bar | bar |
| $p$ | the source | price (default hlc3) |
| $V$ | the volume | shares |

## How to place it
- Pick **Anchored VWAP** in the drawing toolbar, then click a bar: the line starts there. Esc cancels.
- To move it, open its settings: the anchor shows as a date (and time) and **Pick on chart** chooses it again.
- **On another interval** the line starts at the first bar at or after the anchor (an anchor placed on daily bars starts
  at that day's first intraday bar). Before the first loaded bar there is no line: the sums from it are not known.

## How to read it
- **Price above the line:** the average buyer since the anchor is in profit. A pullback to the line often finds buyers.
- **Several anchors** (one from the low, one from the high) show where each group stands.

## Pitfalls
- **The anchor is a choice.** Pick the bar before looking at what happened after it, or the line will seem to work.
- **No volume, no line** (indices and forex have no volume here).

## Sources
- B. Shannon, *Maximum Trading Gains with Anchored VWAP*, 2023.
- ChartLab: `app/indicators/avwap.py`, ADR 0150.
