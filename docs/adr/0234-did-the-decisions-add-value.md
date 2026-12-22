# ADR 0234 — Did the decisions add value: the same money in an index, the portfolio left untouched, and the evidence

- Status: Accepted (2026-12-22)
- Round: RM7 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0191 (the value and the returns) and ADR 0218 (the portfolio if
  sold). No change of `app.db` (schema version 14), no new dependency, no Claude tool.

## Context
The Performance tab says how the portfolio did, against a benchmark's return. It does not say what the user's own deposits
would be worth there, whether buying and selling did better than leaving the holdings alone, which holding made the
profit, or whether any gap means more than luck. The last matters most: a gap is easy to show and easy to read as skill.

Measured before writing (Yahoo, 2016 to 2026): SPY's dividends taxed at 25% cost it about 0.4% a year, so an index with its
dividends untaxed flatters the index. And $1,000 a month into QQQ from January 2016 was ₪318,285 ahead of the same money in
SPY: 4.52% a year with a tracking error of 8.25%, a 95% range of −0.44% to 9.48%. After eleven years that is still not
told from luck.

## Decision
- **One valuation.** The loop that values an account also gives each holding's days (`performance.Values.holdings`), so the
  contributions, the frozen portfolio and the Performance tab stand on the same numbers. The holdings, the funds, the cash
  with its conversions, and the accounts' fees and taxes add up to the period's profit exactly (a property test on random
  ledgers).
- **The same money in an index** (SPY at first, any symbol): each flow buys it at its day's close. Beside the shekels ahead,
  KS-PME (held for each shekel there) and the direct alpha (for more than a year). Its dividends go back in after the
  dividend tax, for the money of the taxed accounts; a switch puts them back whole. It pays no commission.
- **Left untouched**: the lots and the cash of the day before the period, played by the same valuation as a ledger of its
  own. While the user still holds the security its dividends are the ledger's, in proportion to the units kept of the ones
  held before the ex day (the bars' last one up to 60 days before the payment); after it was sold, the bars'. The
  account fees, and a dividend earned before the period and paid in it, are the same shekels on both sides, in cash and
  outside the growth: a later deposit can be far larger than what was held, and must not buy a growth that a fee shrank.
  Money put in on a fee's day for what the cash did not cover (typed as a deposit or not) pays it on both sides and buys
  nothing. A property test plays random fees, dividends and rates with no trade: no gap, on any day.
  So a period with no trade has a gap of exactly 0. A later deposit buys the same mix. It covers the accounts of securities
  together; the funds are the same on both sides. The user's choice: the period picked, and a table by calendar year.
- **Evidence** on full calendar months of the two time-weighted returns: the gap a year, its 95% range by Student's t, and the
  years until it is twice its error. Months, since Tel Aviv closes before New York opens (ADR 0232). Under 12 months no
  yearly number. Both sides take a flow at the day's start, so the same money in the same thing has a gap of 0.
- **After tax**, for all the accounts since the start: both sides sold today without a commission, less the estimated tax of
  every year up to it. The index's purchases, reinvested dividends and withdrawals are rows that `book.run` plays and
  `ledger/tax.py` taxes, by the same rates, loss rules, carried loss and yearly income. The user's `tax` rows are added
  back, but not those of an account valued by its balances, whose tax is not in the estimate.
- **On screen only**, a tab of its own after Performance. No Claude tool reads it, and it advises nothing.
- **A split after everything was sold** can be entered, and Check splits and the ledger's health ask for it. The bars are in
  the split's terms, so until then Performance valued the days the security was held at a fraction (a tenth for 10:1).

## Consequences
- The answer is usually "cannot be told from luck", and the tab says so beside the shekels.
- The gap of the time-weighted returns can have another sign than the shekels ahead, which count the timing of the deposits.
- The comparison is a little hard on the user: the index pays no commission, and the tax of the user's sales is in what
  they have while neither side of the first two rows has paid the tax still waiting.
- The years do not add up to the period: each starts from what was held on its first day.
- `perf.split` is vectorised, with the same results.

## Alternatives considered
- **The benchmark's return times the money put in:** ignores when each deposit came.
- **A total-return index (`^SP500TR`) as the default:** it cannot be bought, and its dividends cannot be told apart to be taxed.
- **Leaving a later deposit in cash on the untouched side:** the gap would then be about being invested, not about the choices.
- **Daily returns for the evidence:** they carry the hours between the two markets.
- **A regression on factors:** more numbers and the same answer at this length of history.
