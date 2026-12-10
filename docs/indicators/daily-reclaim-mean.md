# Reclaim of the 20-day mean

A built-in daily rule (DT6): the close was under its 20-bar simple moving average on the bar before, and is above
it now.

## The rule

With $M_t$ the [SMA](learn:sma) of $n$ closes (20), the registry's own:

$$
\text{matched}_t = C_{t-1} < M_{t-1} \;\wedge\; C_t > M_t
$$

False at the first bar and while the mean warms up (NaN). A close exactly on the mean is neither under nor above
it. Only bars up to $t$ are read.

## What it tells

A close back above a falling mean is common in a downtrend too: the mean's slope is not part of the rule. Combine
it with a trend filter in a rules strategy to ask that question. A matched rule is not a buy and not advice.
Paper only.

Parameters: **Mean of** ($n$).

The rule in the screener, the backtester and the agents: the guide's [Strategies](learn:guide-strategies); the
whole path of a day trade: [Day trading](learn:day-trading).
