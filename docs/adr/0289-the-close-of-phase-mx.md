# ADR 0289 — The close of Phase MX: a learn page, a review of the whole, one demo

- Status: Accepted (2026-12-28)
- Round: MX10 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Closes ADR 0279 to 0288. No new dependency and no change of `app.db`.

## Context
The phase was built in ten steps, each reviewed by itself. What nobody had looked at was where the steps meet, and what a user has to read and to check at the end.

Asked before building, the user chose: **no Claude skill**; a learn page **with the equations and a worked example**; the 23 open manual steps **merged into one tour of about eight**; and the nightly run's failing tests **fixed in this round, in a commit of their own**.

## Decisions
### No skill
The plan had one. ADR 0279's rule is that no Claude tool reads Hindsight, so that an answer that knows the future is never mixed into a real decision. The rule and the test that holds it stay.

### The learn page
[`hindsight`](../indicators/hindsight.md) has the leg, the recursion, the bound with the losses, how each limit is searched and how sure it is, and what a rule is measured against. Its example has two stocks and three dates and is solved by hand: **the tax alone decides whether the first deposit
switches**. `test_learn_example.py` works it out as the page does, and again by the search, the replay, the ladder and the ways that know nothing, and reads the numbers off the page.

### A plan's days of decision are its own
The rhythm "With every deposit" read its days from the deposits. Three comparisons put the deposits elsewhere, and lost those days with them:

- the study fund and the account beside it each decided on their own deposits alone, so a fund with no fee and no tax could end **under** the account;
- the same sum put in at once could never switch, and lost to monthly deposits for that reason;
- the best days to deposit were priced and run without them.

`Plan.moved` puts the money in otherwise and keeps the plan's own days (`own_days`, in the place of `counted_from`). A day the money moved to buys, and is no reason to sell.

### A stock that is no longer listed
The research universe keeps the bars of a member that Yahoo no longer lists from Alpaca. Hindsight never has newer ones, so such a stock read as "could not be read now", and a whole index was refused on every run. It is now a stock that stopped trading: sold on its last day. The answer names every
stock that stops before the plan's end.

## The review
Four findings, each fixed and held by a test that fails without the fix: the days of decision in the fund, and in the deposit comparisons; a plan of the best days whose rhythm was left at "With every deposit" was compared, and described, as one that never sells; and the stock no longer listed.
Numbers change only for plans that decide with every deposit, and only in those comparisons. The run itself does not change.

`ponytail` found four names exported for nobody. `simplify` did not run: the fix took code away (one field for two needs, one test of "may it switch" in the place of four).

## The nightly run
Three tests of the Planner failed on 2026-12-28, none of Hindsight. One was the code: the Market engine raised to a power the fee factors of lots that do not exist yet, which can overflow; the value was thrown away, so no number was wrong. Two were the tests: the constant-rate model's margin
lacked the cost of a dividend bought once a month instead of every day (measured on 70,000 random cases: at most 0.64 of the new margin, and up to 266 times the old one), and a goal a few agorot above what stays is a stretch of equal amounts, not one point. The whole nightly search, run here, found
one more start whose months are three days longer than twelfths of a year.

## Consequences
- *Not done, and why:* the list is in [MX_PLAN.md](../MX_PLAN.md#left-out).
- The user checks the phase with one demo: the recorded walkthrough, the demo day, and eight steps (2317 to 2324). The 23 steps they replace are in the archive.
