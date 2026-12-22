# ADR 0227 — The portfolio's guard: rules that speak once, US assets, and the ledger's health

- Status: Accepted (2026-12-22)
- Round: RM4 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0189 (the notification centre), ADR 0194 (the Risk tab's five
  warnings), ADR 0162 (Telegram) and ADR 0216 (the securities' issuers). `app.db` is schema version 13 (an account's mark
  of a US broker, and the guard's state). No new dependency, no new Claude tool.

## Context
XY15's warnings were seen only by whoever opened the Risk tab. The drift from the targets, the US assets against the US
estate tax's $60,000 (F7 of the plan) and the faults of the ledger itself (an old price, a split not entered, cash below
0) were not said anywhere. The plan's risk: noise, and a private detail in Telegram.

## Decision
- **One message on the crossing, and none until it was back inside a band** (`app/ledger/guard.py`). With $x_i$ a rule's
  number for item $i$, $L$ its threshold and $b$ its band, the items told of after a check are
  $T_t = \{i \in T_{t-1} : x_i \ge L - b\} \cup \{i : x_i > L\}$, and the message is of the new ones. It speaks strictly
  above, as the Risk tab's own warning, and is armed again strictly below $L - b$. An item that was sold is armed again; a
  rule whose numbers cannot be computed keeps what it knows; a rule switched off forgets it.
- **Which rules speak** (the user's answers): one holding, the US assets and the ledger's health are on; the currency,
  the sector, the share of the VaR, the five largest and the drift from the targets (new, 5 percentage points) have a
  switch each and are off. The band is 1 percentage point (Settings › Portfolio); for the US assets, whose number is in
  dollars, 5% of the limit, since a day's market moves more than a point of it. A band is at most half its rule's
  threshold: a distance from a target is never below 0, so a wider one would never let the rule speak again.
- **Once a New York session, half an hour after its close**, in the backend, by that session's closes. The held symbols'
  bars are fetched again after the close and the check waits for them, up to three hours; a session missed (the computer
  was off) is checked at the next start, the last one only. The transactions dated after the session are the next
  check's; a split typed since is undone in the closes of bars read after it, which Yahoo has adjusted for it already.
  The ledger's health is of now, as the page lists it. **Check now** before the session's closes are here reads what
  there is and leaves the daily check to come. With no dollar rate, and dollars in the portfolio, every rule keeps what
  it knows: a dollar would count as a shekel.
- **Where it speaks:** the notification centre (kind **Portfolio**) and Today, once: a name and a percent, never an
  amount. Telegram is off at first, and its text is built from the number of rules crossed and nothing else, so no name
  or amount can reach it. The messages are written before the state, under a key of the session, the rule and its items: a
  crash between the two writes them once.
- **US assets:** the shares and funds of US issuers in the accounts that hold securities, in dollars, by each security's
  issuer (RM0), confirmed or suggested and marked so. One message, at 100% (the user's answer). A fund valued by its
  balances is not looked into: its securities are the fund's. The dollar cash of an account marked **A US broker holds
  it** is written beside the sum and not added (the user's answer: the sources disagree).
- **The ledger's health:** a holding with no price; a last close older than 7 days; a price or a balance typed longer
  ago than 90 days (a field); a split Yahoo has and the account does not (one of its ratio typed within 7 days of
  Yahoo's day, with no trade between the two, is it: a broker may book it later); cash more than 1 unit below 0, but not
  in a fund with a balance. Each opens its fix. The splits are read from Yahoo by the daily check only and kept, so
  opening the page asks Yahoo nothing.
- **Idle cash** is on screen only: the shekels and the dollars waiting in the accounts of securities, their share, and a
  year of the shekels at the Bank of Israel's rate, before tax.

## The sources of the $60,000
- The threshold, and that shares of US companies count wherever they are held: the IRS' pages for
  [estates of nonresidents](https://www.irs.gov/businesses/small-businesses-self-employed/estate-tax-for-nonresidents-not-citizens-of-the-united-states)
  and the [instructions of Form 706-NA](https://www.irs.gov/pub/irs-pdf/i706na.pdf), as excerpts of a search: the site is
  blocked from the session. It is a statutory number, not indexed.
- Cash at a broker is disputed: [Moss Adams](https://www.mossadams.com/articles/2025/10/us-gift-and-estate-taxes-for-non-us-persons).
- **An inference, not a source:** a US-domiciled ETF counts and an Irish one does not, whatever exchange it trades on. It
  follows from the issuer's country and is what advisers describe; no official page read says it of ETFs. The learn page
  says so.
- US bonds are mostly exempt and are not told apart here, so a US bond fund counts: the number errs upwards.

## Consequences
- XY15's five warnings are now rules among eight; `/ledger/risk` gives each its message's state, and `/ledger/health` and
  `/ledger/guard/check` are new. The Claude tool `portfolio_risk` reads the same answer behind XY16's switch, and a test holds
  that no tool reads the notification centre or Today, which now may name a holding.
- `nyse_last_close` moved to the trading calendar, for the backfill and the guard.
- RM10 adds the employer's shares, which are US assets not in the ledger: until then the screen says what it counts.

## Alternatives considered
- **A check on every price:** more messages about the same crossing, and a number that differs from the page's closes.
- **Re-arming at the threshold itself:** a holding at 20% would write every other day.
- **A first warning at 80% of the $60,000:** the user chose one message.
- **Counting the broker's cash:** the user chose a line of its own.
- **LK7's band (`schmitt` in `app/analysis/expr_eval.py`):** it runs over a whole series of bars; the guard keeps a small state
  between days, per item, and its test holds it to a scalar model of the same rule.
