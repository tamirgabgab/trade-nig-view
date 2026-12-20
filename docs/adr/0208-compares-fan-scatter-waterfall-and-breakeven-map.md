# ADR 0208 — Compare's fan, scatter, waterfall and breakeven map

- Status: Accepted (2026-12-20)
- Rounds: TY8 and TY9 (`docs/TY_PLAN.md`), in one session; the user's answers are under "Answers (2026-12-20, before
  TY8 and TY9)". No existing number moved: Compare's run, history study and simulation with two options, three
  options on another pair and another objective are checked against a recording taken before TY8
  (`tests/api/test_ty8_unchanged.py`). No new table and no new dependency.

## Context
Compare gave its results as cards, one histogram and one net-worth chart of the plan as typed. It could not show how
the options' paths spread over the windows or worlds, when one pulls ahead, which worlds each one wins, where an end
value comes from, or how the answer depends on the two rates nobody knows.

## Decisions
- **The fan** (`app.planner.fan`): Simulate and Run history give `fan` (`FanOut`): each option's real net worth by
  month at P10, P25, P50, P75 and P90 (numpy's linear percentile), every realization read on the same month from its
  own first day, at most 240 months drawn and the last; `lead`, $P_k(A > B)$ by month, a tie counting half; `best`,
  each option's P(best) by month, a tie of $k$ giving each $1/k$. The odds follow the objective as if the plan ended on
  the month, before the exit costs (`by`); a goal and a slope follow the net worth. The last month is the existing
  number: the bands the real end values, `lead[-1]` the comparison's p(win), `best[:, -1]` the ranking's.
- **The scatter's data:** each window and world carries `market_return` (the yearly return in shekels of the first
  option's mix that has one, dividends in, before fees and tax, restored monthly; null without a price on the first
  day) and `inflation` (the CPI's yearly rate); a window carries its real end values too, which the scatter plots for
  a goal.
- **A clicked point is that realization alone:** `POST /planner/simulate/world` (the simulation's request with the
  seed, runs and block it ran with, and the world's index) and `POST /planner/study/window` (the study's request and
  a window's start) return its paths (`PathOut`). The page sends the request that drew the result on screen, so a
  click shows the point that was clicked.
- **The waterfall** (`app.planner.waterfall`): `RunResponse.waterfall` lists each option's steps from its own money to
  its end value, nominal and real, each with its label and its group. Nominal, they sum to the end value exactly;
  real, each dated amount is deflated on its day and an Inflation step makes them sum to the real end value. Top-ups
  are their own step; the principal repaid is no step (it is in the own money and comes back in the equity).
- **The breakeven map** (`app.planner.breakeven_map`): `POST /planner/map` and its job (`/planner/map/job`,
  `/planner/map/jobs/{id}`, the jobs' cancel and progress) run the pair on a grid of constant rates, the apartments'
  appreciation from −2 % to 10 % and the market's return from −2 % to 14 % by a point (13 × 17 = 221 runs), each cell
  nominal, real and (for an objective other than the end value) by the objective; per row, the appreciation at which
  the pair ends equal by `study.breakeven` (null outside −20 % to 50 %); today's point (the first apartment's growth
  from purchase to sale and the held mix's return over that span). The map runs on request only.
- **The screen.** One component per chart on the chart kit (`usePageChart` and `ChartFrame`: zoom, readout, PNG):
  `PlannerFanChart`, `PlannerOddsChart`, `PlannerScatter`, `PlannerWaterfall`, `PlannerBreakevenMap`. The fan, the odds
  and the scatter sit in Simulate's and Run history's results, each in its own; the waterfall and the map after the
  run, with one **Values** select (real, nominal) for both and **Steps** (detailed, grouped) for the waterfall. A
  clicked point fills **Net worth along the plan** with that realization's paths and a **Back to the plan as typed**
  button; the cards keep the plan as typed. The map is kept by its request: it stays while the plan on screen is the
  one it was drawn for, and a second **Draw** of the same plan asks nothing.
- **The map's palette:** a diverging scale, A's blue and B's orange poles with a grey midpoint, four `color-mix`
  steps on each arm, as tokens per theme (`--color-map-a`, `--color-map-b`, `--color-map-zero`). Checked with the
  dataviz palette validator (`--ordinal`, each arm without the grey) on the dark and light surfaces: lightness
  monotone, adjacent steps at least 0.06 apart, one hue per arm; the poles pass the colour-blind separation (ΔE 26.8
  protan on dark, 25.9 on light), the normal-vision floor and 3:1 contrast. The light-end contrast check fails by
  design (the faintest step sits next to the grey midpoint: B's 1.96 on dark, 1.55 on light), so a cell's value is
  always in the readout and the legend names each end. The light B pole is `#d9561f`, since `#eb6834` left a 0.059
  lightness gap; `tokens.test.ts` keeps the arms' lightness steps and the poles' separation.
- **Learn pages:** `net-worth-fan`, `outcome-scatter`, `waterfall` and `breakeven-map`, each worked example computed by
  the engine in `tests/unit/planner/test_learn_examples.py`.

## Consequences
- Compare shows the spread of the paths and when the lead changes, which world each option wins and why, where each
  end value comes from, and how far the plan as typed is from the line where the answer flips.
- `BandOut` of the fan is `FanBandOut`: the agent's evaluation has a `BandOut`, and two models of one name make the
  OpenAPI schema rename both.
- Known limits: the fan's windows overlap, so its bands look surer than the independent terms behind them; the map's
  rates are constant (no order of returns, no correlation) and every account holds one asset; points that coincide
  in the scatter draw on top of each other, and the click picks the top one.
