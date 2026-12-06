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
