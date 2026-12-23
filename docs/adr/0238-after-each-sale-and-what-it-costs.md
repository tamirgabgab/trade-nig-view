# ADR 0238 — What followed each sale, whether gains are sold more readily, and what it all costs

- Status: Accepted (2026-12-23)
- Round: RM8 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0234 (the Decisions tab) and ADR 0194 (Income & tax). `app.db` is at
  schema version 15 (`ledger_fund_fees`). No new dependency, no Claude tool.

## Context
RM7 says whether all the choices together added value, and not which kind of choice did. A person's own sales are few and
overlap, so an average over them needs an honest interval, or none. What the portfolio costs was never added up, and a
fund's fee is in no row of the ledger. The user's eight answers are in the plan.

Measured before writing: over 10 sales the 95% interval of the mean gap from SPY is about ±5.5% after a month and ±40%
after a year; over 30, ±3.2% and ±23%. When the sales' months overlap, the plain interval of the mean holds the truth in 82% to
96% of simulated runs, where it says 95%.

## Decision
- **A sale** is everything sold of a symbol in an account on a day. Its money goes to the same account's buys up to 30 days
  after it, in the ledger's order, each buy's money counted once; the rest is cash in the sale's currency
  (`app/ledger/after_sale.py`). The shares are of the sale's currency at the rate of the buy's day, so they do not depend on
  the currency of the view. The ledger has days and no hours: units bought and sold in one day are money again by its close,
  so no sale's money is in them, and a day that sold nothing else is no day of the habit.
- **A Model portfolio** has its sales too, on days of its own, and no tax.
- **1, 3, 6 and 12 months on**, the symbol sold, what was bought and the index (the one picked in Decisions), from close to
  close with dividends. Not the trades' prices: the bars are adjusted for splits that the ledger does not know of once the
  symbol is sold. Before tax, with the commission and the tax beside it. The tax is what the sale added to its year on top
  of the sales before it, so the sales of a year add up to its line in Tax by year.
- **The mean** from 10 sales, with weights that fall with the overlap (Bartlett's) and Student's t on the sales whose months
  do not overlap. In simulation it holds the truth in 94% to 100% of the runs. With one such window there is no interval.
- **Left out of the means**: a sale whose money went mostly back into the same symbol (a loss taken for the tax), and,
  against the index, a sale of the index itself.
- **Gains against losses sold** (Odean 1998): PGR and PLR, with an exact test of its own against a blind pick of as many
  holdings on each day (hypergeometric, convolved over the days), on all the sales and without December's. "Not enough yet"
  is said when no outcome of those days could have been told from luck.
- **What it costs** (`app/ledger/costs.py`), by calendar year in shekels: commissions, conversions against the Bank of
  Israel's rate, account fees, the fees inside the funds, the management fees of the accounts of balances; the total and its
  share of the mean value of the days with anything held. The dividend tax and the estimated tax on sales stand apart,
  outside the total.
- **A fund's fee** is a suggestion of `config/fund_fees.toml` (77 funds, each with its source and the day it was gathered),
  marked Not checked until the user confirms or types it. The file was gathered from what a web search says of each source,
  and the pages themselves could not be opened from where it was written; four funds whose sources disagreed are not in it.
  No fee is "not known", said by name, and never 0. A symbol of the list is a fund whatever its issuer says: 30 of the 77,
  VOO among them, are not in the trading universe, and Income & tax suggested a share for a symbol it does not know.
  From 2026-12-23, by the user's decision, those 30 are suggested as foreign funds whatever currency they were typed in:
  Irish for the five of London (`.L`), American for the rest. It can move the estimated tax and the US assets of a security
  not confirmed yet; one already confirmed keeps the user's word. A Tel Aviv fund's fee is its manager's and its
  trustee's; the variable fee is a cap both ways and not a charge.
- **Routes of their own**, `GET /ledger/sales`, `GET /ledger/costs` and `PUT /ledger/fund-fees`: the Claude tool
  `portfolio_income` reads `/ledger/income`. No Claude tool reads the new ones.

## Consequences
- The list of sales is there from the first sale, an average after ten, and after a year it will rarely be told from luck. The
  screen says so instead of a verdict.
- What was bought is followed as if still held, and money taken out counts as cash.
- Today's fee is read into earlier years; a part of a year is not carried to a whole one; the bid-ask spread is not known.
- `decisions.t_quantile` is exact for 1 and 2 degrees of freedom, where its expansion was far off. RM7 starts at 11, so no
  number of its moved.

## Alternatives considered
- **Each sale against the index only**, or only against what was bought: the first misses the switch, the second misses that
  both were worse than the index.
- **Expense ratios from Yahoo:** refused for every symbol without a session cookie, and it knows few Tel Aviv funds.
- **Annualising the year so far:** one commission in January would read as twelve.
- **One number for the habit's cost:** it needs what would have been sold instead, which nobody knows.
