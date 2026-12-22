# Chande Momentum Oscillator (`cmo`)

Tushar Chande's oscillator is the gains of the last $n$ bars less their losses, over their sum: +100 when every bar
rose, −100 when every bar fell. Unlike the [RSI](learn:rsi) it uses plain sums, so every bar of the window counts
the same and nothing older does. It describes the window's balance of moves; it is not evidence of an edge. Paper
only; not investment advice.

## What it answers
Over the last $n$ bars, how much more did the price go up than down, as a share of all its moves?

## Formula
$$
U_t = \max(x_t - x_{t-1}, 0), \quad D_t = \max(x_{t-1} - x_t, 0), \qquad
\mathrm{CMO}_t = 100\,\frac{\sum_{k<n} U_{t-k} - \sum_{k<n} D_{t-k}}{\sum_{k<n} U_{t-k} + \sum_{k<n} D_{t-k}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source (default the close) | price |
| $U_t, D_t$ | the bar's gain and loss | price |
| $n$ | the length | bars (default 9) |
| $\mathrm{CMO}_t$ | the Chande Momentum Oscillator | −100 to +100 |

**A window with no move at all** is 0/0: empty, never a made-up number. **TA-Lib's `CMO`** smooths the gains and
losses as Wilder's RSI does, which makes it $2\,\mathrm{RSI} - 100$; ChartLab follows Chande and TradingView.

## Defaults

| Setting | Default | Where |
|---|---|---|
| Length ($n$) | 9 | the indicator's settings (`app/indicators/cmo.py`) |
| Source | close | |
| Levels | +50, 0, −50 (Chande's) | drawn in the pane |
| Warm-up | from bar $n$ | |

## Worked example
Closes 10, 11, 10.5, 12 with $n = 3$: the moves are +1, −0.5 and +1.5, so the gains are 2.5 and the losses 0.5.
$\mathrm{CMO} = 100 \times (2.5 - 0.5)/(2.5 + 0.5) = 66.67$.

## How to read it
In its own pane: the **ChandeMO** line (blue), with the levels +50, 0 and −50.

- **Above +50:** the window was mostly up; **below −50**, mostly down (Chande's overbought and oversold).
- **Crossing 0** is the window's balance turning.
- **A bar leaving the window** moves it as much as a new one: it can jump when an old big move drops out.

## Limits
- **Jumps** when a large move leaves the window, the price of plain sums.
- **The levels** are Chande's, not tested thresholds; the length is a choice, tuned on a backtest in-sample.

## Where it comes from
- T. Chande and S. Kroll, *The New Technical Trader* (1994).
- TradingView's built-in "Chande Momentum Oscillator". TA-Lib's `CMO` is the smoothed variant.
- ChartLab: `app/indicators/cmo.py`, `docs/LK_PLAN.md` (LK3).
