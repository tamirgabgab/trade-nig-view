# Coppock Curve (`coppock`)

Edwin Coppock's curve is a [weighted average](learn:wma) of two [rates of change](learn:roc), a 14 and an 11. He
built it in 1962 for **monthly** bars of a stock index, as a sign of a market bottom: the curve turning up from below
0. On daily bars the same lengths are days, and it reads as a plain momentum line. It is not evidence of an edge.
Paper only; not investment advice.

## What it answers
On monthly bars: has the long fall of the index started to turn? On other bars: is the recent momentum up or down?

## Formula
$$
\mathrm{CC}_t = \mathrm{WMA}_w\big(\mathrm{ROC}_l(x) + \mathrm{ROC}_s(x)\big)_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source (default the close) | price |
| $\mathrm{ROC}_r(x)_t$ | $100\,(x_t / x_{t-r} - 1)$ | % |
| $l, s$ | the long and the short ROC lengths | bars (default 14 and 11) |
| $w$ | the WMA's length | bars (default 10) |
| $\mathrm{CC}_t$ | the Coppock Curve | %, around 0 |

## Defaults

| Setting | Default | Where |
|---|---|---|
| WMA length ($w$) | 10 | the indicator's settings (`app/indicators/coppock.py`) |
| Long and short RoC length | 14, 11 | |
| Source | close | |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $\max(l, s) + w - 1$ (23) | |

## Worked example
With $w = 1$, $l = 2$ and $s = 1$, closes 100, 110, 121: on the last bar the 2-bar change is 21 % and the 1-bar
change 10 %, so the curve is 31.

## How to read it
In its own pane: the **Coppock** line (blue), with a zero line.

- **On a monthly chart:** a turn up while below 0 is Coppock's buy signal; he gave no sell signal.
- **On a daily chart:** above 0, the last two to three weeks rose; it is one more momentum line.

## Limits
- **Built for months.** Its signal is about rare, long bottoms: a handful in a decade, too few to test.
- **No sell rule** in the original.

## Where it comes from
- E. S. C. Coppock, *Barron's*, 1962.
- TradingView's built-in "Coppock Curve" (`ta.wma(ta.roc(src, 14) + ta.roc(src, 11), 10)`). TA-Lib has none.
- ChartLab: `app/indicators/coppock.py`, `docs/LK_PLAN.md` (LK3).
