# ADR 0290 — The portfolio's falls, its warnings in one line, and a plan that says why

- Status: Accepted (2026-12-29)
- Round: DH0 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0172 (drawdown periods), 0191 (the value and returns), 0194 (the plan) and 0228 (the
  rules). No new dependency, no change of `app.db`, and no existing number moves.

## Context
A review of the interface found four small things on the Portfolio: its falls from a peak showed only as a strip under **Growth**, which is not the first
view; four or five lines about old prices stood over every tab; a plan with no trade always said that the portfolio was as near its targets as it gets, also when it
was far; and the Planner's Apartment tab was still called Home there.

## Decisions
### The falls are the growth's
**Value** has deposits in it, so its strip stays off (ADR 0191): money taken out would look like a loss. The falls are read on the time-weighted growth, by the backtest's
own `drawdowns.periods` and `deepest`, on every calendar day. Two things differ from a run's table:

- **A weekend at the peak is its Friday.** The growth has every day, and a weekend repeats its Friday, so "the last day at the peak" would be a Sunday.
- **The last bit is no fall:** the growth is rounded to 12 decimals first.

The benchmark's column is its return from the same peak's day to the same lowest day, not its own fall: the question is whether the portfolio fell with it.

The chat's and the MCP server's `portfolio_performance` leaves the falls out, as it does the days: what Claude reads does not change in this round.

### Only carried prices fold
A carried price is said a line a holding, and says nothing of the others. Two or more are one line that opens, with the day when it is one. Every other
warning says that a number on the screen is off (a holding at its cost, no dollar rate), so it is never folded. In the sale's dialog the line starts open.

### A plan with no trade says why
**Near** is the distance of the user's own rule (`warn_drift_pct`). Past it, the message names the group farthest from its target and the first of these that holds: trades
left out, nothing to buy, no money (by currency: that cash an account already has is not converted), less than a whole unit. The rule of the plan itself is as it
was: whether existing cash should be converted, and buy, is left to a round of its own.

## The review
Five findings, all fixed, each held by a test that fails without the fix: the demo day's new check out of its order and with no canned answer; a message that said "nothing can be bought" of the group that has too much; "less than a whole unit" where
that was not the reason (new money that stays cash, a fund that does not trade, another account's money); the benchmark's move of the first day left out of a fall that starts on it; and a transaction typed ahead that lengthened a fall into days that have not come.
