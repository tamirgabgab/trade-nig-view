# ADR 0250 — The whole foreign tax stands against what a loss left of the dividends

- Status: Accepted (2026-12-24)
- Round: a change after RM11, by the user's decision; closes the question ADR 0247 left open, and amends ADR 0216 (the loss
  rules) in the real portfolio and in the Planner's Tax by year. `app.db` stays at schema version 18. No new dependency, no Claude tool.

## Context
A loss is set against a year's dividends before the credit for the tax withheld abroad on them. With less than 25% withheld there and a
loss against part of the dividend, the law can be read in two ways. A dividend of ₪10,000 with ₪1,500 withheld abroad and a loss of
₪4,000 leaves ₪6,000 and an Israeli tax of ₪1,500:

- **the part**: only the foreign tax on those ₪6,000 is credited, ₪900, and ₪600 are owed. This is what the app did;
- **the whole**: all of the ₪1,500 is credited, and nothing is owed.

The user chose the whole as the default, the part as a stricter choice in Settings › Tax, and asked to see how much foreign tax is left
for the coming years.

## What the sources say
- **The Ordinance** ([PDF](https://www.btl.gov.il/Laws1/02_0103_000000.pdf), the National Insurance Institute's copy, read 2026-12-24):
  sections 199 and 200 credit the tax paid abroad up to Israel's tax on the income from there, 204(b) sets that ceiling apart for income at
  a special rate, and 205A lets what is above it be credited in the five tax years after, linked to the CPI, against the tax on income
  from abroad of the same source.
- **Income Tax Circular 26/2002** ([PDF](https://www.capitax.co.il/Attachments/262002.pdf), as a tax firm keeps it): 2.3.3 (a tax above the
  treaty's rate is no credit), 4.1.2 (one ceiling for all of a source's income at a special rate) and 5.2, whose example credits the
  whole foreign tax up to the ceiling of what the loss left: 14,400 of 40,000, and 25,600 are left.
- **Income Tax Circular 10/2025**
  ([PDF](https://www.gov.il/BlobFolder/policy/professional-directives-271125-1/he/IncomeTax_professional-directives-271125-1.pdf)), 6.3: the
  set-off comes before the credit.

The example is of a company with a loss on rent and royalties received, not of a person with a loss on securities and dividends. No source
found states the person's case. The rule in the code that rests on it is marked as not verified (`foreign_credit_whole`), and the
question is still one for an accountant.

## Decision
### The rule
With $d$ the dividend rate, dividends $G_k$ with $f_k \le d$ withheld abroad, and $S$ the loss set against them, Israel's tax is

$$T = \Big(d\,(\textstyle\sum G_k - S) - \sum f_k G_k\Big)^+$$

and the foreign tax that stood against nothing is the same difference below zero. `settle` reads each dividend as two pockets: a share
$(d - f_k)/d$ of it where a shekel of loss gives back $d$, and a share $f_k/d$, already covered by the foreign tax, where it gives back
nothing and leaves $d$ of foreign tax. The loss goes to the pockets that give back the most first, as it did between dividends, so
the formula above is what comes out, for any mix of dividends taxed abroad and in Israel. A year with no loss is as it was.

### The stricter choice
`LossRules.pro_rata_credit`, off in all three modes, is the sixth rule of Settings › Tax: **Credit foreign tax only on the part of a
dividend the losses left**. With it a shekel of loss gives back $d - f_k$, as before this change, and no foreign tax is shown as left. It
is worded so that off is the default, and a saved Strict stays Strict: there no loss is set against a dividend, so the two are the same.

### What is left for later years
- **`TaxYear.foreign_left`** and the column **Foreign tax left** of Income & tax, with the last year it can be credited in.
- **It is shown by year and never as a balance.** No later year uses it here: that needs the index, the order between years and the
  ceiling of each, and the annual return is where it is claimed.
- **Foreign tax above the dividend rate is in neither number.** The part above a treaty's rate is claimed from the country that took
  it, and the app holds no table of treaties. A dividend with 30% withheld is read as one with 25%.
- **All the tax typed on a dollar dividend from abroad is read as foreign**, as before this change. A bank in Israel may show one figure
  that holds Israel's part too; then less is left than the column says. The screen says so. Two fields would need a column in `app.db`.

### Where it applies
In the real portfolio and in the Planner's plans taxed yearly: both settle by the one engine and read the same rules of Settings › Tax.
Form 1324's papers compute no credit, as before.

## Consequences
- Less tax than before in a year with a loss against dividends that had between 0 and 25% withheld abroad. Of ₪10,000 with ₪1,500
  withheld: ₪800 → ₪500 at a loss of ₪2,000, and ₪600 → ₪0 at ₪4,000. With 25% withheld (the usual American dividend of someone living
  in Israel) the tax does not move, and only the column is new.
- The sale simulator, the year-end list's savings, the tax in Costs, the after-tax line in Decisions and the employer's shares read the
  same years, so they move in those years too: a loss sold there gives back 25% of the dividend until nothing is owed, and then nothing.
- The Lenient mode spends no loss on a pocket that gives nothing back, so it can carry more of it to later years.
- If the tax assessor reads the law the other way, the year shows less than is owed. The guide and Settings › Tax say what each
  choice does.

## Alternatives considered
- **The part as the default**: the safer number, and the one the circular's own example does not follow.
- **Crediting what is left in the later years**: asked for as a number to see. A credit counted by itself in a later year would lower
  its tax with money the user may not have claimed.
- **A table of the treaties' rates**: a table to keep up to date for the few dividends taxed above 25%.
- **The rule in the real portfolio only**: two answers to one question, under one setting.
