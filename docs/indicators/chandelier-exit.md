# Chandelier Exit (`chandelier`)

Chuck LeBeau's Chandelier Exit hangs a stop a multiple of the [ATR](learn:atr) below the highest close of the last
$n$ bars (for a long trade) or above the lowest (for a short one). ChartLab draws it as the common TradingView script
does: one line that trails the price while it holds, flips to the other side when the close crosses it, and marks the
flip with Buy or Sell, much as [Supertrend](learn:supertrend) does. It is a rule for exits, not evidence of an edge.
Paper only; not investment advice.

## What it answers
Where would a volatility-sized trailing stop sit now, and has the price just broken it?

## Formula
$$
\begin{aligned}
\ell_t &= \max_{k<n} C_{t-k} - m\,ATR_t, \qquad s_t = \min_{k<n} C_{t-k} + m\,ATR_t \\
L_t &= \begin{cases} \max(\ell_t, L_{t-1}) & C_{t-1} > L_{t-1} \\ \ell_t & \text{otherwise} \end{cases}, \qquad
S_t = \begin{cases} \min(s_t, S_{t-1}) & C_{t-1} < S_{t-1} \\ s_t & \text{otherwise} \end{cases}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C$ | the close (the high and low with "Use close price for extremums" off) | price |
| $ATR_t$ | Wilder's average true range over $n$ bars | price |
| $n$ | the ATR period and the window of the extremes | bars (default 22) |
| $m$ | the ATR multiplier | × (default 3) |
| $L_t, S_t$ | the long and the short stop | price |

Each stop only tightens while the close stays on its side. The **direction** starts long; it turns long when the close
rises above the previous short stop and short when it falls below the previous long stop. The line is $L$ while long
(green) and $S$ while short (red). **Buy** marks the bar it turns long, **Sell** the bar it turns short (also on the
first bar, if it starts short), and the direction (1 or −1) is readable in alerts.

## Defaults

| Setting | Default | Where |
|---|---|---|
| ATR period ($n$) | 22 | the indicator's settings (`app/indicators/chandelier.py`) |
| ATR multiplier ($m$) | 3 | |
| Use close price for extremums | on | |
| Warm-up | from bar $n - 1$ | |

## Worked example
Closes 10, 11, 12, 13, 14 and then 5, highs and lows 0.5 away, with $n = 2$ and $m = 1$:

| Bar | Close | ATR | Long stop | Short stop | Direction |
|---|---|---|---|---|---|
| 1 | 11 | 1.25 | 11 − 1.25 = 9.75 | | long |
| 2 | 12 | 1.38 | 10.63 | | long |
| 3 | 13 | 1.44 | 11.56 | | long |
| 4 | 14 | 1.47 | 12.53 | | long |
| 5 | 5 | 5.48 | (12.53 held) | 5 + 5.48 = 10.48 | **Sell** |

On bar 5 the close falls below the previous long stop (12.53): the line flips to the short stop above the price.

## How to read it
On the price: the **long stop** (green) under the bars in an up trend, the **short stop** (red) over them in a down
trend, with **Buy** and **Sell** marks where it flips.

- **As an exit:** a long trade stays open while the close is above the green line.
- **In a rule** read the **direction**: it crosses above 0 on a Buy and below 0 on a Sell. The marks have a value on
  their own bar only, and on a Sell's bar the long stop is already gone, so `close < long` misses it.
- **The gap** between the line and the price is $m$ ATRs from the extreme: wide in a wild market, narrow in a calm
  one.

## Limits
- **Whipsaws** in a range: every flip is a trade, and costs.
- **The multiple** sets how much room a trade gets; 3 ATR is LeBeau's, tuning it on a backtest is in-sample.
- **Depends on the history loaded:** where the direction started can matter for a while.

## Where it comes from
- C. LeBeau and D. Lucas, *Technical Traders Guide to Computer Analysis of the Futures Market* (1992); A. Elder,
  *Come Into My Trading Room* (2002).
- TradingView's community script "Chandelier Exit" by everget (the flip, the signals, "use close" on by default).
  TA-Lib has none.
- ChartLab: `app/indicators/chandelier.py`, `docs/LK_PLAN.md` (LK3).
