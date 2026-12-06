# Oversold bounce

A built-in daily rule (DT6): the [RSI](learn:rsi) was under 30 on the bar before, and the close is up now.

## The rule

$$
\text{matched}_t = \text{RSI}_{t-1} < L \;\wedge\; C_t > C_{t-1}
$$

with RSI(14) and $L = 30$. False at the first bar and while the RSI warms up. Only bars up to $t$ are read: the
rule is known at the close of $t$, and a backtest enters at the next bar's open, not at that close.

A matched rule is not a buy and not advice. Paper only.

Parameters: **RSI length** (14), **Under** (30).
