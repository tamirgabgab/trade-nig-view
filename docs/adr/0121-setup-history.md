# ADR 0121 — The setup's own history: past firings played to the plan's exits, net of costs (DT1)

- Status: Accepted (2026-12-06). Round DT1 of `docs/DT_PLAN.md`; the user's answers are in "Answers (before
  DT1)". Builds on ADR 0012 (the Trade plan), the backtest engine's costs (B3) and measured spread (A4b), B4's
  trials, G1's regime map and ADR 0119 (the settings document). Runs in parallel with Phase DEF (from DEF0 on).

## Context
The Trade plan tells what a drawn plan is worth on the symbol's paths; it does not tell whether the moment chosen,
the setup, adds anything. A day trader's first question is whether a setup that fired in the past paid when traded
to the same exits, after costs, and whether it paid more than any bar would. Answering it honestly needs the
engine's costs, independent trades for an interval, a correction for the setups tried, and the same exits for every
setup so they compare on their entries.

## Decision
- **One computation, `app/analysis/setup_history.py`, vectorised and pure.** Firings: an opening-range breakout
  (intraday, the first close beyond the first N minutes, once a session), a close crossing a level, or a strategy's
  entries (a saved rules strategy or a Python file, its defaults; its exits ignored). The side is the drawing's.
- **Exits as in the plan, in each firing's own volatility.** Target and stop keep the drawing's distances in units
  of the volatility at the drawing's entry (Yang-Zhang over a month); a firing enters at the next open and exits at
  the first touch, at the open on a gap, at the close of bar f + h (intraday also the session's close), or, for a
  bar that touches both, at the stop; the Brownian bridge's split is shown beside it. Intraday: no entry into the
  next session or in the session's last 15 minutes, by the exchange calendar (a session close inferred from the
  bars would change as bars arrive: a lookahead).
- **Gross and net R side by side.** Net pays the engine's `Settings.slipped` and `fee` on both fills plus half the
  measured spread (`TableSpread`, intraday, once the table is ready; else "not charged"). The verdict and the
  comparison to the random bar use net R.
- **Independence and the verdict.** A firing counts only after the previous counted one exited. The hit rate
  (targets over target and stop exits) against the net break-even p* = |L̄| / (W̄ + |L̄|) by its Wilson interval:
  above, below, cannot tell; "costs" when the target pays nothing net. With no target exit yet, W̄ is what the
  target would have paid the stop exits (its costs are known), so a run of stops reads "below", not "costs". The
  distance in points is graded by the near and far knobs (5 and 15).
- **Multiple comparisons.** Each Run (`POST /api/setup-history`) adds its configuration to the symbol's count in
  the trials store (`app.db`, a name of its own beside B4's), and the interval is widened by Šidák:
  1 − α_m = (1 − α)^{1/m}. A configuration is the kind's own fields, the side, the exits as % distances from the
  entry (to 0.01), the horizon and the interval, so an unused field or the forming bar's volatility does not count
  as a new try.
- **The random bar.** Every eligible bar played alone through the same exits and costs is the baseline; the lift is
  the setup's mean net R minus the baseline's (t on the setup's standard error). A strategy's entries are marked by
  time on the request's bars, so every setup on a symbol has the same baseline.
- **The split.** G1's 3 x 2 map: the regime at the firing and the HV percentile below or from 50; a firing whose
  regime or percentile is still warming up is in no cell; a cell needs 20 firings (a knob).
- **Settings by kind.** The analysis knobs (confidence 80–99.9999 %, the recent windows 60 days intraday and 365
  daily, the grades, a cell's minimum, the "neither" warning at 40 %) are `day_trading.setup_history` in the
  settings document (Settings › Day trading). The setup and costs are a form's values, saved through DEF0's "Save
  as my default" (`my_defaults.setup_history`). DEF0's mechanism is used as it is.
- **The UI.** The Trade plan tab gets Plan and History tabs (`TradePlanTabs`, both mounted); `useDrawnPlan` gives
  both the same drawing. The Trade plan's numbers are unchanged.
- **Tests.** A scalar golden model of eligibility, every outcome, the costs (through the engine's own functions),
  the overlap filter and the verdict, at rtol 1e-9; hand vectors; hypothesis properties (a closed firing never
  changes as bars arrive, `check_no_lookahead` on the firing rules, costs only lower R, a short is the long of the
  reciprocal prices, the same result every run).

## Consequences
- A setup that looks good has to beat its break-even after costs, with an interval widened by every setup tried
  on the symbol, and beat a random bar under the same exits.
- Survivorship stays: the symbols are today's, stated on the tab and the Learn page (`setup-history`).
- A short's borrow is not charged; a strategy runs with its defaults only (searching its parameters here would be
  uncounted tries).
- DT6 adds the daily rules as setups; they plug into the same `history`.
