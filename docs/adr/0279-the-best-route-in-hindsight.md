# ADR 0279 — The best route in hindsight: a search over decision dates

- Status: Accepted (2026-12-27), amended by ADR [0280](0280-the-replay-of-a-route-day-by-day.md) the same day: cash waits only for a purchase or
  the end, and the bound counts what a loss given back could have earned in cash
- Round: MX1 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)): the search, with no screen. Builds on ADR 0019 (the market account), 0096
  (the tax by the law) and 0216 (the order of losses). No new dependency, no change of `app.db`, of the settings, of the API or of
  any existing number; no Claude tool.

## Context
The user asked what a group of stocks could have earned at most, net of tax, had the best decisions been known, when a decision is allowed
only once in a while (a year, half a year). `run_market` buys a fixed mix on given dates and sells once: it cannot choose, nor sell on
the way.

Asked before building, the user chose: commissions of 0.08% to buy and 0.06% to sell as this tool's defaults only; the **nominal** tax base
as the default, as in the Market plan; a sale and the purchase after it on the same day at the close; and the currency conversion fee
already in this round, 0% at first. From the plan: decide once a year on January's first trading day, the money of a deposit waits in a
money-market fund at 2% gross, and the plan's first day always counts as a decision.

## Decisions
### Dynamic programming over legs
- **A leg** is one purchase and one sale. All of its commissions, reinvested dividends, management fee, currency and tax are in one number,
  the net shekels for each shekel put in. It is a difference of running sums, so it costs the same whatever its length, and it equals
  `run_market` of one deposit on the four tax bases.
- **The search** goes from the end backwards and keeps, for every date, the most a shekel in cash can still become. A purchase starts a new
  cost, so no leg's tax depends on another's, and every cost is a share of the sum: the best route of a shekel does not depend on the others.
  Nothing faster is exact, since any leg may be the best one.
- **Dollars stay dollars** between a sale and a purchase of the same day: a second value for every date, of a shekel's worth of dollars. The
  conversion fee is paid only when money really crosses, and is not taken off the taxed gain.

### Exact is computed, not claimed
The plan said that a losing sale is never on the best route, so the law's set-off of losses could be ignored. **That is wrong**: a stock can end
above what was paid and still be a loss to the tax, as its reinvested dividends were added to its cost. So the search runs twice: once with
every sale taxed by itself, and once with every loss given back whole on its own day, which is a **bound** no plan can pass. `Route.exact`
is whether the two meet. On 240 invented plans with yearly decisions, 60 on each base, all did.

The order of sale is said too: the search sells each purchase on its own best date, while the tax takes units first in, first out unless the
seller proves otherwise. `Route.in_order` is false when a later purchase of a stock, or of cash, is sold before an earlier one (7 of the 240).

### The dates
- A decision waits for the first day on which **every stock that trades around then has a bar**, so New York and Tel Aviv decide together.
- **A holding is measured between the calendar's own dates**, not the trading days they fell on: from January to January is twelve months, though
  the first trading day moves. Without it a limit of twelve months kept a yearly plan in cash every other year (found in review).
- A stock joins on its first bar and is sold on its last, however short it was held. A plan that ends after every stock's data is refused.

### Cash
- **A leg like any other**: a fund with a price on every day. The account's management fee comes off its yield day by day, and money steps out of a
  fund that yields less than the fee, so cash never loses. The search and its bound rest on that.
- **The tax.** A unit of a mutual fund is a security, and an individual pays at most 25% on its **real** gain: the Income Tax Ordinance,
  sections 88 and 91(b)(1), read in the National Insurance Institute's copy on 2026-12-27. The fund follows the plan's base: on the nominal one, the
  default, its whole gain is taxed. On the real base it takes the law's caps, or a falling CPI would tax money that earned nothing (found in
  review). A bank deposit pays 15% of its interest as paid (`capital_gains.RULES`, "interest").
- **No commission on the fund.** That banks may not charge one is said by the press; no official page could be read from here.

### Deposits
`Recurring` takes an interval in days, a raise by a share or a sum after every deposit or once a year, and a typed list of amounts. The defaults leave
every saved plan's deposits as they were. The API and the form get them in MX3a.

### Adj Close
Yahoo's Adj Close holds the dividends, and it is where they are read from: the ratio of Adj Close to Close says when one was paid and how much. It is not used
as the price itself, since it reinvests a dividend whole, with no tax. With no tax and no costs a leg is exactly the ratio of two adjusted closes,
and a test holds it.

## How it is held
- A scalar model walks every calendar day of a leg and tries **every** route of a plan, on ten plans; the dates are checked on 216 calendars.
- Sixteen recorded answers of a linear programme, which may split any sum any way, over random legs. `scripts/make_hindsight_fixtures.py` writes them with
  `uv run --with scipy`; `scipy` is not a dependency.
- Properties: more to choose from never leaves less, a dearer plan never leaves more, no random route passes the best.
- 20 faults put in the code on purpose, each caught by a test. The first tests missed four of the first eight, and were added to.
- No module but the tab may import the search (a test): it knows the future.

## Consequences
- 60 stocks over 30 years with monthly decisions take 0.3 s; a budget of 2 s is checked nightly.
- The flat monthly fee, a minimum commission, whole shares and the surtax are not in the search: they tie every shekel to the others. MX2's replay counts
  the first three (ADR 0280), and the search's sum stays a bound for the fee and the commission. It is none for whole shares, whose dividends wait in cash.
- Another market's stock can move the decision dates by days, so adding one is not always for the better.
- *Not chosen:* the law's base as the default (the user kept nominal); buying the day after a sale; `scipy` as a dependency.
