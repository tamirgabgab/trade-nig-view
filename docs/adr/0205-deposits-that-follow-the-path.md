# ADR 0205 — Deposits that follow the path: value averaging, buy the dip and a glide path

- Status: Accepted (2026-12-20)
- Round: TY4 (`docs/TY_PLAN.md`); the user's answers are under "Answers (2026-12-20, before TY4)". No existing number
  moved: a request without `deposit_rule` and `glide` takes the engines' old code paths, and a snapshot of the
  market engine's outputs over its test plans taken before TY4 matched after it, entry by entry. No new table and
  no new dependency: the fields live in the Market request and the stored Planner form.

## Context
Every Planner deposit was bought as typed. Three common ways of saving decide the amounts as the market moves:
value averaging (Edleson: deposit what brings the account to a path), keeping the savings in cash for a fall, and a
glide path (the mix grows safer as the sale nears). Each makes a deposit depend on the account or the prices before
it, which the market engine's vectorised pass did not allow.

## Decisions
- **One module of rules** (`app.planner.deposit_rules`): `averaging` (the path $T_j$ and the bounds of each deposit
  the rule decides), `dip` (a pre-pass over the saving days that returns the deposits the account gets, the cash
  left and its interest and tax), `glide` (the weights by day) and `ruled`, which applies a request's rule to its
  typed schedule. The typed dates stay; one-off deposits are bought as typed; the rule decides the recurring ones.
- **Value averaging inside both engines.** The amount is decided at the month-end event where the deposit joins
  the account (`market.decide`), from the account on the last close before the purchase, so no later bar is read;
  the deposit's purchase arrays are scaled in place. The same code runs in the END pass (`run_market`) and the
  tax-by-year account (`tax_years.run_yearly`). The path is the typed schedule grown at exactly $r$ (5 % real by
  default), each deposit clipped to $[0, 3A_j]$. Selling above the path takes the share $(V - T)/V$ of every lot at
  that event, taxed first in, first out in its year; it is refused once the tax is paid at the end (no year to tax
  it in), and the frontend disables it then.
- **Buy the dip before the account.** The fall is the mix's total-return index in shekels against its peak over
  all the history there is, on the last close before each saving day; the cash earns the Bank of Israel's rate (a
  scenario's when one is on, the last value held past the data) less 0.5 %, its nominal interest taxed 15 % each
  year. The cash keeps the tax due on the year's interest so far, so it never goes below zero. The cash left at the
  end counts in the value; where the plan is handed over (Withdraw's plan, a retirement's first phase) it goes in
  on the last saving day. A plan where no fall bought is refused with the reason.
- **A glide path in the purchase weights.** Each deposit buys the weights of its day, linear or in yearly steps from
  the mix's weights to the target weights on the sale day (reached on that day, a plan under a year included); a yearly rebalance and its refund go to the weights of
  their year's end. A glide to today's weights is bit-identical to no glide. Withdrawals keep the mix's weights.
- **Beside plain deposits.** The response's `deposit_rule` sets the rule against a second run on the same dates:
  value averaging's money spread equally over the deposits it decided, buy the dip's savings as typed, each side
  with what it put in, its largest deposit, what it sold, its net value and net XIRR. The savings vehicles get the
  amounts the rule decided; their table's account row leaves out the dip's cash (it would wait beside a fund alike,
  with the account's own net XIRR) and counts the money sold above the path, which the funds never sell.
- **The totals count what the rule left outside the account** (the user's answer: the cash left counts in the final
  value). Under buy the dip the summary's deposited is the savings, its net value adds the cash left, its net gain,
  net XIRR and real value follow, and its gross gain adds the cash's interest; under value averaging the money sold
  reaches the net gain. The value at the end, the costs and the gross XIRR stay the invested account's; under buy the
  dip the gross gain less the capital gains tax exceeds the net gain by the tax on the cash's interest.
- **Where.** The Market tab and Withdraw's plan (`toMarketRequest`), and both phases' realizations, each on its own
  path (one-market worlds drop the glide); Compare's options keep their deposits as typed (`toRequest`). A form
  stored before TY4 loads buying as typed.

## Consequences
- The Market tab can answer how value averaging, waiting for a fall and a safer mix near the sale would have done
  on history, each beside plain deposits, and the same choice flows into Withdraw and both phases.
- Both phases run about 10 % slower with value averaging (the decision runs inside each realization's loop).
- Known limits: value averaging assumes the money for a large deposit is there; the dip's cash is a deposit at one
  rate with no risk; the fall reads the mix on closes only; Compare does not take a rule.
