# ADR 0230 — The portfolio under stress: past episodes, a month's shock, and hedging the dollar

- Status: Accepted (2026-12-22)
- Round: RM5 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0194 (the Risk tab), ADR 0193 (the baskets) and the Planner's
  `crises.py`. `app.db` is schema version 14 (the user's stand-ins). No new dependency, no Claude tool.

## Context
The Risk tab says what a bad day costs. It does not say what 2008 would do to the holdings of today, nor what a fall of
the American market with a move of the dollar would, nor whether a hedged fund would have been calmer. The plan named two
risks: a holding younger than the episode needs another security in its place, which the screen must name; and relations
read from calm days understate a crash.

Measured before writing (Yahoo and the Bank of Israel, 2020 to 2026): on **daily** returns, a Tel Aviv fund of the S&P
500 has a beta of 0.17 to SPY in shekels, and on overlapping months 0.91. Tel Aviv closes before New York opens, so a day
there answers New York's day before.

## Decision
- **One path a holding** (`app/ledger/stress.py`): the growth of its dividend-adjusted close by weekday, in its own
  currency, and before its first bar its **stand-in's**. A fund's is the index it tracks, a US share's its sector's ETF, a
  Tel Aviv security's the TA-125 at its beta, and anything else's SPY at its beta. The user can choose another for a
  holding, used as it is, with no dollar in it, or at its beta (`ledger_stand_ins`). Each number leaning on one says so.
- **Episodes** hold today's shekels untouched, by the real daily moves with the dollar's: the seven of `crises.py` from
  2000 on, and a period by two dates. 1973-74 and 1983-85 are listed as not computed. With less than half the securities
  measured an episode is not computed; what was measured is in a column of its own.
- **A shock** is a month in which SPY in dollars, the dollar in shekels, or both move a typed percent. Every holding moves
  by its conditional mean given them, $\mu + \Sigma_{\cdot F}\Sigma_{FF}^{-1}(s - \mu_F)$, and the factor not typed too, or
  stays with a switch. A second row reads SPY's worst fifth of months alone.
- **The relations are of overlapping months** (21 weekdays, the last 20 years), never of days, for the reason above.
- **Hedging**: the yearly volatility in shekels with none of the dollars hedged, with all of them, and at the hedge that
  makes it least, with the dollar's share of the variance. A Tel Aviv fund that is not hedged carries the dollar inside its
  price: the index it tracks says so, or the stand-in the user chose for a fund. A share's stand-in says nothing of it.
- **The dollar follows the currency of the prices**, not of the trades: a US share bought in shekels carries it, as the
  Risk tab reads it.
- **The apartment** stays at today's value or moves by a typed percent, and the mortgage's balance does not change.
- **On screen only**, in a tab of its own. No Claude tool reads it, and it advises nothing.

## Consequences
- SPY held in shekels: 2000-02 −32.1%, 2007-09 −48.3%, 2020 −16.7% at the end and −28.6% at the deepest, 2022 −13.3%. In
  dollars the same are −43.9%, −50.1%, −19.4% and −23.9%: the dollar rose in each, so hedging all of it raises the yearly
  volatility (14.46% to 16.57% over 20 years). Over the whole decade 2000-09 it fell: −17.9% against −9.6%.
- The conditional mean is linear and is cut at −100%.
- The Risk tab's VaR still reads daily returns, so it understates how Tel Aviv holdings fall with American ones. RM6 tests
  that VaR on its past and has to settle it; it is in the plan.
- The Tel Aviv indices of Yahoo have no dividends in them, so a holding they stand for shows a fall a little deeper than
  its own would have been.

## Alternatives considered
- **Daily returns with a lead and a lag** (Dimson's beta): two more terms a holding, and an answer for a day where the
  question is of a month.
- **Leaving a young holding out:** the episode would be of another portfolio.
- **A stand-in fixed by the app:** the user chose to be able to change it.
- **Copulas or simulated paths:** the round's question is what a named move does; the likeliest bad scenario is RM6's.
