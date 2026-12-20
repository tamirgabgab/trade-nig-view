# Phase TY — Trinity and yield: withdrawal rules, deposits, distributions, Home vs Market compared (plan)

- Status: **done, awaiting the phase demo's approval** (TY0, TY1 and TY5 done 2026-12-19; TY2, TY3, TY4, TY6, TY7, TY8, TY9, TY10 and TY11 done 2026-12-20; the review is `docs/TY_REVIEW.md`); its place against XY17 and UT9 (the two phases' closes) is the user's call.
- Asked for by the user on 2026-12-19: a look at the Planner's Withdraw tab (the "Trinity" research of withdrawals
  and what is left), the tracking of the user's own sum, and the Home vs Market comparison (options A and B, their
  charts), then proposals that add real value there. Of 34 proposals the user picked 22 (1, 4, 5, 6, 7, 9, 10, 12,
  13, 14, 15, 16, 19, 20, 22, 23, 24, 25, 27, 30, 33, 34) as "Phase TY". The proposals left out (2 path metrics of
  the Withdraw tab, 3 the Pareto front, 8 buckets, 11 several accounts and an order of withdrawal, 17 a mixture of
  sources, 18 regime-conditioned sampling, 21 a distribution's diagnostics, 26 an animated replay, 28 the
  apartment's realism, 29 prepaying the mortgage, 31 re-plan from today, 32 a Telegram alert) stay outside the
  phase, unless the user adds them. Some of their pieces appear inside a picked round where they are needed (TY10
  re-plans from today as part of the tracking).
- **No existing number moves.** Every rule, deposit kind, world model and metric is new and off by default; the
  Planner's current runs, golden tests and learn-page examples give the same numbers after every round.

## The 22 picks, mapped to rounds
| # | The proposal | Value (user's table) | Round |
|---|---|---|---|
| 1 | One objective chosen for every study: end value, area under the net worth, total real withdrawals, PV of income plus a weighted bequest, CRRA utility of consumption, the worst year's income, P(goal), CE | high | TY0 |
| 4 | A target-balance withdrawal rule: withdraw what is above a target, clamped to [min, max]; below it a negative withdrawal (an injection) up to a cap | high | TY1 |
| 5 | Guardrails (Guyton-Klinger) | medium-high | TY2 |
| 6 | VPW: a withdrawal by amortization over the years left, to a chosen bequest | medium-high | TY2 |
| 7 | A floor and a ceiling on the yearly change of a percent rule | medium | TY2 |
| 9 | Events and needs by age: dated one-off withdrawals and inflows, a pension from an age, a personal inflation | high | TY3 |
| 10 | The reverse solver widened: the starting capital for an income at a share of the worlds, the largest target balance | medium-high | TY3 |
| 12 | Deposits to a target path (value averaging), clamped to [min, max], with or without sales above it | medium-high | TY4 |
| 13 | Buy the dip: a monthly saving to cash, invested when the market is down by X % | low | TY4 |
| 14 | A glide path: weights that move with time, in the deposits and in the withdrawals | medium | TY4 |
| 16 | A distribution from a chosen symbol: a range, a bar interval, iid / block / stationary bootstrap or permutation, optionally rescaled to a μ and σ | high | TY5 |
| 20 | A synthetic twin: K2's parameters fitted to a symbol's range | low | TY5 |
| 15 | K2's and K3's generators in the Planner's worlds: t, skew-normal, GARCH, jumps, AR(1), regime switching, several assets jointly | high | TY6 |
| 19 | A library of stress scenarios: a historical crisis placed at the start of the plan, then the world | high | TY6 |
| 27 | Three to four options instead of two | low | TY7 |
| 22 | The options' fan over time (P10 to P90 of the real net worth) and P(A > B) by month | high | TY8 |
| 23 | The worlds as a scatter, A against B, with a click to a world's path | high | TY8 |
| 24 | A waterfall of where the money went, both options on one axis | medium | TY9 |
| 25 | A two-dimensional breakeven map: the apartment's appreciation against the market's return, the line where A = B | medium | TY9 |
| 30 | The plan against reality: a saved plan's fan, the actual balance month by month, its percentile, P(success) from today, the rule's signal | high | TY10 |
| 33 | Model risk: one plan on several world methods side by side | medium-high | TY11 |
| 34 | A learn page for every new rule, deposit kind and generator, each worked example pinned to the engine | (convention) | every round; checked in TY11 |

## What ChartLab already has (built on, not rebuilt)
- **Withdraw** (`app/planner/withdraw.py`, ADR 0026 to 0030, 0099): a starting capital split by weights, a cost
  share between the two tax bounds, two rules (`Rule.FIXED`: a net amount a month, indexed or not; `Rule.PERCENT`:
  a yearly fraction sold), fees, the gains tax with the carried loss, an owned apartment (kept, sold on a date, sold
  when the account runs out, a forced sale), lots sold first in first out (`Lots`, `_Running`), several parts
  (`run_parts`: an account, a study fund, a provident fund). Over many realizations (`run_many`, `Many`): the
  histogram of what is left, the share still paying (`withdraw_study.survival`), the income fan, the sustainable
  amount by bisection (`largest`), the months in reverse (`reverse`).
- **Retirement in two phases** (`app/planner/retire.py`, M6): the deposits, then the withdrawals from their own lots.
- **Deposits** (`app/planner/deposits.py`): one-off and recurring, indexed once a year; a schedule fixed before the run.
- **The market account** (`app/planner/market.py`): fills, fees, dividend tax, three tax bases, tax across the years (M4).
- **Compare** (`app/planner/scenario.py`, `study.py`, `risk.py`, `explain.py`; ADR 0021 to 0024): two options (an
  apartment, an account or both on each side, the renter investing the difference), rolling windows with the
  effective-sample count, P(A > B), XIRR, breakeven rates by bisection, the win map, the time-averaged net worth,
  the bad tail (CVaR), regret, stochastic dominance, the certainty equivalent, drawdown, Sharpe and Sortino, the
  apartment's return by source (Shapley), the tornado, the lead chart, the same money split.
- **Worlds** (`app/planner/paths.py`, ADR 0022, M6): the block bootstrap of the shared monthly panel, or one
  lognormal market; the CPI's model; the dwelling indices; the Bank of Israel rate; a rate and inflation scenario;
  history then drawn after the splice; the uncertainty of the mean. One world per seed and index, the same for both
  options.
- **Synthetic symbols** (ADR 0031 to 0034): K1 dwelling prices, K2 five families with AR(1), Merton jumps and
  GARCH(1,1) keeping μ and σ, exact in the distribution or the path; K3 a block permutation of a frozen range.
  They are symbols only: the Planner's worlds do not use their generators.
- **Charts:** `PlannerBandChart` (Withdraw's many runs, the Equity worlds), `PlannerWorthChart`, `PlannerLeadChart`,
  `PlannerHistogram`, `PlannerWinMap`, `PlannerTornado`; UT6's kit (`components/pageChart`: axis, hover readout,
  crosshair, zoom, PNG, ADR 0193) and UT7's results as a story (`app/planner/notes.py`: warnings and assumptions,
  ADR 0195), which every new chart and result uses.
- **The real portfolio** (XY12 to XY16, ADR 0190 to 0197): the ledger, its daily value, TWR and MWR, and the
  portfolio in the Planner; TY10 reads the actual balance from it.
- **Saved scenarios** (`/api/planner/scenarios`): both options' forms, versioned so older ones still load.

## Rules for every round
- One round per session unless joined below; the start and end of a round as in `CLAUDE.md §9` (plan and questions
  in Hebrew, failing tests first, the cleanup pipeline, the changed area's tests, HANDOFF, fetch and merge
  `origin/main`, push to `main`, CI green with Windows, the demo to HANDOFF's "דמו שממתין לסוף").
- **No existing number moves** (above). A round that finds a wrong number reports it to the user and fixes it only
  with the user's decision, in its own commit.
- **Every engine as a DUT:** a scalar golden model of each new rule or deposit kind (a plain loop over the months),
  directed vectors worked by hand, Hypothesis properties (e.g. a target-balance rule with an unreachable target and
  no cap equals the fixed rule; VPW ends at the bequest on a flat world; value averaging on a path that is always on
  target deposits nothing extra), the vectorised engine against the scalar model at `rtol=1e-9, atol=1e-12`.
- **Honesty:** the effective-sample count wherever history starts are counted; worlds are never read as independent
  history; every assumption (a model's parameters, a crisis placed at the start) is listed beside the result; no
  advice wording.
- **Numbers on screen** only through `format(value, kind)` / `app.display.fmt` (ADR 0105, 0120).
- **Saved scenarios** keep loading: a new field has a default that reproduces today's behaviour; the scenario's
  version is raised only when a field's meaning changes. A table added to `app.db` goes through AB3's migrations
  (ADR 0176) with its fixture.
- `schema.ts` and `openapi.json` only through `./scripts/gen-api.sh`; an ADR per round whose design is new (the next
  free number at the push: a parallel session may take numbers).
- **The user guide follows the UI:** every new control's line in `docs/guide/<chapter>.md`, its entry in
  `controls.json`, the screenshots it changed (`scripts/guide-shots`).
- **Performance:** a study of 1,000 worlds × 50 years stays within today's budget for the same size (the vectorised
  engine, no per-world Python loop); a new rule that needs a per-month state is vectorised over the worlds.
- **No new dependency** unless the user approves it (none is planned; `scipy` is already there for the fits).

## Rounds at a glance
**Model:** Opus 5.5 for money, tax and engines whose mistake is hard to see on the screen (every round here touches
one); Sonnet 5.5 is not recommended for this phase except where noted. **Effort:** `xhigh` for the three rounds that
change a vectorised engine's core (TY1, TY4, TY6) and the one that crosses the whole Planner (TY7); `high` for the rest.

| Round | Theme | Picks | Size | Model and effort | Needs |
|---|---|---|---|---|---|
| TY0 | The objective: one choice for every study (done 2026-12-19, ADR 0199) | 1 | M | Opus 5.5, high | — |
| TY1 | The rule engine opened; the target-balance rule with negative withdrawals (done 2026-12-19, ADR 0201) | 4 | L | Opus 5.5, xhigh | — |
| TY2 | Guardrails, VPW, a floor and a ceiling (done 2026-12-20, ADR 0203) | 5, 6, 7 | M | Opus 5.5, high | TY1 |
| TY3 | Events and needs by age; the reverse solver widened (done 2026-12-20, ADR 0203) | 9, 10 | M | Opus 5.5, high | TY1 |
| TY4 | Deposits that follow the path: value averaging, buy the dip, a glide path (done 2026-12-20, ADR 0205) | 12, 13, 14 | L | Opus 5.5, xhigh | — |
| TY5 | A distribution from a chosen symbol; a synthetic twin (done 2026-12-19, ADR 0200) | 16, 20 | M | Opus 5.5, high | — |
| TY6 | The generators in the worlds; stress scenarios (done 2026-12-20, ADR 0204) | 15, 19 | L | Opus 5.5, xhigh | TY5 |
| TY7 | Three to four options (done 2026-12-20, ADR 0206) | 27 | L | Opus 5.5, xhigh | TY0 |
| TY8 | The options' fan over time; the scatter of the worlds (done 2026-12-20, ADR 0208) | 22, 23 | M | Opus 5.5, high | TY7 (or two options only) |
| TY9 | The waterfall of the money; the two-dimensional breakeven map (done 2026-12-20, ADR 0208) | 24, 25 | M | Opus 5.5, high | — |
| TY10 | The plan against reality | 30 | M–L | Opus 5.5, high | TY1 to TY3 (XY13 and XY16, done) |
| TY11 | Model risk; the close: learn pages checked, the guide, one combined demo | 33, 34 | M | Opus 5.5, high | all |

### Sessions, with the joins (10 instead of 12)
| Session | Rounds | Why together, or why alone | Size | Model and effort |
|---|---|---|---|---|
| 1 | TY0 | The objective is read by every later round's results; built first so they report through it | M | Opus 5.5, high |
| 2 | TY1 | The withdrawal engine's core: kept alone so its review covers nothing else | L | Opus 5.5, xhigh |
| 3 | TY2 + TY3 | Both plug into TY1's rule seam and the same form; together still one session | M–L | Opus 5.5, high |
| 4 | TY4 | The market engine's deposits become path-dependent: alone | L | Opus 5.5, xhigh |
| 5 | TY5 | A new kind of synthetic source and its dialog | M | Opus 5.5, high |
| 6 | TY6 | The worlds' generator (`paths.py`): alone | L | Opus 5.5, xhigh |
| 7 | TY7 | Crosses the Compare tab, the API and the saved scenarios: alone | L | Opus 5.5, xhigh |
| 8 | TY8 + TY9 | Four charts on the Compare tab over the same results, on UT6's kit | M–L | Opus 5.5, high |
| 9 | TY10 | The user's own data in `app.db`: alone | M–L | Opus 5.5, high |
| 10 | TY11 | Model risk and the close | M | Opus 5.5, high |

The order is the table's. TY4, TY5 and TY9 need no earlier TY round and can move earlier or run in a parallel
session (they touch other files than TY1 to TY3). TY8 before TY7 is possible if the user prefers the charts first:
then they are built for two options and widened in TY7.

## Rounds

### TY0 — The objective: one choice for every study
- **What:** an `Objective` chosen once in the Planner (beside the real/nominal switch) and read by every study that
  ranks or counts: Compare's P(A > B), the win map, the histogram and its P(a ≤ X ≤ b), the breakeven rates; the
  Withdraw tab's histogram, its sustainable amount and its comparison of two plans; the simulation's layer 2.
- **The objectives** (each a pure function of one realization's monthly path, in `app/planner/objective.py`):
  the real end value (today's default, so nothing moves); the time-averaged net worth (exists in `study`);
  the area under the real net worth, :math:`\sum_k W_k \Delta t` (the user's "sum"); the total real withdrawals;
  the present value of the income plus :math:`\beta` times the present value of what is left (a discount rate and a
  bequest weight); the CRRA utility of the yearly real income, as its certainty equivalent; the worst year's real
  income; P(the end value ≥ a goal) (a goal amount); the end value less a penalty on the max drawdown.
  A derivative: the slope of the real net worth over the last N years (is it still growing at the end).
- **Rules:** the default is the real end value, so every current screen gives today's numbers; a study's caption
  names the objective; an objective that a side cannot have (income for a side with no withdrawals) is greyed out.
- **Tests:** each objective against a scalar loop; the default reproduces today's P(A > B), win map and
  histogram bit for bit (snapshots taken before the change).
- **Learn:** a section "What counts as better" in `docs/indicators/` (planner pages), each objective's formula.
- **Questions before the round:** the list of objectives (all of the above or fewer); whether the breakeven rates
  follow the objective or stay on the end value; the default discount rate and bequest weight.

### TY1 — The rule engine opened; the target-balance rule
- **The seam:** today the fraction sold comes from `Rule.FIXED` (a closed form, or a search with lots) or
  `Rule.PERCENT`. TY1 adds a rule state carried month to month over the worlds (vectorised: arrays of shape
  `(N,)`), so the amount owed in month :math:`k` may depend on the balance, the past income and the month; FIXED
  and PERCENT become two rules of it with the same numbers.
- **The target-balance rule:** at each decision date (monthly or yearly, a field) the amount is
  :math:`W = \operatorname{clip}(V - T_k,\ W_{min},\ W_{max})` with :math:`T_k` the target (real or nominal, a
  field). Below the target :math:`W` may be negative down to :math:`-C` (the injection cap): an **injection**,
  money put in from outside, bought at the buy commission as a new lot (sold last under first in, first out). A
  minimum :math:`W_{min} > 0` is a floor of income even below the target; :math:`W_{min} < 0` allows injections.
- **New outputs** (`Result` / `Many`, additive): the injected money by month, its total and present value, the
  largest injection, the months injecting; the net lifetime cash flow (withdrawals less injections). **Failure**
  is redefined for this rule: a month that needed more than the cap, or the balance below a floor (a field), and
  the "still paying" chart reads it.
- **Tests:** the scalar golden model; properties: an unreachable target with :math:`W_{min} = W_{max}` equals the
  fixed rule, injections are never taxed and their lots are sold last; FIXED and PERCENT unchanged bit for bit.
- **UI:** the rule's select gains "Target balance" with its fields; the results add the injections' chart and table.
- **Learn:** `withdrawals` gains the rule and the meaning of a negative withdrawal.
- **Questions before the round:** the decision frequency's default; the target real or nominal by default;
  whether an injection counts as cost basis at its price (yes in law: a new purchase) and whether it may come from
  the apartment's rent first; what "failure" means by default.

### TY2 — Guardrails, VPW, a floor and a ceiling
- **Guardrails (Guyton-Klinger):** an initial rate; each year the amount is indexed unless the year lost and the
  current rate is above the initial (the skip rule); a cut of x % when the current rate exceeds the upper rail
  (initial × (1 + u)), a raise of x % below the lower rail; each a field with the literature's defaults.
- **VPW:** the year's amount is :math:`\mathrm{PMT}(r, n, -V, B)`: the payment that ends at the bequest :math:`B`
  after the :math:`n` years left at the assumed real return :math:`r`; paid monthly.
- **A floor and a ceiling:** a percent rule whose real amount may change by at most +c % and −f % a year.
- **On TY1's seam**, so tax, lots, fees, the apartment and the parts apply unchanged.
- **Tests:** each against a scalar model; VPW on a flat world at :math:`r` ends exactly at :math:`B`; guardrails
  with rails at infinity equal the indexed fixed rule; a floor and ceiling of ±∞ equals the percent rule.
- **Learn:** `sustainable-withdrawals` gains the three rules, with the sources (Guyton-Klinger 2006, the Bogleheads
  VPW, Vanguard's dynamic spending).
- **Questions before the round:** the defaults of each rule's fields.

### TY3 — Events and needs by age; the reverse solver widened
- **Events:** dated one-off withdrawals (with a repeat every N years: a car) and one-off inflows (an inheritance,
  bought as a new lot); a pension or allowance from an age (a monthly net amount, indexed) that lowers what the
  rule must take; a personal inflation (CPI + x % a year) for the amount owed.
- **The reverse solver:** by bisection as `largest` does: the starting capital for an income at a share of the
  worlds; the largest target balance (TY1) kept at a share; the longest horizon an income lasts at a share.
- **Tests:** an event of zero changes nothing; a pension equal to the amount owed sells nothing; the solver's answer
  run forward gives the share asked within the bisection's tolerance.
- **Questions before the round:** the age needs the birth date (a new field) or months from the start; whether the
  pension is taxed here or typed net.

### TY4 — Deposits that follow the path
- **Why it is large:** today a deposit schedule is fixed before the run (`deposits.py`) and the market account's
  vectorised engine buys it. Here the amount depends on the account's value, so the deposits are decided inside
  the month loop, for every world at once.
- **Value averaging (Edleson):** a target path growing at r % a year (real or nominal) from the first deposit; each
  month deposits :math:`\operatorname{clip}(T_k - V_k, D_{min}, D_{max})`; above the path either nothing (the
  default) or a sale of the excess (taxed, first in first out), a field. Compared with plain monthly deposits of the
  same total money: XIRR, the largest deposit, the total.
- **Buy the dip:** a fixed monthly saving to cash (earning the Bank of Israel rate less a spread, or nothing); the
  cash is invested when the market's drawdown from its peak passes X % (all of it, or a share). Compared with
  investing every month.
- **A glide path:** the mix's weights move linearly (or by steps) between two sets over the years, in the deposits
  (new money bought at the current weights, no sales by default) and in the withdrawals (sales taken to move toward
  the current weights).
- **Tests:** scalar models; value averaging on a path always on target deposits only the path's growth; buy the
  dip with X = 0 equals monthly investing; a constant glide path equals today's mix bit for bit.
- **Learn:** a new page `deposit-rules` (value averaging, buy the dip, a glide path, each with its honest result).
- **Questions before the round:** sales above the path by default or not; the cash's rate; a glide path in the
  deposits only, or in the withdrawals too in this round.

### TY5 — A distribution from a chosen symbol; a synthetic twin
- **A resampled source:** a symbol, a frozen range, a bar interval (daily, weekly, monthly returns), and a method:
  iid bootstrap, fixed blocks, the stationary bootstrap (Politis-Romano, blocks of geometric length with a mean),
  or K3's permutation; optionally the returns shifted and scaled to a chosen μ and σ ("the history's shape, my
  mean"). Saved as a synthetic symbol (K0's frame, the "synthetic" mark) **and** as a source the Planner's worlds
  can use (TY6).
- **A synthetic twin:** K2's parameters (μ, σ, the skew-normal's shape, the t's degrees of freedom, AR(1), GARCH,
  jumps) fitted to the symbol's range by maximum likelihood or moments (each fit's method stated), shown beside the
  source's statistics, and created as a K2 symbol.
- **Tests:** a permutation keeps the total return (K3's property); the stationary bootstrap's mean block length;
  the rescaling hits μ and σ exactly in the path mode; a fit on K2's own draws recovers its parameters within a
  stated tolerance (a written reason for the tolerance).
- **Learn:** `synthetic-symbols` gains the resampled source and the twin.
- **Questions before the round:** the bar intervals offered; the stationary bootstrap's default mean length; the
  twin's fit method.

### TY6 — The generators in the worlds; stress scenarios
- **World methods** (`paths.WorldSpec`, additive): beside the block bootstrap and the lognormal market, K2's families
  (t, skew-normal, GARCH(1,1), Merton jumps, AR(1)) and a two-state regime switch (bull and bear, each with its μ,
  σ and staying probability); TY5's sources. **Several assets jointly:** one shock vector per month with the
  assets' correlation from the chosen history (a Gaussian copula over each asset's own marginal), stated as an
  assumption; the CPI, the shekel and the dwelling indices keep their current treatment unless the round's
  questions decide otherwise.
- **Stress scenarios:** a library of historical crises (from the data the app has: e.g. 2000–2009, 2008, 1973–1974
  where the series reach, the Israeli 2001–2002 and 2008, the dwelling-price fall of the 1990s where the index
  covers it) placed as the first months of every world, then the chosen method; the result beside the same plan
  without it. Each scenario lists its months and series; a scenario whose series do not reach that far is greyed out.
- **One world per seed and index** stays: each new draw gets its own stream, so the existing worlds do not change.
- **Tests:** each family's draws match its moments within a stated tolerance; the copula keeps the target
  correlation; a world with the bootstrap method is bit for bit today's; a stress scenario's first months equal history.
- **Learn:** `synthetic-symbols` or a new `planner-worlds` page: each method, its assumptions, what it cannot show.
- **Questions before the round:** which families first (all, or t + GARCH + regime switch); the crisis list; whether
  the CPI and the shekel get models of their own in this round.

### TY7 — Three to four options
- **What:** options A to D on the same money, each with its forms (H4's pattern, "same as A" per option); every
  study ranks them: P(each is best), the pairwise P(X > Y) matrix, the win map by the best option, the histogram
  of each.
- **Wide:** `scenario.run_pair` becomes `run_options` (two options give today's numbers); the API's response keeps
  the pair's fields for two options; saved scenarios with two options load as before (a version raise with a
  migration of the stored JSON).
- **Tests:** two options reproduce today's results bit for bit; a third option identical to A ties with it.
- **Questions before the round:** three or four; whether the Withdraw tab's "two plans side by side" also goes to
  four in this round.

### TY8 — The options' fan over time; the scatter of the worlds
- **The fan:** each option's P10–P90 (and P25–P75) band of the real net worth by month on one chart, the medians
  as lines; under it P(A > B) (or P(best)) by month, by the chosen objective's path where it has one.
- **The scatter:** one point per world (or history start), x = A's objective, y = B's, the diagonal; coloured by
  the start year, the inflation or the market's return (a select); a click opens that world's two paths in the
  worth chart. For more than two options, a pair is chosen.
- **The backend** returns the per-month percentiles and the per-world values (not every path: the clicked world's
  path on request, by its seed and index).
- **Tests:** the bands against `np.percentile` on the paths; a click's path equals the run of that world alone.
- **Questions before the round:** colour by what by default; history starts and worlds in one scatter or two.

### TY9 — The waterfall of the money; the two-dimensional breakeven map
- **The waterfall:** for each option, from the money put in to the real end value: for an apartment the down
  payment, the purchase costs and taxes, the interest, the owner costs, the rent received, the appreciation, the
  sale costs and taxes; for an account the deposits, the fees, the taxes, the dividends, the growth. Both on one
  axis; the bars sum exactly to the end value (a test), in real or nominal shekels.
- **The breakeven map:** a grid of the apartment's yearly appreciation × the market's yearly return (assumed
  rates), the end-value difference as a heat map and the line A = B traced by bisection along each row; the
  user's current assumptions as a point.
- **Tests:** the waterfall's sum; the map's line against `study.breakeven` on each row.
- **Questions before the round:** the waterfall's grouping; the map's ranges and grid size.

### TY10 — The plan against reality
- **What:** a plan saved as a "tracked plan" (its forms, its seed and its fan at the time); each month the user
  types the actual balance, or it is read from the real portfolio's daily value (XY13, an account or all); the screen shows the
  actual line on the saved fan, its percentile today, P(success) re-run from today's balance and the months left
  (re-plan from today), and what the plan's rule says now (TY1 and TY2: the amount, a guardrail crossed).
- **Storage:** a table in `app.db` through AB3's migration, with its fixture and the migration's test; the user's
  own numbers, never sent anywhere.
- **Tests:** the percentile of a value against the saved fan; re-planning from today on the plan's own path at
  month k gives the original plan's month k onward.
- **Questions before the round:** typed only, or also a CSV of balances; monthly or any date; whether a Telegram
  alert below P10 joins later (proposal 32, left out).

### TY11 — Model risk; the close
- **Model risk:** one plan run on several world methods side by side (history starts, the block bootstrap, the
  lognormal model, TY6's families and TY5's sources): a table of each method's objective percentiles, P(success)
  and the spread between methods, so the answer's dependence on the assumption is seen.
- **The close:** every new rule, deposit kind, generator and chart has its learn page and worked example pinned by a
  test (34); the guide's Planner chapter and `controls.json`; a review of the phase (`TY_REVIEW.md`); one combined
  demo in Hebrew.
- **Questions before the round:** the methods in the table by default.

## Questions for the user before the phase starts
1. The order: the sessions table's, or the charts (TY8, TY9) earlier?
2. Its place against XY17 and UT9 (the closes of those phases).
3. Each round's own questions are asked in Hebrew at its start, as in the earlier phases.

## Answers (2026-12-19, before TY0)
The user started with TY0 (the sessions table's order). Every answer is the recommended option.

| Question | Answer |
|---|---|
| The objectives | All of them, the area under the net worth and the time-averaged net worth one objective (shown as both: they decide alike on a shared horizon): the end value, the area, the total withdrawals, the PV of income plus a bequest, the CE of consumption (CRRA), the worst year, P(goal), the end value with a drawdown penalty, the slope at the end. |
| One selector or two | One for the whole Planner. The income objectives are greyed out in Compare (no withdrawals there), and Compare falls back to the end value and says so when one of them is chosen. |
| The net worth on the way | Compare's path before exit costs and tax (`study.worth_path`, real), its last point replaced by the net end value, so the path ends where the end value does. A sale in every month (`time_average`) is too costly for a thousand worlds. |
| The breakeven rates | Follow the objective when it is continuous; P(goal) (an indicator) keeps the end value, with a line that says so. |
| The sustainable amount | Unchanged: the largest monthly amount that lasts in the target share. The objective acts on the histogram, the two plans compared and the summary. |
| The parameters' defaults | A real discount rate r = 2 %, a bequest weight β = 0.5, γ = 2 (as the existing CE), a drawdown penalty λ = 1, the slope over the last N = 5 years; the goal is the real money put in (Compare) or the real starting worth (Withdraw) unless typed. |
| The histogram's Measure | The objective is a fifth option of the simulation's Measure, its default when the objective is not the end value; the four existing options stay. |
| Where it is kept | In the saved scenario (a new field with a default, so older scenarios load as before), and its default for a new scenario in Settings › Planner. |

Refined in the round's review (ADR 0199): the net end value is given apart from the path, and only the average ends
at it; the drawdown and the slope read the path before the exit, so the exit's tax and costs are not a fall. A
negative end is not penalised further, and a penalty never takes more than the end value.

## Answers (2026-12-19, before TY1)
Every answer is the recommended option.

| Question | Answer |
|---|---|
| The decision frequency | Yearly by default, paid in 12 instalments: on each decision month the monthly amount is :math:`\operatorname{clip}((V - T_k)/12,\ W_{min},\ W_{max})`, held for the 12 months after it. A field switches to monthly (:math:`\operatorname{clip}(V - T_k, \dots)` each month). The fields' amounts are a month's, as the fixed rule's. |
| The target | Real by default (shekels of the first day, rising with the CPI); a field makes it nominal. |
| An injection | Bought at the buy commission as a new lot (cost basis at its price, as a purchase in law), sold last under first in, first out. With an apartment, the month's rent surplus pays it first; only the rest comes from outside. |
| Failure | A month that needed more than the injection cap, or a balance below a floor (a field, 0 by default: the account emptied). The "still paying" chart and the share that lasts read it. |
| The defaults | :math:`T` = the starting capital, :math:`W_{min} = 0`, :math:`W_{max}` none, the cap :math:`C = 0`: no money comes from outside until the cap or a negative minimum is typed. |
| Where | Everywhere in Withdraw: a single run, history, simulated worlds, two plans side by side and both phases. |
| The sustainable amount | For the target rule, the largest target that lasts in the share asked, by bisection as `largest` does. |

Found in the round (ADR 0201): lasting gets easier as the target rises (a target of 0 sells everything in the first
year), until a target so high that it asks for more than the cap; so the search gives the lowest target that lasts,
and the highest only when the least is below minus the cap (otherwise the cap never binds and any higher target
lasts too). The fixed and percent rules give the same numbers bit for bit; the lots' running totals are kept lazily
up to the last slot used, which a target run needed for speed.

## Answers (2026-12-20, before TY4)
Every answer is the recommended option.

| Question | Answer |
|---|---|
| Where | The Market tab, the savings vehicles beside it (the same deposits) and both phases of retirement (each realization decides on its own path; Withdraw takes the account over). Compare is unchanged: its budget is the same money every day, computed from both sides' flows before the run. |
| The target path | What the typed schedule (one-off and recurring deposits) would be worth growing at exactly :math:`r`; on each recurring deposit's date the deposit is :math:`\operatorname{clip}(T_k - V_k, D_{min}, D_{max})`, the one-off deposits bought as typed. :math:`r` = 5 % a year real, :math:`D_{min}` = 0, :math:`D_{max}` = 3 times the month's typed amount. Compared with plain deposits on the same dates and the same total money. |
| A sale above the path | A box, off by default; it needs the tax by year (as Rebalance does), and the sale is taxed first in, first out in its year. |
| A glide path | In the deposits (each bought at its date's weights) and in the yearly rebalance (back to that year's weights), linear or by yearly steps from today's weights to the target weights on the sale date; no other sales; Withdraw unchanged. |
| The cash of buy the dip | The Bank of Israel's rate of the month less 0.5 % a year (a field), its interest taxed 15 % nominal (a field), each year; what is left in cash at the end counts in the final value. |
| The dip | The mix's total-return index in shekels, from its peak over all the history there is, read on the last close before each saving day; X = 10 % by default, and all the cash goes in (a field for a share of it). |

## Answers (2026-12-20, before TY6)
Every answer is the recommended option.

| Question | Answer |
|---|---|
| The families | All of K2's (Student-t, skew-normal, Laplace, uniform, AR(1), GARCH(1,1), Merton jumps) at monthly steps, and a separate two-state regime switch: bull 14 %/14 % staying 98 % a month, bear −20 %/25 % staying 92 %. |
| The parameters | μ and σ measured on history; the family's other fields typed with K2's defaults; each value shown with its source. |
| Several assets | Each asset at its own μ and σ, one family for all, tied by a Gaussian copula of their monthly returns' correlation, in shekels; the regimes are one market for the whole mix. |
| History's sources | Stationary blocks (Block is the mean length) and single months beside today's bootstrap, and an optional rescale to a typed yearly μ and σ by one affine map computed on history; no permutation. |
| The crises | The full list (US 1973-74, 2000-02, the lost decade 2000-09, 2007-09, 2020, 2022; Israel 2001-03, 2008, 1983-85 and the real fall of dwelling prices 1997-2008) and a typed window. |
| What a crisis plays | Every series of the plan; a series missing in the window greys the crisis, naming the series and its first month. |
| Where it goes | First, then the same world from its own first month, cut to the plan's length. |
| The CPI and the shekel after it | As the plan sets them today; stated as an assumption. In the crisis they play their own history. |

Found in the round (ADR 0204): a measured μ and σ are not held to K2's typed bounds (a money-market fund, a coin);
an apartment of an assumed value grows at its median through a crisis; both phases play no crisis and refuse the
mean's uncertainty with a typed or modelled mean. Today's methods give the same worlds bit for bit.

## Answers (2026-12-20, before TY2 and TY3)
TY2 and TY3 run in one session, as the plan joins them.

| Question | Answer |
|---|---|
| Guardrails' defaults | Guyton-Klinger 2006: an initial rate of 5 %, rails 20 % either side of it, a cut or a raise of 10 %, the skip rule on, and no cut in the plan's last 15 years; each a field. |
| VPW | An assumed real return :math:`r` of 3 % a year, a bequest :math:`B` of 0 in shekels of the first day, and :math:`n` the plan's years left; each a field. |
| A floor and a ceiling | Symmetric: the real amount may rise or fall by at most 5 % a year (two fields). |
| What the studies show for TY2's rules | The income and the objective (TY0), as a percent rule does today: no search. |
| The age | One Born on for the whole tab: the two phases' field moves to the main form and serves the pension and the events too. |
| A pension | Typed net (indexed); its tax stays outside the model and a note says so. |
| The pension and the rules | A rule of an amount (fixed, guardrails, target) sells less by the pension, and the amount stays the whole income; under a rule of a share (percent, VPW, floor and ceiling) the pension adds to the income. |
| The reverse solvers | Both: the starting capital for a fixed amount that lasts in a share :math:`\alpha`, and the longest horizon it lasts in :math:`\alpha`; hidden when the account is what the Market tab's plan accumulated. The largest target was built in TY1. |

Found in the rounds (ADR 0203): a rule of a share with no needs lasts at any capital, so the capital solver refuses
it; the guardrails' growth is the account's own, measured before an inflow or a home sale, so money coming in does
not read as a good year. The existing rules give the same numbers bit for bit.

## Answers (2026-12-19, before TY5)
TY5 ran in a parallel session with TY0 (it needs no earlier TY round). Every answer is the recommended option.

| Question | Answer |
|---|---|
| Where the source lives | K3 extended: a Method field in the copy (permutation by default, so a stored copy is unchanged), the kind renamed "Resampled copy of a symbol". |
| The bar intervals | Day, week (Monday to Sunday) and month. |
| The stationary bootstrap's mean length | 21 trading days by default, an editable field (the block field is the mean for stationary). |
| The copy's length | The range's: the same bars and dates as the source. |
| Where the twin lives | Inside Statistics (parametric), a "Fit to a symbol" section that fills the fields. |
| The twin's fit method | Maximum likelihood without jumps: the five families by MLE and the lowest AIC, AR(1) by OLS, GARCH(1,1) by QMLE, jumps left at 0, each parameter's method shown. |
| The rescale | Exact on the path, like K2's exact mode. |
| The block's unit | The interval's: 21 days, 4 weeks, 3 months by default. |

Found in the round (ADR 0200): scipy is not a dependency, so the fit's optimisers are numpy; the twin's column shows
its daily returns' statistics in the source's formulas (K2's μ and σ are defined otherwise).

## Answers (2026-12-20, before TY7)
Every answer is the recommended option, except the pairwise studies (a pair selector).

| Question | Answer |
|---|---|
| How many | Four at most, A to D; two at least. |
| The same money | One budget for all: on every day each option spends :math:`b(d) = \max(f_A(d), \dots, f_D(d), 0)` and invests the rest. A and B among three are not A and B alone; the screen says so. |
| The pairwise studies | A pair selector (A and B by default): the breakeven, the lead, the regret, the dominance, the same money split, the correlation, the tornado, the decomposition and every study's difference are the chosen pair's; the ranking of every option (P(each is best), the pairwise P(X > Y) matrix, the win map by the best option, each option's histogram) is always shown. |
| Another pair | Runs again: a run computes the chosen pair's pairwise studies only; a pair already run comes back at once from the query cache. The response keeps its pair's fields (`x`, `y`) for the chosen pair. |
| The mix of a top-up | An option without a mix invests its top-up in the mix of the first other option, in the order A to D, that has one: with two options today's rule. |
| Withdraw's two plans side by side | Stay two: each option keeps its own Withdraw settings; the plan on screen is shown beside A's, and beside B's while A is on screen. |

## Answers (2026-12-20, before TY11)
Every answer is the recommended option.

| Question | Answer |
|---|---|
| The methods in the table by default | All seven, each with a checkbox: history starts (Run history), the block bootstrap, the stationary bootstrap, iid, the lognormal model, K2's family and two regimes. A method the plan cannot run on gets its row with the reason. |
| The family and the regimes in the table | The form's TY6 fields; a family left at normal runs Student-t with 5 degrees of freedom (the row says so), so its row is not the lognormal again. |
| How it runs | A Model risk button beside Simulate in Withdraw; each method on the plan's worlds and seed, in the background with its progress by method and Cancel; the table below the results. |
| Each row, and the note | P(success), the objective's P10, P50 and P90 (TY0; the share that met the goal for P(goal)) and the median left in real terms; a Spread row (largest less smallest) and the plan's own method marked; a sentence that the answer depends on the assumption when P(success) spreads by more than 10 percentage points. |

## Answers (2026-12-20, before TY10)
Every answer is the recommended option.

| Question | Answer |
|---|---|
| What can be tracked | One account only: a Withdraw plan with a capital of its own, with no apartment, no two phases and no handover from the Market tab (the button and the API both refuse the rest). |
| How often | Once a month: one balance per plan month, on the plan's monthly date, after that month's withdrawal; a month left empty counts as an even monthly growth between the entries around it. |
| Where the balance comes from | Typed, or read from the real portfolio's daily value (XY13) on the month's date, one account or all. |
| A withdrawal off the plan | The rule is assumed to have been kept: what the balance does not explain is put down to the market, and the rule's memory (a guardrail's amount, a target's amount, the loss carried) is rebuilt from the balances month by month. Only a balance is typed; the assumption is on the screen. |
| Where | A sixth Planner tab, Track; Withdraw gets one button that saves its simulated plan for tracking. |
| A Telegram alert | Not now. |

Found in the round (ADR 0211): a target decided every month cannot be tracked either, since its balances do not tell
the market apart from the rule; the button and the API refuse it with that reason.

## Answers (2026-12-20, before TY8 and TY9)
TY8 and TY9 run in one session. Every answer is the recommended option, except the waterfall's detail (detailed, with
a switch to grouped).

| Question | Answer |
|---|---|
| The scatter's colour | A select of start year, inflation and market return; market return by default. |
| History and worlds | Two scatters, each in its own results (Run history's windows, Simulate's worlds). |
| The fan with three or four options | The chosen pair as bands, the other options as a median line each. |
| P(A > B) by month for a goal or a slope | By the real net worth, the last month by the net end value (End value's p_win): a goal and a slope have no value on the way. A line under the chart says it is not the chosen objective. End value, average and drawdown follow their objective as if the plan ended that month, before the exit costs. |
| The waterfall's detail | Detailed by default (own money, top-ups, purchase tax, purchase costs, interest, loan indexation, owner costs, rent, appreciation, selling costs, early repayment fee, betterment tax, deposit fees, commissions, account fees, dividend tax, gains tax, growth with dividends; a step zero in every option is left out), with a select that groups them: own money, top-ups, interest and indexation, costs and fees, taxes, rent, growth (appreciation and the market). |
| Inflation in the real view | Each step in shekels of its own date's prices, and an Inflation step for what the time between that date and the end took. |
| The map's grid | 13 × 17: the apartment's appreciation from −2 % to 10 % a year and the market's return from −2 % to 14 % a year, a step of one point. |
| The map's axes | Fixed: appreciation × market return. |
| Today's point on the map | The plan as typed: the yearly growth of the pair's first apartment's value until it is sold, and the yearly return in shekels of the pair's first account's mix over the same span (dividends in, before fees and tax). Its cell is not the run's difference, since the plan's paths are not constant rates; a line under the map says so. |
| Real or nominal | One Values select (Real (today's shekels) by default, or Nominal) for the waterfall and the map; with an objective other than the end value the map is always real, and says why. |
