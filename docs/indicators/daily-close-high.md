# 20-day closing high

A built-in daily rule (DT6): the close is above every close of the 20 bars before it. One of the five rules that
the Strategy tab lists under **Built-in daily rules (read only)**, read the same way by the backtester, the paper
agents and the Trade plan's History tab: one implementation for all of them.

## The rule

With $n$ closes (20 at first):

$$
\text{matched}_t = C_t > \max_{1 \le j \le n} C_{t-j}
$$

It reads closes only, and only closes up to $t$: the value at a bar never uses a later bar. It is false for the
first $n$ bars (fewer than $n$ closes before it) and on a missing close.

## When it fires

On **every** bar the condition holds, not only the first: a run of new highs fires on each bar. A strategy that
should enter once per run needs its own exit or a flat-only entry, as any strategy does.

## What it is not

A bar that matched a rule is not a buy and not advice. The rule says nothing about costs, the gap to the next
open, or whether new highs paid on this symbol: the History tab and the backtester answer that, after costs.
Paper only.

Parameters: **Closes** ($n$, 2 to 400).

The rule in the screener, the backtester and the agents: the guide's [Strategies](learn:guide-strategies); the
whole path of a day trade: [Day trading](learn:day-trading).
