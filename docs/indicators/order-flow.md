# Order Flow (`order_flow`)

The volume of each bar split into the part that **bought** and the part that **sold**, and the balance between
them. A bar's volume says how much traded; this says who was in a hurry. Only for the symbols whose order flow is
downloaded, on intraday bars of a minute and longer.

## What it measures
Every trade has a buyer and a seller, so "more buyers than sellers" means nothing by itself. What differs is who
crossed the spread (the gap between the best bid and the best ask) to trade now: a trade at the ask was started by a buyer, a trade at the bid
by a seller. The indicator adds up the shares of each kind in a bar, and answers "which side was paying to get in?"

## Formula

### One trade
For a trade at price $p$, with the best bid $b$ and ask $a$ quoted at its time:

$$
m = \frac{a + b}{2}, \qquad
\text{side} = \begin{cases} \text{buy} & p > m \\ \text{sell} & p < m \\ \text{the tick test} & p = m \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p$ | the trade's price | price |
| $b$, $a$ | the national best bid and ask in force at the trade's time: the last quote at or before it | price |
| $m$ | the midpoint of that quote | price |
| the tick test | a buy if $p$ is above the last different trade price of the session, a sell if below; unclassified while the session has had no change of price | — |

The tick test also decides a trade with no usable quote (none yet, a one-sided one, a crossed one). This is Lee
and Ready's rule (1991), without the five-second lag their data needed: here trades and quotes carry the tape's own
nanosecond stamps.

### One bar

$$
\textcolor{#089981}{B^{(n)}_t} = \sum_{k=0}^{n-1} B_{t-k}, \qquad
\textcolor{#F23645}{S^{(n)}_t} = \sum_{k=0}^{n-1} S_{t-k}, \qquad
\textcolor{#2962FF}{I_t} = 100\,\frac{B^{(n)}_t - S^{(n)}_t}{B^{(n)}_t + S^{(n)}_t}, \qquad
\textcolor{#787B86}{Q_t} = 100\,\frac{U^{(n)}_t}{B^{(n)}_t + S^{(n)}_t + U^{(n)}_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $B_t$, $S_t$ | the shares of bar $t$'s trades classified as buys, as sells | shares |
| $U_t$ | the shares not placed on a side: odd lots, auction prints, late reports, and trades the tick test could not decide | shares |
| $n$ | the length: how many bars the sums run over | bars, default 1 |
| $\textcolor{#089981}{B^{(n)}_t}$, $\textcolor{#F23645}{S^{(n)}_t}$ | buy and sell volume over the last $n$ bars (sell is drawn below zero) | shares |
| $\textcolor{#2962FF}{I_t}$ | the imbalance | %, from $-100$ (all sold) to $+100$ (all bought) |
| $\textcolor{#787B86}{Q_t}$ | the unclassified share of the whole volume | %, 0 to 100 |

Only trades that set the price are classified (a regular sale, a sweep): the same trades that draw the bar. $B + S$
is the classified volume and $B + S + U$ the bar's volume.

## Defaults
| Param | Default | Why |
|---|---|---|
| Length | 1 | Each bar by itself; 6 on 5-minute bars reads the last half hour |

## Warm-up
$n - 1$ bars. A longer window runs across the night into the previous session, like any moving sum.

## How to read it
- **The imbalance above zero**: buyers crossed the spread more than sellers in that bar. A run of bars on one side
  while the price does not follow is the classic divergence: someone is absorbing the flow.
- **Tall columns on one side with a small price move**: a large passive order is filling against the aggressors.
- **The grey line** says how much of the volume the picture leaves out. When it is high (the open and the close,
  with their auction prints; a stock that trades mostly in odd lots) the imbalance is of a small part of the bar.
- **Empty**: the symbol is not marked for order flow, the bar's trades are not downloaded yet, or the bar is outside
  the regular session. A missing value is never drawn as zero.

## Why it works
A market order pays the spread to trade immediately, so a side that keeps paying it has a reason to hurry:
information, or a large order to finish. The dealers and resting orders on the other side move their quotes away
from the pressure, which is how the pressure becomes a price move. The link is real but short-lived, minutes at
most in liquid stocks, and it is strongest when the flow is one-sided for several bars. It is also the hardest
kind of edge to keep after costs: acting on it means crossing the same spread.

## Combine with
- **[VWAP](learn:vwap)**: buying pressure above VWAP agrees with the session's trend; below it, it may be covering.
- **The [opening range](learn:opening-range)**: a breakout with the imbalance on its side has aggressors behind it;
  one against the imbalance is more likely to fail.
- **The measured spread** (Data quality tab): a wide spread makes each classification surer and each trade dearer.

## Differences vs TradingView
- TradingView's volume-delta scripts guess the side from lower-timeframe bars (an up bar's volume is "buying").
  Here every trade is classified against the quote at its own time, from the consolidated tape.
- There is no built-in TradingView indicator to match: the numbers are ours, by the documented rule.

## Pitfalls
- **Only marked symbols.** Trades and quotes are heavy to download (minutes of Alpaca calls for each session), so
  the order flow covers the 20 most recent closed sessions of the symbols marked in Data quality, and each new
  session after them.
- **It lags a session.** A session is downloaded after it closes: today's bars are empty until then.
- **Midpoint and hidden trades.** A trade inside the spread is placed by which half it printed in, and at the exact
  midpoint by the tick test: a guess. Published studies of the rule found it right for roughly three
  quarters to nine tenths of trades, and least often inside the spread.
- **Odd lots and auction prints are not classified.** In a high-priced stock odd lots are a large share of the
  trades; the opening and closing auctions have no aggressor at all.
- **Buying pressure is not a buy signal.** The imbalance describes the bar that closed.
- **Costs**: a strategy on it trades often and pays the spread each time. Backtest with the measured spread on.

## Exercise
1. Mark a liquid symbol and an illiquid one for order flow. Compare the grey line: which has more unclassified volume,
   and at what time of day?
2. On 5-minute bars, find three bars with an imbalance above $+40$ %. What did the price do over the next six bars?
3. In the Strategy tab (Day profile), add the condition "imbalance above 20" to an opening-range breakout, and
   backtest both versions with the measured spread charged.
