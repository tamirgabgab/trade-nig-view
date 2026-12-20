# ADR 0206 — Up to four options on one budget, a pair to study and every option ranked

- Status: Accepted (2026-12-20)
- Round: TY7 (`docs/TY_PLAN.md`); the user's answers are under "Answers (2026-12-20, before TY7)". No existing number
  moved: two options give the numbers they gave before, checked against a recording of seven requests (run, study,
  simulate, with and without an apartment) taken before TY7 (`tests/api/test_ty7_unchanged.py`). No new table and no
  new dependency: the options live in the stored Planner forms and in a saved scenario's JSON.

## Context
Compare set exactly two options side by side. A question like "an apartment, the market, or an apartment with its
own deposits" took two comparisons, each on its own money, so their numbers could not be read together.

## Decisions
- **One budget for all** (`app.planner.scenario.run_options`): two to four options, the day's budget the largest of
  their own spending, $F(d) = \max(f_A, \dots, f_D, 0)$, each option topping up the difference into its own mix, or,
  without one, into the first other option's mix in the order A to D. `run_pair` is `run_options` of two, so two
  options run the same code and give the same numbers.
- **A pair for the pairwise studies.** The request's `more` holds options C and D and `pair` the places (0 for A) of
  the two that the cards, the breakeven rates, the sensitivity, the lead, the liquidity, the history's p(win) and
  dominance compare; the response's `x` and `y` are that pair, computed with every option in the budget. The
  default pair is A and B, so a request without `more` and `pair` is today's. What the pair's cards read follows the
  pair too: the rent breakeven exists when the pair rents and shows the pair's rents, the correlation card reads the
  pair's apartment against its own mix (without one, the mix its top-ups go to), and the run's "different mixes"
  assumption reads the mixes the pair's money is held in (`_held` in `scenario_data`). A breakeven input still moves
  every option alike, as one world does (the rent multiple scales option C's rent too, which can move the budget).
  The simulation's "one modelled market" assumption reads every option's mix, since the worlds rank them all.
- **Every option ranked, always.** `RunResponse.options` and `ObjectiveOut.all` give each option's end value and score;
  `StudyResponse.ranking` and `SimulateResponse.ranking` (`OptionRanking`: P(best), a tie of k options giving each
  1/k; $P(X > Y)$, a tie counting half; each one's median) rank them over the starts or the worlds; each window's
  `objectives`, each win-map cell's `best` (the option that scores highest, null for a tie at the top) and the
  simulation's `samples.objectives` carry the rest.
- **The forms hold four options.** The Planner store keeps the shown option and its partner in the registers the tabs
  edit, and the other two parked (`collect` / `spread` are each other's inverse, so a switch moves no form); the
  apartment store holds four apartments the same way. `count` (2 to 4), `same` per option (C and D start as A) and
  the pair live in the Planner store; adding an option starts it as the same as A, removing takes the last. The one
  inflation, Settings' follow and a reset reach the parked options too.
- **The screen.** Each tab's option switch gains **Add an option**, C and D's boxes and radios and **Remove option C /
  D**; Compare gains **Pair to study** (three or four options), the **Every option** table after a run and **Every
  option ranked** after history or the worlds; the win map names the best option of each cell by its letter, and
  the histogram draws a panel per option (series 3 and 4 checked with the palette validator on both surfaces). The
  pair's views keep their two-option wording with the pair's names.
- **Another pair runs again, a pair already run comes back at once.** Compare keeps each request's promise by its body
  (30 at most, failures dropped) for the run, the history, the simulation, the plain simulation beside a crisis and
  the run without a rate path; a button clears it, so pressing Compare, Run history or Simulate always asks afresh.
- **Saved and stored state.** The Planner store's version is 4, the apartment store's 3 and a saved scenario's 3; what
  was stored or saved with two options loads as exactly those two (C and D as option A, not compared).

## Consequences
- Up to four plans compare on one wallet, with each pair's detail one choice away and the ranking beside it.
- A pair's numbers among three or four are not the pair's alone: each option tops up to the most of all of them, which
  the screen and the learn page say beside the pair.
- Known limits: two options only in the Withdraw tab's plans beside each other (the shown option beside A's, and
  beside B's while A is shown); a top-up never goes to an option's own deposits' schedule, only its mix.
