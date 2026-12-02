# ADR 0088 — Priced entry orders: limit, stop, stop-limit and auction limits, with conservative fills inside a bar

- Status: Accepted (2026-12-02)

## Context
AG1a (`docs/PHASE5_PLAN.md`). A recommendation (AG1b) must be an order a person can place, and it may only name an
order the model was tested with. Until now every entry was a market order at the next open (or a session's
auction, E7); the exits already were orders (stop, target, trailing stop, time stop). The user's answers
(2026-12-02, PHASE5_PLAN "The user's answers before AG1a and AG1b"): the entry order is one field of the strategy
for both sides; a limit and a stop are priced from the signal bar's close or an indicator's output; the default
time in force is the day; a break-even stop and a scale-out at up to two targets are in; a trailing stop-limit,
adding to a position and everything that needs an order book are out. Bars do not show the path inside a bar, so
every rule below takes the worse reading when two are possible. Paper only (CLAUDE.md §10): nothing here sends an
order anywhere.

## Decision
- **The strategy's `entry`** (`EntryOrder`, `backtest/strategy.py`): `kind` (market, limit, stop, stop_limit,
  limit_on_open, limit_on_close), a base per side (`long_at`, `short_at`: an indicator's output or a price field;
  null: the signal bar's close), an `offset` from the base (% of it, or ATRs), a stop-limit's `limit` offset from
  its stop, `time_in_force` (`day`, `bars` with `bars: N`, `gtc`). With s the side, b the base and d the offset:
  limit = b − s·d (the better side), stop = b + s·d (the worse side), a stop-limit's limit = stop + s·d_l.
  A priced order is made at a close, so both sides' entries are `next_open`; an auction limit needs daily or
  weekly decisions (an intraday bar seldom opens or closes a session, so Swing and Day refuse it); a Python
  strategy's base is a price field. `runs.entry_of` turns the field into per-bar prices (`engine.Entry`); the
  engine never sees an operand.
- **Default: market at the next open.** `entry=None` in the engine is the old code path. A strategy's hash (an
  agent's frozen copy) and its trial keys (`structure_key`) are made of `stable_json`, which leaves AG1a's fields
  out where they are at their defaults: nothing stored before moves. Checked on 327 stored answers (backtests,
  leaderboards, researches, agents): no value differs.
- **Fills inside a bar** (`engine.work`; O, H, L, C the bar, x its extreme on the order's better side):
  - *limit* at l: at the open when the bar opens beyond it (the better price), else at l only when the bar trades
    **through** it (s·(x − l) < 0). A touch fills nothing: the queue is not known.
  - *stop* at p: at the open when it gaps through (the worse price), else at p when the bar reaches it (a touch
    triggers), as a market order. A halt inside the bar that jumped over it fills at the first price after (E8).
  - *stop-limit*: triggered as a stop; filled there when the slipped price is within the limit, else it rests as a
    limit, which fills in the trigger's own bar only where the path after the trigger must cross it (the low after
    a trigger at the open, the close after one inside the bar).
  - *limit-on-open / limit-on-close*: the next bar's open (close), the official auction's price with the auction
    fills (E7), when it is at the limit or better; else the order expires there (`unfilled`).
- **Costs:** a limit and an auction limit pay the commission only: no slippage and no half spread (it gives the
  spread, it does not cross it). A stop pays the slippage and the half spread, the wider of the bar's two ends when
  it fills inside the bar (ADR 0061).
- **The bar an order filled inside** is read pessimistically: the stop when the bar's extreme reaches it (it may
  have come after the entry: the loss is taken); a target only when the path after the entry must reach it (the
  bar's extreme after a stop entry, which the price reached moving with the side; only the close after a limit,
  reached against it); the stop when both. After a limit filled inside a bar the trailing stop and the break-even
  read that bar's close, not its extreme. The bar counts as held for the time stop.
- **Time in force.** `day`: on daily and longer bars the one bar after the close that made it; on intraday bars
  the session of its first bar, expired at the next session's first bar (known then, not before). `bars`: N bars.
  `gtc`: until cancelled. A new entry of its side replaces the order (reason `replace`; at the same price only its
  time starts again and nothing is recorded); the other side's entry (`opposite`), the side's own exit signal
  (`exit`) and the Day profile's last minutes or a new session (`session`) cancel it. A bar wholly in a halt does
  not extend a day order.
- **Nothing is dropped silently.** Every order placed, replaced, cancelled or expired is in `Run.orders` with its
  kind, price and limit; `Decisions.expired` and `cancelled` count the unfilled; an order with no price yet (the
  base's or the ATR's warm-up, a price not above zero) is no order and is counted with the unsized; a fill the
  trade cap or the size refuses ends the order as `cancel` / `refused` (counted where it was refused).
  `Run.waiting` is the order still to fill after the last bar (the agent's pending order). The agent journal takes
  these rows as they are: no accounting of its own.
- **Exits.** `exits.break_even`: once a bar's extreme has reached the gain, the stop is the entry price from the
  next bar (exit reason `break_even`). `exits.second_target` with `first_share`: the first target closes that
  share of the units (whole units for stocks; a share that rounds to no unit closes nothing), the second the
  rest; one trade a position, its exit price the units' average, its return the whole net profit over the entry's
  traded value. A second target not beyond the first (levels of two kinds) is no scale-out.
- **The order type is a number the leaderboard walks** (`backtest/families.py`): each profile gains a family
  whose limit distance is an axis (0, 0.25, 0.5, 1 ATR; 0 is the market order, the same configuration as the
  market family's point) and a breakout family that enters with a stop at the channel's edge while the close is
  on that side of the channel's middle (of VWAP for the opening range). 25 families: each choice is a trial, so
  the Deflated Sharpe of every row is deflated by more trials than before. The robustness variations
  (`research.numbers`) move the order's offset, limit and bars and the new exits' numbers.
- **The golden scalar model** (`tests/golden/backtest_model.py`) learned the same rules on its own and is compared
  on every bar, trade, order and execution at 1e-9; the property tests draw order types and keep the prefix
  (no-lookahead) property; `tests/unit/test_backtest_orders.py` has a directed test for each rule.

## Consequences
- A limit strategy shows its real price: fewer fills, and those mostly when the price keeps moving against it.
- The fill rules lose trades a real order would sometimes have made (a touch, a target on the entry bar). That is
  the side to err on: AG3's reconciliation will measure the difference on live paper orders.
- A leaderboard run walks more families and deflates by more trials: a row's Deflated Sharpe is lower than in a
  run before AG1a on the same data. The backtest of any single strategy is unchanged.
- The rule editor does not edit the entry order yet (AG1b shows it); it keeps it when a rule is edited.

## Not done
Trailing stop-limit, adding to a position, market-if-touched, pegged and iceberg orders, immediate-or-cancel,
fill-or-kill, execution algorithms, extended-hours orders (PHASE5_PLAN's order catalog).
