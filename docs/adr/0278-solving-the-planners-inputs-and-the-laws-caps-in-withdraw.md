# ADR 0278 — Solving the Planner's inputs, and the law's caps in Withdraw

- Status: Accepted (2026-12-27)
- Rounds: CR3 (what reaches a goal, the breakeven price and equity, the return a withdrawal needs) and CR4 (the law's caps
  in Withdraw, and the day a capital was bought). Builds on ADR 0277 (`study.leads`, every solution), 0030 (the
  withdrawals), 0096 (the tax by year and by the law) and 0216 (the law's caps in the Market tab). No new dependency, no
  change of `app.db`, of the settings or of a default, no Claude tool.

## Context
The Planner could solve four inputs of a comparison (appreciation, market return, mortgage rates, rent) and, for a withdrawal, the
sustainable amount, the target, the horizon and the capital. It could not say what it takes to reach a net amount, at
which price an apartment is even, or which return a withdrawal rests on.

Withdraw taxed a sale "by the law" on its gain over the indexed cost and said that the law's caps were not applied. The caps are
part of the rule the tab names: an index rise above the gain only cancels it, and a fall of the index is not a gain. A
capital at a cost share also linked its cost only from the plan's first day, as if it had been bought then.

Asked before building, the user chose: two answers for the deposits of a goal (the recurring ones and the one-off sum); also the
day a goal is reached and the return a withdrawal needs; the nominal base stays the default; and an optional average
purchase date beside the cost share.

## Decisions
### What was already there, and stays
The sustainable amount, the targets that last, the horizon and the capital needed are not built again. The breakevens of
appreciation, market return, mortgage rates and rent keep their numbers bit for bit. Withdraw's solves keep theirs on the
nominal, real and currency bases; by the law they move with the engine they are solved on.

### CR3 — solving over the engine
- **No second model.** Every answer is found by running the plan itself at other values, with the grid and bisection of
  ADR 0277. A closed form (its derivation is in `app.planner.goal`) only says where to look first. A test types each
  answer back into the plan and gets the goal, for plain plans, fees, a flat fee, tax by year, by the law, a tax shield,
  CPI-indexed deposits, value averaging, buy the dip and a glide path.
- **A goal** is a net value in shekels of the first deposit's day, the number the Market tab calls "Net value, real". Four
  answers, each with the rest of the plan as typed: the recurring deposits' multiple, the one-off deposits' (with none
  typed: one on the first day), one constant yearly return of every asset, and the first day a sale gives the goal.
  - The return replaces prices only. Each asset keeps its weight, its kind and the index its cost is linked to, so a
    dollar asset's gain by the law still follows the dollar.
  - Buy the dip has no constant return: it waits for the mix's own falls. The money it holds in cash counts.
  - The day is not a crossing to bisect, because prices fall too. Month dates are read in order, then the days of the
    month before the first one that reaches it. A goal reached and lost between two month dates is not seen, and the
    screen says so.
- **The breakeven price and equity** are offered when exactly one option of the pair holds an apartment (the equity also needs a
  loan). A price keeps the equity in shekels, up to the whole price. Every track is multiplied by one factor, the rule
  that the constant-rates section already had (`home.financed`, now shared). The card says the loan's share of the price; the
  search does not stop at a bank's limit.
- **The return needed** is the lowest constant yearly return with which a withdrawal plan lasts, with its own rule, fees, tax,
  lots and apartment. Rules of a share alone have none.

### CR4 — the caps, lot by lot
- With $p$ what a unit sells for, $c$ its cost as paid and $\hat c$ that cost moved by its index, the taxed result is
  $p - \operatorname{median}(p, c, \hat c)$ (proof in `app.planner.withdraw`). It cannot be read from the sum of the lots' indexed
  costs, so by the law both costs travel with every lot, through both engines (one pooled lot, known lots), both phases
  and Track. The other bases carry nothing new and run as before.
- **A capital at a cost share is one purchase**, so its caps are on the average; the results say so. A Market plan's lots have
  their own.
- **Capital bought on** links the cost from that day by what was published until the plan's first day. It is a fact of that day, so
  every window and every world uses the same number, as they do the cost share. Empty: as before. On the nominal base, or
  with no capital, the date is not read.

## What moved, before and after
Only plans **by the law** in Withdraw, in both phases and in Track. In 100 recorded runs, the 77 on the nominal, real
and currency bases and of the Market tab are the same bit for bit, and 23 by the law moved. It goes both ways: a dollar
that fell no longer adds gain (less tax), and an index above the gain no longer makes a loss to set off (more tax).

One purchase, ₪4,000 a month, the published CPI and dollar rate:

| Plan by the law | Tax, before | Tax, after | Balance at the end |
|---|---|---|---|
| A dollar asset, +7 % a year in dollars, 2002–2012 (the dollar fell) | 39,965 | 19,348 | +3.27 % |
| The same, 2015–2025 | 38,543 | 29,568 | +1.20 % |
| The same, 1996–2016 | 193,995 | 193,983 | 0.00 % |
| A shekel asset, +5 % a year, 2005–2025 (always above the CPI) | 81,837 | 81,837 | the same |
| A shekel asset, 2 % a year (below the CPI for years) | 3,666 | 7,897 | −6.75 % |
| A shekel asset, 0 % for 8 years, then 9 % | 31,888 | 49,774 | −9.88 % |

## Consequences
- `POST /api/planner/market/goal` runs the plan about 90 to 190 times, 0.3 to 1.4 s on a test plan of ten years, asked for by a
  button. Compare's `/planner/run` takes about 0.3 s more on the test plan, and a withdrawal 0.2 to 0.6 s more for the return needed.
- A thousand worlds of a plan with 240 known lots by the law take 1.5 s with one asset and 4.2 s with three, where they
  took 0.5 and 1.1 s. The other bases take what they took.
- A rule added to the account's taxes must state what it does to a unit's result on both costs, and gets its case in
  `test_withdraw_law.py`, which holds both engines to a scalar loop over the lots.
- A date before the CPI's or the dollar rate's first value is refused where that index is read.
- A plan by the law tracked before this change still opens and runs from today. Its saved fan and its share of worlds at the
  save are of the old rule and are not made again, while from today is of the new one: to compare like with like, track it
  again.
- *Not chosen:* the law's base as the default (the user kept nominal); a list of purchases in Withdraw (a Market plan
  gives real lots); two inputs solved at once (the breakeven map draws one such pair).
