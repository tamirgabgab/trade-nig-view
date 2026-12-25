# ADR 0261 — One account of many assets: a trend portfolio, three ways side by side

- Status: Accepted (2026-12-25)
- Round: BT2 (`docs/BT_PLAN.md`). Builds on ADR [0050](0050-leaderboard-final-models.md) (walk forward, the holdout) and
  [0259](0259-a-fair-yardstick-for-a-model.md) (interest on idle cash, one account judged by a role). No `app.db` migration
  (a document beside the boards'), no new dependency.

## Context
Every rule of the Leaderboard trades one symbol at a time and is then judged as one account of its symbols. None of them
decides *between* assets, so none can hold more of what rises and leave what falls to cash. The user asked for that, with
the formula of "1, 3, 6 and 12 months, once a month", and for a search of how many times, which, and how often.

Before the questions, 810 combinations of times and rhythms were measured on the 20 diversified ETFs, on the days before
October 2016 only (the holdout untouched). Which rhythm was best depended on the start day as much as on the rhythm, and
the choice of a search jumped from year to year. So the plan was to show the search beside ways that choose nothing.

## Decision
**The engine** (`backtest/trend_portfolio.py`): daily bars, on the days every asset that has started trades. At the last
close of a period each asset gets the inverse of its 63-day deviation, as a share of all of them, times the share of its
trend times over which it returned more than cash. The rest is cash at BT1's rate. The orders fill at the next open and pay
their costs from the account. No cap and no smallest trade (the user's answers).

**Three ways, three rows**, on the same symbols, days and costs:

- **Fixed** is the user's formula. Nothing in the run chooses it.
- **Search** reads the form's times (5 days to 12 months at first, one to four together) and rhythms, and takes the
  point with the best in-sample Sharpe again in every window. The account is one: a new choice pays for its trades.
- **Average** is every point at once. The mean score over all sets of up to $k$ times is by symmetry the mean over the
  times, so it is one part of the capital a rhythm, each with every time, left alone after the start.

**The walk** is the Leaderboard's: windows in sample and out, 5 years and 1 at first, the last 30% of the history from one
date held out, and the top row alone run on it. The date is the longest history's, as on the other boards, so the same
symbols have the same holdout everywhere. The first decision waits until half the assets (two at least) have a year of
bars, or as many as the longest trend time; holding starts on the same day and buys each asset when it has a year of bars,
whatever times the search reads.

**The Deflated Sharpe** charges each row with what was tried to get it: **Search** with every point in every window, the
other two with one try a list of assets, summed over every run so far.

**Where:** a fifth choice in the Leaderboard, **Portfolio**, with the 20 ETFs and **Cuts risk** at first. It is not a trader
profile: the Strategy tab's and the Agents' profile stay where they were. 60% SPY and 40% IEF stands beside the rows for
information and judges nothing.

**No paper account yet** (the user's answer): the row cannot be saved as a model. That is BT4.

## What it measured, before the holdout
On the 20 ETFs up to October 2016, after costs, cash at 2%:

| Row | Return a year | Sharpe | Deepest fall | Tries | Deflated Sharpe |
|---|---|---|---|---|---|
| Fixed | 6.0% | 0.65 | −7.0% | 1 | 0.99 |
| Average | 5.4% | 0.61 | −6.7% | 1 | 0.98 |
| Search | 5.5% | 0.53 | −14.9% | 7,776 | 0.02 |
| Holding the same 20 | 7.0% | 0.40 | −42.4% | | |

Out of sample from December 2004, in 12 windows. All three cut risk by the role's rule, and none of them returned more than
holding.

## Consequences
- **The search did worse here than both ways that choose nothing,** and its Deflated Sharpe says so. The sketch before the
  questions had the three alike (0.85, 0.84 and 0.83): it paid cash each day's real short rate, 0.8% a year on those days
  against the fixed 2% here, and its walk began in July 2006. So the order of the three rests on such details. In neither
  was the search clearly better, which is why it stands beside **Average** and is not the answer by itself.
- **Fixed's Deflated Sharpe is a best case.** The run counts one try, but the formula and the form's range were set after
  the 810 combinations above were read on the same days. The board says so under its rows, always.
- It is measured on funds that exist today. The ones that closed are missing, so the past looks a little better.
- A second run on the same symbols looks at the same holdout again (ADR 0259's note holds here too).
- A list with one very long history puts the holdout before the others began; the run then says which symbol sets it.
