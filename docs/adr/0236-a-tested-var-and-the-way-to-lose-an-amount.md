# ADR 0236 — A tested VaR a day, a week and a month ahead, and the likeliest way to lose an amount

- Status: Accepted (2026-12-22)
- Round: RM6 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0194 (the Risk tab) and ADR 0232 (the Stress tab). No schema change
  of `app.db`, no new dependency, no Claude tool.

## Context
The Risk tab's VaR was checked by nothing, and RM5 found that it reads daily returns, on which a Tel Aviv fund of the S&P
500 has a beta of 0.17 to SPY against 0.91 on months: Tel Aviv closes before New York opens. The Stress tab answers "what
would this move do", and not "what would it take to lose this much". The user's eight answers are in the plan.

Measured before writing (Yahoo and the Bank of Israel, in shekels, at 95%): on half VOO and half a Tel Aviv S&P 500 fund the
day's VaR times √21 says 7.66% a month and the months themselves 4.87%. Since 2008 a week read from 2 years is broken 4.8% to
6.1% of the time, a month read from 8 years 4.9% to 7.7%, and a month read from 2 years 7% to 10.5%.

## Decision
- **The day's number stays** (`app/ledger/risk.py`). A **week** and a **month** are 5 and 21 weekdays of RM5's paths, today's
  shekels held through them, read from the last 2 and 8 years (at least 2). Normal: the mean and the deviation of the
  portfolio's own overlapping periods. Filtered historical: the days rescaled to today's volatility (EWMA), then compounded.
- **A test is a walk of the number shown** (`app/ledger/tail.py`): each forecast is made as the one on screen is, from what was
  known at its close, against what those shekels made in the next period; the periods do not overlap. The last forecast of
  the day equals `/ledger/risk`'s, and a test asserts it.
- **Two pasts of today's holdings**, a switch: since 2000 with the stand-ins, and only the outcomes of own prices in the last
  1,000 trading days. A close with less than half of the shekels measured is not tested. **The portfolio as it was** is the
  same walk with each close's shekels from XY13's daily values.
- **Three tests** (`app/analysis/risk.py`): Kupiec, Christoffersen, and Acerbi-Szekely's $Z_2$ with its p by 500 seeded
  simulations. The verdict is Kupiec's at 5% and needs five expected breaks, else "too few to tell". Christoffersen's p is
  low also when a break makes the next one rarer; only breaks that make it likelier are said to come together.
- **A number that failed is said beside it** with its counts, and is not changed; no message is sent.
- **Reverse stress** (`app/ledger/reverse.py`): $x^* = \mu - \frac{w^\top\mu + L}{w^\top \Sigma w}\Sigma w$ on RM5's
  overlapping months of 20 years times the length, with SPY and the dollar as two columns of weight 0. A holding past −100%
  is held there and the rest solved again, and one that need not be is let go (Lawson and Hanson's active set, against
  every choice of what is held in a test), so the scenario loses exactly what was typed and none is likelier. **SPY alone**
  and **the dollar alone** are RM5's own shock with the other staying where it is: the smallest move that does it, looked
  for from 0 outwards, since a share that falls as the dollar rises loses at both ends.
- **How likely** is the formula's $\Phi(-d)$ beside the share of the starts since 2000 whose period lost as much, how many
  separate times, and the worst; the screen says so when one is over twice the other and they are a point apart.
- **Its own route**, `GET /ledger/var` (the walks take seconds, and the Claude tool `portfolio_risk` reads `/ledger/risk`),
  and `reverse` in `/ledger/stress`. No Claude tool reads either.

## Consequences
- Since 2000 on VOO in shekels the counts hold at every length (the Normal day broken 312 times of 6,430, 322 expected), and
  the Normal ES does not: the losses beyond the VaR were deeper, and the breaks come together. The filtered historical
  passes all three. In the last 1,000 days the Normal day is too high: 33 breaks of 935, 47 expected.
- A month has some 50 periods in 1,000 trading days, 2 or 3 breaks expected: it is "too few to tell" there, always.
- Losing 20% in a year on VOO in shekels: the formula 1.9%, the history 5.2% of the starts in 4 separate times, the worst
  −48.4%, to October 2008. The two apart is the point of showing both.
- About 36 tests are on screen at once, so one or two fail by luck; the screen says one in twenty.
- `ewma_sigma` runs in blocks and not a day at a time (the walk calls it thousands of times); its numbers are the same to
  rounding. `portfolio_risk.scenarios` leaves a series that never moved at 0, where it divided by 0.

## Alternatives considered
- **The day's VaR times √h:** too high by half on a mixed portfolio, for the reason above.
- **Overlapping periods in the tests:** more of them, but the tests count independent ones.
- **The other factor following in "alone":** the dollar alone then has no answer for a portfolio of US shares, since they
  tended to rise as it fell; and "alone" says alone.
- **Changing a number that failed** (a multiplier, as the Basel rules have for a bank): the user chose to be told.
- **A fat-tailed law for the chance** (Student's t): one more parameter to estimate on a few years; the history beside it
  answers the same doubt with facts.
