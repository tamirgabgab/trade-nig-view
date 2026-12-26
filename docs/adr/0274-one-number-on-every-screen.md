# ADR 0274 — One number on every screen of the portfolio

- Status: Accepted (2026-12-26)
- Round: WV9 (`docs/WV_PLAN.md`), the review of Phase WV (`docs/WV_REVIEW.md`). Corrects the days of ADR
  [0191](0191-the-portfolio-value-and-returns.md) and reads on with ADRs [0253](0253-a-portfolio-that-opens-on-its-number.md),
  [0268](0268-the-portfolios-days-and-the-way-to-its-value.md) and [0270](0270-a-page-for-a-day.md). No new endpoint, no `app.db` migration.

## Context
Phase WV put the same portfolio on more screens: the squares of its days, the way to its value, a page for a day, a page for a symbol, and the
explanation of a number, which refuses to show one it cannot make again. The review asked each screen for the same number in unusual ledgers. In
five of them two screens did not agree, or one was wrong. None shows in an ordinary ledger: on one with a
row of every kind, 143 answers of 20 endpoints were the same field by field before and after these changes.

## Decision
1. **The days start one day before the first transaction** (`days_of`). A fund that follows a basket makes the basket's move on the day of its first
   deposit, and the dollar's part of that move is counted from the day before. Alone in its account the fund had no such day, so that part was lost,
   and its value stayed that much off until a balance was typed: ₪96,526.78 on Performance and Decisions against ₪97,850.13 on the headline for a
   deposit of ₪100,000 on a day the dollar moved 1.4%. The headline was right. What an index would have made is still counted from the close of
   the first day, when its first money is put in.
2. **The day is Israel's on every screen.** Performance, the overview and Decisions ended on UTC's day and the sale of everything and the page of a day on
   Israel's, so for two or three hours a night Net worth's rows did not add up (by a day of a fund's fee, ₪1.97 in the test ledger) and a period
   that starts today was refused.
3. **A Model portfolio's row typed ahead moves no real number.** The overview reads the accounts together, and such a row stretched everyone's days to
   its own: a fund was charged its yearly fee up to it (₪31.57 of ₪933,431.71), Day's change lost the dollar cash's part (₪5,527.54 for ₪5,601.55), and the
   explanation of what is left after a sale answered 500. The overview and the explanations now read the real accounts apart from the
   Models. A Model's own number still counts its row ahead, as Performance does, and so does a real account's (ADR 0268).
4. **"Year to date" and "1 year" are today's**, whatever is typed ahead. A deposit dated 10 January started Performance's year on 1 January next year.
5. **With no Bank of Israel rate at all, a dollar is never a shekel.** The overview and the sale refused it. Performance, Decisions and the page of a day
   counted one dollar as one shekel beside a warning: ₪719,850 for a portfolio worth ₪930,930. They refuse it now too, with the same sentence, and still
   answer when everything is in shekels. It takes a first run with no network: a rate once read is kept.

## Consequences
- Every point has a test that fails on the code before it (`tests/api/test_ledger_one_number.py`). No golden model and no snapshot moved.
- **Left as it is:** a fund valued by its balances stops being valued by them once it has a trade (ADR 0191), and a trade typed ahead does that already
  today. The same happens on the day itself, so the rule and not the date is what would have to change.
- The headline's change of the day and the page of that day can still differ: the first is the last session of each price and of the dollar's rate, the second a
  calendar day (ADR 0268).
