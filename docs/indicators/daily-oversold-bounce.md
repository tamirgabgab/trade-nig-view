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

## What it is not

A bar that matched a rule is not a buy and not advice. The rule reads closes only and says nothing about costs, the
gap to the next open, or whether it paid on this symbol: the [Setup history](learn:setup-history) tab (with the
rule as its strategy) and the backtester answer that, after costs. The symbols are today's listed ones, so a
rule's past on them looks better than it was (survivorship). Paper only.

The rule in the screener, the backtester and the agents: the guide's
[Strategies](learn:guide-strategies); the whole path of a day trade: [Day trading](learn:day-trading).
