# Squeeze Momentum (`squeeze`)

John Carter's squeeze, as LazyBear's TradingView script draws it: Bollinger Bands inside the Keltner Channel mark a
quiet market (the squeeze is **on**), and a histogram of momentum shows which way the price is leaning. It describes
how compressed the volatility is; a squeeze is not a forecast that a move will come or which way. Paper only; not
investment advice.

## What it answers
Is the market unusually quiet right now (the [Bollinger Bands](learn:bollinger-bands) have shrunk inside the
[Keltner Channel](learn:keltner)), has the quiet just ended, and is the price above or below the middle of its
recent range?

## Formula
$$
\begin{aligned}
\mathrm{BB}^{\pm}_t &= \mathrm{SMA}_b(C)_t \pm m_b\,\sigma_b(C)_t \\
\mathrm{KC}^{\pm}_t &= \mathrm{SMA}_k(C)_t \pm m_k\,\mathrm{SMA}_k(R)_t \\
\mathrm{on}_t &= \mathrm{BB}^-_t > \mathrm{KC}^-_t \;\wedge\; \mathrm{BB}^+_t < \mathrm{KC}^+_t \\
\mathrm{off}_t &= \mathrm{BB}^-_t < \mathrm{KC}^-_t \;\wedge\; \mathrm{BB}^+_t > \mathrm{KC}^+_t \\
M_t &= \mathrm{LinReg}_k\!\left(C - \tfrac12\left(\tfrac{H^{\max}_k + L^{\min}_k}{2} + \mathrm{SMA}_k(C)\right)\right)_t
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C, H, L$ | the bar's close, high and low | price |
| $b, m_b$ | the Bollinger length and multiplier | bars (default 20), × (default 2.0) |
| $k, m_k$ | the Keltner length and multiplier | bars (default 20), × (default 1.5) |
| $\sigma_b$ | the population standard deviation of the last $b$ closes | price |
| $R_t$ | the true range ([ATR](learn:atr)'s page), or $H - L$ with "Use true range" off | price |
| $H^{\max}_k, L^{\min}_k$ | the highest high and lowest low of the last $k$ bars | price |
| $\mathrm{LinReg}_k$ | the end point of the least-squares line through the last $k$ values | price |
| $M_t$ | the momentum histogram | price, around 0 |

The **state** is 1 when the squeeze is on, −1 when it is off, and 0 when it is **mixed** (one band inside, the other
outside). Exactly one of the three dots on the zero line shows it.

**LazyBear's slip.** His script computes the Bollinger width with the Keltner multiplier, so its "BB MultFactor"
input does nothing and both bands use 1.5. ChartLab's BB multiplier works; set it to **1.5** to get the script's
values exactly.

## Defaults

| Setting | Default | Where |
|---|---|---|
| BB length ($b$), BB multiplier ($m_b$) | 20, 2.0 | the indicator's settings (`app/indicators/squeeze.py`) |
| KC length ($k$), KC multiplier ($m_k$) | 20, 1.5 | |
| Use true range | on | |
| Level | 0 | drawn in the pane |
| Warm-up | from bar $\max(2k - 2,\ b - 1,\ k)$ | the momentum's line needs $k$ values of a $k$-bar average |

## Worked example
Three moments with a 20-bar mean close of 100, a mean true range of 2 (so the Keltner Channel is 97 to 103), and a
different standard deviation of the closes:

| $\sigma_b$ | Bollinger (×2) | Inside the Keltner Channel? | State | Dot |
|---|---|---|---|---|
| 1.0 | 98 to 102 | both bands | 1 (on) | red |
| 2.0 | 96 to 104 | neither band | −1 (off) | green |

With the means of the two lengths apart (say $b = 10$, $k = 30$), the Bollinger Bands can sit with one band inside
and the other outside: the state is 0 (mixed) and the dot is blue.

## How to read it
In its own pane: the **momentum** histogram, bright green when it rises above 0, dark green when it falls above 0,
bright red when it falls below 0 and dark red when it rises below 0; the dots on the zero line; and the **state** in
the legend.

- **Red dots (on):** volatility has shrunk below the Keltner Channel's width; the price is coiling.
- **The first green dot after red** is the squeeze "firing": the bands have opened again. The histogram's side shows
  which way the price is leaning, not which way it will go.
- **Alerts** read the state (1 on, 0 mixed, −1 off), so an alert can fire when a squeeze starts or ends; the
  dots themselves are not readable.

## Limits
- **A squeeze ends both ways.** The quiet resolves up, down or into more quiet; the dot does not say which.
- **The multipliers set how often it fires.** 2.0 against 1.5 and LazyBear's 1.5 against 1.5 give very different
  counts of red dots; tuning them on a backtest is in-sample.
- **The momentum is in price units**, so its height cannot be compared across symbols.

## Where it comes from
- J. F. Carter, *Mastering the Trade* (the TTM Squeeze).
- LazyBear's TradingView script "Squeeze Momentum Indicator [LazyBear]" (the momentum, the colours and the bands'
  slip). TA-Lib has none.
- ChartLab: `app/indicators/squeeze.py`, `docs/LK_PLAN.md` (LK2).
