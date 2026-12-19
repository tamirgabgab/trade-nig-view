# ADR 0200 — Resampled copies and synthetic twins

- Status: Accepted (2026-12-19)
- Round: TY5 (`docs/TY_PLAN.md`); the user's answers are under TY5 in "Answers (2026-12-19, before TY5)". No
  existing number moved: a copy stored before TY5 loads to the new fields' defaults and gives its bars bit for bit
  (a test compares it with K3's `shuffled`). No new table: the new fields live in the synthetic symbol's definition.

## Context
K3's shuffled copy (ADR 0034) permutes a symbol's days in blocks: the same total return, another order. TY5 asks for
two more ways to make a history-shaped series: drawing the days with replacement (bootstraps, by day, week or
month), optionally moved to a chosen mean and volatility, and a parametric symbol (K2) whose parameters are fitted to
a symbol's range. TY6 will put these sources in the Planner's worlds.

## Decisions
- **K3 extended, not a new kind.** `ShuffleDefinition` gains `method` (`permutation` by default, `iid`, `blocks`,
  `stationary`), `interval` (`day` by default, `week`, `month`), and an optional pair `rescale_mean_pct` /
  `rescale_vol_pct` (both or neither). `block_days` now counts units (21 days, 4 weeks, 3 months as the dialog's
  defaults). The dialog's kind is renamed "Resampled copy of a symbol"; the stored `kind` stays `shuffle`.
- **Units.** The moves 1..n−1 are grouped by day, by calendar week from Monday (`(days + 3) // 7`) or by month
  (`datetime64[M]`). A permutation of weeks or months moves blocks of units with K3's `block_order` (rng
  `[seed, 5]`); the bootstraps draw from rng `[seed, 7]`, a new stream, so K3's copies are untouched.
- **The bootstraps.** iid draws units uniformly; fixed blocks are circular (Politis and Romano, 1992); stationary
  blocks continue with probability 1 − 1/B (Politis and Romano, 1994), so their mean length is B. Units are laid
  end to end and the last is cut at n−1 moves: the copy keeps the source's dates and bar count. `pick(starts,
  moves, method, block, seed)` is pure and is the hook for TY6.
- **The rescale** is exact on the path, as K2's exact mode: P = (n−1) over the range's years of 365.25 days,
  m = (1+μ)^(1/P) − 1, s = σ/√P, and every ratio x of a bar (O, H, L, C to the previous close) becomes
  1 + m + (x − 1 − r̄)·s/ŝ. One increasing map, so bars stay valid; the copy's daily mean and population standard
  deviation are m and s to rounding. The 99%-a-day floor holds and the preview counts its days.
- **The twin** (`app/data/synthetic_fit.py`, `POST /api/synthetic/fit`) fits K2's fields by stated methods: the
  memory by lag-1 least squares; GARCH(1,1) by Gaussian QMLE with variance targeting (a grid refined five times),
  kept only for a log-likelihood gain of 3 or more and α ≥ 0.005; each family's shape by maximum likelihood on the
  standardised innovations and the family by the lowest AIC (the uniform excluded when a day lies outside it); σ by
  moments with the memory's year (K2's targets give back the daily variance); μ by bisection so that K2's daily mean
  is the range's. Jumps are not fitted (their likelihood on one range is unstable) and stay 0. A value past K2's
  bounds is clamped and said. The response carries the shape, each parameter's method, every family's AIC, the
  range's statistics and one twin path's (as long as the range, seed 0, exact, so the mean and σ agree and the
  skewness and kurtosis include GARCH's clusters) in the same formulas, and notes. A range whose closes do not move
  is a 422.
- **A copy's price digits.** A saved copy takes its source's decimals plus one per power of ten its lowest close
  falls below the source's (at most 8): a bootstrap or a rescale to a low mean can end orders of magnitude lower.
  A stored copy keeps the digits it was saved with; a new permutation gains one only when its path dips a power of
  ten below the source's lowest close.
- **numpy only.** The TY plan assumed scipy; it is not a dependency, and the optimisers (grid refinement,
  golden-section, bisection) are a few lines of numpy each. No dependency was added.
- **The dialog.** The copy's fields: Method, Unit, Block (hidden for iid), Rescale (a select) and the rescaled
  mean and σ; the preview names its units and the floored days. Statistics (parametric) gains a "Fit to a symbol"
  fold: Fit source, Fit from, Fit to, Fit the fields; it fills the form's fields (keeping the user's Exact) and
  shows the two columns, the AICs, the methods and the notes.

## Consequences
- A bootstrap's last close is not the source's; the preview's sequence measures show by how much.
- The twin is a starting point, not a model of the source: one range's sampling error, no jumps, no order.
- TY6 reads `pick` and the rescale for its worlds; `app/planner` is untouched by TY5.
