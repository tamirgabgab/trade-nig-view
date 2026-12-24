# ADR 0247 — Closing Phase RM: interest, Form 1324, the way to a goal, and the review

- Status: Accepted (2026-12-23)
- Round: RM11 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0194 (the ledger's tax years), ADR 0225 (the tax papers) and ADR 0244 (the
  goals). `app.db` stays at schema version 18. No new dependency, no Claude tool.

## Context
RM0 to RM10 built the decisions on the real portfolio. Three things were left open on the way: Form 1324 (income from abroad) beside
Form 1325, what a goal's odds look like before its day, and a failure when an account is deleted in the middle of a request. The
user picked the three into the closing round, beside a review of the whole phase, one new learn page and one short demo. The
twelve answers are in the plan.

## Decision
### Interest on cash
- **A kind of its own** in the ledger, `interest`: gross and tax withheld, typed or from a CSV, with no symbol. In a file, a row of
  interest with a negative amount is interest paid, and is a fee. A bond's coupon is not told apart from it.
- **Its tax** is 25% in dollars and 15% in shekels (Settings › Tax): a deposit in a foreign currency counts as linked to it. What was
  withheld comes off it. **No loss is set against it**: the guide allows one against interest from securities only.
- **Its place in the year**: `TaxYear.interest`, inside the capital income the surtax stands on, and in what is still owed.

### What an account abroad still owes
- **`TaxYear.owed`** is Israel's part of what an account with no Israeli tax withheld received: a dividend from an issuer abroad at the
  dividend rate less what was withheld there and never below 0, and interest at its rate the same way.
- **This corrects two errors.** Before, such a dividend was never charged Israel's part, and a loss set against it gave back a tax that
  had not been paid. The year's tax is now the tax on sales, plus what is owed, less the refund, plus the surtax, and the refund
  counts only the dividends whose tax was withheld in Israel. A year with a dividend taxed abroad below 25% shows more tax than before.

### Form 1324
- **The year's income from abroad by the form's lines** (`ledger/form1324.py`), for the accounts of ADR 0225 and no others: dividends (462,
  431), interest by its rate (460, 451, 457 and 453 with 412, 428, 417 and 415) and the total of the sales (439, 422). The dividends and
  the sales by the issuer's country; the interest's country is left for the user. The field numbers are the 2025 form's, read
  from it, and the screen says so.
- **Income is after set-offs**, so a line shows the gross, the loss set against it and the income. The lines tie to the year.
- **No credit is computed** for the tax paid abroad: it needs the broker's certificate and the unused credits of earlier years.

### The way to a goal
- **`goals.path`** stops the same 2,000 worlds after each of at most 24 steps from today to the day, and sells everything then by the
  same rules: the middle, and the ends of the lowest and the highest tenth. Its last point is the table's row, which a test and
  the demo day hold it to.
- **Drawn on a button**, by history or cautious, and computed only then (`GET /ledger/goals/{id}/path`).
- An employer's tranche is a capital gain from the day its 24 months end, so the way has each day's own tax.

### One read of the accounts
- `Today` holds the accounts, their terms and whether each has Israeli tax withheld, read once with the transactions. A request
  that began before an account was deleted answers for the state it read, and does not fail.

### The learn page and the notes
- **One new page**, *Goals and the employer's shares*, with every number of its example computed by the app's code in a test.
- **The notes of the Portfolio page** are about two lines each. Every warning and number of a run stayed; the rest is in the guide.

### The review of the phase
Four tracks (the tax; risk and stress; decisions, costs and rules; the employer and the goals)
and the seams between them, each a `code-review` at high over the code as it stands: 52 findings. 50 are fixed, with a test
wherever something computes or acts (four needed only a sentence in the app and the guide). One was no defect: an employer's
symbol always reads as the ledger's, since only indexes, futures and currencies have another name on screen. One is a
question of law, open below. The code review of the round's own changes found five more, and one over those fixes four, three
of them in a rule it then put back (below); all are fixed. What moved a number, by the user's answer fixed and told:

| What | Before | Now |
|---|---|---|
| A goal's odds (65 months of history, 10 years, a cautious 1%) | 37.6% by history, 36.9% cautious | 22.9% and 22.1% |
| The return of a day that took nearly everything out | −96.7% | −62.7% |
| The day's VaR beside a holding whose prices stopped | 3.50% | 3.20%, and it is named |
| The same beside prices typed once a week | 2.72% | 1.28%, and it is named |
| SPY alone, when the average loses the amount already | +5.66% | 0, no move is needed |
| Decisions after tax, with interest in a fund kept by its balances | 375,988.50 | 376,870.00 |
| "Tax on sales" of a year with interest only | ₪1,000 | ₪0 |
| A dividend in shekels from abroad with nothing withheld | ₪0 owed | ₪250 of ₪1,000 |
| The day's return of a fund of ₪100, its basket up 10%, with ₪90 taken out | +10% | +1%; ₪11 are left in both |
| The tax in Decisions' after-tax line, with $9,000 of interest typed for tomorrow | ₪8,816 | ₪1,211 |

- **A world's months join in a circle.** Blocks that could not pass the last month drew the first and the newest months less than the
  others, so the worlds grew by another average than the screen says. The gap shrinks with the history: about 2.6 points a year at 60
  months, 0.5 at 312. The Planner's block draw has the same rule and was not touched.
- **A day's money in is at its start, its money out at its end.** This replaces ADR 0191's rule of both at the start, which left almost
  nothing to divide by on a day that took almost everything out. The same money in the index and the portfolio left untouched count it
  the same way (100 in the index, 50 out on a day of +2%, was a gap of −1.92% against the index itself).
- **A fund that follows a basket keeps ADR 0191's order**, both flows at the day's start. With the withdrawal at its end, money moved
  from one fund to another earned the day twice, and a fund taken out whole kept the day's move for good, below 0 on a day of a fall.
  The price is the fund's return on a day of a withdrawal W: $r\,(1 - W/V_{t-1})$ and not the basket's r. The next balance typed puts
  the value right, but that day stays in the chained return: a tenth of the portfolio taken out on a day of 1% is 0.1 of a point.
- **A split and a price are in the same terms.** A typed price counts the splits up to its own day, a bar those up to the day it was
  read, and a split typed ahead waits for its day. A typed price keeps the splits it was put in the terms of, each on the day the
  account itself booked it (a row of the same ratio within a week), so one that sold before the split keeps its past too.
- **The day's VaR holds only what moves by the day**: typed prices and stopped ones are left out and named.
- **The plan where no Israeli tax is withheld** keeps the tax in cash for the year, instead of taking it out at the sale and changing
  dollars for it.
- **Losses of one day are matched with what was bought again by their size**, the largest a unit first. By the order of typing, two
  ways to type the same day gave ₪25 or ₪2,000 at risk.
- **A row dated ahead of today** is in no decision, after tax included, no value and no list of expected dividends. A day before
  1900 is refused, since a year typed as `0202` made every day since then one of the ledger's.

### Not changed, for the user to decide (decided on 2026-12-24: the whole of it, ADR 0250)
- **The credit for tax withheld abroad after a set-off.** When a loss is set against part of a dividend taxed abroad below 25%, the
  app credits the same part of the foreign tax. By another reading of sections 199, 200 and 204(b) of the Ordinance the whole of it is
  credited against what is left: of a ₪10,000 dividend with ₪1,500 withheld and a ₪4,000 loss from abroad, ₪600 is owed by the first
  and ₪0 by the second. The app kept the reading that shows more tax until ADR 0250, where it is a choice in Settings › Tax.

## Consequences
- A year's tax can be higher than the app said before this round, in an account abroad that received dividends.
- A goal shows lower odds than in RM10, the more so the shorter the history.
- The field numbers of Form 1324 are of one year's form. A new form needs the module's table checked.
- The interest's rate is by the currency, not by the deposit's terms: a shekel deposit linked to the index pays 25% and is the user's to
  set in Settings for all shekel interest.

## Alternatives considered
- **Interest as a dividend with no symbol**: it would have entered the losses' set-off, which the guide does not allow.
- **A country on each account** for the interest: a new column in `app.db` for one field of one form.
- **A credit computed for the tax paid abroad**: it would look like the form's own result, and the ledger lacks what decides it.
- **The fan opened for every goal at once**: seconds of work for a picture not asked for.
