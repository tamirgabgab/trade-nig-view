# Auction Volume (`auction_volume`)

The share of each day's volume that traded in the day's two **auctions**: the opening auction that starts the
session and the closing auction that ends it. Only for US stocks and ETFs, on daily bars, from 2016.

## What it measures
A US stock does not open and close with an ordinary trade. Its listing exchange (NYSE, Nasdaq, NYSE Arca...)
collects orders before the open and before the close, and matches them all at one price in a single print: the
**official** open and close. Index funds rebalance there, and market-on-close orders (orders to trade at
whatever the close is) go there. The indicator says how much of the day's trading met at each end of the day.

## Formula

$$
\textcolor{#2962FF}{\text{open}_t} = 100\,\frac{O_t}{V_t}, \qquad
\textcolor{#FF6D00}{\text{close}_t} = 100\,\frac{C_t}{V_t}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $O_t$ | the size of day $t$'s opening auction print on the listing exchange | shares |
| $C_t$ | the size of its closing auction print | shares |
| $V_t$ | the day's volume, every venue | shares |
| $\textcolor{#2962FF}{\text{open}_t}$ | the opening auction's share of the day | %, usually a few |
| $\textcolor{#FF6D00}{\text{close}_t}$ | the closing auction's share of the day | %, often around ten in large stocks |

The sizes and the volume are split-adjusted alike, so a split does not move the share.

## Defaults
No parameters: each day by itself.

## Warm-up
None. A day without a stored auction is empty, never zero.

## How to read it
- **A high closing share** means a large part of the day's trading waits for the close: index funds, the end of
  the month, the end of a quarter, a change to an index. An order at the close moves the price least on those days.
- **Spikes** mark the days the whole market meets at the close: index rebalances and the third Friday of the last
  month of each quarter, when options and futures expire.
- **A low opening share** is normal: most of a day's trading is continuous. A high one follows news overnight,
  when the opening auction has to find a price far from yesterday's close.
- **Empty**: not a US stock or ETF, a day before 2016, a day whose auctions are not downloaded yet (the backfill
  queue fetches them), or bars that are not daily.

## Why it works
An auction gathers the orders of a day's end in one place and time, so a large order meets many others at once
and moves the price less than in the continuous market. Funds that track an index must trade at the official
close to match the index, which is computed from it: so the closing auction has grown into one of the largest
single moments of liquidity of the day.

## Combine with
- **[Volume SMA](learn:volume-sma)**: the share says how the day's volume was spread; the volume SMA says how
  large the day was.
- **[OBV](learn:obv)**: a cumulative volume that counts the whole day, auctions included.
- **Auction fills** (the strategy's cost settings): a backtest that fills at the official open and close, as a
  market-on-open or market-on-close order would.

## Differences vs TradingView
- TradingView has no built-in indicator of the auctions' share. The prints come from Alpaca's auctions endpoint
  (the consolidated tape), and the listing exchange is the universe's.

## Pitfalls
- **Daily bars only.** An intraday bar holds a part of the day, a weekly bar several auctions: the share is empty.
- **The listing exchange's print only.** Other venues report auction prints of their own: they are not the
  official open or close and are not counted.
- **A share, not a direction.** A large closing auction says nothing of whether the price closed up or down.
- **Today's bar** has no auctions until its close is in (and the free plan's 15-minute delay behind it).

## Exercise
1. Add the indicator to SPY's daily chart. On which days of the last year was the closing share largest? Check
   them against the third Fridays of March, June, September and December.
2. Compare a large stock and a small one: which has the larger closing share?
3. In the Strategy tab, backtest a strategy that exits at the close, with and without **Auction fills**. How much
   did the half spread cost without them?
