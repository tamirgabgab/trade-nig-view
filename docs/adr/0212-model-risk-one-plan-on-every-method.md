# ADR 0212 — Model risk: one plan on every method

- Status: Accepted (2026-12-20)
- Round: TY11 (`docs/TY_PLAN.md`), the close of Phase TY; the user's answers are under "Answers (2026-12-20, before
  TY11)". No existing number moved: each row is the plan's own Run history or Simulate, called unchanged (a test
  checks a row against the plain call to 1e-12). No new table, no new dependency.

## Context
A withdrawal plan's P(success) is read off one way of drawing the worlds. Phase TY added six (TY6) beside every start
of history, and each rests on an assumption: history repeats in blocks, a lognormal market, K2's family, two regimes.
How much the answer moves when only that assumption changes was not on screen.

## Decisions
- **One request, many methods** (`app.api.withdraw_risk`): `ModelRiskRequest` is Simulate's request plus `methods`,
  all seven by default (every start of history, then `bootstrap`, `stationary`, `iid`, `monte_carlo`, `families`,
  `regimes`), in that order, repeats dropped. Each method runs as its own request: `windows` through Run history's
  `study_report`, the rest through Simulate's `simulate_report` with only the method changed, the same seed, worlds
  and form. Searches (`solve_capital`) are off: the table compares the plan as entered.
- **K2's family on a normal family runs Student-t** with the form's degrees of freedom (5 by default): normal shocks
  on one market are the lognormal model again, a row that would add nothing. The row's note says so.
- **What each row plays, so the spread is the method's** (found by the round's code review): K2's family and the
  two regimes run on the form's typed fields whatever the form's method; a rescale of history moves history's months
  only, so the modelled methods run unrescaled (their note says so); every start of history plays no crisis first
  and no rescale, so with either it is shown with that note and left out of the spread.
- **A method that cannot run is a row with why** (history's months on an assumed return, two regimes on an assumed
  return, a modelled market with no volatility): the `PlanError`'s message, and it is left out of the spread.
- **The row**: P(success) (`bounds[1].lasts`, the cost share entered), the objective's P10, P50 and P90 over the
  realizations (or the share that met a goal), the median real money left, the count, and whether it is the form's
  own method.
- **The spread** is the largest less the smallest over the rows that ran (`spread_of`), for P(success), the median,
  the goal's share and the money left. Above 10 percentage points of P(success) (`DEPENDS`) the sentence says the
  answer depends on the assumption; with fewer than two rows there is no spread.
- **The API**: `POST /planner/withdraw/model-risk` (in the request) and `POST /planner/withdraw/model-risk/job` with
  `GET /planner/withdraw/model-risk/jobs/{id}` (a job, one tick a method: seconds each).
- **The screen**: Withdraw's **Model risk** button runs the job with its bar and Cancel; **Model risk runs** under
  History and simulated worlds ticks the methods (stored as an object of booleans, which the store's reader keeps
  box by box); the table **Model risk: the same plan on every method** with its Spread row, the sentence and the
  assumptions. An edit clears the table and its error. Both phases have no Model risk (a note in the box's place).
- **Learn page:** "Model risk" in `simulated-worlds`, its example's spread computed by `spread_of` in
  `tests/unit/planner/test_learn_examples.py`.

## Consequences
- The assumption behind the worlds is a visible part of the answer: a plan whose P(success) moves 30 points between
  methods is read differently from one that moves 3.
- Known limits: seven runs take seven times a Simulate; each row's P(success) carries its own sampling error, so a
  spread of a few points at a few hundred worlds is noise, not model risk; both phases (M6) are not compared.
