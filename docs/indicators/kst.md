# Know Sure Thing (`kst`)

Martin Pring's KST adds up four [rates of change](learn:roc) over longer and longer spans, each smoothed by an
[SMA](learn:sma) and weighted 1 to 4, so the slow cycles count most. A signal line (its SMA) goes with it. It
describes momentum over several horizons at once; it is not evidence of an edge. Paper only; not investment advice.

## What it answers
Taken over a short, a medium and two long spans together, is momentum up (above 0) or down, and is it turning?

## Formula
$$
\mathrm{KST}_t = \sum_{i=1}^{4} i\;\mathrm{SMA}_{s_i}\big(\mathrm{ROC}_{r_i}(C)\big)_t, \qquad
\mathrm{signal}_t = \mathrm{SMA}_g(\mathrm{KST})_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the close | price |
| $\mathrm{ROC}_r(C)_t$ | $100\,(C_t / C_{t-r} - 1)$ | % |
| $r_1 \dots r_4$ | the four ROC lengths | bars (default 10, 15, 20, 30) |
| $s_1 \dots s_4$ | their SMA lengths | bars (default 10, 10, 10, 15) |
| $g$ | the signal's length | bars (default 9) |
| $\mathrm{KST}_t$ | Know Sure Thing | %, weighted, around 0 |

## Defaults

| Setting | Default | Where |
|---|---|---|
| ROC lengths #1 to #4 | 10, 15, 20, 30 | the indicator's settings (`app/indicators/kst.py`) |
| SMA lengths #1 to #4 | 10, 10, 10, 15 | |
| Signal length | 9 | |
| Level | 0 | drawn in the pane |
| Warm-up | KST from bar $\max_i(r_i + s_i) - 1$ (44), the signal $g - 1$ later (52) | |

## Worked example
If the four smoothed rates of change are 2 %, 3 %, 4 % and 5 %, the KST is
$1 \times 2 + 2 \times 3 + 3 \times 4 + 4 \times 5 = 40$. The 30-bar rate alone gives half of it.

## How to read it
In its own pane: the **KST** (green) and its **signal** (red), with a zero line.

- **KST crossing above its signal** is Pring's buy signal, **below** his sell; above or below 0 says on which side
  of the long cycle it happens.
- **Its weights** make it follow the long spans: it turns slowly.

## Limits
- **Eight lengths and a signal**: many choices, so tuning them on a backtest is easily in-sample.
- **Pring's lengths were for monthly and daily versions**; the defaults are TradingView's daily set.

## Where it comes from
- M. J. Pring, "Summed Rate of Change (KST)", *Technical Analysis of Stocks & Commodities*, 1992.
- TradingView's built-in "Know Sure Thing". TA-Lib has none.
- ChartLab: `app/indicators/kst.py`, `docs/LK_PLAN.md` (LK3).
