# ADR 0284 — Hindsight's comparisons: one thing changed at a time, and a ladder that holds

- Status: Accepted (2026-12-27)
- Round: MX5 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 to 0283. No new dependency, no change of `app.db`, and no number of a run moves. No Claude tool reads it.

## Context
A run says what the best route would have left. It does not say what that is made of: how much of it is knowing the best stock, how much is switching, how much the month one decides in, and what the tax, the commissions and the limits take.

Asked before building, the user chose: each comparison **on its own click**, so Run stays fast; every rung of the ladder buys **on each deposit's own day**, with the plan and the S&P 500 beside the ladder and not in it; what an input costs is a
**new search without it**, with the route's change said and a note that the differences do not add up; and the ways to deposit take **the total and the period from the form**, with the yearly return beside the profit. They also asked to see the deposits before a run.

## Decisions
### The ladder stands on the deposits' days
The plan of the phase said the ladder is "nested by definition". It is not: an equal split buys on every deposit's day, and a plan that waits for January keeps its deposits in cash until then, so the best route can end under an equal split. A
difference between the two would mix what was known with how long the money waited. So every rung buys on each deposit's day, with no limits and no holding times: an equal split, the one best stock, the best stock for each deposit, and
switches on the plan's calendar. From the third on each allows all that the one before it did.

It is still not nested by the search alone, as the search leaves out the losses set off and the replay counts them. What the rung before left is therefore a floor: where the search did worse, the earlier account is kept.

The one exception is the one best stock. It is not a wider choice than an equal split but another one: a split goes on with a stock that joins later, and one stock cannot. It may add less than nothing, and the page says so when it does.

### How often, and in which month
Both rhythms at every 24, 12, 6, 3 and 1 months from every calendar month there is, with switches and with nothing ever sold: 68 runs, 15 to 60 seconds. A plan that also decides on the deposits' days goes on doing so. The table gives the best, the middle and the worst month:
their distance is luck, and says how little the best one means.

Some searches try plan after plan and take seconds each (the best weights, a range kept on every switch day, a few of more than 20 stocks). Those run from the plan's own month only. A plan of the best days has no months; its spacing changes instead.

### What an input costs
The plan again without it: each fee, whole shares, the tax, each limit, all the costs together, and the dollar. The plan's own route is still allowed without a cost or a limit, so it is a floor. Two rows have none: a standing order is other days to buy on and not a limit, and the
dollar moves both ways. Without its moves the dollar stays **at the first day's rate**, for the stocks, the deposits typed in dollars and a least commission.

"Another route" is said when a day buys another stock, keeps it until another day, or splits its money otherwise by more than half a percent (and more with whole shares, by what rounding alone can move).

### The same sum, another way
Once on the first day, or evenly every 1, 3, 6 or 12 months until the end; a way with one deposit only is the first one again and is left out. Money that is in early is longer in the market, so the profit always favours it; the yearly return stands beside it.

### A job each, of the run on screen
`POST /planner/hindsight/compare` takes the run's own request and `of`; each of the four is a job kind of its own, so they do not stop each other. The page sends the run's last day as the end, or a new price would compare two plans. A new run clears them and stops the one that is going.

`POST /planner/hindsight/deposits` gives every deposit of a form before a run, by the code the run uses, until today at the latest.

## What the review found
Six findings, all fixed, each held by a test that fails without the fix: the rhythms dropped a plan's "buy with every deposit", and showed the idle money as the month's effect; another split of the same stocks was called the same route; the dollar's row set the rate to 1, which made a
$5 least commission ₪5; dollar deposits into shekel stocks had no dollar row; the deposits were drawn past the last day a run can have; and four buttons had no entry in the guide.

## How it is held
- The ladder never goes down in six invented worlds, with stocks that join and stop, whatever the plan's rhythm and limits.
- Every rhythm and month equals the plan asked by itself, to $10^{-12}$; the run's own row is among them.
- No cost or limit removed leaves less, in 20 plans; the bare plan pays none.
- Every way to deposit puts in the same sum.
- The demo's steps 2281 to 2285 as an E2E test, and 2286 on the user's own data in the demo day.

## Consequences
- MX6 can ask the same comparisons over other periods: each is a plan and a list of rows.
- *Left for later:* the rhythms of a heavy plan from every month (minutes), and a graph of the rhythms side by side.
