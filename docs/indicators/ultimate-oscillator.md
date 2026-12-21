# Ultimate Oscillator (`ultimate`)

Larry Williams's Ultimate Oscillator measures buying pressure (how far the close is above the bar's true low) as a
share of the true range, on three spans at once, 7, 14 and 28 bars, weighted 4, 2 and 1. Mixing spans was meant to
cut the false signals of a one-span oscillator. It describes where the closes sat in their ranges; it is not
evidence of an edge. Paper only; not investment advice.

## What it answers
Over a short, a medium and a long window together, did the closes sit near the tops of their bars' ranges (high) or
near the bottoms (low)?

## Formula
$$
\begin{aligned}
BP_t &= C_t - \min(L_t, C_{t-1}), \qquad TR_t = \max(H_t, C_{t-1}) - \min(L_t, C_{t-1}) \\
A^{(n)}_t &= \frac{\sum_{k<n} BP_{t-k}}{\sum_{k<n} TR_{t-k}}, \qquad
\mathrm{UO}_t = 100\,\frac{4A^{(f)}_t + 2A^{(m)}_t + A^{(s)}_t}{7}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C, H, L$ | the close, high and low | price |
| $BP_t$ | buying pressure: the close above the true low | price |
| $TR_t$ | the true range (as in [ATR](learn:atr)) | price |
| $f, m, s$ | the three lengths | bars (default 7, 14, 28) |
| $A^{(n)}_t$ | the share of the range bought over $n$ bars | 0 to 1 |
| $\mathrm{UO}_t$ | the Ultimate Oscillator | 0 to 100 |

Bar 0 has no previous close, so the sums start on bar 1. **A window with no range** has no value.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Fast, middle, slow length | 7, 14, 28 | the indicator's settings (`app/indicators/ultimate.py`) |
| Levels | 70 and 30 (Williams's) | drawn in the pane |
| Warm-up | from bar $s$ (28) | |

## Worked example
If the three shares are $A^{(7)} = 0.6$, $A^{(14)} = 0.5$ and $A^{(28)} = 0.4$:
$\mathrm{UO} = 100 \times (4 \times 0.6 + 2 \times 0.5 + 0.4)/7 = 54.29$. One bar with previous close 10, high 12,
low 11 and close 11.5 has $BP = 1.5$ and $TR = 2$: on its own, 75.

## How to read it
In its own pane: the **UO** line (red), with the levels 70 and 30.

- **Above 70:** the closes sat near the tops of their ranges; **below 30**, near the bottoms.
- **Williams's buy signal** is a divergence: the price makes a lower low while the UO makes a higher one, below 30,
  then the UO breaks above the high between them.

## Limits
- **Still one number** for three spans: a strong short span can be hidden by a weak long one.
- **The divergence rule** is a pattern, judged by eye; it is not tested here.

## Where it comes from
- L. Williams, "The Ultimate Oscillator", *Technical Analysis of Stocks & Commodities*, 1985.
- TradingView's built-in "Ultimate Oscillator". TA-Lib's `ULTOSC` agrees on every bar.
- ChartLab: `app/indicators/ultimate.py`, `docs/LK_PLAN.md` (LK3).
