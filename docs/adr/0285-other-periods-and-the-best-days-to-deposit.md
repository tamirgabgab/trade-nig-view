# ADR 0285 — Hindsight over other periods, and the best days to deposit

- Status: Accepted (2026-12-28)
- Round: MX6 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 to 0284. No new dependency, no change of `app.db`, and no number of a run moves. No Claude tool reads it.

## Context
A run is one period. The user asked from the start for the same strategy over other lengths and other periods: was the answer the plan's, or the period's?

Asked before building, the user chose: the deposits **move with the start and are cut at the end**, in **the same shekels**; a click on a cell opens **a short view** beside the map; the map is painted **by a choice of two**, the gap from an equal split or the real yearly return.
To the first answer they added the optimal algorithm on each period with a comparison, and, asked what to compare, chose **the days of the deposits themselves**: when the same sums had better been put in.

## Decisions
### When to deposit: what makes it a question
A shekel in the plan may wait in cash, so for the search a deposit on the first day is never worse than the same one later. The days matter only because the money buys **on the day it comes**, which the plan's calendar may not name. So the better days are priced for money
that buys on its own day, and the plan's own dates bought so stand between, or the wait for January would be taken for the worth of the day.

$V(d)$, what a shekel bought on day $d$ leaves at the end, is one more row of the recursion's legs: each trading day of the plan against its sale dates, times the values the recursion has there (`timing.worth`). It is exact, for 20 years of days in a fraction of a second. From it:

- **each deposit on its best day until the next one comes**, as money cannot be put in before there is any;
- **all of it on the one best day** of the plan.

The calendar stays where it was: a rhythm counted from the first deposit would otherwise move every later decision with it, and the day that was priced would not be the day that is run (`Plan.counted_from`).
A sum typed in dollars is the same dollars at its new day's rate. The plan is then searched and run on the new days with its own limits. With limits, or several deposits, that is a good choice and no proof, and the screen says so; the plan's own days are a floor.

### The map and every start
`periods.py` moves the request's deposits by whole months and cuts them; a cell is **the run of its own dates**, to the agora. The map has a start a year (the newest 20, the plan's own always among them) and lengths of 1 to 20 years; every start has the plan's own length, from each month, at most 120 of them.
A start needs a price, a rate for every stock that needs one, and an index; a period refused for another reason says why on its cell. A star marks a start on which fewer stocks traded.

A plan whose search takes seconds gets fewer: a range kept on every switch day, the best weights, the best days of trade, or more than 1,000 groups of stocks (`compare.heavy`, which counted stocks and not groups until now).

The day-by-day account spent two thirds of its time on the net line, which a cell does not show: `replay(..., daily=False)` leaves it out, and a map takes about a third of the time.

### Periods that overlap
Two starts a month apart are nearly the same days. The page gives the number of separate periods by `study.effective_samples`, $(S + T)/T$, beside the spread, and says that the spread is about this history. It also says that the stocks were picked today, knowing how they did: that is MX7's question.

## What the review found
Five findings, all fixed, each held by a test that fails without the fix: the calendar that moved with the deposits; the plan's own start missing from the map when it is older than 20 years; a period still being computed after a new run took its map away; every empty cell said "no prices"; and long searches that
were not counted as long. Found while building: months with no rate or index were counted among the starts, so that the ones that could run were thinned to every third.

## How it is held
- $V(d)$ equals the whole search of one deposit on that day, to $10^{-9}$, with stocks that join and stop, both tax bases and a conversion fee.
- No sampled day leaves more than the one picked, on six invented worlds.
- Better days never leave less, under every kind of limit, and always put in the same sum.
- Each cell equals the plan asked by itself, in the engine and over the API; so does the plan's own start.
- The demo's steps 2290 to 2293 as an E2E test, and 2294 on the user's own data in the demo day.

## Consequences
- MX7 can stand on `periods.py`: the winner of one period, run in the next.
- *Not proved:* the days of several deposits together, and any days under limits.
- *Left for later:* the best days as a paint of the map.
