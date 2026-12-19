# ADR 0198 — What counts as better: one objective for Compare and Withdraw

- Status: Accepted (2026-12-19)
- Round: TY0 (`docs/TY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before TY0)". At the default (the
  end value) no number, card or CSV column moved; every existing response field is as it was. No new table: the
  objective is a field of the settings document and of the saved scenario.

## Context
Compare and Withdraw ranked everything by the end value. A plan that ends high after a deep fall, or one that pays a
steady income and leaves little, was judged by one number. TY0 lets the user choose what "better" means, once for
the whole Planner.

## Decisions
- **One function** (`app/planner/objective.py`): `score(objective, times, worth, income, goal)` on the real net-worth
  path (shekels of the first day). The kinds: `end_value`, `average` (the trapezoid area over the span: area and
  average are one objective), `drawdown` (W_T(1 − λD), D the deepest fall from a peak), `slope` (OLS over the last
  N years), `goal` (1 when W_T ≥ G), and, needing a plan's withdrawals, `withdrawals`, `present_value` (each month
  discounted at r, plus β times what is left), `consumption` (the CRRA certainty-equivalent of each year's mean
  monthly income, γ) and `worst_year`. A golden scalar model and property tests check it.
- **Compare's path** is the pre-exit worth path in real terms with its last point replaced by the net end value
  (after the exit costs and the tax). Compare has no withdrawals: an income objective is scored as the end value,
  with a warning, and is greyed in its selector.
- **New fields only.** `objective` in the run, history, simulation, Withdraw, Withdraw study and Simulate responses,
  `x_objective`/`y_objective` on windows and samples, `objective_difference` on the win map. P(A > B) at the end
  value on real values equals the nominal one, since both sides share the deflator.
- **Breakevens** follow every continuous objective; a goal (an indicator, no root to find) keeps the end value and
  says so. The tornado and the sustainable amount keep the end value.
- **Defaults** (answers): r = 2%, β = 0.5, γ = 2, λ = 1, N = 5; the goal defaults to the real money put in
  (Compare) or the real start worth (Withdraw), sent as null. Settings › Planner holds a new scenario's objective;
  the saved scenario keeps its own (`compare.objective`).
- **The screen**: a "What counts as better" card in Compare and Withdraw; the simulation's Measure gains the
  objective, its default when the objective is not the end value; Withdraw shows a histogram of the objective (a
  goal: the share that met it). CSV files add the objective columns only when it is not the end value.

## Consequences
- A plan can be ranked by the income it pays or the ride it gives, on the same draws as before.
- The learn page `what-counts-as-better` gives the formulas with a worked example pinned by a test.
