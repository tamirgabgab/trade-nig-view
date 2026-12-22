# ADR 0225 — The papers of sales with no tax withheld

- Status: Accepted (2026-12-22)
- Round: RM3 of Phase RM ([RM_PLAN.md](../RM_PLAN.md), "Answers (2026-12-22, before RM3)"). Extends ADR 0194 (the tax by
  year), 0216 (a year's losses) and 0222 (a loss bought back). `app.db` goes to version 12. **Moves numbers:** the tax of
  a shekel holding, by the CPI's new rule below; dollar holdings do not move.

## Context
An Israeli bank withholds the tax of a sale. A broker abroad does not, and the user reports the sale: once a half-year
with an advance (section 91(d) of the Income Tax Ordinance), and once a year on Form 1325. The ledger already holds what
both need. Next date: 31 January 2027, for the sales of July to December 2026.

What was read, and what it changed in the plan:
- Section 91(d) binds a seller who must file a yearly return under section 131. The screen says it as a condition, since
  the app cannot know it.
- **The half-year report is five amounts** (the proceeds, the gains, the losses, the net, the advance), not Form 1325.
  This and the losses the advance may count come from the Tax Authority's guidance of 2 July 2006 as Capitax quotes it;
  the guidance itself was not found, so `capital_gains.RULES["advance_losses"]` stays unverified.
- **The surtax is not in the advance**: Tax Authority instruction 5/2025, section 4.
- **Form 1325**: A the cost, B one plus the index's rise (not below 1), C = A × B, D the proceeds, the gain D less C, the
  loss A less D. Separate forms for issuers in Israel and abroad, and for each half-year of sales with no tax withheld.
- Its notes index by the last CPI published before the day. The ledger took a CPI worked out
  inside the day's own month, which nobody knew on that day.

## Decisions
- **The CPI by the form's rule, everywhere in the ledger's tax**: a month's index counts from the 16th of the next month
  (`app.macro.derived.known_on`, the rule the macro pages use), and a lot bought before 1994 from the index of 1 January
  1994, since only later inflation is exempt. The Planner simulates months and keeps its own. On the committed CPI, over
  200,000 random pairs of days from 2016 to 2026, the indexed cost moves by 0.55% of the cost at the median and 2.9% at
  most. `scripts/cpi_rule.py` prints each past year's taxable gain before and after, and the most its tax can move, on
  the user's own ledger.
- **One arithmetic**: a row of the form is built from `tax.shekels`, which `taxable_ils` is built from, so gain less loss
  is the taxable result of the piece (a property test).
- **Always by the law**, also when Settings › Tax counts the years nominal: the form has no such choice. A note says so.
- **A loss under a falling index** is the app's (circular 10/2025, the fall taken off the loss), less than the form's
  words "A less D". Such rows are named under the table.
- **Lots from before 2006** are in the table with a warning: their transition rules are not computed.
- **Whose sales**: an account's broker withholds or not, a third state beside the exemption in Fees & tax; until it is
  set, a shekel account's does and a dollar account's does not, and the screen names what it assumed.
- **The advance's losses**, one pool in the order of time, three modes in Settings › Tax. By the guidance (the default):
  losses not used yet, of these accounts and carried in. Lenient: also what the accounts with tax withheld had not set
  off themselves by the half-year's end, counted once. Strict: the same half-year's only. By the guidance, the amount an
  approval would save stands beside. The pool ignores the "reported" mark: a mark is a note, not an input. The year's own
  loss rules come first: with no set-off there is none here, and with no carrying on the strict pool is used.
- **Marked as reported**, with an optional paid amount: a row by year and half, not by account. It ends the reminder, and
  the year's table shows what is left to pay: the tax less the ledger's Tax rows (what a bank withheld) and less the
  advances. A half-year marked stays in the list of years when its sales are gone, or its payment could not be undone.
- **The dates.** The Calendar has 31 January and 31 July for everyone, by the law and not by the ledger: Claude's calendar
  tool reads that answer, and the ledger is behind XY16's switch. Today's line does read the ledger, by a query of its own:
  the number of sales, no amount; 30 days before (a field; 0 is none) and as long after, a warning from 7 days before. Its
  day is the Thursday before when the 31st is a Friday or a Saturday: no text was found that moves the date.
- **New tables, not columns** (`ledger_withholding`, `ledger_advances`): version 12 rewrites no row.
- **No Telegram message, and no Claude tool** reads the papers this round.
- **Printing** is the browser's: `PrintSheet`, taken out of XY3's report.

## How it is checked
- Hand vectors of the form (a dollar that rose, one that fell, a gain smaller than the rise, an unknown cost); the
  columns against each other and against the year's tax (Hypothesis).
- The advance against a scalar model that meets each gain with the losses one by one; lenient ≤ guidance ≤ strict.
- The API against Income & tax: the rows of the halves and the bank's losses are the whole year.
- The Calendar's dates against `Half.due`; the reminder's edges by a patched clock.
- The demo day (step 1789) checks the columns and the half-years on the user's own ledger.

## Not done, and said on screen
- Nothing is filed, sent or paid, and the name and file number are never asked for.
- Form 1324 (dividends from abroad), interest and linkage on a late payment, the short report's track.
- A month's index published before the 15th still counts from the 16th.
