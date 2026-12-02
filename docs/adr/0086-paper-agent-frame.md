# ADR 0086 — The paper agent's frame: a definition frozen by a hash, an append-only journal, the engine to a cursor

- Status: Accepted (2026-12-02)

## Context
AG0 (`docs/PHASE5_PLAN.md`) is the backend frame of the paper agent: an agent document, a paper account, an
append-only journal and a runner on the backtest engine, with no accounting of its own; no UI (AG1b) and no order
types (AG1a). Paper only (CLAUDE.md §10): no broker adapter and no trading endpoint exist, and none is added. The
user's answers (2026-12-02): the engine may grow what the agent needs; an agent is frozen at its first run (a draft
is edited before); a saved model carries the last day of its data beside its strategy; a strategy of the user's
own is in-sample up to the day it was last saved; deleting an agent deletes its journal; forward is a manual run to
the last closed bar; one agent may hold strategies of several profiles (each trades by its own profile's rules, the
agent's profile is a label); the equity at the cursor is what the account would be sold for, with the positions
still open shown beside it.

## Decision
- **The definition** (`app/agent/definition.py`, `DocumentStore("agents")`): a profile (a label), 1 to 50 sleeves
  (a saved strategy on its symbols, an optional decision interval of its profile), the account's currency (USD; a
  symbol in another currency is refused until AG2), the backtest settings (capital and costs), the start, and the
  mode: `replay` (to `end`) or `forward` (to now). Until its first run it is a draft (`PUT` with a revision). The
  first run freezes it: each strategy is copied whole (`Frozen`) with `data_until` (a saved model's, else the day the
  strategy was last saved) and a Python strategy's file SHA-256. The hash is the SHA-256 of the canonical JSON
  (sorted keys) of the definition without its name and the copies; it is stored in the document and in the
  journal's first row, and every run computes it again: a changed definition, copy or Python file is refused (409
  `agent_started`): a change is a new agent.
- **The journal** (`app/agent/journal.py`): its own table `agent_journal` in `app.db`. Rows: `start` (the hash),
  `order` (a close's decision for the next open: open, close or reverse, its side and reason), `fill` (entry or
  exit, the units in the account, the price, where in the bar) and `run` (the cursor, the equity, `diverged`,
  `late`, `gone`). Each has the wall time it was written, its bar, when that bar closed (`known_at`), the data
  source, whether the bar was provisional and whether it is in its strategy's sample. SQLite triggers refuse any
  `UPDATE` and any `DELETE` while the agent exists, and delete the rows with the agent's document. A run writes
  after the rows it read or not at all (409 `journal_changed`: two runs at once).
- **The cursor** is a moment (UTC epoch seconds): a replay's day is the midnight UTC after it, a forward agent's is
  now (the `clock` dependency). Each sleeve loads its bars up to the session of the cursor's moment (forward: the
  newest, the provisional tail included) and keeps those **closed** by it: `close_times` (`backtest/market.py`), the
  moment each bar closes (an intraday bar at its end or its session's close, a daily bar at its session's close, a
  week or a month when it ends; `last_closed` reads it now). The signals are computed on those bars only
  (`IndicatorSource.prefix`).
- **The engine records what it does** (`engine.py`): every order a close makes (`Run.orders`) and every fill
  (`Run.executions`), and `Run.marked`, the equity at the last close before a position still open is closed there.
  `decide_last` lets the last close decide too, as every other close does (its order waits for a bar that is not
  there yet). Nothing else changes: the golden model records the same and is compared on every bar.
- **The account is `portfolio.combine`** at equal weight 1/N over all N sleeves of the definition (N fixed, so an
  allocation does not depend on how many have bars yet), on the grid of every sleeve's close moments. Two additions
  for an agent's sleeves: `opens` (`open_times`: an intraday bar at its time, a daily bar at its session's start, a
  CME future's the evening before) sizes an entry on the equity at the last close at or before its bar opened, and
  `sold` sells what is still open at the end. On the way a position is marked at each close; the last equity is the
  account sold at the cursor, as `/backtest`'s last equity. `Combined.scale` gives each fill's units in the account.
- **A run** (`POST /api/agents/{id}/run`) appends what became known after the last run's cursor. What it computes
  again before that cursor is compared with the journal: an event the journal does not hold is appended (late: its
  bars came after that run, e.g. a provider's lag) and one it no longer computes is listed by seq as `gone` (its bars
  changed: a provisional bar made final, a dividend that rescaled the history, since the prices are adjusted with
  the provider's `adj_close`); either makes the run `diverged`, once. A cursor at or before the last run's appends
  nothing (a look back). The response has the account's equity on its grid, metrics, buy-and-hold of the sleeves'
  symbols, the open positions, the orders waiting for the next open, and each strategy's sample: in sample, partly or
  out of sample against its `data_until`.
- **A saved model carries its data** (`SavedModel` in `api/strategies.py`): the leaderboard's save writes
  `model: {data_until, symbols, holdout_from}`; a model saved earlier is read from its description ("Data to ...");
  a `PUT` that changes only the description keeps it, other rules drop it.
- **API:** `POST /agents`, `GET /agents`, `GET /agents/{id}`, `PUT /agents/{id}` (a draft), `DELETE /agents/{id}`,
  `GET /agents/{id}/journal`, `POST /agents/{id}/run` (`AgentRunResponse`).

## Consequences
- The account equals `/backtest` on one symbol and the watchlist's equal-weight portfolio on several (rtol 1e-12);
  an agent to any moment wrote what the agent to the end wrote to that moment (hypothesis, bars of a day and of an
  hour, a coin); the same agent writes the same journal. No numeric result of the engine, an indicator or a golden
  model changed.
- Shortcuts: a week's or a month's bar closes when its period ends, not at its last session's close; an exit
  within a longer bar may fund that bar's entry (the order of booking at its close); the dividend adjustment uses
  today's `adj_close`, so a replay's prices before a later dividend are scaled by its factor (decisions of
  scale-free rules and the equity are not; the journal's prices are).
- Out of AG0: order types (AG1a), recommendations and the Agents screen (AG1b), scheduled runs and accounts in
  shekels (AG2).
