# ADR 0304 — What the review of Phase MG corrected

- Status: Accepted (2026-12-31)
- Round: MG5, the close of Phase MG ([MG_PLAN.md](../MG_PLAN.md), [MG_REVIEW.md](../MG_REVIEW.md)). Amends ADR 0302 (the
  repayment over history) and ADR 0303 (refinancing). No change of `app.db`, no new dependency.

## Context
Rounds MG1 to MG4 were read together against the order's text and against scratch models that share no code with them. The
fee, the bar and today's answers held. Four numbers of the later days and of history did not follow the rule that their own
screen states. Each was measured before and after, and the user approved each one.

## Decisions
### 1. A later day's fee is by the time left on that day (Now, or later)
- The order takes both averages for the time left **on the day of the repayment** (section 7(a), ADR 0300). The table took
  today's averages for the time left today. The averages are published in steps of the time left, so a loan that passes a step
  while it waits got the wrong pair, and the wrong price of money with it.
- Now each later day takes the averages of its own time left, still today's published ones, as the table says that the rates
  stay. The offers stay the ones on the screen (ADR 0303), and **The offers may rise by** is counted from them. So a row is
  what **Refinance** gives when it is run on that day with the same offers typed.
- Measured, ₪1,000,000 fixed at 5.6% for 23 years, taken 34 months ago, waiting two months: the fee ₪22,864 in place of
  ₪13,054, the gain ₪42,065 in place of ₪51,455, beside ₪49,173 now. So waiting is not better. On 1,152 rows of ordinary fixed
  loans refinanced at the average, 123 changed which one is better, and 486 fees moved, by ₪3,846 at the median and ₪36,228 at
  most. The example loan of the screen does not move, and no answer of today does.
- **An offer at today's average is not priced again for the shorter time.** It was tried and taken back: the gain and the rise
  then start from a rate that the screen does not show. Where the average for the shorter time is lower, waiting is worth more
  than its row says.

### 2. An unlinked variable rate still changes in history (Every month in history)
- The answer of the tab changes a variable rate at its next change by the Bank of Israel's move since it was set. The sweep held
  it for good, so one loan had two answers: a loss of ₪20,766 and, as the start of its own day, a gain of ₪12,968.
- Now the sweep gives the Bank of Israel rate of the day the rate was set until the refinancing, and the one of that day after
  it. The start of the loan's own day is the answer of the tab, to the agora. With the example's third amount at 5% unlinked, taken
  at the end of 2023, 79 of 129 starts gained after three years in place of 52. Fixed loans do not move.

### 3. A linked variable rate stays in history, and the screen says so
- ADR 0302 holds a linked rate as it is, as it is a real one. The table of tracks and the answer of the tab move it by the
  Bank of Israel's (the user's decision, with a note).
- Measured on the published averages of every five years since August 2011 (125 of them, which overlap): the average linked rate
  for up to five years moved by **0.04 points for each point** of the Bank of Israel rate. The unlinked one moved by 0.31.
- So no number moves. The sweep's assumptions say that it differs from the answer above, and the notes give the number.
  `test_a_linked_average_hardly_moves_with_the_bank_of_israel_rate` holds it to the data.

### 4. Today's rate is today's (Every start in history, with the Bank of Israel's moves unticked)
- "Every loan starts at today's rates" was not so for an unlinked variable rate that had already changed: it started at the rate
  of its first period plus the moves of the start's own years, often 0%. Now it is today's rate on the start's day, and the fee of
  each start is the one the tab shows. Later changes still move by the Bank of Israel's of those years.
- Measured on a loan taken at the end of 2020 at 2.5%, ten years: the median return needed 6.73% in place of 0.00%.

### 5. An average typed for the fee is of the fee alone (Every month in history)
- The average at the grant that can be typed is for the time that is left. The sweep also took the loan's margin above the average
  from it, which is for the loan's whole term. So typing the published number moved the loan's rate from 4.80% to 4.886%.
- Now the margin is from the published average of the day, and from the typed one only when none was published.

## Also corrected, no number moved
A track that ends on the day of the repayment is no longer said to end "before" it. A sweep that no start can run gives the
reason of the shortest length the loan can have, and not a grace longer than five years.

## Tests
`test_a_wait_is_the_answer_of_its_own_day`, `test_the_start_of_the_loans_own_day_is_todays_answer`,
`test_an_average_typed_for_the_fee_leaves_the_loans_rate` and `test_a_rate_that_changed_starts_at_todays_when_the_rates_stay`
compare two routes to one number, so a change of one alone fails. Each failed on the code before it.
