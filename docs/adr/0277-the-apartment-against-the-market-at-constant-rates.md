# ADR 0277 — The apartment against the market at constant rates, and every solution of a breakeven

- Status: Accepted (2026-12-26)
- Rounds: CR1 (the model and the solver) and CR2 (Compare's section). Builds on ADR 0021 and 0023 (Compare and its
  breakevens), 0208 (the waterfall and the breakeven map) and 0273 (an explanation is computed from its parts). No new
  dependency, no change of `app.db` or of the settings, no Claude tool.

## Context
Compare runs day by day on paths, so "what if every rate were constant" could be asked only one input at a time, by a
breakeven or by the map, and the answer came as one number without its parts. The user asked for the general equation
with its special cases, over every constant: the returns, the loan, inflation, the capital gains tax, the deposit and
management fees and the rest.

Asked before building, the user chose: values that start from the plan, with sliders that change the section alone; one
chart with an axis to pick; the surtax and a refinancing as extras (a yearly change of the dollar was offered and not
chosen); and every solution of a breakeven, with who leads between them.

## Decisions
- **One model, tested against the engine.** `app.planner.constant` is Compare's "same money" rule on months: the two
  accounts differ by the apartment's flows alone, each grown at the market's rate. The apartment is `app.planner.home`
  itself on constant series, and an account is a sum over its lots, since fees, a monthly amount and the law's caps
  break a single power series. On assets priced once a month it equals `app.planner.scenario` to 1e-9; on daily ones it
  differs by the calendar (under 0.2% of the end values on the tested plans), and the section shows the engine's number
  beside its own.
- **The live equation is its parts.** By ADR 0273 no formula's text stands beside a number, because it drifts. The
  section shows the terms of the sum in shekels of the last day, and a test adds them up to the difference. The
  symbols and the derivation are on the learn page, whose example a test computes from the model.
- **The start is the plan.** A path becomes its average yearly rate over the plan (a track's rate by the balance it ran on).
  A slider moves one input and nothing else: rates are not tied to each other. Only what must follow does: the
  equity is held to the price, and the purchase tax follows its table until it is moved.
- **A fee or a tax moves both options' accounts** by the same factor (from zero, by the same amount), up to the end of
  its slider, so equal accounts stay equal; moved to zero, it is zero in both.
- **Each point of the curve is the section moved there:** the same inputs, asked again with that one value.
- **The surtax and the refinancing are in this section only.** Compare's engine, history and the simulations do not have
  them, and the section says so and shows its number without them beside the engine's. The surtax takes the year of
  the sale alone, at the rates of the income-tax tables. That an apartment's gain joins it only when the sale is not
  exempt and is above about ₪5.38 million comes from accountants' summaries: **the law's text was not read**, and the
  screen says it.
- **Loan to value** is a chart of its own in the Apartment tab: the balance over the value on the same months, no new number.

### The solver
`study.leads` reads who leads on a grid over the range and bisects between two points where the leader changes;
`study.crossings` gives every such value, the two ends of a stretch of equality included. This changes answers that were wrong, and
only those:

| Case | Before | After |
|---|---|---|
| The two options are identical | −20.00%, the low end of the range | "Equal at every value" |
| A slope objective, two apartments, by appreciation | none | −33.25% and −16.40%, with who leads between them |
| Equal over a stretch between two leads (B ahead to 3%, equal to 20%, then A; the test's own function) | 3.00%, one end | 3.00% and 20.00%, both ends |
| One crossing | the bisection's number | the same number, bit for bit |

A single number (`appreciation`, `market_return` and so on) is null when there are several, and `solved` lists them: a
row of the breakeven map with several shows a dot at each and its line breaks there, where it had one point before. The
map's search reads more points a row, so it takes about 750 runs of the plan, not 650.

- *Not chosen:* one closed formula for the whole answer (true only without fees and taxes, where a test holds it); a
  derivative or an elasticity per input (the parts and the curve say it in shekels); two inputs at once, which is the
  breakeven map; the user's ledger as the surtax's income (it is personal: the income is typed).

## Consequences
- `POST /api/planner/constant` answers in about 0.2 s on a plan of 25 years, so the sliders ask again as they move.
- Two crossings between the same two points of the grid are not seen (41 points along the section's axis, 9 to 13 for a
  breakeven).
- A rule added to the account's taxes or fees must be added to the model too, with its case in `test_constant.py`, which holds
  the model to the engine.
- Three or four options: the section holds its pair alone, to that apartment's sale, and says so.
