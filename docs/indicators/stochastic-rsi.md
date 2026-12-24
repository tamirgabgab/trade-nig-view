# Stochastic RSI (`stoch_rsi`)

Chande and Kroll's Stochastic RSI applies the [Stochastic](learn:stochastic) to the [RSI](learn:rsi) instead of the
price: where today's RSI sits between its own lowest and highest of the last $n$ bars. It moves faster than the RSI
and reaches its extremes often. It describes the RSI's recent range; it is not evidence of an edge. Paper only; not
investment advice.

## What it answers
Is the RSI at the top of its recent range (near 100), at the bottom (near 0), or in between?

## Formula
$$
\begin{aligned}
R_t &= \mathrm{RSI}_r(x)_t \\
K^{raw}_t &= 100\,\frac{R_t - \min_{k<n} R_{t-k}}{\max_{k<n} R_{t-k} - \min_{k<n} R_{t-k}} \\
K_t &= \mathrm{SMA}_{s_k}(K^{raw})_t, \qquad D_t = \mathrm{SMA}_{s_d}(K)_t
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | the source (default the close) | price |
| $r$ | the RSI's length | bars (default 14, at least 2) |
| $R_t$ | Wilder's RSI | 0 to 100 |
| $n$ | the Stochastic's length | bars (default 14, at least 2) |
| $s_k, s_d$ | the smoothing of K and of D | bars (default 3 and 3) |
| $K_t, D_t$ | the two lines | 0 to 100 |

**A window where the RSI did not move** has no range: a straight run keeps it at 100, and a price that stopped (a halt,
a thin market) keeps it where it was. It is empty, never a made-up number, and so are the averages over it. A range of
$10^{-10}$ or less counts as none: it is the computer's rounding, and one tick moves the RSI by far more.

## Defaults

| Setting | Default | Where |
|---|---|---|
| K, D | 3, 3 | the indicator's settings (`app/indicators/stoch_rsi.py`) |
| RSI length, Stochastic length | 14, 14 | |
| Source | close | |
| Levels | 80 and 20, the band between them shaded | drawn in the pane |
| Warm-up | K from bar $r + n + s_k - 2$, D from bar $r + n + s_k + s_d - 3$ | |

## Worked example
With $n = 3$, $s_k = 1$, and the RSI's last three values 40, 70 and 55: the range is 40 to 70, and 55 is half way,
so $K^{raw} = 100 \times (55 - 40)/(70 - 40) = 50$. Had the RSI closed at 70 again, K would be 100.

## How to read it
In its own pane: **K** (blue) and **D** (orange), with the levels 80 and 20.

- **Above 80:** the RSI is at the top of its recent range; **below 20**, at the bottom. Both happen often, so the
  levels mark short swings, not reversals.
- **K crossing D** is the usual signal, as on the Stochastic.
- **In a strong trend** it can sit at 100 (or 0) for a long time.

## Limits
- **Two layers of smoothing and a range of a range:** fast and noisy; tuning its four lengths on a backtest is
  in-sample.
- **No range, no value:** in a straight run, and where the price did not change for $n$ bars, the line breaks. With a
  Stochastic length of 2 that is every bar that closed where the one before it did.

## Where it comes from
- T. Chande and S. Kroll, *The New Technical Trader* (1994).
- TradingView's built-in "Stochastic RSI" (`ta.sma(ta.stoch(rsi, rsi, rsi, n), smoothK)`). TA-Lib's `STOCHRSI`
  (no K smoothing) agrees with K smoothing 1.
- ChartLab: `app/indicators/stoch_rsi.py`, `docs/LK_PLAN.md` (LK3).
