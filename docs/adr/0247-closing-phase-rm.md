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

@@REVIEW@@
## Consequences
- A year's tax can be higher than the app said before this round, in an account abroad that received dividends.
- The field numbers of Form 1324 are of one year's form. A new form needs the module's table checked.
- The interest's rate is by the currency, not by the deposit's terms: a shekel deposit linked to the index pays 25% and is the user's to
  set in Settings for all shekel interest.

## Alternatives considered
- **Interest as a dividend with no symbol**: it would have entered the losses' set-off, which the guide does not allow.
- **A country on each account** for the interest: a new column in `app.db` for one field of one form.
- **A credit computed for the tax paid abroad**: it would look like the form's own result, and the ledger lacks what decides it.
- **The fan opened for every goal at once**: seconds of work for a picture not asked for.
