# ADR 0095 — Honest evaluation: a forward record against its models' band

- Status: Accepted (2026-12-04)

## Context
AG5 (`docs/PHASE5_PLAN.md`): an account (AG2, ADR 0090) and a forward paper agent (AG0, ADR 0086) keep a record of
what came after their model was saved, but nothing said whether that record is what the model's evidence expected,
or whether its edge is gone; a ticket's "Forward record" was "None yet". The user's answers 77 to 88 (PHASE5_PLAN
"The user's answers before AG5") fix the record a band is drawn from, the block length, the band and how it is
judged, how models saved before are walked, where each thing shows, the statistics and their thresholds, the note,
the calibration, the comparison, the practice card and the rolling Sharpe. AG5 only reads and measures: no number
of the engine, an indicator, a golden model, a model or an agent's hash moves. Paper only (CLAUDE.md §10).

## Decision
- **A model's record** (`app.agent.record`, answers 77 and 80): its family walked forward again on the same symbols,
  windows and costs as its leaderboard run up to its holdout (`leaderboard.walk`, no trial counted again), and the
  saved model run on the holdout (`on_holdout`); each symbol's equity at the last bar of each session as a daily
  return, the model's return of a day the mean of its symbols' (1/N, rebalanced daily), out of sample then holdout.
  A model saved from AG5 on keeps how it was walked (`SavedModel.walk`); one saved before uses its profile's
  leaderboard run when it is the one it came from (same last day and holdout), else the profile's defaults, marked
  not exact. Computed once per model in a background thread (`Records`) and stored for good
  (`DocumentStore("model_records")`); a failure is tried again an hour later (bars that could not load may load). A walk again reads the bars as they are now: close to the leaderboard's, not
  equal, after a dividend.
- **The band** (`evaluation.band`, answers 78 and 79): the records at the account's weights (equal by symbols,
  fixed by weight, risk parity as equal), a stationary block bootstrap (Politis–Romano, mean block 21 sessions, B4's
  `stationary_index` with `n` bars, 1,000 draws, seed 0) of as many steps as the record's final sessions; the
  5/50/95 % points drawn, and a **simultaneous lower band**: each path's depth is its lowest rank over the steps, and
  the band is each step's k*-th order statistic with k* the ⌊αD⌋-th smallest depth (α 5 %), so at most 5 % of the
  paths ever cross it. Below: the last final session (16 minutes after the close, `FINAL_S`) under that band; above:
  over the 95 % point; else inside. The band is in the curve's money (capital × each point's rate in a shekel account).
  Golden scalar models check the bootstrap, the percentiles and the simultaneous band (`rtol=1e-9, atol=1e-12`);
  properties check the order, that at most αD paths cross, and that a longer record never raises it.
- **The statistics** (`app.agent.evaluate`, answers 82, 83 and 88), each with what it has and needs, null below it:
  the forward Deflated Sharpe (PSR(0), one trial) on the daily dollar returns and on their excess over buy-and-hold
  (60 returns); the models' out-of-sample Sharpe, its MinTRL and the months left (21 sessions a month), and the
  record's own MinTRL (60); the rolling 63-session Sharpe; closed trades' hit rate and average win and loss (20);
  calibration (100 independent outcomes, a bin from 10); practice sessions (5); a comparison (60 common sessions).
- **Calibration** (answer 85): the causal forecast indicator recomputed on the sleeves' bars (boards are
  overwritten), P(up) against whether the close h bars on was higher, h the profile's horizon; forward from the
  sleeve's start and history before it; Brier against the base rate's (`evaluation.reliability`, shared with B3's
  trade plan, the same numbers). Under a board: its model's symbols, split at the profile's live account's start.
- **Practice** (answer 87): B6's saved sessions on the record's symbols at its profile's first decision interval:
  how many beat buy-and-hold and the strategy, the median annual excess, a two-sided sign test.
- **The comparison** (answer 86): another account or forward paper agent over the sessions both have closed: each
  one's return and Sharpe, and PSR(0) of the difference of their daily returns.
- **API**: `GET /api/agents/{id}/evaluation[?compare=]` for an account (shekels) or a forward agent (dollars); a
  replay is refused (its band is its backtest). `GET /api/recommendations/{profile}/calibration` for the board.
- **The note** (answer 84): `AgentService`, after each account's reconciliation is due (the day's bars final),
  checks its band; a note when it goes below, one when it leaves it (back inside, or above); the last state of each account is kept
  (`agent_notes` "bands"), so a restart notes nothing twice. Above the band is shown, not noted.
- **The UI** (answer 81): the band beneath an account's and a forward agent's curve; a sixth tab **Evaluation**
  ("Evaluation (below the band)" when below) in accounts and forward paper agents; a ticket's **Forward record**: its
  symbol's closed trades in the profile's live account on that model; a calibration line under each board.

## Consequences
- The first band of a model saved before AG5 waits for one walk (minutes, in the background); the tab says so.
- The band ignores the AG4 limits (they cut entries the records did not); risk parity is banded at equal weights.
- A short record is mostly "Not enough yet": the simultaneous band is wide early and catches a lost edge only after
  months (on the synthetic test, half a year of edge then a year and a half of costs is caught in at least 15 of 20).
