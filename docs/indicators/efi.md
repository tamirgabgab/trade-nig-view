# Elder Force Index (`efi`)

Alexander Elder's Force Index multiplies each bar's price change by its volume, then smooths it with an
[EMA](learn:ema): a big move on heavy volume is a lot of force, the same move on thin volume little. It describes the
force behind recent moves; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Were the recent moves pushed by volume, and in which direction? Far above 0: strong rises on heavy volume; far below
0, strong falls.

## Formula
$$
F_t = (C_t - C_{t-1})\,V_t, \qquad \mathrm{EFI}_t = \mathrm{EMA}_n(F)_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$ | the bar's close | price |
| $V_t$ | the bar's volume | shares |
| $F_t$ | the bar's force | price × shares, any sign |
| $\mathrm{EMA}_n$ | the exponential average, $\alpha = 2/(n+1)$, seeded by the SMA of its first $n$ values | |
| $n$ | the length | bars (default 13) |

Bar 0 has no change, so the average starts on bar 1 and its first value is bar $n$.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 13 | the indicator's settings (`app/indicators/efi.py`) |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $n$ | |

Elder also used a 2-bar Force Index for timing entries; set the length to 2 for it.

## Worked example
Closes 11, 10, 11, 13, 13 and volumes 100, 200, 300, 400, 100, with $n = 2$ ($\alpha = 2/3$):

| Bar | Change | Force | EFI |
|---|---|---|---|
| 1 | −1 | −200 | |
| 2 | +1 | 300 | (−200 + 300)/2 = 50 |
| 3 | +2 | 800 | 50 + ⅔ (800 − 50) = 550 |
| 4 | 0 | 0 | 550 + ⅔ (0 − 550) = 183.33 |

## How to read it
In its own pane: the **EFI** (red), with a zero line.

- **Above 0:** the recent force was up; **below 0**, down.
- **A new extreme** on a move says the move had volume behind it; a price high with a lower EFI high says it had less.
- Its scale is price × shares, so compare a symbol's EFI only with its own past.

## Limits
- **One bar can dominate**: a gap on earnings volume swamps the average for many bars.
- **No volume** (an index, a currency pair): every force is 0, the line stays at 0 and the legend says why.
- **Costs.** Judge any rule built on it after costs and slippage.

## Where it comes from
- A. Elder, *Trading for a Living*, 1993.
- TradingView's built-in "Elder Force Index" (`ta.ema(ta.change(close) * volume, 13)`). TA-Lib has none.
- ChartLab: `app/indicators/efi.py`, `docs/LK_PLAN.md` (LK1).
