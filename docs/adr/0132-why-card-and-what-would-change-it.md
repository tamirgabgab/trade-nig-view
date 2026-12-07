# ADR 0132 — The "why" card and what would change the decision (DT12)

- Status: Accepted (2026-12-07). Round DT12 of `docs/DT_PLAN.md` (ideas e and f); the user's answers are in
  "Answers (before DT12)". Builds on ADR 0130 (the odds, DT11), ADR 0122 (setup history, DT1), ADR 0126 (sizing and
  the pre-trade check, DT4, DT5), ADR 0098 and ADR 0119 (the settings document). Runs in parallel with Phase DEF.

## Context
The Odds tab gives one probability and the Size & check tab a size and a verdict, but neither says what the number
is made of, nor how far an input would have to move for the decision to flip. The round adds both, read only: no
number of F1, G1, AG6, AG7, DT1, DT2, DT4, DT5 or DT11 changes, there is no new data source, no new dependency and
no new endpoint, and every number on the cards comes from the computation (none from Claude; AG7's text stays
separate).

## Decision
- **Where** (answer 2): a section inside each tab. `POST /api/odds` gains `what_if` (the search's settings) and
  `explain` (null with no probability: the response already says why); `POST /api/trade-plan/size` gains
  `explain`. The math is pure, in `app/analysis/why.py`; the cards in `app/api/odds_why.py` and
  `app/api/size_why.py`.
- **The odds' terms**: the stacked logistic's intercept, each kept column's raw value, standardised value, weight and
  product, each unknown flag's term, and their sum by `math.fsum` (a golden scalar loop equals the model's own
  `design @ beta` at `rtol 1e-9, atol 1e-12`); sigmoid of the sum, the calibration step as its formula with its
  numbers (the isotonic segment around the score, or the end knot beyond the knots, where the map is flat), the
  calibrated p, and the threshold: break-even before costs, 1/(1+R), reached at p ≥ θ (answer 1). A model that
  does not beat the constant still has its card, beside DT11's warning (answer 9).
- **One input, exactly**: the map is inverted to the log-odds L* where p meets θ: Platt exactly
  ((logit θ − b)/a, its direction by the sign of a); isotonic by linear interpolation, and a threshold on a flat step
  is a **range** of log-odds. Each column is linear in its raw value with the rest held; the session's two columns
  are one quadratic in its share (stable roots). Solutions only inside the input's range; a probability column
  shown as a probability; the setup's flag toggled; weight 0 and an unknown source say so. An open end is sent as
  null (JSON has no infinity).
- **The last bar, by search**: the close (answer 3: the open kept, the high and the low stretched to hold it) and the
  range (answer 4: the wicks times k, the open and the close kept), each searched alone (answer 10). Held fixed: the
  model, its map, the exits in sigmas and every earlier bar; recomputed on the moved bar, only for the sources the
  model keeps: F1's p (h ≤ 60), the variance-ratio z, the volatility rank, the setup's flag (a strategy reruns on the
  moved bar, its context bars not moved; answer 6) and its Laplace hit rate. The recompute reads a tail long enough
  that, at the actual bar, it equals the features (a test), and on a moved bar it equals a full recompute (a test).
  The search: a grid outward on each side, then a bisection of the first bracket, to one tick for the close (range
  close·exp(±m·σ0·√h)) and to 0.01 for k in [0, k_max]; the nearest flip below and above, or "none in the range"
  with no number. With no kept source reading the price, nothing is searched.
- **The size** (answer 7, against the recommended option: as the screen sizes): each limit's money as its parts,
  divided by the risk a unit or the price, the units before and after whole units, the binding one; the stop where
  the smallest risk limit and the smallest value limit give the same units (exact before whole units: M/U), computed
  on the size without the History Run (no Kelly, a thin ladder), as the screen would size after the stop moves; and
  the stop at which reward to risk falls to the minimum.
- **The check** (answer 8): every rule, passed ones too, with its value, threshold, operator and room; the state is
  the verdict's own reason, so the card never disagrees with the check (a property test).
- **Settings** (answer 5): Settings › Day trading › What would change it (`day_trading.why`): the close's range in
  σ√h (4), the range's top k (4) and tolerance (0.01), the grid points a side (40).

## Consequences
- A search costs up to four scans of about 40 grid points and a bisection, each a last-bar recompute (about 13 ms on
  daily bars without F1; F1 refits its last window when the forecast is kept); a strategy setup reruns the user's
  strategy, with its lookahead guard, on every probe, which can take seconds.
- The decision is not monotone in the close (F1's p is a share, the rank and the flag are steps): the nearest flip on
  the grid is found, a flip narrower than a grid step can be missed; the grid is a setting.
- The cards are a what-if of the model, not a cause and not a recommendation; the Learn page "Why: the terms and
  what would change the decision" says so and states the formulas.
- DT13 (the decision journal) and the agents' tickets are out of this round (answers 11 and 12).
