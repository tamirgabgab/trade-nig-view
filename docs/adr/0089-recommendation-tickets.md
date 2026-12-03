# ADR 0089 — Recommendations as order tickets, and the Agents view

- Status: Accepted (2026-12-02)

## Context
AG1b (`docs/PHASE5_PLAN.md`), the user's first bottom line: for each trader profile, what its model would do now,
said as an order a person could place. The user's answers (PHASE5_PLAN "The user's answers before AG1a and AG1b"):
only the symbols the profile's model was validated on; the top five and a "no edge" state; a fifth view, "Agents".
A recommendation may name only an order type the model was tested with (AG1a, ADR 0088), and every number on it
must come from code that already computes it: one implementation serves the chart, the backtest, the agent and the
board. Paper only (CLAUDE.md §10): a board is a model's output, not financial advice; nothing sends an order.

## Decision
- **The run is the agent's.** A board reads one of the profile's saved models (the newest unless asked), and runs
  each of its symbols as a paper agent's sleeve (`runner.run_sleeve`) from the symbol's first bar to the cursor (the
  last closed bar now, or the end of a past day), its last close deciding too (`decide_last`), on a fifth of the
  board's capital. What that close left is the ticket (`app/agent/recommend.py`): an order waiting
  (`Run.waiting`): **buy**, **sell short**, **reverse** (a position held is closed first), **close**; else a
  position held (`Run.held`, new): **hold**; else nothing (counted as quiet). A priced reversal whose close has
  already filled leaves only its entry resting: that is a buy or a sell short, not a reversal.
- **The size and the exits are the engine's own.** The engine's opening of a position became a function,
  `engine.position_at` (sizing, VaR cap, whole units for stocks, stop, target, trailing stop, scale-out,
  break-even, from the ATR at the bar before), called by the engine and by the ticket alike. A ticket's size is
  what the sleeve's capital buys at the order's price (a limit's limit, a stop's stop; a market order's last
  close, as the next open is not known), not what a run compounding since the first bar would hold. The money at
  risk is the units times the stop's distance. No result moved: 327 stored answers compared before and after.
- **Expected value after costs** (percent, a log return), with s the side the ticket leaves (0: flat), E the
  `forecast` indicator's expected return at the profile's horizon (`families.FORECAST`, the same parameters as the
  forecast families), c a fill's proportional cost (`Settings.rate`: the commission plus the slippage, as the
  engine's decisions price a fill) and k the fills still to pay (an entry and its exit 2, a reversal 3, a close or a
  held position's exit 1): EV = s·E + 100·k·ln(1 − c).
- **The board's order:** what needs an action first (entries, closes), then what is held; within each by EV (none
  last), ties by the model's holdout return above buy-and-hold's on the symbol. The five first are the board; the
  rest are counted (`more`, `quiet`, `skipped`).
- **The evidence is stored with the model.** Saving a leaderboard row now keeps its evidence (`SavedModel.evidence`):
  the family, the counts, and per symbol the out-of-sample Deflated Sharpe and its trials, the record in bars, the
  **minimum track record length** (MinTRL, Bailey and López de Prado 2012, `evaluation.min_track_record`:
  1 + (1 − γ₃·SR + (γ₄ − 1)/4·SR²)·(z/(SR − SR*))², SR* the trials' expected best, the deflation's own
  benchmark; none when SR ≤ SR*), and the holdout's annual return against buy-and-hold's. A model saved before
  AG1b has none; the ticket says so. The forward record is "none yet" until AG2.
- **No edge.** A model saved with " (does not beat buy-and-hold)" has no ticket: the board says "No edge found:
  hold the index" and shows its evidence. A model's name whose rules were saved over (no data) or are a Python
  strategy's is not a model of the board.
- **A past day** (`as_of`): the bars closed by the end of that day; a bar within the model's data is marked
  in-sample.
- **Context** at the last closed bar, from the registered indicators: the regime, the volatility percentile
  (`hv_percentile`), the news count and whether it is unusual. One symbol that cannot be read is skipped with its
  reason; the board still answers.
- **The Agents view** (a fifth view): *Recommendations* (a profile switch, the model, the capital, "as of", a list
  of up to five beside the chosen ticket: the order in one sentence, then Order, Exits, Context | Size, Forecast,
  Evidence; "Open the chart", "Open the model in Strategy") and *Paper agents* (the list, a new agent's panel, and
  an agent's KPIs, equity against buy-and-hold, positions, orders waiting, journal, "Run to the last closed bar",
  delete with a confirmation naming it, and its trades on the chart through the existing trade boxes). A started
  agent is shown as its last run left it (`GET /api/agents/{id}/run`, nothing written). "A model's output, not
  financial advice" is on the screen. The Strategy tab now says a strategy's entry order and scale-out (read
  only), and a backtest counts its expired and cancelled entry orders.
- **The top bar folds one button's width earlier** for the fifth view (measured, no page scroll from 960 px):
  the views' words go below 1560 px (was 1440), the Shortcuts button below 1160 (1120), the Alert and
  fullscreen buttons below 1120 (1100), the symbol button shrinks below 1020 (1000), and below 1000 the chart's
  theme button leaves too (Settings and the palette switch the theme).

## Consequences
- A ticket is the model's decision at the close as the agent would make it, with the same fills, cap and sizing:
  what a board recommends is what a paper agent on that model trades. A cap of trades per period applies when
  the order fills: a ticket can say buy while the period's cap is full, and the fill is then refused (counted).
- The board is computed when it is asked for (a few sleeves on the profile's bars): there is no schedule and no
  notification yet; the cadence of the plan is AG2's, with the live accounts.
- The holdout's and the out-of-sample evidence are shown; they do not reorder the board beyond a tie.

## Not done
The scheduled board and its notifications, live accounts and the shekel account (AG2), reconciliation (AG3), a
recommended portfolio and the risk manager (AG4), the forward record and calibration (AG5), the rule editor for
the entry order, and every order type the catalog marks "not planned" or "out of scope".
