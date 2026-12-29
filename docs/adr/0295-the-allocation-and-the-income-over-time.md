# ADR 0295 — The allocation over time, and the income by month

- Status: Accepted (2026-12-30)
- Round: DH5 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0193 (the page charts), 0194 (the allocation and the income), 0274 (no dollar at one shekel), 0292 (the daily values
  kept) and 0294 (the stacked chart). No change of `app.db`, no new dependency.

## Context
The Allocation tab had today's weights alone: not when a holding began to take the portfolio over. Income & tax had tables of the dividends, and no picture of whether the income grows.

The user chose (2026-12-30): the allocation opens in percent; the eight largest groups and the rest together; the income's bars split into what was received and the tax withheld;
and the interest on cash always with the dividends.

## Decisions
- **The allocation by day is the table's own lines on every day** (`allocation.by_day`): the daily values of each holding, which the portfolio's value is already made of, the rest of an
  account as its cash, and a fund by its basket. So the last day is the table, and each day adds up to Performance's value: both are tested in the five dimensions, with a split, a sale, two
  funds, a symbol with no bars and a transaction typed ahead. The demo day checks it on the real ledger (step 2357).
- **What is not known of the past is today's, and said**: a security's type and sector, and a fund's basket. The targets are not drawn, as the earlier ones are not kept.
- **The largest groups** are by the mean weight over the days and today's together: one that was large and was sold keeps its name, and so does one bought yesterday. A colour is
  a group's for all its days.
- **The income is a bar a month or a year**: received, and the tax withheld on top. The interest's own tax is now in the answer (`interest_withheld`), and in the table.
- **The line is the mean month of the last 12, not their sum**: the same scale as the bars, so one axis. It begins with the twelfth month and stops before the one that is not over.
- **Ahead there is only what was announced**, as the user chose in ADR 0194, hatched and before tax.
- **One stacked chart** (`StackChart`) and one table of the change since the year began serve this and Net worth.

## What changed in numbers that were there
- **Dividends expected** also has a dividend whose ex date has passed and that was not paid yet, on the units held before that date, until one is in the ledger. It used to vanish
  on the day after the ex date, weeks before the money.
- **Dividends received** has no row dated after today: one typed ahead was shown as received.

## Not done
- **How much of a change of weight is a price's and how much a trade's**: the split depends on the order the two are taken in.
- **A forecast of dividends.**

## The review
Five findings, each mended with a test that fails without it:
- With no dollar rate the chart counted a dollar as a shekel. It is refused, as Performance is.
- A transaction typed for next year made the table compare two days that have not come.
- The two of the dividends, above.
- Download PNG had the areas and none of their names, in Net worth's chart (ADR 0294) too.
