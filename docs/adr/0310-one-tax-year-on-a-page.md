# ADR 0310 — One tax year on a page, and the last day to sell in it

- Status: Accepted (2027-01-01); corrected by [ADR 0312](0312-what-a-loss-carried-on-saves.md) (§3: why its last line can be above 0, and its name)
- Round: TX1 and TX2 of Phase TX ([TX_PLAN.md](../TX_PLAN.md)), built together. On ADR 0194 (tax by year), 0222 (the year-end
  list), 0250 (the foreign tax credit), 0273 (where a number comes from) and 0276 (the bank's checks). No change of `app.db`, no new
  dependency.

## Context
What this tax year owes, what could still lower it and what its last day takes away were in four places of the app. The user asked
for one page of it, at any moment of the year, with the last day to sell by the kind of security.

## Decisions
### 1. The last day is by each exchange's own holidays (TX1)
- `app/ledger/tax_dates.py` has the settlement of each place: New York one business day since 28 May 2024 (two from 5 September 2017, and
  three before: the SEC's dates), Tel Aviv one, London and the rest of Europe two until 11 October 2027 and one from that day, crypto the same day
  (a coin of the app's universe; any other is taken for a security, whose day is never later). Older years have New York's five until 7 June 1995, and London's and Europe's three
  until 6 October 2014.
- The sessions of New York, Tel Aviv and London come from the calendars the app has. The rest of Europe stays by weekdays alone, and
  the page says so. A security in shekels with no exchange the app knows is **ask your bank**: it may be a mutual fund,
  which has its own hour and day, typed by its number or by a name. An American ticker outside the app's universe that is kept in shekels is
  there too: no day is better than one that may be wrong.
- **Not verified at its source:** that a Tel Aviv sale of Thursday settles on Friday, with the trading week of Monday to Friday. Only a
  search summary of Clearstream's notice said so; its page could not be opened from here. The two older dates, 1995 and 2014, are from search
  summaries too (FINRA's and the LCH's notices). Germany is said to have had two days before 2014 already, so a sale there of those years may
  be named as settled in the next year when it was not.
- **Measured against the rule before it** (weekdays alone, one day in New York in every year): from 2024 to 2033 no last day moved in the
  three exchanges, so nothing the year-end list shows now changed. In earlier years, which only the new page asks about, New York's last day is one to four
  days earlier (its longer settlement, and its holidays), and Tel Aviv's moved by a day or two in 2012, 2016, 2018, 2021 and 2022. No amount moved.

### 2. What the bank counts by is the user's to type, and moves no amount
- No official text was found on whether the trade or the settlement puts a sale in its year. So Settings › Tax has **Your bank counts a
  sale by**: not known (at first), the trade, or the settlement.
- It changes the last day shown and its warnings: on the page, in the year-end list, in Simulate sale and, by name, for the sales
  that settled only in the next year, and for a mutual fund's sales of December, with no day. The ledger goes on counting a sale in the year of its trade.

### 3. Who takes the year's tax
With $Y$ the year's tax, $B_a$ the tax of an account with tax withheld closed by itself, $O$ that of the accounts with none together,
with the loss carried into the year and the whole portfolio's surtax,

$$Y = \sum_a B_a + O + D .$$

- $B_a$ is a line to hold against the bank's own figure. $O$ less its tax rows and advances is what is left for the user to pay. The two are
  never added to one "left to pay", as the bank's part is not the user's to pay.
- $D$ is what closing the accounts together changes, which only a yearly return does. It has a line of its own, **Between the accounts**,
  so the lines make the year. It is mostly below 0. It is above 0 when a loss from abroad is spent first on another account's
  dividends from abroad.

### 4. What could still lower it is the year-end list's own answer
The page asks the same question as the list and shows its sum, so the two cannot differ. Doing nothing is given as its two ends, 0 and
that sum: a loss not sold can still be used later, and nothing says whether it will be. The part that is tax of this year's
dividends is apart, as a loss carried on is set against gains alone.

### 5. What 31 December ends
- Section 92(b) of the Ordinance carries a loss on with no last year, against capital gains only, **provided a return was filed for the
  year of the loss**. The page says both ways with the amount. No computation changed: the ledger carries a loss on by Settings › Tax.
- **A gain that adds no tax** is the largest gain after which the year's tax is as it was, by bisection on the engine that exists. It is not
  the loss that is left: a gain first takes back a loss that returned tax on dividends. It is given for a gain in Israel and, when it
  differs, for one from abroad.
- **The room until the surtax** is the year's threshold less the yearly income of Settings › Tax and the portfolio's income of the year.

### 6. Every amount opens its sum
`/ledger/explain` has the year's tax, gains, losses and dividends, a bank's part and the user's own, each built from the function
that makes the number shown. What the page adds up itself opens into those.

### 7. No Claude tool reads it
`GET /ledger/tax-year` is not in the tool catalogue, with the switch of Settings › Keys & privacy on either. `test_broker_safety.py` holds it.

## Left out
TX3 (now, or wait) and TX4 (a learn page). Today mentions the year's losses in December alone, as before.

## Tests
`test_tax_dates.py` (each place's last days, every year 1990 to 2060), `test_tax_year.py` (two years worked out by hand, and on random years:
the parts make the year, up to the free gain nothing is added and past it something is), `test_ledger_tax_year.py` (each year is Tax by
year's, the days around a year's end), `test_ledger_explain.py` (every number of the page), `TaxYear.test.tsx` and `e2e/demo-tx.spec.ts`.
