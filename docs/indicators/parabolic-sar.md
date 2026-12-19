# Parabolic SAR (`psar`)

Welles Wilder's "stop and reverse": a trailing stop drawn as dots under the bars in an up trend and over them in a down
trend, that speeds up toward the price as the trend makes new extremes, and flips to the other side when the price
crosses it. It describes a trend and a place for a stop; it is not evidence of an edge. Paper only; not investment
advice.

## What it answers
Where would a stop that tightens with the trend sit today, and has the trend just turned? The dot follows the price
from the side of the trend: slowly at first, faster with each new high (in an up trend) or new low (in a down trend),
until the price reaches it. Then it jumps to the other side and starts again.

## Formula
In an up trend, with the trend's extreme point $EP$ (its highest high) and the acceleration factor $a$:

$$
S_t = S_{t-1} + a\,(EP - S_{t-1}), \qquad S_t \le \min(L_{t-1}, L_{t-2})
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S_t$ | the SAR on bar $t$ | price |
| $EP$ | the extreme point: the highest high of the up trend (the lowest low of a down trend) | price |
| $a$ | the acceleration factor: from the start, up by the increment at each new extreme, to the maximum | 0.02 to 0.2 |
| $H$, $L$, $C$ | the bar's high, low and close | price |

When $S_t$ (before the clamp to the two previous lows) is above the bar's low, the trend flips down:
$S_t = \max(H_t, EP)$, $EP = L_t$ and $a$ goes back to the start. The down trend is the mirror: over the bars, the
lowest low as $EP$, and $S_t \ge \max(H_{t-1}, H_{t-2})$. On a trend's first bar, $EP$ and $a$ do not move. The first
trend is set on bar 1: up if $C_1 > C_0$ (from $S = L_0$, $EP = H_1$), else down (from $S = H_0$, $EP = L_1$).

Each value depends on the previous one, its extreme point and its factor, so it is computed bar by bar (a loop, not a
formula over a window).

## Defaults

| Setting | Default | Where |
|---|---|---|
| Start ($a$ at a trend's start) | 0.02 | the indicator's settings (`app/indicators/psar.py`) |
| Increment (per new extreme) | 0.02 | the indicator's settings |
| Maximum ($a$'s cap) | 0.2 | the indicator's settings |
| Drawn as | dots | the line style `dots` |
| Warm-up | the first value on bar 1 | bar 0 sets nothing |

## Worked example
Five bars with the defaults.

| Bar | H | L | C | SAR | Why |
|---|---|---|---|---|---|
| 0 | 10 | 9 | 9.5 | | |
| 1 | 11 | 10 | 10.5 | 9 | up ($C_1 > C_0$): $9 + 0.02 \times (11 - 9) = 9.04$, clamped to $L_0 = 9$ |
| 2 | 12 | 11 | 11.5 | 9 | 9.04 again, clamped to 9; the high 12 is a new $EP$, $a = 0.04$ |
| 3 | 13 | 12 | 12.5 | 9.12 | $9 + 0.04 \times (12 - 9) = 9.12$; $EP = 13$, $a = 0.06$ |
| 4 | 12.5 | 9 | 9.2 | 13 | $9.12 + 0.06 \times 3.88 = 9.3528$ is above the low 9: flip down at $\max(12.5, 13) = 13$ |

## How to read it
On the price pane: one blue dot a bar.

- **Dots under the bars:** an up trend; the dot is a trailing stop for a long position.
- **Dots over the bars:** a down trend; the dot is a trailing stop for a short one.
- **A dot that jumps to the other side** marks a flip: the price crossed the stop.
- **A larger start or maximum** follows the price closer and flips more often.

## Limits
- **Whipsaws.** In a range it flips back and forth, and a rule that follows every flip pays the costs each time.
- **Always in.** It always shows a side; it never says "no trend".
- **TA-Lib differs.** TA-Lib decides the first trend from the first two bars' moves and clamps the SAR before testing
  the cross, where Pine (and ChartLab) tests first. On a bar where only the unclamped value crosses the price, Pine
  flips and TA-Lib does not, until a later flip joins them again. ChartLab follows Pine, as TradingView draws it.
- **Where the history starts.** The SAR depends on its whole path: a chart window is computed from 250 bars before it,
  where the two paths meet within a few flips at the defaults. With very small factors (a start of 0.002 and a maximum
  of 0.02) they can take about 600 bars to meet, so the first bars of a window may differ from the same bars of the full
  history.
- **Costs.** Judge any rule built on it after costs and slippage, not on gross returns.

## Where it comes from
- J. W. Wilder, *New Concepts in Technical Trading Systems*, 1978 (the Parabolic Time/Price System).
- TradingView's `ta.sar` (its reference loop in the Pine manual) and built-in "Parabolic SAR" script.
- ChartLab: `app/indicators/psar.py`, ADR 0177, `docs/XY_PLAN.md` (XY5).
