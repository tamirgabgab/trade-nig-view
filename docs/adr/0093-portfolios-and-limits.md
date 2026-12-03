# ADR 0093 — Portfolios, weights, limits and the kill switch

- Status: Accepted (2026-12-03)

## Context
AG4 (`docs/PHASE5_PLAN.md`): an account traded one profile's model at equal weight with no risk rule beyond "no
leverage" (ADR 0048, 0090). The user wants several models on one account, a choice of weights, limits that gate
the entries (never silently), a daily loss stop, a drawdown kill switch, and each profile's board to show how a
capital splits over its tickets. The user's answers 62 to 76 (PHASE5_PLAN "The user's answers before AG4") fix
the accounts that exist, the weights, where the limits are, their defaults, trimming, several entries on one bar,
the daily loss stop, the kill switch, the board's portfolio, how the limits show, a portfolio's defaults, how many
portfolios, the paper agents and the scope. Paper only (CLAUDE.md §10).

## Decision
- **The definition** (`AgentDefinition`) gains `weighting` (`equal`, `fixed`, `risk_parity`),
  `target_volatility_pct` (τ, 10 %), a `weight` per strategy (fixed only, adding up to at most 100 %) and `limits`
  (`portfolio.Limits`: `max_exposure_pct` at most 100, `max_symbol_pct`, `max_positions`, `daily_loss_pct`,
  `kill_drawdown_pct`; each null: off; all off: none). Each field at its default is left out of the hash, so a
  definition from before AG4 hashes as it did (answer 62: an account's hash and numbers never move; pinned in
  `test_agent_limits.py`).
- **Weights** (answer 64): equal 1/N of the sleeves, as before; fixed, a strategy's % of the equity shared by its
  symbols (w/100/n); risk parity τ/(Nσ), σ the sleeve's HAR forecast a year at the close before the entry (B5),
  none yet: no allocation.
- **`portfolio.admit`, the gates of a bar's entries** (answers 67 and 68), in order: `max_positions` m (a symbol
  not held, once m are, the bar's earlier entries included, is blocked: the models', then the symbols' order);
  `max_symbol_pct` p (a symbol's allocations at most p·E, trimmed); `max_exposure_pct` x (the entries share the
  room cash − (1−x)·E pro rata). With the exposure limit off, the cash goes first come first served, as without
  limits. A cut is a `Gate` (given 0: blocked, else trimmed). `combine` without limits runs the loop it ran before
  AG4, untouched; a golden scalar model and properties check `admit`, and `combine` with every limit off equals
  `combine` without them.
- **The daily loss stop** (answer 69): once the equity at a close is L below the equity at the last close before
  its session opened, no entry whose bar opens later in that session is taken. One stop a session, a `Gate`
  `daily_loss` for each entry it blocks.
- **The kill switch** (answer 70): the first close c* at which the account's dollar equity is D below its peak
  (E / max(C, E₀…E_t) − 1), on final bars only (a provisional bar may be revised; a kill is for good), is a `kill`
  row. From it each sleeve enters nothing and holds nothing (its exit signal at every close from c*): flat at its
  next open, for good. Found once, the sleeves run again from it; journaled, it is given back (`killed`), as a pause
  is. A live account killed is `stopped`: no Pause or Resume, only Reset or Retire.
- **The journal** (answer 72) gains `block` rows (`blocked` or `trimmed`, the limit, the dollars asked and given;
  `stop` with the day's change) and the `kill` row (its drawdown). Reconciliation compares `order` and `fill` rows
  only; a limit's rows follow them. `AgentService` notes each kill and each daily loss stop. The run returns a
  `risk` block (each limit, the measure now, the blocks and trims counted, the stops, the kill), shown as the Risk
  card.
- **Defaults** (answer 66, `accounts.LIMITS`): exposure 100 % for all; per symbol 25 % (Long-term 30 %); positions
  8 Day, 10 Swing, 12 Position and Long-term; a daily loss stop 2 % Day, 3 % Swing, off otherwise; the kill switch
  10, 15, 20, 25 %. A new account starts with its profile's (editable in its Start panel); the accounts that exist
  keep none.
- **Portfolios** (answers 63, 73 to 75): a fifth card in Accounts, several, each named (unique among those not
  retired); several saved models with edge, of one profile or several; the strictest of their profiles' limits by
  default (each limit's minimum, off only where off for all), the costliest profile's costs and the quickest
  profile's clock. A paper agent takes several models, the weights and the limits the same way.
- **The board's portfolio** (answer 71): each profile's board shows the capital over its five tickets that leave a
  position, equally (a fifth each, as each ticket is sized) or by risk parity (τ 10 %), through the profile's
  default limits: each ticket's amount, its units scaled, the limit that cut it, and the cash left.

## Consequences
- The engine, the indicators and every existing number stay as they were; without limits an account's run is
  bit-identical (its hash too).
- A default account now writes `block` rows and may stop for good; Reset is the only way back.
- A portfolio's clock is its quickest profile's, so its slower models decide on the newest bars too.
- Limits act on new entries only: a held position is never cut, and an exit is never blocked.
