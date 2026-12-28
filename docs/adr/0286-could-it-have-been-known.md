# ADR 0286 — Could it have been known: ways that do not see the future, and lists to pick stocks from

- Status: Accepted (2026-12-28)
- Round: MX7 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 to 0285. No new dependency, no change of `app.db`, and no number of a run moves. No Claude tool reads it.

## Context
The tab says what the best decisions would have left. It does not say whether anybody could have taken them. That needs ways that do not know the future on the same deposits, costs, tax and calendar, and something to tell a rule from luck.

Asked before building, the user chose: **their own list now**, with **S&P 500 and Nasdaq stocks to pick from** and **whole ETFs** beside single stocks, and a run over every stock of an index in a later round; the look-back of a rule is **a length they type**;
a random route picks **a stock or cash**; and whether money may wait in cash is **a choice, on by default**.

## Decisions
### One base: the ladder's last rung
Every way stands on `compare.on_deposits`: the plan's calendar of switches, no limits, and money that buys on the day it comes. So the equal split and the S&P 500 are the ones of the final numbers, and the most is the last rung of the ladder. On a plan that waits for January the
difference between a rule and an equal split would be the waiting.

### A way is a pick a decision
A stock, or cash, for the whole account; what is deposited until the next decision buys it too; a stock picked again is kept. A plan that never switches decides for each deposit by itself.

Two rules, fixed in advance: the stock that made the most in the look-back, and the one that made the least, in shekels with dividends. **The look-back ends the day before the decision.** The plan buys at the close, and a rule that ranks by that close would trade on a price it did not have.
A stock with no prices all along the look-back is not picked. With cash allowed and no stock up, both rules hold it. More rules, or a scan of look-backs, would find one that worked by luck.

### Random routes, exactly
What a route leaves is the search's own recursion along its picks, so 10,000 of them cost a fraction of a second (`known.leaves`), and when there are fewer than that they are **all** run. The seed is fixed: the same plan has the same answer.

They leave out what the search leaves out: losses set off, a flat fee, a least commission, whole shares. So a way's place among them, and its line on their graph, is of its sum **measured the same way** (`Way.measured`), while the table shows its account's.
The axis is logarithmic, as a route multiplies what it has.

### Does a winner go on winning
All the history of the stocks, in periods as long as the look-back that do not overlap. In each pair of neighbours: the place of the first one's winner, and loser, in the second. Chance gives each place alike, so both the number of repeats and the sum of the places have an exact
distribution, a convolution of small uniform ones, and the page shows the chance of a result at least as good. With ten yearly pairs a hint is all there is to have, and the text says so.

### Lists to pick from
`GET /planner/hindsight/lists`: today's S&P 500 (`config/research`), today's Nasdaq-100, and the app's ETFs of New York and Tel Aviv. The Nasdaq-100 is a new file, `nasdaq100_current.csv`, from Wikipedia's list of its companies (CC BY-SA, as the S&P 500's), refreshed by
`scripts/research-universe`, which refuses a page that is not the list it knows and keeps the old file. "Nasdaq" here is the Nasdaq-100 and not the exchange's 3,000 stocks. A plan still holds 60 at most.

An index's list is **today's**, so picking from it is already knowing who did well. The page says it on the list and under the answer. Undoing it needs every member as it was on each day, which is the round the user put off.

## What the review found
Five findings, all fixed, four of them held by a test that fails without the fix: money that comes too late for any purchase was in the accounts and in no random route; the lines on the graph stood at another measure than the routes'; a plan with no purchase day crashed; Enter in the picker's search ran the plan; and
the Nasdaq-100 was promised before its file was there.

## How it is held
- Each random route equals the day-by-day account of its picks, with stocks that join and stop, a conversion fee and four calendars.
- No route passes the bound; with one deposit the best of all routes **is** the search's answer.
- The rules' picks equal a scalar loop, and changing every price from a decision's own day on changes no pick up to it.
- In an invented market whose winner always repeats the rule finds the ceiling, and in one that turns every year it leaves the least of all.
- The chances equal a count over every way the places could fall.
- The demo's steps 2298 to 2301 as an E2E test, and 2302 on the user's own data in the demo day.

## Consequences
- MX7b (put off by the user): every member of an index as it was on each day, for the search, the rules and the random routes.
- *Not done:* a rule for when to deposit; rules of more than one stock.
