# ADR 0244 — The employer's shares beside the portfolio, and goals with odds

- Status: Accepted (2026-12-23)
- Round: RM10 (`docs/RM_PLAN.md`, Phase RM); extends ADR 0232 (the paths and the stand-ins) and the Planner's section 102 rules
  (`planner/equity_lots.py`). `app.db` is at schema version 18 (`ledger_awards`, `ledger_goals`). No new dependency, no
  Claude tool.

## Context
A salary, RSU grants and ESPP purchases often hang on one company, and no tab showed how much of everything does. The
Planner's Equity tab is a form for a plan, not a record. The Planner also has odds of a goal, but on a plan and not on what is
held. The user's eight answers are in the plan: the shares are with the trustee and in no account of the ledger; they are
recorded in the Portfolio page and can be filled from the Equity tab; what has not vested is a second number beside the first;
they are in a new exposure table, in Net worth and, behind a switch, in Stress; a goal has two odds side by side, the accounts
the user picks, an amount after tax in today's shekels, and the employer's shares only when asked for.

## Decision
### The employer's shares
- **A record of their own** (`ledger/employer.py`, `/ledger/employer`, `/ledger/awards`): an RSU grant or an ESPP purchase, in
  units and prices as they count today, after any split. An RSU vests by `equity_lots.vest_dates`; what was sold comes off
  the oldest tranches. They are in no account, so nothing is counted twice.
- **Filled from the Planner's form** as a proposal: the grants and purchases it would have given by today, each with a tick. It
  is computed from a plan, so the user checks it against the trustee's statement.
- **The tax if sold today** is section 102's, tranche by tranche, by Settings › Equity's track and months, on top of the yearly
  income of Settings › Tax and of selling the whole portfolio too. With no income typed the work part is taxed at the top
  rate, and the screen says so. The loss that sale would leave unused is set against their capital gain; a capital loss of
  theirs saves no tax here.
- **Under section 3(i)** a purchase's reference counts as paid: its discount was taxed at the purchase.
- **A split after an award was saved** is warned of, since the closes are rescaled by it and units left as typed are worth a
  fraction. The daily check (ADR 0228) and Check splits read the splits, the ledger's health lists them, and the user
  corrects the units, as in the ledger. They are not rescaled by themselves: Yahoo lists some spin-offs as splits. The warning
  goes only when the user says that the units count it: a correction of another field, or of the units before the split was
  read, proves nothing.
- **What has not vested** is in no total: it is lost by leaving.
- **The exposure table** has three columns (the portfolio, with what vested, with everything) and five rows: the employer, its
  sector, its currency, the largest holding and the five largest. A fund is not looked into.
- **The net worth's chart is without them**: the days they were sold are not recorded, so a past value would be a guess.

### The goals
- **A goal** (`ledger/goals.py`, `/ledger/goals`): a name, a day, an amount after tax, a monthly deposit, the accounts that serve
  it, and the employer's vested shares when ticked. In today's shekels at first: the amount and the deposit rise with the CPI.
- **2,000 worlds** string 12-month blocks of the past together: each account's mix of today, the dollar and the CPI of the same
  months, with RM5's paths and stand-ins. At least 60 whole months are needed, and the seed is fixed, so the same goal has the
  same odds. An odds of 80% is within two points.
- **Two means.** By history as it was; cautious with the same swings and an average of 3% a year above prices (Settings ›
  Portfolio), never above the history's. A good past of a few years is the largest error in such a number, so the two are always
  shown together.
- **The employer's share grows on average like the index** (SPY in shekels) in both, with its own swings, as in ES5: one that
  won is not taken to go on winning.
- **The deposit a goal needs**: what is left on the day only rises with the deposit, so each world has the least one that
  reaches the goal, found by halving. The one for 80% (Settings) is the 80th percentile of those: one pass, with no search
  over noisy odds.
- **The tax on the day** is Settings › Tax's on each account's gain, indexed by the mix's own share of the dollar and the CPI,
  with the losses of one account against the others. The shares' work income stands under the surtax too. A study fund, a provident fund and a pension are exempt.
- **How much past stands behind it** is said beside the odds, in months and in separate spans as long as the way to the goal.

### Both
- **Claude reads neither**, with XY16's switch on or off: no field of theirs is in a route one of its tools reads, and a test
  fails if one gets there. No Telegram message names one.
- **Where**: the shares in Holdings, the exposure in Allocation, the goals in a tab of their own.

## Consequences
- What the goal's odds leave out: the tax of restoring the mix every month, the tax of the dividends on the way, the fee of
  selling, and interest on shekel cash. All but the last flatter the odds a little; the screen says all four.
- A holding with no path stays at its value, and one with an unknown cost in shekels has no gain to tax. Both are warned of. An
  employer's share with no path leaves its goal without odds and says why: it may be most of what serves it.
- With a way of 10 years, 26 years of past hold about 2.6 separate spans, and the screen says how many. Under one, it calls the odds a sketch.
- **The US assets against $60,000 (ADR 0228) stay without the employer's shares.** That ADR left them to this round; the user
  was offered it and did not pick it. The row goes on saying what it counts.

## Alternatives considered
- **The shares as an account of the ledger**: section 102 has its own basis and its own rates, and their rows would enter the
  tax papers, which are of the securities held at a broker.
- **Reading the Planner's form each time**: a change of a plan would rewrite what is owned.
- **One number with the unvested shares at a discount**: the discount would be a guess. Two numbers say more.
- **One mean**, history's or a cautious one: the first promises a lucky past, the second hides what the past was.
- **A search for the deposit over the odds**: slower, and it stops where the noise lets it.
- **A share of an account for each goal**: more to type and to keep right. An account in two goals is warned of instead.
