# ADR 0130 — One calibrated probability and conformal ranges (DT11)

- Status: Accepted (2026-12-07). Round DT11 of `docs/DT_PLAN.md` (ideas a and b); the user's answers are in
  "Answers (before DT11)". Builds on ADR 0010 (indicator harness), ADR 0014 (the forecast, F1), ADR 0097 (the
  meta-label filter, AG6), ADR 0122 (setup history, DT1), ADR 0124 (the session clock, DT2) and ADR 0119 (the
  settings document). Runs in parallel with Phase DEF.

## Context
Several tabs already put a number on a drawn plan: F1's P(up), AG6's walked chance to earn, G1's regime, DT1's hit
rate and DT2's place in the session. Each is shown alone, on its own terms, and none is calibrated against the
drawing's own question: does the target come before the stop within the holding time? Nor did any tab give a range
for the move with a coverage that was measured. The round adds one probability for that question, judged out of
sample against the base rate, and conformal ranges, with no new data source and no new dependency.

## Decision
- **The label** (answer 1): every eligible bar is played to the drawing's exits by DT1's `play` (no costs): 1 at the
  target, 0 at the stop, a bar touching both the stop; neither by the horizon and still open have no label. A
  label is known at its exit bar.
- **One walk, shared with AG6** (`app/analysis/walk.py`): `known_at(exit, embargo, clock)` and
  `trainable(known, first)` purge and embargo both AG6's meta-label walk and DT11's; AG6's numbers are unchanged
  (its tests pass as they were). Refits follow the calendar (a week intraday, a month daily, F1's `refit_spans`;
  answer 11), on the last 5,000 trainable rows, with an embargo of h bars.
- **Stacking** (`app/analysis/calibration.py`): a logistic regression over the sources' standardised columns, an
  unknown value 0 with a flag column per source (one model, answer 5), a ridge of 1 on the slopes and flags, by
  `meta_models.irls`. A source known on under 30 % of the rows or constant there is left out. **Weight zero**
  (answer 8): backward elimination by the forward-chained, purged Brier on the training rows only (3 scored blocks
  of 4); a removed source's weight is exactly 0, and the tab says it adds nothing.
- **The sources** (`app/api/odds.py`): F1's P(up) as a logit (h ≤ 60); a chosen saved model's AG6 walked p on this
  symbol and side, as a logit, on its decision day (daily) or the next session (intraday), only when the user picks
  a model (answer 5); G1's variance-ratio z and volatility rank; DT1's setup from the History form as a fired flag
  and its Laplace rate (w+1)/(n+2) over the firings exited so far (answer 9); DT2's session fraction and its square
  (intraday). Each is read as computed elsewhere; no number of F1, G1, AG6, DT1 or DT2 moves. DT5's check and the
  agents' tickets are out of the round (answers 6 and 7).
- **Calibration** (nested): each window's stacked probabilities are mapped by a calibrator fitted on earlier
  windows' out-of-sample probabilities whose labels may train it. Isotonic (pool adjacent violators, vectorised)
  or Platt (`σ(a logit s + b)`, a ridge of 1e-6); Auto takes Platt under `platt_below` points (500). Each source
  alone is walked and calibrated the same way; the constant is the refit's training base rate.
- **The verdict**: Brier out of sample of the combined model, each source alone and the constant, on the same bars,
  with the reliability diagram; `beats_constant` is false when the combined Brier is not lower, and the screen says
  so in the badge and the caption (never hidden).
- **Conformal ranges** (`app/analysis/conformal.py`, answers 4 and 10): split conformal on the walk's residuals of
  the log move over h bars, `k = ⌈(n+1)(1−α)⌉`, none when k > n or n < `min_residuals`; centres F1's expected
  return (h ≤ 60) and zero; plain and normalised by the Yang–Zhang volatility × √h (the adaptive version); at the two
  coverages of the settings; the coverage measured on later bars shown beside the stated one.
- **Too little data**: a refit or a calibration under `min_events` of the rarer outcome, or a range under
  `min_residuals`, gives no number and "Not enough yet (x of N …)".
- **Settings** (section 18, `day_trading.probabilities`, DEF0's document): the two coverages (80 %, 90 %; the lower
  below the higher), the calibration (auto, isotonic, Platt), `platt_below` (500), `min_events` (50) and
  `min_residuals` (100).
- **The screen**: a fourth Trade plan tab, **Odds** (answer 2): the meta-label model, Run, the verdict card, the
  Brier table and the reliability diagram, the sources with their status and weights, the ranges. Numbers through
  `format` (Brier as `stat`, 3 digits). The Learn page `odds` holds the formulas, the conformal promise, its
  exchangeability assumption and what it does not mean. Paper only, "information, not a recommendation".

## Consequences
- Every probability shown was made by a model and a calibrator that never saw its label; the golden scalar models
  (`tests/golden/odds_models.py`) check stacking, elimination, isotonic, Platt, the walk and both conformal ranges
  at `rtol=1e-9, atol=1e-12`, and the properties check no lookahead, coverage on exchangeable data, isotonic's
  monotony and a calibrated model's invariance.
- On the synthetic e2e data (a random walk) the model does not beat the constant, as it should.
- A 5-minute history since 2016 walks in some 13 s (the 5,000-row cap).
