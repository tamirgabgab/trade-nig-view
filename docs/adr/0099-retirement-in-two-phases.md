# ADR 0099 — Retirement in two phases

- Status: Accepted (2026-12-04)

## Context
Phase M (`docs/PHASE_M_PLAN.md`), round M6. Withdraw's Run history and Simulate, from a Market plan, started every
realization from the one account the plan built on its own dates (one capital at its cost share): only the
withdrawal years varied, so a crash just before the switch was never drawn, and a plan longer than its history had no
window at all. The user asked for both phases on every realization, and for the months past the data to be drawn and
reported as assumptions. The user's answers (PHASE_M_PLAN questions 7 to 26, 2026-12-04) fix the choices below.
Without a new choice no existing number changes; the planner baselines guard this.

## Decision

### Where and what
- **A choice in Withdraw** (question 15), under *What the Market tab's plan accumulated*: *Run the deposit years in
  every realization*, with a birth date (question 7), the capital and its cost share on the plan's first day (the
  plain account only; the funds start empty, question 19) and a study fund's rate before its lock (47 % by default,
  on the whole amount withdrawn, question 18). Two endpoints, `/planner/withdraw/retire/study` and
  `/planner/withdraw/retire/simulate`, beside the existing ones; Run stays the Market tab's plan alone.
- **Fixed and percent rules only** (question 16); no sensitivity table (question 11); no warning threshold on the
  share drawn, the report only (question 24).

### Both phases on one realization (`app/planner/retire.py`)
- **Phase one** is `run_market` filled at the close (a realization has no intraday bars) and each vehicle beside it
  (`vehicles.vehicle_parts`), on the realization's deposits until the switch.
- **The switch hands over parts** (`withdraw.run_parts`), the exact lots on every realization (question 12): the plain
  account's lots as the Market tab would tax them on that day and the loss it carries; a fund as one lot an asset at
  its vehicle's cost (the deposits above a study fund's ceiling; the deposits moved by the CPI for a provident fund);
  a provident fund's money above its ceiling joins the plain account. Selling everything on the switch day pays M5's
  tax: no gain is taxed twice or forgotten.
- **The withdrawals sell the same fraction of every part** (question 17, pro rata), each part with its own lots, fees
  and tax by month. The engine reads the lots from running totals (`withdraw.Lots`), so a batch of realizations runs
  as arrays.
- **The capital** is the plain account's oldest lot, held from the first day; its fees are paid by selling it, as a
  withdrawal plan pays them.
- **The tax by month** (question 13): a study fund pays the early rate on all its two parts give before its lock
  (6 years from its first deposit); after it, nothing within the ceiling and the tax on the nominal gain above it
  (question 25). A provident fund pays the tax on its real gain until the month of age 60 and nothing after, as an
  annuity without its actuarial factor. A fund's loss is not carried. Each vehicle runs alone beside the plain
  account (question 14).
- **Each rule keeps its source and read date** in `vehicles.FACTS` (`WITHDRAWALS_READ`); the unconfirmed ones are
  `verified=False` and said on screen.

### The months past the data (`app/planner/paths.py`)
- **The splice** is the last month start every series of the panel covers (question 20, jointly). A realization is
  history when it ends by the splice, history then drawn when it crosses it, and drawn otherwise. Study starts on
  every month up to the one before the splice, the later months drawn (question 9); Simulate never reads history
  alone. A single Run past the last bar is still refused (question 21).
- **How they are drawn** (question 8): a block bootstrap of the panel, or a model with μ and σ estimated from it or
  typed. A modelled market drawn whole is one asset.
- **The uncertainty of the mean** (question 10): a choice, off by default. Each world draws one shift
  $\xi \sim N(0, \Sigma/T)$ for the mix jointly in log space, on its own random stream, so without it the worlds are
  exactly today's. The CPI and USD/ILS keep their own.
- **Reported as data**: `drawn` (the splice, the first drawn month, the months from history and drawn, the method,
  the history range, `effective`, the starts past the data and how long the money lasts over the starts of history
  alone), and `drawn_share` and `source` on every realization, curve point and income year, which reach the CSV
  files. On screen: a note, a dashed line where the drawn months start, and lighter curves where more are drawn.
- **The evidence** counts both phases' months: the independent terms are at most the history over the plan's length.

### Speed
- Measured here: 500 worlds of 20 + 20 years with three alternatives take about 36 s (49 s with the vehicles'
  sustainable amounts); a study of a 40-year plan, about 21 s. The bottleneck is phase one's `run_market`.
- So: the two-phase Simulate has its own default of 500 worlds (question 22); the vehicles' sustainable amounts are on
  a separate button (question 26); a run above 10 s says how long it took and what multiplied it (question 23); a
  request above the memory bound is refused before any world is drawn.

## Consequences
- The withdrawal results add *Each vehicle alone, from the same deposits*, the drawn report and its file columns.
  Figures are in shekels of the switch day.
- Unverified, said on screen and in the learn page *Retirement in two phases*: the early rate on both of a study
  fund's parts; its nominal gain above the ceiling; a provident fund's partial gain taken pro rata; whether its
  annuity must be a recognized one; its 2026 ceiling. A July 2026 recommendation to cap these benefits at ₪200,000
  is not modelled (not law).
- The code review of the round found and fixed: the Market tab's vehicles were not sent with both phases; a hidden
  uncertainty box was still sent; a study fund's early rate of 100 % reached the engine.
