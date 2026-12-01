# ADR 0081 — Planner results: a guide before a run, errors under their inputs, a headline with groups

- Status: Accepted (2026-12-01)

## Context
G6 (`docs/DESIGN_PLAN.md`) is the Planner's result side. Before a run it was empty; a run's error was one line over
the results, far from the input it was about; and the Market and Apartment results were a grid of a dozen cards of
equal weight. The user's answers (2026-12-01, recorded in `docs/DESIGN_PLAN.md`): a short guide before a run; an
error under its field with a fix button beside it, and a short line on the result side leading to the field; one
headline (the net value on the sale day) with three numbers beside it, then three groups; a fix button only for a date
error with one answer, which moves the date and does not run. Compare stays factual.

## Decision
- **The error names its input.** A planner error may carry two more problem+json members besides `code`:
  - `field`: the input it is about, one of `deposits` (the first deposit's date or a recurring start), `sell`
    (Sell everything on), `withdraw_start` (Starts on) and `withdraw_years` (Years);
  - `fix`: an ISO date that clears it, sent only when there is one.

  `PlanError(message, field, fix)` (`planner/market.py`) carries them, `InvalidPlanError.at_field` passes them to the
  response and `ChartLabError.extra()` adds them to the body. Only `POST /api/planner/market` and
  `POST /api/planner/withdraw` send them; the scenario and study endpoints, whose dates are not the user's inputs,
  do not.
- **How the fix is found** (no number changes; the run is unchanged):
  - Start: the latest first bar across the mix's assets, plus the longest lead of any timed deposit (one bought on
    the day before its own, Tokyo's morning), so every deposit moved there buys on a day with data.
  - Sale: the earliest, across the assets, of each asset's last bar on or before the end, offered only when it
    still falls after the last deposit (a sale on or before a deposit would leave it out).
  - Withdrawal start: the latest first bar across the mix. Years and "the end must be after the last deposit" carry
    a field and no fix.
- **The frontend shows it under the input.** `ApiError` keeps `field` and `fix` (a fix that is not an ISO date is
  dropped). The input gets `aria-invalid` and `aria-describedby` to the message under it (`role="alert"`), with a
  button "Start on DD/MM/YYYY" / "Sell on DD/MM/YYYY". The button moves the date(s) and does not run, so the user
  sees what changed first:
  - deposits: every one-off date and recurring start before the fix moves to it; a moved series drops the payments
    before the fix (its count), so it still ends when it did;
  - sell and the withdrawal start: the one date.

  The result side keeps one line, "One input stops the run: …", and a "Go to the field" button that focuses the
  input. An error with no field, or a field not shown on the tab, is shown whole on the result side as before.
  The error is kept with the inputs it was for, so an edit, a Reset or the other option clears it (the Withdraw
  tab's from the Market tab's inputs too, for a plan run from it).
- **A guide before a run** on every Planner tab: what the tab answers, three steps, and a run button
  (`PlannerGuide`).
- **A headline with groups** for Market and Apartment (`PlannerHeadline`): the net value on the sale day, three
  numbers beside it, then three titled groups of rows. Every number the cards showed is kept, its note on hover.
  - Market: Money (deposited, value at the end, gross gain), Costs (capital-gains tax, fees, dividend tax),
    Returns (yearly gross, yearly net real).
  - Apartment: Purchase, Until the sale, The sale.

## Consequences
- The API contract gains two optional problem+json members (`docs/ARCHITECTURE.md §9`); the OpenAPI types are
  unchanged (errors are not in the schema).
- The other planner errors (weights, amounts, a missing exchange rate, a bar missing between a deposit and the end)
  stay on the result side, as before.
- The responses of every run are unchanged (checked against a baseline of the four planner endpoints).
