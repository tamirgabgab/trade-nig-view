# ADR 0287 — A whole index in one choice, instead of the index as it was on each day

- Status: Accepted (2026-12-28)
- Round: a small one of Phase MX ([MX_PLAN.md](../MX_PLAN.md)), in place of MX7b and MX8, which the user dropped. Builds on ADR 0279 to 0286 and 0148. No new dependency and no change of `app.db`. No Claude tool reads it.

## Context
MX7b would have run the search over every stock of the S&P 500 as it was on each day. The user asked for less: take today's S&P 500 and Nasdaq-100 as they are, take it that those stocks were always there, and let all of them be added at once instead of typing 500 tickers. They will mostly type their own stocks.

MX7 already had today's lists to tick names in, up to 60 stocks a run. The two indexes together are 518.

## Decisions
### One choice
**Add a whole list** has the S&P 500 and the Nasdaq-100 beside the watchlists and the groups. A run takes up to 600 stocks (`MOST_STOCKS`); the Market plan's list stays at 60. No price is invented: a stock that was not traded yet joins on its first day with prices, as before.

The answer is as optimistic as any list picked today, and the screen goes on saying so. That is what the user chose over MX7b.

### A long list is read, not refused, stock by stock
More than 60 stocks (`MANY_STOCKS`) are a whole index and not a typed list:

- A stock nobody has prices of, or with more than a week with no bar in the plan's days, is **left out and named**. A day is open when every stock trades on it, so one with a two-month hole would close those months for all the others. The hole is looked for in each plan's own days, so another period leaves out its own.
- When the price source stops in the middle, the others are still read, and then the run is **refused** with how many are missing. What was read is kept, so the next run goes on from there. A stock whose refresh failed counts as missing when its bars end a week before the others': they would read as a stock that stopped trading.
- Many stocks that join later are one line and not one each.

A typed list still refuses a stock with no prices by its name.

### Read once a day, from the first year
Hindsight reads its stocks with `BarService.research_daily`: once a day and again after a close, and not every 15 minutes. At two requests a second a whole index takes about five minutes, and a comparison after a run would have taken them again.

It also reads from the first year there is. The research universe keeps its members' bars from 2016 on (ADR 0148), and a plan from 2010 had said that such a stock joined in 2016. This was so for a single stock picked from an index since MX7, and is fixed for every list.

### No weights for a whole index
A range, weights of one's own and the best weights are for at most 60 stocks, and the form says why. A range kept on the whole account took 5 GB on 503 stocks. An even split of them, in steps of 0.01%, left 4% in cash, and a graph of hundreds of names says nothing. The equal split is beside every run anyway.

A table of more than 40 million legs is refused before it is made, whatever the list.

## What was measured
Invented prices, 518 stocks, ten years, a deposit a month and a decision each half year, on one core:

| What | Time |
|---|---|
| The search, with no limits | 0.6 s |
| With a limit on the switches, the number of stocks, a standing order, or always invested | up to 1 s |
| On the best days, half a year apart | 10 s |
| The equal split beside it, day by day (62,000 lots) | 14 s |
| The ways that know nothing | 18 s |

The map and every start run fewer periods for such a list, as they do for a slow limit.

Random prices, on which no stock is better than another, show what the ceiling of a long list is. The median of eight draws, ten years, by how many times the money grew:

| Stocks | A decision a year | Each half year |
|---|---|---|
| 10 | 30 | 118 |
| 20 | 57 | 247 |
| 100 | 258 | 1,557 |
| 500 | 615 | 8,045 |

So the most of a whole index is mostly luck that somebody would have had to know.

## The review
Seven findings, all fixed, each held by a test that fails without the fix: the range's memory; a hole before the plan's days in another period; a hole around the first deposit; a refresh that failed read as a stock that stopped; the even split's rounding; an index read again every 15 minutes; and small holdings that were named as cash. Four of them are the reasons for the decisions above.

## Consequences
- MX7b and MX8 are in the plan's "Left out". Next: MX10, the close; MX9 is optional.
- *Not done:* the Nasdaq-100 or the S&P 500 as they were on each day; weights on hundreds of stocks; reading the prices from more than one source at a time.
