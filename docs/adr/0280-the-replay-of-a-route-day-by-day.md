# ADR 0280 — The replay: an account run day by day on the route

- Status: Accepted (2026-12-27)
- Round: MX2 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 (the search), 0216 (the order of losses), 0096 (the tax by the law) and
  0019 (the market account). No screen yet, no new dependency, no change of `app.db`, of the settings, of the API or of any existing number; no
  Claude tool.

## Context
The search (ADR 0279) prices a purchase and its sale with one formula. That is what makes it fast, and it leaves out whatever ties one shekel to the
others: a flat monthly fee, a least commission, whole shares, losses set against gains. The screen also needs what the search never has: the money on
every day, a row for every purchase and sale, and where every shekel went.

Asked before building, the user chose: no least commission at first, with a field for one in the stock's currency; parts of a share, with a switch for
whole ones; units sold **first in, first out**; the flat monthly fee out of cash first and then out of the stocks.

## Decisions
### A second implementation, which checks the first
`replay.py` walks the calendar with units, lots and a tax year. It shares no formula with the search, only the law's own functions
(`capital_gains.settle`, `taxable`, `first_in`). Where the search leaves nothing out the two must be one number to 1e-9 (`agrees`). Where it does leave
something out, the replay's number is the one shown, and the search's sum is its bound.

It paid for itself at once. The two disagreed on the law's base and on the real one: the search sold its cash and bought it back on a deposit's day,
only to use a small fall of the CPI. Cash now waits for a purchase or for the end. That in turn broke a step of the bound's proof, so a loss given
back is now worth what the shekel could have grown to in cash (`route.py`). All 240 plans of ADR 0279 are still exact.

### The order of a day
Dividends, deposits, sales, purchases, a month's end, a year's end. A sale and the purchase after it are on one close. The fees of a month's end come after the
day's trades, so a plan that ends on that day does not pay them.

### The tax
- **Every sale pays its own tax, and the year is settled at once.** What the year's losses save comes back on the day they are made, never before. A dividend or
  a gain later in the year can make some of it owed again; it is paid from the day's money, and then as a fee is.
- **The unused loss** is carried to later years, by the loss rules the plan has.
- **A tax that is more than the whole account** goes unpaid, and the steps say so.

### The fees
- **Fee sales are the Market plan's**: no commission, and their gain is taxed when the rest of the lot is sold. That keeps an equal split the same number in both.
- **With whole shares a fee is a plain sale** of the largest holding, of as many shares as cover the fee, the commission and the tax. The rest waits in cash and
  pays the next months. A holding whose sale would bring nothing stays.
- **A fee larger than what is left** sells everything and takes what there is.

### Whole shares
What does not buy a share waits in cash for the next purchase, and so do the dividends. The search reinvests dividends at once, so its sum is **no bound** for
whole shares, and nothing says it is. A share is today's: before a split the price is per today's share.

### The net line, and a name for every shekel
- **The net line** of a day is what would be in hand had the plan ended there: after commissions, conversion and tax. `before` is the same before that day's
  deposit; the profit between deposits (MX3b) and the time-weighted return need it.
- **Twelve steps** (price, dollar, dividends, what cash earned, each fee, each tax, what the losses saved) by stock. The deposits and the steps add up to the final
  sum, by construction and by a test.

### The final numbers
`summary.py`: the final sum, the profit, the sum in shekels of the first day and before tax; **the equivalent yearly return** (`xirr`), after inflation, before tax and
before every cost; the time-weighted return; the deepest fall with its dates; the best and the worst whole year; the months with a gain; purchases, sales, how
long a stock was held, the share of the time in cash, and the stock that made the most. Falls and years are read on the growth of one shekel, or a deposit would
hide a fall.

## What the review found
Eleven findings, all fixed, each with a test: six in accounts that a flat fee empties or that hold whole shares, two in the summary's years, and three kinds of orders the
search never gives but the replay accepted (dollars into cash, dollars into a shekel stock, more than the money in hand), which are refused now. A random search
written after them found one more: a refund lost when the plan ended with nothing left to sell.

## How it is held
- Cases worked by hand for each fee, whole shares, losses, a loss from abroad and an emptied account.
- An equal split is `run_market` to rounding, with the flat fee and losing lots.
- The search, on random plans over the four tax bases; the replay is never above its bound.
- The net line of a day is the plan ended on that day, on random plans with every cost, a third of them emptied by the fee.
- 23 faults put in the code on purpose, each caught by a test. The first tests missed seven of the first 22, and were added to.

## Consequences
- 60 stocks over 30 years take about 1.6 s, most of it the net line, against 0.3 s for the search. A budget is checked nightly.
- The route is still the search's. With a large flat fee or whole shares, another route could leave more than this one; the bound says by how much at most, except
  with whole shares.
- *Not chosen:* the units the seller picks (the user kept first in, first out); a commission on the Market plan's fee sales; the surtax (MX9).
