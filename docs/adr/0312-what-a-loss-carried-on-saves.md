# ADR 0312 — What a loss carried on saves, the surtax in it; and what the review of Phase TX corrected

- Status: Accepted (2027-01-01)
- Round: TX4, the review of Phase TX ([TX_REVIEW.md](../TX_REVIEW.md)). Corrects ADR 0310 §3 and ADR 0311 §2. By the user's answer for this round
  ([TX_PLAN.md](../TX_PLAN.md#the-answers-for-tx4)): an amount that contradicts the law or what the screen itself says is corrected at once and
  reported with its before and after. No change of `app.db`, no new dependency.

## 1. The second end of Now, or wait counts the surtax
**Before.** A loss that its year does not use was worth the gains' rate, 25 %, once later gains use it, whatever income was typed.
Section 121B adds 3 % to what passes the yearly threshold, and 2 % more to capital income that passes it alone, so a gain that such a loss covers would have paid more.
The same page counted the surtax in what the loss saves today, so the two sides were not by one rule.

**Now.** $W_1 = W_0 + S(L_\text{later} - L_\text{now})$, where $S(L)$ is the tax that a gain of $L$ adds to next year by the engine
itself (`Taxed.added`): the gains' rate, and the surtax with next year's income of Settings › Tax. "Just enough" gains is the one size that needs
no guess. $S(-L) = -S(L)$.

| A sale in 2026; 100,000 of gains this year; 100 units that cost ₪60,000, at ₪200; yearly income | Waiting is worth, no later gain | With later gains, before | With later gains, now | The price for it, before | now |
|---|---|---|---|---|---|
| not typed | −₪10,000.00 | ₪0.00 | ₪0.00 | ₪200.00 | ₪200.00 |
| ₪600,000 | −₪10,000.00 | ₪0.00 | ₪0.00 | ₪200.00 | ₪200.00 |
| ₪700,000 | −₪11,200.00 | −₪1,200.00 | −₪646.80 | ₪216.00 | ₪208.98 |
| ₪900,000 | −₪11,200.00 | −₪1,200.00 | ₪0.00 | ₪216.00 | ₪200.00 |

- **What moved:** the second amount of **Waiting is worth** and the price for it in **Both sides**, only for a loss, and only when a yearly income
  near or above the threshold is typed. The first amount, its price and every number of every other page are as they were.
- **Checked** against the tax of two whole years, with the gains in the second (`test_later_gains_save_what_they_would_have_paid`).

## 2. The two amounts are cases, not bounds
ADR 0311 and the code said that the truth is between them. It is not always:
- larger gains can pass a threshold of the surtax that "just enough" does not;
- a loss sold in January is set against the **dividends** of that year too (section 92(a)(4)), and one carried on is not (92(b)). With a
  year that has nothing left to set the loss against, and dividends next year, waiting is worth more than both.

Next year's dividends are not known, so they stay out of the amounts, as in Simulate sale. The page, the guide and the learn page now say so, and a holding whose only change is through
them is not in the table. For the same reason "Doing nothing costs between ₪0 and…" is now "at most".

## 3. What only a yearly return does can cost more
ADR 0310 gave one cause for a line above 0. There is another, with Israeli securities alone: the bank's account has a loss of 4,000 and dividends of 4,000,
whose ₪1,000 it returns; the other account has a gain of 6,000, and 5,000 came into the year. Section 92(a)(1) sets the year's loss
"first" against its gains, so together it meets the gain of 6,000 and returns nothing of the dividends: the line is +₪750. The amounts are right and did not move. The claim, and the property that
held it in the tests, were wrong.

The line is called **Only in a yearly return** and not "Between the accounts": with one account it is the loss of earlier years, which the bank does not know.

## 4. Sentences that were not true
Listed in [TX_REVIEW.md](../TX_REVIEW.md), each with what it said. None of them moves an amount.

## Not changed
- No day of `tax_dates.py` moved: what the review says of Europe's 31 December, of Friday in Tel Aviv and of a few suffixes rests on search summaries, as the exchanges'
  pages are not reachable from the cloud. It is in the review as not verified.
- The order of the set-off, in the shared engine, is section 92's own.
