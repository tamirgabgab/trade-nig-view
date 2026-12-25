# ADR 0271 — What the phase review corrected: an asset that stops trading, and small inaccuracies

- Status: Accepted (2026-12-25)
- Round: BT6 (`docs/BT_PLAN.md`, `docs/BT_REVIEW.md`). Amends ADR [0090](0090-live-paper-accounts.md),
  [0095](0095-honest-evaluation.md), [0259](0259-a-fair-yardstick-for-a-model.md), [0261](0261-one-account-of-many-assets.md),
  [0262](0262-a-robustness-check-before-an-account.md) and [0264](0264-a-trend-portfolios-paper-account.md). No `app.db`
  migration, no new dependency. Paper only.

## Context
The review of Phase BT found one state in which an account stood still for good, and places where a number was a little off
or read the wrong setting. Each changes a result or a trading rule, so the user decided on each one.

## Decision
**An asset of a trend portfolio's account that stops trading** (the user's answer: sell and go on). The account decides on the
days its assets share, so an asset with no more bars stopped it for good.

- **Stopped** is no bar for more than ten days while the others trade, the limit the board already leaves a symbol out by, and
  a provider that answered after them. A download that failed says nothing about it: the account waits, and so do a run and
  Retire by hand.
- It keeps its last price, is worth nothing in the next decision, and is sold at that price at the next open after it. The
  others share its part. Before it is sold a merger's or a bankruptcy's real price is not known, so this is an assumption.
- It stays out when its bars come back: the account is computed from its start on every run, and one that let it in again
  would no longer be the journal's.
- One note says so, and the account's page names it. An asset the universe no longer has is read from the stored bars, and a
  symbol that an account trades is not removed (409, as for a watchlist).
- **Clear the bars cache** (ADR [0129](0129-data-storage-and-memory.md)) keeps the daily bars of a symbol that stopped trading
  by the same rule, and those of an account's asset that the universe no longer has: nothing would download them again, and
  the account is computed from them on every run.
- The days waited are decided when the account goes on, as after any day with no backend.

**A saved model that a live account trades** is neither deleted nor given other rules (409 `model_in_use`): retire the account
first. The account runs its own frozen copy, but its band is walked from the saved one.

**Five inaccuracies** (the user's answer: correct all):

| What | Was | Is |
|---|---|---|
| Half a trading day in an account's record | its day's return was joined to the next one | a session of its own |
| A new account's costs and interest | the profile's costs and that day's Settings | its model's run's own, which its band is made of; a portfolio's: its costliest model's |
| The return a year after tax | over the years from the first bar to the last | over the years the CAGR reads (one bar more) |
| A Search with a trend time above a year | each window waited for the longest time any window chose, a later one's too | it waits for the longest time in the menu, as it does when it chooses |
| Long-term's shuffled copies | cut at the holdout's day, inside the row's last week | end with that week |

An account that runs keeps the costs and the interest it was frozen with. Only the count of its sessions is corrected.

**Read again on its own days.** A run of the Portfolio board keeps the holdout's first day, and a robustness check, an account
and a CSV read the run on it; when older bars moved its windows they ask for a new run.

**Left as it is** (the user's answers): a board's account gives every symbol an equal part from the first day, and a part waits
in cash until its symbol has the history, in the model's account and in holding alike. The row's detail now says from which day
half of the symbols are in. And what an account decided at the close at which its stop rule paused it still fills at the next
open, as after Pause: the texts now say so.

## Consequences
- Saved runs keep their numbers until they are run again; the corrections move them little (`docs/BT_REVIEW.md` has the numbers
  measured).
- A model that was deleted under a running account before this round has no band; the account goes on.
- A trend account's own line waits for its own longest time, and the board's Search for its menu's. They differ only for an
  asset younger than the menu's longest time.
