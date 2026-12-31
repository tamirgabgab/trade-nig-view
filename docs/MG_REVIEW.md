# Phase MG review: what was read, what was wrong, and what is left (MG5)

> Created by MG5 (2026-12-31), the close of Phase MG (the plan: [MG_PLAN.md](MG_PLAN.md)). Rounds MG1 to MG4 (ADRs 0300 to
> 0303) were read together. In theory: there is no real mortgage behind the phase.
>
> **Severity:** high = a wrong answer in common use; medium = wrong or misleading in some loans; low = a small gap.

## In one paragraph
The fee of the law, the return from which investing wins and today's answers held against models that share no code with
them. **Four numbers of the later days and of history did not follow the rule that their own screen states;** they are corrected,
measured before and after, each with the user's approval ([ADR 0304](adr/0304-what-the-review-of-phase-mg-corrected.md)). The
example loan's answers of today did not move. The rest were sentences that said more than the numbers did, and small faults of the
screens.

## How it was read
Three reviews side by side, each with a scratch model of its own that imports none of the functions it checks:
- **The law and the engine:** every clause of the order's text ([Wikisource's](https://he.wikisource.org/), as amended in 2014)
  against the code: 12,000 random loans' fees, 3,000 refinancings, 725 whole requests, 8,400 lookups of an average rate.
- **The API, the sweeps over history, a holding's sale, and the seams** where two rounds meet: the
  same number was asked for by two routes and had to agree. 19,200 parts of fees, 124 later days, 252 rows of tracks, both
  sweeps' own days, and a sale of a holding worked out by hand.
- **The screens and the guide:** every sentence against the number beside it, stored forms, two runs at once, the keyboard, and
  the tables at 1280 and 1440.

**The two learn pages were a fourth check.** Their three payments were solved by hand first, and a scalar loop, the engine and
the printed text have to agree (`tests/unit/planner/test_learn_examples.py`).

## What was wrong

### Numbers

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 1 | high | **Now, or later** took a later day's fee by the averages for the time left today. In 123 of 1,152 rows the answer to "is it better to wait?" was the wrong one, and 486 fees were off, by ₪3,846 at the median and ₪36,228 at most | **fixed** (ADR 0304, 1) | `test_a_wait_is_the_answer_of_its_own_day` |
| 2 | medium | **Every month in history** held an unlinked variable rate for good, so a loan that loses ₪20,766 gained ₪12,968 as the start of its own day | **fixed** (ADR 0304, 2); a linked rate stays, and the screen says so (3) | `test_the_start_of_the_loans_own_day_is_todays_answer` |
| 3 | medium | **Every start in history** with the Bank of Israel's moves unticked did not start at today's rate, when a variable rate had already changed: many started at 0% | **fixed** (ADR 0304, 4) | `test_a_rate_that_changed_starts_at_todays_when_the_rates_stay` |
| 4 | low | An average typed for the fee moved the loan's own rate in **Every month in history** | **fixed** (ADR 0304, 5) | `test_an_average_typed_for_the_fee_leaves_the_loans_rate` |
| 5 | low | A variable track's last payment had a row of its own in **Now, or later**, "A rate changes" | **fixed:** a rate that has no payments left does not change | `test_mortgage_refinance.py` |
| 6 | low | A track repaid whole showed a second "bank's way" with the same sum | **fixed:** there is a choice only where a part is repaid | `test_mortgage.py` |

### Screens

| # | Severity | What | Now | Checked by |
|---|---|---|---|---|
| 7 | medium | Worlds drawn while another run was on its way landed over the new answer | **fixed:** not drawn until it ends | `PlannerMortgage.test.tsx` |
| 8 | medium | Average rates typed for one track stayed when another one was picked as the repaid one, or the track was removed | **fixed:** they go with their track | `PlannerMortgage.test.tsx` |
| 9 | medium | A balloon or a grace replaced by "the same kind" became a loan of equal payments, and nothing said so | **fixed:** said under the offer | `PlannerMortgage.test.tsx` |
| 10 | low | Refinanced on the day a rate changes, today's row of the later days said "—" | **fixed** | `test_mortgage_refinance.py`, `PlannerMortgage.test.tsx` |
| 11 | low | The last column of two tables was cut at 1280, until scrolled | **fixed:** a long name wraps | measured at 1280 and 1440 |
| 12 | low | After **Run every month** the keyboard was sent to the top of the page; three folds had one name | **fixed** | `PlannerMortgage.test.tsx` |

### Sentences that the numbers contradicted
"₪60 is paid for each" beside a fee of ₪0; "the days the law makes cheaper" beside a fee that rises from ₪60 to ₪120; an offer
below the average as the only thing that gains, which holds for a fixed track alone; "the rate is not fixed ahead" on the day a
rate changes; "in today's value" of a refinancing on a later day; "since 2013" of averages that start in 2011 for linked loans; and
"gained less than −₪633.02". All are reworded, on the screen and in the guide. The guide's chapter is in the screen's order, shorter,
and points to the learn pages.

## Checked and right
- **The fee:** no difference on 12,000 random loans in every clause, kind of track, way of repaying and way of charging (at most
  8e-14 of what is repaid). The identity $G = dF - ₪60$, the month the fee is back and the return that decides hold too.
- **What the rounds agreed on:** the parts of the fee are the same when a track is repaid whole and when it is refinanced; a later day
  is **Refinance** run on that day (within ₪2.02 on ₪1,000,000: prices rise by the day until the day asked for, and by the month
  after it); a row of the tracks' table is that track run alone; the fee of a start with today's rates is the tab's, for eight kinds
  of loan; and a sale of a holding agrees with its lots and its tax by hand, with a gain, with a loss and with too few units.
- **Safety:** the 80 tables of `app.db` were the same before and after every route, and no Claude tool or skill names one of them.
- **Edge cases:** some forty on the four routes and 400 random loans, with no server error and no missing number.
- Forms stored before the last round, a retry after every error, a cancel, a switch of modes, a track removed after a run,
  **Undo**, and a holding with a gain, a loss and too few units.

## Known limits, left as they are
- **It was not compared with a bank's own statement.** There is no loan behind it. The supervisor's instructions to the banks
  on the discounting (section 9(a)) were not found.
- **Our readings of the order** ([ADR 0300](adr/0300-the-early-repayment-fee-and-the-bar.md), [ADR 0303](adr/0303-refinance-the-mortgage.md)): the condition of 3(4) is the lower of two results, and for a rate that
  changes it is taken at its last change; a discounting below 0 is set off against the other parts, whole; each track is a loan
  of its own; ₪60 is the order's sum, and section 9(b) lets the supervisor raise it.
- **A variable track's refinancing** is counted to the last payment as if no rate moves, while its fee counts to the next change
  alone. So it may show a gain that a move of the rates takes back; the screen says so.
- **A CPI-linked variable rate moves with the Bank of Israel's** in the table of tracks and in a refinancing's answer (the user's
  decision), and stays in both sweeps. Over five years its published average moved by 0.04 points for each point. The screens say so.
- **The early-repayment percent typed in Apartment, Withdraw and Net worth stays typed** (the user's decision), with a line that
  points to the law's fee.
- **The rate that pays is looked for up to 100% a year.** A loan of one month in place of thirty years may gain at more.
- **A loan of one's own whose grace is longer than a sweep's length** has no start of that length; the table says why.
- **On a later day an offer at the average keeps today's rate** (ADR 0304, 1). The average for the time left then may be lower,
  and waiting is worth more than its row says: with ₪1,000,000 left for 23 years, ₪47,302 and not ₪42,065. Pick that day as the
  day of the refinancing to see it.
- **The averages start in 2013 (linked: 2011),** so the sweep of refinancings holds only a few separate loans.
