# Phase TY review: the findings register (TY11)

> Created by TY11 (2026-12-20), the close of Phase TY ([TY_PLAN.md](TY_PLAN.md)). Rounds TY0 to TY10 were checked
> against the plan's item 34 ("a learn page for every new rule, deposit kind and generator, each worked example
> pinned to the engine"), and TY11's own code went through the round's code review. Each finding has an id, a
> severity, a location and a status. A fix names its commit.
>
> **Severity:** high = a wrong number or a broken promise the user would act on; medium = wrong in some cases;
> low = a small inaccuracy, a misleading text or a gap in the tests; info = measured, nothing to fix.
> **Status:** **fixed**; **documented** (a known limit, written where the user reads it); **deferred** (changes
> no number, not fixed here, with the reason).

## How it was read

- **The learn pages (item 34).** Every page a TY round added to or changed (`what-counts-as-better`,
  `withdrawals`, `sustainable-withdrawals`, `deposit-rules`, `synthetic-symbols`, `simulated-worlds`, `same-money`,
  `net-worth-fan`, `outcome-scatter`, `waterfall`, `breakeven-map`, `plan-against-reality`) was read section by
  section against its round's ADR (0199 to 0211), and each number it prints was looked for in a test that both
  computes it with the engine and reads it off the page (`shows()`). A number in prose that no test reads, or a
  formula with no number under it, is a gap.
- **TY11's code** (`app/api/withdraw_risk.py`, the Withdraw tab's Model risk) went through the round's code review
  at `high` on `525b4b5a..HEAD`; its three findings are below.
- **Not done here:** a second reading of rounds TY0 to TY10's code. Each of them went through its own code review
  (findings fixed in those rounds, in `HANDOFF.md`'s session logs), and no existing number moved in any round (each
  round's snapshot test, e.g. `test_ty10_unchanged.py`).
- **Review coverage:** the high code review read `525b4b5a..HEAD`; the fixes after it (`9269e23f`, TY-12's demo-day check and `test_a_crisis_first_leaves_every_start_out_of_the_spread`) were read again by hand, each with a test that fails without it.

## Findings

| Id | Sev | Where | Finding | Status |
|---|---|---|---|---|
| TY-1 | low | `docs/indicators/simulated-worlds.md` (TY6) | Stationary blocks, single months, the rescale, K2's family with its copula, two regimes and a crisis first had formulas but no worked example; the regimes' "50 months of bull and 12.5 of bear, 80 % of the time" was prose no test read. | fixed in `1b9e9b6c`: five examples, `test_learn_examples_ty.py::test_simulated_worlds_*` (the regimes' share also measured on 400 seeds) |
| TY-2 | low | `docs/indicators/synthetic-symbols.md` (TY5) | The bootstraps by day, week or month (single draws, circular blocks, stationary) had no example. | fixed in `1b9e9b6c`: `test_synthetic_symbols_bootstraps`, `test_synthetic_symbols_weekly_units` |
| TY-3 | low | `withdrawals.md`, `sustainable-withdrawals.md` (TY3) | Money in, a repeating event, a personal inflation and the capital needed had no numbers. | fixed in `1b9e9b6c`: `test_withdrawals_money_in_repeats_and_personal_inflation`, `test_sustainable_withdrawals_capital_needed` |
| TY-4 | low | `withdrawals.md` (TY1) | The targets that last (the lowest and the highest target the solver finds) were prose only. | fixed in `1b9e9b6c`: `test_withdrawals_targets_that_last`, on the real `run_many` |
| TY-5 | low | `same-money.md` (TY7) | P(best) and the P(X > Y) matrix of three or four options had no numeric example, and their formulas sat outside "Worked example". | fixed in `1b9e9b6c`: "Every option ranked" in the worked example, a circle of three and a tie, `test_same_money_every_option_ranked` |
| TY-6 | low | `test_withdraw_target.py`, `test_synthetic_resample.py`, `test_synthetic_fit.py`, `test_scenario_options.py` | Four tests pinned a page's example by its numbers without reading the page, so the page could drift. | fixed in `1b9e9b6c`: each also calls `shows()` |
| TY-7 | medium | `app/api/withdraw_risk.py` (`_body`) | Code review: with history rescaled, the three modelled rows (Monte Carlo, K2's family, two regimes) failed, since the rescale is refused off history; the spread then never compared history with a model. | fixed in `9269e23f`: they run unrescaled and say so; `test_a_rescale_moves_history_only_and_leaves_every_start_out_of_the_spread` |
| TY-8 | medium | `frontend/src/planner/withdraw.ts` (`toModelRisk`) | Code review: K2's family and the two regimes were sent only when the form's method was theirs, so their rows ran on the API's defaults, not on what was typed. | fixed in `9269e23f`: always sent as typed; `withdraw.test.ts` |
| TY-9 | medium | `withdraw_risk.py` (`run_risk`) | Code review: every start of history plays no crisis first and no rescale, so with either its gap to the simulated rows was the crisis's, not the method's, and could alone trip the "depends" sentence. | fixed in `9269e23f`: that row says so and is left out of the spread |
| TY-10 | info | `withdraw_risk.py` | Each row's P(success) has its own sampling error (a few points at a thousand worlds), so a spread of a few points at a few hundred worlds is noise. | documented in `simulated-worlds.md` ("Model risk") and ADR 0212 |
| TY-11 | info | the Withdraw tab | Both phases (M6) have no Model risk: seven two-phase runs would take minutes, and the user asked for one plan's methods. | documented: a note in the method boxes' place, the guide, ADR 0212 |
| TY-12 | medium | `scripts/demo_day.py` (check 1701) | After TY-9 the check still computed the spread over every row that ran, so on a tracked plan with a crisis first or a rescale it would FAIL a correct answer; at a thousand worlds the seven runs could also pass the client's 120 s. | fixed: the spread leaves every start of history out exactly as the API does, the check runs 200 worlds, `test_demo_day.py` (`_crisis_first`, `_crisis_first_spread`); run against the real API on a rescaled and a crisis-first plan |
| TY-13 | info | `withdraw_risk.py` | A family typed for K2 that its own form rejects (e.g. a GARCH with α + β ≥ 1) while the form's method is another one fails the whole Model risk request with a 422, not only K2's row: the request's model validates every field it carries. | documented here: the 422 names the field, which is corrected on K2's form |

No finding moved an existing number.

## What Phase TY delivered

Eleven rounds in ten sessions (TY2+TY3 and TY8+TY9 together), ADRs 0199 to 0206, 0208, 0211 and 0212: one
objective for the whole Planner (TY0); a target balance with injections (TY1); withdrawal rules that move with the
market, needs by age and the solvers (TY2, TY3); deposit rules that follow a path (TY4); resampled copies and twins
of a symbol (TY5); four more ways to draw the worlds and a crisis first (TY6); up to four options on one budget
(TY7); the fan, the scatter, the waterfall and the breakeven map in Compare (TY8, TY9); a plan tracked against its
balances (TY10); Model risk and this close (TY11).
