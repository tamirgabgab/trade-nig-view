# ADR 0313 — An income of its own for each year, so a year that is over keeps its surtax

- Status: Accepted (2027-01-01)
- Round: TX5, after Phase TX closed ([TX_PLAN.md](../TX_PLAN.md#the-answers-for-tx5)). Replaces ADR 0218's "for the current year only" and ADR 0311 §5's
  field of next year's income. **Amounts move,** by the user's decision: below. The settings document is version 8. No change of `app.db`, no new dependency.

## Context
The surtax needs the user's income besides the portfolio. It was one number in Settings › Tax, "this year's", read as of whatever year ran. So
on 1 January the year that had just ended lost its surtax on every page, while it was still owed, and the new year got an income nobody typed
for it. The review of Phase TX said so and left it to the user ([TX_REVIEW.md](../TX_REVIEW.md)), as the rule is RM1's and other pages share it.

## Decisions
1. **One list of years,** `portfolio.incomes_ils`, from 2022, the first year of the tax tables, to next year. It is typed in Settings › Tax alone.
2. **A year with none takes the last one typed before it** (`tax.income_of`), and the screens say of which year it is. Before the first one
   typed the surtax is not counted, and the screens say that.
3. **0 is an income of nothing.** It was "not counted" in the yearly field and a real 0 in next year's; now an empty field is the one that says
   nothing, and a 0 holds until another is typed.
4. **Next year's row moves Now, or wait alone** until its year begins, and only when this year has an income: both sides of a wait or neither. The
   ground of every other page is built without the years after this one, so none can read it by mistake. On 1 January it is the year's.
5. **What was typed before** becomes 2026's, and holds for 2027 until another is typed. A "next year" typed before is 2028's: the field was added on
   2027-01-01. A 0 in the yearly field becomes no row. A settings file exported before is read the same way.
6. **The tax year** says under **What was realized** which year's income counts, and beside a year with none of its own there is a button to type it.
   A year before 2022 has no button: no income can be typed for it, and the sentence says so.
7. **A year taken off is taken off `app.db` too.** A save of the settings keeps the fields only the server has, so the incomes are saved by the year,
   as the Logic analyzer's lanes are by the rule: a year missing here was taken off, and a year another window typed stays.
   So the document a save compares with must be one the stores were given: the second backup folder's own save now puts another browser's changes
   in the stores before it goes on. Before, the next save undid them, in any setting.

## What moved
A gain of ₪200,000 in 2026, 2026's income typed, seen on 1 January 2027. 2026's tax on **The tax year**, **Tax by year** (its Surtax and Left to pay
too), **Costs** and **Decisions** (after the tax, every year's):

| Income of 2026 | On 31 December | On 1 January, before | On 1 January, now |
|---|---|---|---|
| not typed | ₪50,000.00 | ₪50,000.00 | ₪50,000.00 |
| ₪300,000 | ₪50,000.00 | ₪50,000.00 | ₪50,000.00 |
| ₪700,000 | ₪55,353.20 | ₪50,000.00 | ₪55,353.20 |
| ₪900,000 | ₪56,000.00 | ₪50,000.00 | ₪56,000.00 |

- Only a year that is over, has an income and passes the threshold moved. This year's amounts, a simulated sale, the value if sold, the goals
  and the employer's shares are as they were.
- The half-year advance, Form 1325 and Form 1324 have no surtax in them, and did not move.
- An income typed for 2022 to 2025 adds the surtax to those years, which could not have it before.

## Tests
- `test_each_year_is_counted_with_the_last_income_typed_up_to_it`, by hand over seven years.
- `test_a_year_that_is_over_keeps_its_surtax`: the third row above on the four pages, on 31 December's side and on 1 January's, and with 2027's typed.
- `test_the_surtax_and_next_years_income`: next year's row moves no amount of five other pages.
- `test_the_one_yearly_income_becomes_2026s_once`, and the same for an imported file in `settingsSync.test.ts`.
- `settingsSync.test.ts`: an income taken off is off in `app.db`, and another window's year stays; a backup folder saved
  over another browser's changes keeps them.
- The old tests moved to the new field with no expected amount changed.
