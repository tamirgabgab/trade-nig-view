# ADR 0204 — More ways to draw the Planner's worlds, and a crisis first

- Status: Accepted (2026-12-20)
- Round: TY6 (`docs/TY_PLAN.md`); the user's answers are under "Answers (2026-12-20, before TY6)". No existing number
  moved: the worlds and the API outputs of today's methods (bootstrap and Monte Carlo, in Compare, Withdraw and both
  phases) are pinned by fingerprints taken before TY6 (`tests/api/test_ty6_unchanged.py`,
  `tests/unit/planner/test_paths_ty6.py`), and a request without the new fields reads as before. No new table and no
  new dependency: the fields live in the simulation requests and the stored Planner state.

## Context
The Planner's simulated worlds came in two kinds: history's months in fixed blocks, or one lognormal market. TY5
gave synthetic symbols more ways to resample and K2's family of shocks; TY6 brings them to the Planner, with two
questions the two kinds could not answer: what a market that switches between a bull and a bear state does to a
plan, and what one historical crisis at the plan's start does to it.

## Decisions
- **One engine, more choices** (`app.planner.paths`): `WorldSpec` gains `sampling` (`blocks`, `stationary`, `iid`),
  `model` (K2's family, per asset or one market), `regimes` and `stress`. Each kind of draw keeps its own seeded
  stream; the new ones (`FAMILY`, `JUMPS`, `REGIME`) are new streams, so today's worlds draw what they drew.
- **History's months.** The stationary bootstrap (Politis and Romano: a block restarts each month with probability
  1/b, circular) and single months, beside today's fixed blocks; an optional rescale moves the mix's monthly log
  growth by one affine map computed on history so that the estimate of the rescaled history is exactly the typed
  yearly mean and volatility. The rescale moves the assets' price growths only (the CPI, the shekel and the
  dividends keep theirs).
- **K2's family on each asset.** Each asset at its own μ and σ measured on the months the assets share, from one
  family shared by all, tied by a Gaussian copula (the correlation of the monthly returns, its root by `eigh`, each
  latent normal mapped by the family's quantile, computed by integrating each tail from its own end). The family's
  other fields are typed with K2's defaults and every note names what was measured and what was typed. A measured
  μ and σ are not held to K2's typed bounds (a money-market fund's σ or a coin's μ). Modelled assets are priced in
  shekels with the dividends in their prices; an assumed yield is paid and taxed by the account, as for a resampled
  asset. Typed μ and σ draw one market in place of the mix.
- **Two regimes.** One market, a two-state Markov chain of monthly lognormals; the first state drawn by the chain's
  long-run share. Defaults bull 14 %/14 %, staying 98 % a month; bear −20 %/25 %, staying 92 %. Typed, not measured.
  Refused on Withdraw's assumed return, whose yearly return the typed states would leave unused (a modelled
  market and K2's family take it as their mean).
- **A crisis first.** Ten crises (US 1973-74, 2000-02, 2000-09, 2007-09, 2020, 2022; Israel 2001-03, 2008, 1983-85 and
  the real fall of dwelling prices 1997-2008) or a typed window. Every series the plan uses plays its own history in
  the crisis months; then the same world follows from its own first month, cut to the plan's length. An apartment's
  modelled value grows at its median through the crisis (the note says so). The CPI and the shekel after the crisis
  are drawn as the plan sets them (the user's answer). A crisis the data does not reach is greyed with the series
  and its first month (`POST /planner/simulate/crises`, `POST /planner/withdraw/simulate/crises`, the same body as
  the simulation). Refused with a rate and inflation scenario (one fixed CPI and rate path), with an assumed return
  (no history to play) and in both phases (a crisis at the switch is not a crisis at the start).
- **With and without.** With a crisis, the run shown is the one with it; the frontend then runs the same request
  without it and shows a "With and without the crisis" table. A failure of the second run keeps the first, with the
  reason above it; a crisis the plan cannot play fails the run with the reason, so a stored crisis the plan no longer
  reaches is named, not silently dropped.
- **Both phases (Retire).** The new methods run; no crisis first; the mean's uncertainty is refused with K2's
  family, the regimes, a typed market and a rescale (a mean typed, not measured).
- **The frontend** sends each method's own fields only (`family` with K2's family, `regimes` with two regimes), so a
  hidden field the API would refuse does not block another method; the crisis list is asked only for a plan that can
  run, once it has stopped changing, while the tab is on screen.

## Consequences
- The Planner can show fat tails, volatility clustering and jumps per asset, a market with long bull and short bear
  spells, and the plan's fate under a named crisis, each beside today's methods.
- Progress of a background Simulate with a crisis restarts for the run without it (two runs, one bar).
- Known limits: the copula ties the assets by their correlation only; the regimes are typed; a crisis is one path,
  not the worst one.
