# ADR 0126 — Sizing and the pre-trade check in the Trade plan (DT4, DT5)

- Status: Accepted (2026-12-06). Rounds DT4 and DT5 of `docs/DT_PLAN.md`; the user's answers are in "Answers
  (before DT4/DT5)". Builds on ADR 0012 (the Trade plan), ADR 0089 and 0090 (the paper accounts), ADR 0094 (the
  portfolio limits, AG4), ADR 0122 (the setup's own history), ADR 0124 (the session clock) and ADR 0119 (the
  settings document). Runs in parallel with Phase DEF.

## Context
The Plan tab sizes a drawing by one rule (account × risk % / risk a share). A day trader has more limits than that
(a loss a trade, a position cap, the largest order, the cash), wants the size to follow the evidence behind the
setup, and needs a last check before an entry: today's risk and trades, the time of day, a duplicate, a stale price.

## Decision
- **The size is the smallest any limit allows** (`app/analysis/position_size.py`): max loss a trade (% and $, the
  stricter), position cap (% and $), largest order ($), the cash less a buffer, Kelly at the lower bound, the
  evidence ladder and the correlated bet; each a row with its money and units, the binding one marked. Whole shares;
  a coin in fractions. A null limit is off.
- **Kelly from the lower bound.** f = φ · max(0, p̲ − (1 − p̲)/b), with p̲ the low end of DT1's Wilson interval widened
  by Šidák (the configurations tried), b = W̄/|L̄| the net R of the target and stop exits, φ = ½. A loss at the stop of
  |L̄| R risks f/|L̄| of the account. Binary on the target and stop exits; the share hitting neither is shown beside it.
  Kelly 0 blocks with its reason. No History Run: no Kelly row, and the ladder reads thin.
- **The evidence ladder.** Thin, moderate or strong from the firings hitting a side (30 / 100), the interval's width
  (0.30 / 0.15), agreement (the recent hit inside the all-history interval, ≥ 10 recent firings) and PBO (skipped:
  nothing measures it for a setup yet). Each level caps the risk at a share of the max loss a trade (25 / 50 / 100 %).
- **The correlated bet.** L + Σ ρ⁺ⱼ Lⱼ ≤ max loss a trade, with ρ⁺ = max(0, s·sⱼ·ρ) from 60 daily log returns up
  to now (`daily_rho`, no later bar). It only shrinks a size or blocks; the day's limit stays the plain sum of the
  losses at the stops. A position without a stop (a model's) counts its 1-day 99 % VaR.
- **A fresh price.** IEX's newest live minute, else the newest cached bar's close; its age from the bar's open. For
  an entry now at the market, the worse of it and the plan's entry for the side, if younger than 15 minutes; a
  resting order, or a replay, keeps the plan's price. Every price shows its age.
- **The pre-trade check** (`app/analysis/pre_trade.py`): PASS or BLOCK, every reason with its fix: the stop's side,
  max loss, reward to risk (1.5), today's risk at the stops (3 %), trades a day (5), the entry window (09:45 to 15:30
  New York, the end moved by an early close; a coin always; other calendars "not checked"), a duplicate (same symbol,
  side and day), a stale or missing price, Kelly 0, the ladder's cap, the correlated bet. The other side of a
  position a paper account holds is an exit: every reason only a warning (today's list records entries, not closes, so
  its other side is no exit). A paper account's trades closed today count in the day's trades and, at their realised
  loss, in its risk. A list is sized and checked in order, each passed one taken as filled: it counts in the next
  rows' open risk, cash, day's risk, trades and duplicates.
- **Today's entries**: a list in `app.db` (`day_entries`, kept 7 days), added by hand with a confirm, only for a
  ticket that passed. A chosen paper account is read (its equity, cash and positions at its last run), never written:
  its journal is a deterministic model run. No order is sent anywhere.
- **A list's budget split** (`app/analysis/budget_split.py`): the buffer off the top, water-filling by weight under
  the position cap, the smallest slice under the minimum (2 % or $500, the stricter) dropped and shared out, again
  until none is. Only in the Check a list tool.
- **API**: `POST /api/trade-plan/size`, `POST /api/trade-plan/check-list`, `GET`/`POST`/`DELETE /api/day-entries`.
  **Screens**: the Trade plan's Size & check tab; Settings › Day trading › Sizing and Pre-trade check
  (`day_trading.sizing`, `day_trading.check`, DEF0's mechanism as it is); an agent ticket's "Check against my
  limits", on request, read only (a model's ticket: no Kelly, no ladder).
- **PDT**: no rule. FINRA's Regulatory Notice 26-10 (2026-04-20, effective 2026-06-04, phased in to 2027-10-20)
  replaces the pattern day trader's 4 trades and $25,000 minimum with an intraday margin standard; the Learn page
  says so and points to the broker's own rules.
- **Tests.** Scalar golden models (the limits, Kelly, the ladder, the water level by bisection, Pearson) at
  rtol 1e-9; hand vectors of every limit and rule, the early close, the exit; hypothesis properties (no limit broken,
  a tighter limit or more correlated risk never grows a size, Kelly monotone, the ladder monotone, a split never
  overspends, an exit never blocked, deterministic, the correlation reads no later bar).

## Consequences
- With no ticket opened and no new limit, the Plan and History tabs, the agents' cards and AG4's limits are as
  before; the agents' ticket only gains a button.
- The size follows the evidence: thin evidence risks a quarter of the max loss.
- The day's count depends on the user adding what they took; a model's paper account adds its own positions.
- PBO joins the ladder when DT1 measures it per setup.
