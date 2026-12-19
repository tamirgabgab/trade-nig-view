# ADR 0195 — The Planner's results as a story

- Status: Accepted (2026-12-19)
- Round: UT7 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-19, before UT7)". No number of a
  computation moved, and `app.db`'s schema is unchanged (the new setting rides in the settings' JSON).

## Context
A Planner result opened with a row of cards and a stack of yellow notes, the lead chart below them. The notes mixed
two kinds: what happened in this run (a rate fetched from the Bank of Israel, a value held flat past its data, a
deposit dropped after the end day, an input that had no effect) and the model's fixed simplifications (taxed every
year, no dividend tax, one path, the CPI assumed). The second kind is the same on every run, so it buried the first.

## Decisions
- **Two lists from the backend** (the user's answer): every Planner response (`MarketResponse`, `HomeResponse`,
  `RunResponse`, `StudyResponse`, `SimulateResponse`, `WithdrawResponse`, `WithdrawManyResponse`,
  `EquityPlanResponse`, `EquityWorldsResponse`) inherits `app.planner.notes.Noted`, with `warnings` and a required
  `assumptions`. A note is marked at its source as `Assumption` (a `str` subclass); a `before` validator moves the
  marked notes out of `warnings`, so no call site changes its list. A body that already has `assumptions` (a job read
  back from its store) is kept as it is. A note built from an assumption with an f-string or `replace` is wrapped
  again.
- **The line between them:** an assumption is a simplification the model always makes for that choice of inputs.
  Data, rates, held-flat values, dropped inputs and inputs that had no effect stay warnings, so they stay in view.
- **The sentence** (the user's answer): `planner/plannerSentence.ts` writes one sentence per result from fields the
  response already has (the end value in real shekels with the nominal in brackets, the winner and its margin, the
  share of worlds, how long the money lasts), formatted with `format()`. Nothing new is computed.
- **The order:** the sentence, the run's warnings, the **Assumptions (N)** fold, then the tab's lead chart (Market's
  lead, Compare's worth chart, the win map, the simulation's distribution, Withdraw's over-time chart, the worlds'
  band, Equity's worth chart, the equity worlds' bands), then the cards and tables. All five tabs (the user's
  answer).
- **The fold** (the user's answer): open the first time a tab shows assumptions, folded from then on. The tabs that
  have shown them are `general.planner_seen` in Settings (`plannerSeen` in the store), synced like the rest; a new
  run folds the list again.

## Consequences
- The generated types read `assumptions` without a fallback; every client parser checks it is an array.
- The old fixtures of `test_planner_defaults` compare the two lists together against the old `warnings`.
- A note's text did not change, only its list; the chat's tools and the skills see both fields.
