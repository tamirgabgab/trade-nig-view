# RSI under 30

A built-in daily rule (DT6): the [RSI](learn:rsi) (Wilder's, 14 closes) under 30.

## The rule

$$
\text{matched}_t = \text{RSI}_t < L
$$

with $L = 30$ at first. False while the RSI warms up (NaN). It fires on every bar the RSI stays under the line, so
a long slide fires many times; [Oversold bounce](learn:daily-oversold-bounce) waits for a higher close instead.

A matched rule is not a buy and not advice: an oversold reading can get more oversold. Paper only.

Parameters: **RSI length** (14), **Under** (30).

## What it is not

A bar that matched a rule is not a buy and not advice. The rule reads closes only and says nothing about costs, the
gap to the next open, or whether it paid on this symbol: the [Setup history](learn:setup-history) tab (with the
rule as its strategy) and the backtester answer that, after costs. The symbols are today's listed ones, so a
rule's past on them looks better than it was (survivorship). Paper only.

The rule in the screener, the backtester and the agents: the guide's
[Strategies](learn:guide-strategies); the whole path of a day trade: [Day trading](learn:day-trading).
