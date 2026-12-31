# ADR 0303 — Refinancing the mortgage: what the fee leaves of a lower rate

- Status: Accepted (2026-12-31)
- Round: MG4 of Phase MG ([MG_PLAN.md](../MG_PLAN.md)). Builds on ADR 0300 (the fee), 0301 (the Mortgage tab) and 0302 (a loan moved in time). No change of `app.db`, no new dependency, no trade and nothing written.
  No number of another screen moves.

## Context
A bank offers a lower rate. The old loan has to be repaid for it, and the fee of that is what the bank loses by the lower rates. The question is what is left.

The user chose (2026-12-31): the tracks that are marked, each with its own offer, a row for each and one for all; the same kind at first, another can be picked; the gain in the value of the day, by the average rate of new
mortgages; the fee in cash at first, with a switch to add it to the loan; one field for all the other costs, ₪0 at first; waiting at rates that do not move, with how much the offer may rise until then; a sweep over history;
and offers that open on today's average.

## Decisions
### The gain
- $G = \sum_k (o_k - w_k) D_k - c$: the old payments less the new, each discounted by the average rate of new mortgages for the time the old track has left ($D_k$, in real terms for a linked one), less the fee and the other
  costs. For a fixed track it is the rate the law discounts the fee by, so the two are measured by one price of money; a variable one's fee takes the average until its next change.
- **So a fall of the rates alone gives only the reduction.** At the average rate, $G = dF - ₪60$, with $F$ the fee's discounting and $d$ its reduction (0, then 20% after three years, 30% after five). It holds for a fixed
  track whose own rate was not above the average at the grant for the time that is left. A variable rate's fee is counted to its next change alone and its gain to the last payment, as if no rate moves, so it may gain or lose more. Everything else is the offer against the average, and the screen shows the two apart.
- One kind replaced by another is discounted by the old track's rate too. Its payments then rest on the Bank of Israel rate and the inflation typed, and the answer says so.
- **An example**, asserted in the tests: ₪333,000 at a fixed 4.80%, 240 months left, taken 48 months ago, an average rate of 4.00% now. The discounting is ₪23,617 and the fee ₪18,954.

  | New rate | Gained | What was paid is back after |
  |---|---|---|
  | 4.25% | −₪2,620 | never |
  | 4.00% (the average) | ₪4,663 | 176 months |
  | 3.80% | ₪10,426 | 132 months |
  | 3.50% | ₪18,962 | 97 months |

  It pays below 4.16%, and below 4.15% with the fee in the loan. The months are of payments in the value of the day, so they are later than plain sums divided by the monthly saving would say.

### Each track is a loan of its own
- The order speaks of "the loan" and never of tracks. Here every track pays its own ₪60, and a track below the average rate, whose discounting is negative, does not lower another's fee. It is the dearer reading. The screen says so,
  and that the bank's own statement decides.
- No part for a missing notice when the same bank lends again (section 3(2)(a)): the box is "Ten days' notice given, or the same bank lends".
- The other costs are paid once, and split between the tracks by what is left of them, so the tracks' gains add up to the whole one.

### Offers
- An offer opens on the average of the last month published: of a fixed rate for its term, of a variable one for the time between its changes, and for prime "up to a year". The Bank of Israel publishes effective rates, and an
  offer is a nominal one; prime's is a spread above the prime rate **of the month that was averaged**, not of today.
- The rate that decides is a spread too, where the offer is prime. It is found by bisection, as the gain falls with the rate.

### Now, or later
- The later days are the ones the law makes cheaper: three and five years after the grant, and the next change of a rate that pays discounting, when it is ₪60 alone. Until then both ways pay the old track, so $G$ of that day is
  brought back by $D$.
- The offers and the averages are today's. The last column is by how many points every offer may rise until then before waiting leaves less. When the average rises as well the fee falls, so it may rise further; that is a note
  and not a second table.

### Every month since 2013
- A track like the marked one is taken in every month with averages (linked ones since 2011) and refinanced after 1 to 10 years. Its rate is the average of the day it was set and the offer's the average of the day of the
  refinancing, each with today's margin. As much is owed as today.
- Each start is as it was known on its day: the Bank of Israel rate stays after it and prices rise evenly. So a start of last year runs too, unlike the repayment's (ADR 0302), which needs the loan to have ended.
- The histogram is split by whether the average rate fell since, as the fee's discounting turns on it.
- There are some thirteen years of averages: about three separate loans refinanced after four years. The screen says it beside the histogram.
- `POST /api/planner/mortgage/refinance/history` takes one to two seconds, so it is a plain request behind a button, not a job.

### The screen
- The Mortgage tab has two modes, **Repay or invest** and **Refinance**, over the same loan and the same years ahead. An offer is kept with its track. Each mode keeps its last answer, and a sweep that runs goes on in the other.
- The Planner reads nothing of the ledger for it, and no Claude tool has it.

## Tests
- Two payments left, by hand; every kind of track into every kind of offer against a scalar model of each payment and its discount; the identity $G = dF - ₪60$ at the average, on random tracks; $G = 0$ at the rate that decides;
  the month from which what was paid stays covered; and the example above with a year of waiting.
- The average offer by the time its rate holds, a start of the sweep by hand, and every month of the averages as a start.
- `e2e/demo-mg.spec.ts` (steps 2400 to 2405) and the demo day's 2409 on the real averages.

## Left out
A set-off between tracks as one loan; offers read from a bank; refinancing more than once; the insurance of the mortgage.
