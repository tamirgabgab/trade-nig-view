# ADR 0211 — A withdrawal plan against reality

- Status: Accepted (2026-12-20)
- Round: TY10 (`docs/TY_PLAN.md`); the user's answers are under "Answers (2026-12-20, before TY10)". No existing
  number moved: the withdrawal engine's results on twelve cases (every rule, a target with injections and decided
  every month, lots, an apartment sold, dated needs, both parts) are checked bit for bit against a recording taken
  before the round (`tests/unit/planner/test_ty10_unchanged.py`). One new table (`app.db` version 9), no new
  dependency.

## Context
The Withdraw tab simulates a plan once. A retiree who follows it has no way to tell, a year later, whether the
account is where the plan expected it, how likely it is to last now that part of the market's path is known, or what
the plan's rule says to do next.

## Decisions
- **The engine stops and resumes** (`app.planner.withdraw`): `resume_many(plan, grid, state, stop)` runs months
  `state.month + 1 .. stop` and returns the loop's `State` (the balance, both books, the carried loss, a target's aim,
  a guardrail's real amount, the months owed, the apartment's state). One realization's state spreads to every world
  (`State.spread`, copies). With no state and no stop the loop is the old one: `run_many` gives what it gave.
- **The actual months are read back from the balances** (`app.planner.tracking.actual`). Only one balance a month is
  known, after that month's withdrawal, so the plan's rule is assumed kept and what a balance does not explain is put
  down to the market. Between two balances every asset grew by the same factor $g$ a month (the mix keeps its
  weights; no dividend is reinvested, since the balance cannot tell one); a month left empty grows evenly. $g$ is
  found by a scan of 64 growths between a fall of 80 % and a rise of 400 % a month, narrowed eight times to the bracket
  where the balance minus the one typed changes sign: not a bisection, which would assume the balance rises with $g$
  (a guardrail's cut breaks that). Of several brackets the one nearest no growth is taken; with none the month is
  refused ("was money added or taken off the plan?"). The CPI is the actual one (`historical_cpi`), held at its last
  publication after it, with a warning; a cost level that follows the CPI in the plan's own worlds follows it
  (where their CPI is flat, at an assumed 0 %, the tax base decides: the real base, or the law's for a shekel asset), any
  other is held (a currency base assumes the rate unchanged, an assumption on screen).
- **A target decided every month is refused**: its balances do not tell the market apart from the rule (the rebuilt
  unit was 0.7 % off in a check). A plan from the Market tab (two phases) and a plan with an apartment are refused
  too: one account only, in the API (422) and greyed out on the button.
- **From today** (`tracking.from_today`): the plan's worlds are made again from its saved request and seed, each
  world's months after the last one put down scaled to go on from the actual unit, cost level and CPI (a dividend's
  cost a unit by the unit's scale over the level's), and the plan resumes in every world from the actual state. A
  world lasts from today when no month after it is short. The worlds are made with today's data, so their history and
  fitted market may have moved since the save: an assumption on screen. The saved fan does not move.
- **The rule now** (`tracking.now`): what the rule paid and owed in the last month put down; for Guardrails the yearly
  rate $12 a I_m / B_m$ against the rails $r_0 (1 \pm w)$; the next decision month for a rule that decides once a year.
- **Storage** (`app.db` version 9, `tracked_plans`, the documents' table): the filled Simulate request (Settings'
  worlds, seed and inflation written in), the fan (the percentiles 0..100 of the balance on each month date, whole
  shekels: about 400 kB for fifty years) and its survival, and the balances by month with their source (typed or the
  portfolio). Revisions guard every write; a name taken is a 409.
- **The API**: `GET /planner/tracked`, `POST|GET|DELETE /planner/tracked/{name}`,
  `PUT|DELETE /planner/tracked/{name}/balances/{month}`, `POST /planner/tracked/{name}/today`.
- **The screen**: a sixth Planner tab, **Track** (`PlannerTrack`): the plan, a month's balance typed or read from the
  portfolio's daily value (`/ledger/performance`, the last day on or before the month's date, one account or all),
  the saved fan as bands with a dot for each balance (`PlannerBandChart`'s `dots`), the cards, the balances with
  their percentiles. Withdraw's **Track this plan** names and saves Simulate's request. No Telegram alert (the user's
  answer: not now).
- **Privacy**: the balances are the user's own numbers. No Claude tool (the chat's catalogue and proposals, the MCP
  server, the skills) reads a tracked plan: `tests/unit/test_broker_safety.py` fails if one names it.
- **Learn page:** `plan-against-reality`, its worked example computed by the engine in
  `tests/unit/planner/test_learn_examples.py`.

## Consequences
- A plan can be followed month by month: where the account stands on the fan it was saved with, the odds from today,
  and whether the rule is about to cut or raise the amount.
- Known limits: money added or taken off the plan is read as the market, or refused when no market could make it;
  the assets are assumed to move alike between two balances; the regenerated worlds drift with the data while the
  saved fan stays frozen; the CPI after its last publication and the exchange rate are held.
