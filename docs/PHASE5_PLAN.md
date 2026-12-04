# Phase 5 — The paper agent: recommendations and live paper accounts (plan)

- Status: **done** (2026-12-04), its demo pending: AG0 (ADR 0086), AG1a (ADR 0088), AG1b (ADR 0089), AG2 (ADR 0090),
  AG3 (ADR 0092), AG4 (ADR 0094), AG5 (ADR 0095), AG6 (ADR 0097), AG7 (ADR 0098) and AG8 (ADR 0100); the phase's
  review in [PHASE5_REVIEW.md](PHASE5_REVIEW.md). Asked for by the user on 2026-12-02. Rounds AG0 to AG8; sizes and models in the
  table under [Rounds](#rounds). One round per session unless the user decides otherwise.
- **The user's two bottom lines (2026-12-02):**
  1. **Recommendations:** the agent recommends future investments for each trader profile (Day, Swing, Position,
     Long-term).
  2. **A live paper account:** it starts with an amount of money and runs live; over time the user sees how much it
     earned or lost.
  Both are delivered by AG0 to AG2 (AG1 in two parts: order types, then the recommendations). AG3 to AG8 make the
  numbers trustworthy and add ML and Claude.
- The user answered the planning questions on 2026-12-02: [The user's answers](#the-users-answers-2026-12-02). Each
  round's session asks only what its own design still leaves open.

## Goal

Phase 4 answers "did it work in the past?". Phase 5 answers the next question: **does it work on data the model has
never seen, when it must decide in real time, with delayed data and data that is revised after the decision?** And
it turns the answer into what the user uses every day: a list of recommendations per profile, and a paper account
per profile whose profit or loss is shown over time.

In verification terms: the backtester is the golden model, the agent is the DUT running on "silicon" (the real
clock, provisional bars, SIP 15 minutes late), and a scoreboard compares the two decision by decision; every
difference has a stated reason.

## Constraints (every round)

- **Paper only** (`CLAUDE.md` §10): the money is virtual. No order is sent anywhere: no broker adapter interface, no
  Alpaca trading or account endpoint, and no paper orders through Alpaca either (`docs/ALPACA_PLAN.md`: "Phase 5's
  agent stays inside ChartLab"). `tests/unit/test_alpaca_safety.py` keeps holding. Real-money trading would be a
  separate, newly designed phase that only the user can start.
- **Not financial advice:** a recommendation is the output of a model, shown with the evidence for it. Acting on one
  outside the app is the user's own decision; the app says so where recommendations are shown.
- **One implementation:** the agent's accounting is the backtest engine's (`app/backtest/engine.py`, `portfolio.py`),
  its signals the strategies' (`signals.py`, `python_loader.py`), its indicators the registry's. No second
  accounting.
- **No lookahead:** decisions on closed bars only (`last_closed`, `app/backtest/market.py`); fills at the next bar's
  open, as the engine's.
- **No numeric change** to indicators, the engine or the golden models; the agent only composes them.

## Design principles

1. **The agent is a deterministic function** of its definition and the bars up to the last closed bar. At each new
   closed bar it runs the engine again from its first bar (as practice does, ADR 0049), so its result equals the
   backtest on the same bars by construction.
2. **An append-only journal** records each decision as it happened: the wall-clock time, the bar it was made on, the
   data's source (provisional, SIP, Yahoo) and the recommendation or order it produced. It is never edited.
3. **Pre-registration:** an agent's definition is frozen by a hash when it starts. Any change starts a new agent
   (and a new paper account) beside the old one, which stays in the history. So the forward period's trial count is
   1: its statistics need no multiple-testing correction.
4. **A replay window is not evidence.** A window that ends before the model's data's last day is in-sample (the
   model was chosen on it) and is marked so. Replay is for the mechanics and for known-answer tests on synthetic
   markets; evidence comes from forward data.
5. **"No edge" is an answer.** When a profile has no model that beats buy-and-hold after costs, its recommendation
   says so ("no edge found: hold the index") instead of inventing picks. ADR 0050 expects most models on real symbols
   to land below a Deflated Sharpe of 0.95.
6. **Recommend only where validated:** on the symbols the profile's model was walked forward on; the rest of the
   universe joins when the leaderboard has been run on it.
7. **Proof takes time.** By the minimum track record length (Bailey and López de Prado),

   $$\text{MinTRL} = 1 + \Big[1 - \hat\gamma_3\,\widehat{SR} + \tfrac{\hat\gamma_4 - 1}{4}\,\widehat{SR}^2\Big]\Big(\frac{z_\alpha}{\widehat{SR} - SR^*}\Big)^2$$

   (per-bar Sharpe, skewness $\gamma_3$, kurtosis $\gamma_4$), a strategy with an annual Sharpe of 1 needs about 2.7
   years of forward daily returns to be significant at 95 %. The phase is far better at catching a broken model
   than at proving a good one; so the live accounts start as early as possible (AG2), and the later rounds are
   built while they run.

## What Phase 5 builds on

| Need | Already present |
|---|---|
| Accounting | The engine: next-open fills, stops, sizing, costs, the measured spread, auctions, halts (ADR 0037, 0046, 0061, 0077, 0078) |
| A run up to a moment | `cursor` on `/api/backtest`; practice turns orders into signals and runs the engine again (ADR 0049) |
| Several symbols on one capital | `app/backtest/portfolio.py` (B5, ADR 0048) |
| Validated models | Each profile's leaderboard and the saved "<Profile> — vN" strategies (ADR 0050, 0051) |
| Signals on the last closed bar | The screener (`app/api/watchlist_runs.py`, B5) |
| Probabilities and size | The forecast indicator (`forecast`, P(up) and the expected move), the trade plan (T1), VaR, the HAR volatility forecast, the regime |
| A live background loop | `AlertService` (`app/data/alerts.py`, G8): a thread woken by live trades and bar closes |
| Notifications | A toast and a browser notification (G8, ADR 0082) |
| Live prices | The IEX stream and the provisional tail (ADR 0060); SIP 15 minutes late (ADR 0042) |
| Honest evaluation | Trials, the Deflated Sharpe, walk-forward, the luck check (B4, ADR 0047) |
| Claude | The SDK, structured output, what may be sent (C1, C3; ADR 0039, 0043) |

## Rounds

| Round | What | Size | Needs | Recommended model (effort) | Economical model (effort) | What the economical one risks |
|---|---|---|---|---|---|---|
| AG0 | The frame: an agent document, a paper account, the journal, the runner (backend) | L | — | Opus 5.5 (high) | Sonnet 5.5 (high) | The equivalence with the engine and the no-lookahead proof |
| AG1a | Order types in the strategy model and the engine: limit, stop and stop-limit entries, time in force | L | AG0 | Opus 5.5 (xhigh) | Opus 5.5 (high) | A fill rule that is optimistic inside a bar; an earlier result that changes |
| AG1b | **Recommendations per profile** as a full order ticket, and the Agents view | L | AG1a | Opus 5.5 (high) | Sonnet 5.5 (high) | A recommendation that says more than its evidence allows |
| AG2 | **Live paper accounts**: the agent on the real clock, profit and loss over time, notifications | L | AG1b | Opus 5.5 (xhigh) | Opus 5.5 (high) | Decisions on an open bar, decisions taken twice after a restart |
| AG3 | Reconciliation: the journal against a fresh run, execution realism | M–L | AG2 | Opus 5.5 (high) | Sonnet 5.5 (high) | A difference classified with the wrong reason |
| AG4 | A recommended portfolio per profile and a risk manager (kill switch) | L | AG2 | Opus 5.5 (high) | Sonnet 5.5 (high) | Risk gates that change results silently |
| AG5 | Honest evaluation of the recommendations and the accounts | M | AG2 | Opus 5.5 (medium) | Sonnet 5.5 (high) | Statistics shown before they mean something |
| AG6 | ML: a meta-labeling filter on the recommendations | L | AG5 | Opus 5.5 (high) | Opus 5.5 (medium) | Leakage between training and test windows |
| AG7 | Claude: each recommendation explained, a periodic review | M | AG5 | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | Sending what Claude must not see (holdout, keys) |
| AG8 | Learn pages and the phase's close | M | all | Sonnet 5.5 (high) | Sonnet 5.5 (medium) | Little |

Order: AG0 → AG1a → AG1b → AG2 is the core; after it both bottom lines are there and the live accounts start
counting time.
AG3 to AG7 in any order after AG2 (AG6 and AG7 after AG5); AG8 last.

### AG0 — The frame (backend)

Done 2026-12-02 (ADR 0086). As built, beyond the plan below: the cursor is a moment and a sleeve keeps the bars
closed by it (`close_times`), so one agent holds bars of a day and of an hour; the engine also decides at its last
close (the order for the next open); a run appends events that came late and lists by seq those it no longer
computes (`diverged`, once); a strategy in a currency other than the account's (USD) is refused until AG2.

- **The agent document** (`DocumentStore("agents")`): a name, a profile, the saved strategy (or strategies) with
  their symbols and decision interval, the starting capital and its currency, the costs, the start date and the mode
  (a replay window or forward). Frozen by a hash when it starts.
- **The journal:** append-only (its own SQLite table in `app.db`), one row per decision: wall-clock time, bar time,
  data source, the action, the size, the fill once known.
- **The runner:** the engine per symbol and `portfolio.py` for the account, run to a cursor; nothing of its own in
  the accounting.
- **The model's data's last day** is carried as a field of the saved model (today the leaderboard run has `until`
  and the saved model states it in its description); a window before it is marked in-sample.
- **API:** create, read, delete an agent; run it on a window.
- **Tests:** an agent on a window equals the backtest of the same strategy (rtol 1e-12, the scoreboard of a golden
  model); the agent at bar t equals the agent on `bars[:t+1]` (no lookahead); the same input gives the same journal.

### AG1a — Order types in the strategy model and the engine

Done 2026-12-02 (ADR 0088, backend only). As built, beyond the plan below: the default time in force is the day;
a limit-on-open or limit-on-close order needs daily or weekly decisions (Swing and Day refuse it); the base of an
order is the signal bar's close or, per side, an indicator's output or a price field; an order with no price yet is
counted with the unsized; the same order again (side, price, limit) only starts its time again; an intraday day
order expires at the next session's first bar; after a limit filled inside a bar the trailing stop and the
break-even read that bar's close; a fill the trade cap or the size refuses ends the order as cancelled
(`refused`); the exit reason `break_even`; eight new families (a limit and a stop one per profile, 25 in all);
`Run.waiting` is the agent's pending order; 327 stored answers compared before and after: no value differs.

Asked for by the user (2026-12-02): "buy" and "sell" are not a practical decision; a recommendation must say which
order to place (market, limit, stop, a stop loss, ...). Today the engine's exits already are orders (a stop loss, a
target, a trailing stop, a time stop; the stop fills first when both are inside one bar), but every entry is a
market order at the next open (or a session's auction, E7). A recommendation may only name an order the model was
tested with, so the order types go into the engine first.
- **The entry order of a strategy** (a field of the strategy document; the default, market at the next open, keeps
  every earlier result as it is):
  - **market** at the next open, or at the session's opening or closing auction (exists);
  - **limit:** buy below, sell above; the price as an offset from the signal bar's close (%, or ATRs) or an
    indicator's output (a band, a moving average);
  - **stop:** buy above, sell below a level (a breakout entry);
  - **stop-limit:** triggered at the stop, filled only up to the limit.
- **Time in force:** the session (Day), a number of bars, or until cancelled by the opposite signal. An order that
  expires unfilled is counted and shown, never silently dropped: missed trades are part of the result.
- **Fill rules inside a bar** (conservative, as the engine's exits):
  - a limit fills only when the bar trades **through** it (a touch is not a fill: the queue is unknown); a bar that
    opens beyond it fills at the open;
  - a stop fills at the worse of its level and the open, with the slippage;
  - a stop-limit whose trigger and limit lie in one bar fills only when the bar's path cannot have skipped it.
- **Costs:** a market or stop fill pays the half spread (the measured one where there is one, ADR 0061); a limit
  fill pays none. The backtest then shows the limit order's real price: fewer fills, and those mostly when the
  price keeps moving against the order.
- **The order type is a number to validate:** a family may carry it as a choice the leaderboard walks forward, each
  choice counted among the trials.
- **Tests:** the golden scalar model learns the same rules; directed bars for each rule (a touch, a gap through, both
  levels in one bar); the property test draws order types; no order type, no change in any earlier result.
- Out of scope: iceberg and pegged orders, immediate-or-cancel and fill-or-kill, execution algorithms: they need an
  order book, which bars cannot give honestly; a trailing stop-limit and adding to a position (the user,
  2026-12-02).
- **Scaling out** (the user, 2026-12-02): a position may close in parts at up to two targets (the share closed at
  the first is a number of the strategy); no adding to a position. The golden model learns the same.

#### The order catalog (surveyed 2026-12-02, the user's request)

Every order carries: the symbol, the side (buy, sell, sell short, buy to cover), the quantity (units, money, a share
of the equity, or a risk at the stop: the strategy's sizing), its type with the type's own parameters, and a time in
force. A level is given as a price in the ticket; in the strategy it is an offset from the signal bar's close (%, or
ATRs) or an indicator's output, so the model's numbers can be walked forward.

| Order | Its parameters | In ChartLab |
|---|---|---|
| Market | none | exists (the next open) |
| Limit | the limit price | AG1a |
| Stop (stop-market) | the stop price | exists as an exit (the stop loss); as an entry AG1a |
| Stop-limit | the stop price, the limit price | AG1a |
| Trailing stop | the trail (%, ATRs or money); optionally the price that activates it | exists as an exit |
| Trailing stop-limit | the trail, the limit's offset | not planned (the user, 2026-12-02) |
| Market-on-open, market-on-close | none (the session's auction) | exists (auction fills, E7) |
| Limit-on-open, limit-on-close | the limit price | AG1a: filled when the official auction price is at the limit or better |
| Market-if-touched, limit-if-touched | the trigger price (and the limit price) | not planned: on bars the same as a limit |
| Take profit | the target price (a limit exit) | exists (the target) |
| Time stop | the bars held | exists |
| Break-even stop | the gain that moves the stop to the entry price | AG1a |
| Bracket (entry, take profit, stop loss) | the entry order's, the target, the stop | exists for a market entry; every entry type in AG1a |
| One-cancels-the-other | two orders | exists (the stop and the target; the stop first when both lie in one bar) |
| Scale out | up to two targets and the share of the position closed at the first | AG1a |
| Scale in (adding to a position) | the levels and the size of each addition | not planned (the user, 2026-12-02) |
| Pegged, iceberg, immediate-or-cancel, fill-or-kill, TWAP, VWAP | offsets, the shown size, a schedule | out of scope (an order book) |

| Time in force | Its parameter | In ChartLab |
|---|---|---|
| Day | none (ends at the session's close) | AG1a |
| Good till a date | the date, or a number of bars | AG1a |
| Good till cancelled | none; here cancelled by the opposite signal | AG1a |
| At the open, at the close | none | exists (auction fills) |
| Extended hours | a flag | not planned: decisions are on regular-session bars |

**What the agent may decide at each closed bar** (the recommendation's action):
- flat, no order waiting: nothing, or place an entry order (its type and parameters, with its bracket);
- an entry order waiting: keep it, move its price, or cancel it;
- in a position: hold, move the stop or the target, close a part at the first target, close at the market, reverse.

**The price of a wider choice:** every order type and every parameter is a number chosen on the past, so each
choice counts among the trials and raises the bar of the Deflated Sharpe. A family carries a small grid (for
example market against a limit at 0.25, 0.5 and 1 ATR), not every combination.

### AG1b — Recommendations per profile, and the Agents view

Done 2026-12-02 (ADR 0089). As built: a ticket is what a paper agent's sleeve on the profile's saved model leaves at
the cursor (an order waiting, else a position held), sized by the engine's own `position_at` on a fifth of the
board's capital; the expected value after costs is the forecast's expected return on the ticket's side less the
fills still to pay; a leaderboard row saved from now on keeps its evidence (out-of-sample Deflated Sharpe, MinTRL,
holdout against buy-and-hold). The board is computed when it is asked for (`/api/recommendations/{profile}`): the
cadence and the notifications below are AG2's, with the live accounts. A cap of trades per period is checked when
the order fills, so a ticket can say buy while the cap is full. The Agents view has two tabs, Recommendations and
Paper agents (create, run to the last closed bar, journal, trades on the chart, delete).

The first bottom line.
- **A recommendation** (one per symbol and profile, on the last closed bar of the profile's decision interval) is an
  **order ticket**:
  - the side: buy, sell (short where the model trades both sides), close, hold, or nothing;
  - the entry order: its type (market, limit, stop, stop-limit), its price or prices, and until when it is valid;
  - the exit orders placed with it: the stop loss, the take profit (one cancels the other), a trailing stop where
    the model uses one;
  - the size for the account's capital (the strategy's sizing, the VaR cap) and the money at risk at the stop;
  - what to do when the entry does not fill by its expiry (cancel);
  - the forecast's P(up) and expected move at the profile's horizon, after costs;
  - the context: the regime, the volatility percentile, the news count;
  - the evidence: the model's out-of-sample Deflated Sharpe, its holdout result, its forward record so far (from
    AG2) and its MinTRL.
- **The board:** for each profile the top recommendations ranked by their expected value after costs and the model's
  evidence, and the profile's "no edge" state when its model does not beat buy-and-hold.
- **The cadence** (each profile's own; a notification when the list changes):

  | Profile | Updated | What it is |
  |---|---|---|
  | Day | before the open, then at every closed 5m bar | trades inside the session; stale within minutes |
  | Swing | at every closed 1h bar; a summary at the week's start | trades of a few days |
  | Position | at every daily close; a summary at the month's start | positions for weeks |
  | Long-term | at every weekly close; a summary each quarter | mostly an allocation: what to hold, against SPY |

- **"As of" a past date:** the board as it would have been, marked in-sample before the model's data's last day.
- **The Agents view** (a fifth view, beside Chart, Research, Planner and Markets): the four profiles' boards, each
  agent's status, its account (AG2) and its journal; the agent's trades on the chart through the existing
  `TradeLayer`.
- **Tests:** the board on a synthetic market with a planted edge ranks the edged symbol first and shows "no edge" on
  a random walk; E2E of the view.

### AG2 — Live paper accounts

Done 2026-12-03 (ADR 0090). As built, beyond the plan below: an account is an AG0 forward agent with an `account`
block (the shekels, X₀ and its day), so every earlier agent keeps its hash; the shekels are a dollar sleeve
translated (answers 35 and 36); a pause masks the signals of its bars and cancels an entry order still resting, so a
run from the start gives the same journal; a live account fixes its bars a year to the year before its start (the
estimate over the bars traded moved every past bar's borrow); the service downloads the model's bars again at each
decision bar's close (the bar cache keeps 1h and daily bars 15 minutes); short only is a leaderboard side the user
asks for ("Short only too": half as many trials again would deflate every row otherwise), and a saved model's name
says its side as "long only", "long+short" or "short only" (so it fits a document name's 60 characters, which
have no slash); an account refuses a
model saved with no edge; the board stays sized in dollars (the account's, or USD 100,000); a reset is a retire
and a new account; the band the backtest expected is AG5's (answer 52).

The second bottom line.
- **An account per profile, in shekels:** ILS 100,000 each at the start (editable per account), its date; the
  equity now; profit and loss in money and in percent since the start and today; open positions with their profit
  or loss at the live price; closed trades with their reason (from the journal). US stocks and ETFs first; Tel Aviv
  shares later, crypto once E5 is in `main`.
- **The dollar in a shekel account:** US positions are converted at the Bank of Israel's representative rate
  (`app/macro`), and the profit is shown in shekels **in two parts**: what the trading earned and what the dollar's
  move added or took. The exact convention (cash in shekels, converted at each fill, or a dollar sleeve) is AG2's
  design decision, with an ADR.
- **Each profile's model in two versions,** long only and long and short (as the leaderboard walks both); the user
  picks which one an account runs.
- **Autonomous:** every recommendation is traded on the account; the record is the model's alone.
- **The equity curve since the start** against two lines: the same amount in buy-and-hold from the same day, and the
  band the backtest expected (AG5 refines it).
- **On the real clock:** `AgentService`, a thread like the alerts', woken when a bar of a followed symbol closes. It
  runs the agent to `last_closed` and appends the new decisions to the journal; a fill is recorded when the next
  bar's open arrives. During the session positions are marked at the IEX live price; the final number settles when
  SIP arrives (15 minutes), shown as provisional until then. Tel Aviv shares are marked from Yahoo's bars (no live
  stream).
- **When the app was closed:** decisions on bars that closed meanwhile are taken at start and marked "late". A Windows
  scheduled task (like the collector's) starts the backend in the background in market hours, so no bar is missed
  while the computer is on.
- **The Day profile decides on the provisional bars** (Yahoo and IEX), at once, as a trader would; AG3 marks every
  decision the final SIP bars would have changed.
- **Notifications:** each order, fill and risk event, through G8's toast and browser notification.
- **Pause, Resume, Retire,** each a journal row. A reset starts a new account; the old one stays in the history.
- **Tests:** a fake clock with bars arriving one by one; no decision on an open bar; a restart takes no decision
  twice; the account's equity equals the engine's on the same bars.

### AG3 — Reconciliation and execution realism

Done 2026-12-03 (ADR 0092). As built, beyond the plan below: each live run stores beside the journal the bars it
read that were not final (`agent_seen`, append-only) and its span; the final run goes to the earlier of the last
run's cursor and now minus 16 minutes; a difference with no evidence of its own follows the one before it (its
sleeve, else the account when only its size or price moved) and takes its reason, else it is unexplained; the
realism is measured on the final run's fills (the engine's own prices, so that it calibrates the engine), the quote
a day's price taken to the bars' adjustment; a limit order's tape check reads at most 20 pages of trades a bar; the
report is stored beside the journal and its quotes and verdicts are reused, so each day asks SIP only for the new
fills.

- **The scoreboard:** run the agent again on the final data (SIP) from its start and compare with the journal.
  Each decision is the same or different; each difference gets a reason from a closed list: a provisional bar
  revised by SIP, a late decision, a halt, a corporate action, a missing bar.
- **Execution realism:** each fill's price as the engine assumed it, against the SIP quote (bid or ask) at the
  decision's instant (A2b) and the official auction price (E7): the implementation shortfall in bps. For a limit
  order on a symbol with stored trades (A2a), whether the tape really traded through its price.
- **Calibration:** what was measured comes back as a proposed cost setting for the backtester ("assumed X bps,
  measured Y bps"); applied only by the user.
- **Tests:** planted differences (a revised bar, a halt) are caught with the right reason.
- **Decided with the user (2026-12-03):** answers 53 to 61 below.
- **Three UI texts the guide found contradicting the code (UG7, `docs/GUIDE_PLAN.md`; added by the user on
  2026-12-03):**
  - the shortcuts dialog (`components/shortcuts.ts`) lists `Ctrl+Shift+Z` as redo too (`redoesChart` takes it)
    and says that `Cmd` stands for `Ctrl` on a Mac; the guide's table follows (`shortcuts.test.ts` checks it);
  - a ticket's "No size" (`agents/TicketView.tsx`) names every cause the engine has (`_units` in
    `backtest/engine.py`): the capital buys no unit, no volatility forecast yet for a size by volatility, no VaR
    yet under a VaR cap, no stop for a size by risk;
  - the **Amount ₪** field of the **Start the … account** panel is wide enough for its own default (100,000 shows
    as "10000" today) and for larger amounts.
  Then the guide's lines are brought in line (`docs/guide/agents.md`, `reference.md`) and the entries removed from
  GUIDE_PLAN's list of UI texts left as they are.

### AG4 — A recommended portfolio and a risk manager

- **Several models on one account,** from one or several profiles: weights fixed, equal, or risk parity (B5).
- **Limits:** maximum exposure, maximum per symbol, the number of positions, a daily loss that stops new entries
  until the next session, and a drawdown kill switch (flat at the next open, the agent stopped).
- **Every block is counted and journaled** ("blocked: daily loss"), never silent.
- **The recommended portfolio:** how a given capital splits across a profile's recommendations under the limits.
- **Tests:** a golden model of the gates; properties (never more than the equity; flat after the kill switch).

### AG5 — Honest evaluation

- **The expectation band** from the bootstrap of the model's out-of-sample and holdout returns; the forward record
  drawn on it.
- **MinTRL** for each account ("about N more months before this result means something").
- **The forward Deflated Sharpe** with a trial count of 1; decay over time; against buy-and-hold and the user's
  practice sessions (B6); v1 against v2 side by side on paper.
- **Calibration of the recommendations:** when P(up) said 60 %, did it happen 60 % of the time (reliability
  diagram, Brier score); hit rate and average win and loss.
- **Tests:** on synthetic markets a planted edge stays in its band, and an edge that disappears midway is caught.
- **Decided with the user (2026-12-04):** answers 77 to 88 below.
- **Done (2026-12-04, ADR 0095):** a model's record (its family walked again to its holdout, then the holdout) in a
  background thread; the band (a 21-session stationary block bootstrap, 5/50/95 % and a simultaneous lower band) on
  the curve and in a sixth tab, Evaluation, of accounts and forward paper agents, with the forward Deflated Sharpe,
  MinTRL, a rolling 63-session Sharpe, trades, calibration, practice and Compare with; a note below the band and
  back; a ticket's forward record; a calibration line under each board. On the synthetic test a planted edge stays
  in its band (at most 1 of 20 records below), and half a year of edge then a year and a half of costs is caught
  (at least 15 of 20).

### AG6 — ML: meta-labeling

Done 2026-12-04 (ADR 0097). As built, beyond the plan below: shown only (answer 92), on the record AG5 walks (its
runs now keep their trades); the penalties at the Fellner–Schall fixed point (PQL's REML); the filter's trials pooled
with the leaderboard's for the Deflated Sharpe; no filter line on a past day's board (its model learnt from later
trades) nor on the boards the agent service stores; each stored record and filter keeps the saved model's
fingerprint, so a name saved again is walked again.

- **A secondary model** that predicts whether a recommendation's trade will earn after costs, from features that
  exist: the regime, the volatility percentile, the forecast's P(up), the news count, the order-flow imbalance, the
  spread. The primary model (the saved strategy) keeps its side and its rules; the filter only takes a trade or
  passes on it, and no number of the primary model moves.
- **The label:** 1 when the trade's net return (the profile's commission and slippage, as the engine closes it: at a
  target, the stop or in time) is above 0, else 0. One row per trade the primary model made, on all its symbols and
  walk-forward windows.
- **Trained walk-forward** with purging (a trade whose label window, entry to exit, overlaps the test window leaves
  the training set) and an embargo (bars after the test window not trained on). Each configuration counts among the
  trials.
- **Two models, numpy only, no new dependency (answers 89 and 90):**
  1. **A Bayesian linear logistic regression:** each feature as its rank (percentile) in the training window, an L2
     (Gaussian) prior, fitted by IRLS (Newton); the prediction from the Laplace posterior (shrunk towards the base
     rate when the evidence is thin; as built, MacKay's moderation toward 0.5, ADR 0097).
  2. **A penalised logistic GAM (P-splines):** each feature a smooth curve, logit P = b0 + sum_j f_j(x_j), each f_j
     cubic B-splines with a second-difference penalty (Eilers and Marx), fitted by penalised IRLS,
     b = (X'WX + lambda D'D)^-1 X'Wz; lambda chosen by the marginal likelihood (Laplace, REML) on the training window
     only, so it spends no out-of-sample trial. A large lambda makes every curve a line: model 1 is its limit.
  - In both: trades that overlap in time weighted by their average uniqueness (mean over their bars of 1/c_t, c_t
    the trades open at t); a missing feature (order flow before it was collected) is 0 after standardising plus a
    "missing" flag, so the whole history trains.
- **The rule that picks the model (answer 91)**, fixed in the ADR and in the agent's hash, read at each refit from
  the training window only, never from a test window's result:
  - fewer than 50 events of the smaller class (min(wins, losses)): **no filter** (every trade passes), shown as
    "Not enough yet", as in AG5;
  - events per parameter (EPV: the smaller class's events over the GAM's effective degrees of freedom, tr H) under
    10: **model 1**; 10 or more: **model 2**; hysteresis so a refit does not flip back and forth (to the GAM from
    EPV 12, back to the linear model under 8);
  - a feature in under 30 % of the training trades is left out of that refit.
  - Every decision of the filter is written to the journal with the model chosen, its EPV and P(earn).
- **The threshold:** a trade is taken when its expected net return is above 0,
  p * mean win - (1 - p) * |mean loss| - costs > 0, the means from the training window; not p > 0.5. (As built:
  the trades' returns are net, so the means already carry the costs and nothing more is subtracted; ADR 0097.)
- **The null:** the filter against 1,000 random filters that take the same share of the trades; its p-value is its
  rank among them. Without beating them the filter is "no edge found".
- **Shown as:** the same trades with and without the filter (curve, Sharpe, Deflated Sharpe, hit rate, trades
  taken and passed on), the random-filter null, the model each refit chose, and each feature's curve (model 2) or
  coefficient (model 1), so a blocked trade says why. Calibration with AG5's reliability and Brier.
- **A stronger model** (shallow gradient boosting, scikit-learn) only if these two show there is something to find,
  and then with the user's approval of the dependency (and a check that Smart App Control allows it).
- **Tests:** golden scalar models of the IRLS fits (`rtol=1e-9, atol=1e-12`); a planted linear relation found by
  model 1 and a planted U-shaped one by model 2 (missed by model 1); the rule picks no filter, model 1 and model 2
  on synthetic samples of growing size, with the hysteresis; nothing of a test window changes the choice; no
  leakage across the purge and the embargo; a planted relation beats the random-filter null, pure noise does not.

### AG7 — Claude as a research assistant

Done 2026-12-04 (ADR 0098). As built, beyond the plan below: every number Claude writes is a placeholder of a fact
the app fills in (a digit is refused); a ticket's Why on **Explain**, kept by its ticket; a review on demand of one
profile since the previous, its records and symbols as letters, one to three hypotheses each an Idea and a
leaderboard family walked at once or queued; a guard in every call to Claude (keys, `.env`, the holdout in AG7's).

- **Each recommendation explained in words** ("why"), from the same numbers the board shows.
- **A periodic review:** what happened, the differences, the regime. Its hypotheses become Ideas (C3), each walked
  forward and counted.
- **Rules:** Claude never changes a running agent and never sees the holdout (ADR 0043).
- **No "Claude as the trader"** (the user, 2026-12-02). Noted for whoever reopens it: on real history a language
  model remembers the future (lookahead through its training data), which a replay cannot block, so such an
  experiment is valid only forward in time or on synthetic symbols.

### AG8 — Learn pages and the close

Done 2026-12-04 (ADR 0100). As built: five concept learn pages (`paper-trading`, `reading-a-recommendation`,
`backtest-vs-live`, `risk-limits`, `meta-labeling`), MinTRL as a formula and text, linked from the guide and the
Learn index only; the Phase 5 terms in both glossaries; `docs/guide/agents.md` read whole against the code, with a
new section "Running the live accounts" and FAQ entries; the phase's review (`docs/PHASE5_REVIEW.md`) against its
principles, its bugs fixed with a test each (a forward record after its models' data, frozen spread curves, an
account retired before it is deleted, the in-sample mark shown, Explain again beside a kept Why, a paper agent's
reconciliation on request), its design questions left for the user.

- Learn pages: paper trading and forward testing (incubation, pre-registration, MinTRL); "Backtest vs live: why
  they differ"; risk limits and the kill switch; meta-labeling; reading a recommendation.
- The phase's review, the docs, and a guide to running the live accounts on the user's machine.
- The user guide's read-through of the phase (asked for by the user on 2026-12-03; Phase PU closed with UG7): read
  `docs/guide/agents.md` whole against the code after AG3 to AG7, as UG7 read the whole guide: stale facts,
  paragraphs that contradict each other or the code, a term used in two meanings (add it to the glossary in
  `docs/guide/reference.md`), and the FAQ in `docs/guide/troubleshooting.md`. Each round keeps its own controls
  current (CLAUDE.md §9); this pass checks the chapter reads as one. Fixes and any UI text that contradicts the
  code are recorded in `docs/GUIDE_PLAN.md`, the pictures retaken with `scripts/guide-shots`.

## Out of scope

Real orders; Alpaca's paper trading API; a broker adapter; options; leverage or margin; an order-book simulation;
outside notification services (email, phone).

## The user's answers (2026-12-02)

| # | Question | Answer | Round |
|---|---|---|---|
| 1 | The starting amount of each paper account | ILS 100,000 for each of the four profiles | AG2 |
| 2 | The accounts' currency | Everything in shekels; the profit shown in two parts, the trading and the dollar's move | AG2 |
| 3 | When ChartLab is closed in market hours | A scheduled task runs the backend in the background | AG2 |
| 4 | Which symbols are recommended | Only the symbols each profile's model was validated on; the rest later | AG1b |
| 5 | How many recommendations per profile | The top 5, plus "no edge" when there is none | AG1b |
| 6 | The ML dependency | A logistic regression in numpy, no new dependency (made precise by answers 89 to 91) | AG6 |
| 7 | Claude's role | Explains and reviews only; no "Claude as the trader" experiment | AG7 |
| 8 | Where the agent lives in the UI | A fifth view, "Agents" | AG1b |
| 9 | Who decides on the live account | The agent alone (autonomous on paper) | AG2 |
| 10 | Crypto (E5) | Joins after E5 is merged into `main`; Phase 5 does not wait for it | AG2 |
| 11 | When to start | The next session, once the plan is clear; G5 and G9 approved by the user | AG0 |
| 12 | Which entry order types | Market, limit, stop, stop-limit, limit-on-open and limit-on-close, and a break-even stop; no trailing stop-limit | AG1a |
| 13 | When a limit counts as filled on bars | Only when the bar trades through it (a touch is not a fill) | AG1a |
| 14 | Who chooses the order type and its parameters | The model (the leaderboard walks the choice forward); the user may set another in a strategy of their own | AG1a |
| 15 | Scaling in and out | Scale out at up to two targets; no adding | AG1a |
| 16 | Long and short | As the model: each profile in two versions, long only and long and short; the user picks one per account | AG1b, AG2 |
| 17 | Markets at the start | US stocks and ETFs first; Tel Aviv shares later | AG1b |
| 18 | The Day profile's live data | The provisional bars, at once; AG3 marks what the final bars change | AG2 |

## The user's answers before AG1a and AG1b (2026-12-02)

| # | Question | Answer | Round |
|---|---|---|---|
| 19 | A waiting entry order's price, and a new entry signal of its side | The price is fixed at the signal bar; a new signal of the same side replaces the order (a new price, its time in force starts again) | AG1a |
| 20 | What a limit fill pays | The commission only: no slippage and no half spread (a limit never fills worse than its price) | AG1a |
| 21 | Exits in the bar an entry fills inside | Pessimistic: a loss is taken when it is possible, a gain only when it is certain (the stop when the bar's extreme reaches it; the target only when the bar's path cannot have skipped it; both: the stop) | AG1a |
| 22 | How the families carry the order type | New families beside the existing ones (a limit axis on a pullback or reversion, a stop entry at the channel on a breakout); the existing families and their results do not change | AG1a |
| 23 | How a scaled-out position is counted | One trade a position: its return is the whole net profit over the entry's traded value, its exit price the units' average, its reason the last part's; both fills are in `Run.executions` and the journal | AG1a |
| 24 | The entry order in the Strategy tab | Shown read-only in AG1b (the order type of a loaded strategy, the expired orders in the results); editing it is a round of its own after AG1b | AG1b |
| 25 | Which model a profile's board reads | A list of the profile's saved models to choose from; the newest by default | AG1b |
| 26 | The "no edge" state | The message and the evidence only ("No edge found: hold the index"); no ticket | AG1b |
| 27 | The ranking | The expected value after costs: side × the forecast's expected return at the profile's horizon, less the round trip's costs; ties by the model's holdout result on the symbol. The evidence is shown, it does not reorder | AG1b |
| 28 | What the five hold | What needs an action first (a new entry, a close, a waiting order), then what the model holds; the symbols with nothing are counted in one line | AG1b |
| 29 | The capital a ticket is sized on | A Capital field of the board (USD 100,000 by default); each ticket's sizing runs on a fifth of it, as the agent's equal weight; shekels in AG2 | AG1b |
| 30 | The Agents view's layout (mock-up 1) | 1A, a split pane: the profiles as a segmented switch (a profile without an edge says so there), a Model list, Capital and As of in one bar; the profile's five recommendations as a compact list at the left (the action, the symbol, the expected value, one line of the order), the selected one's full ticket at the right; arrow keys move the selection | AG1b |
| 31 | The full ticket (mock-up 2) | A, sections of facts in two columns: Order, Exits, Context at the left; Size, Forecast, Evidence at the right; above them the symbol, a status badge ("Buy · limit"), the order in one sentence as the key line, and a one-line summary; below, "Open the chart", "Open the model in Strategy" and the not-financial-advice line | AG1b |
| 32 | Where the paper agents are (mock-up 3) | 3A, a second tab of the view ("Recommendations", "Paper agents"): the agents as a list at the left, the selected one at the right (the equity sold at the cursor, since the start, buy-and-hold, open positions, orders waiting, expired unfilled; the equity against buy-and-hold; Positions, Orders waiting and Journal as tabs) | AG1b |
| 33 | How much agent management the view has | "New paper agent" opens a short form in a panel at the right (a name, a saved model with its symbols, the capital, the start, replay or forward); Run to the last closed bar; Delete with a confirmation that names the agent; Show trades on the chart. An agent of several strategies stays the API's | AG1b |

Closed without asking (from the plan and the engine's rules, in the round's ADR): one `entry` field of a strategy,
the short side its mirror; an order other than market only with `next_open` fills, limit-on-close not in the Day
profile; a limit fills only through its price (strictly), at the open when the bar opens beyond it; a stop at the
worse of its level and the open, with the slippage and the half spread; a stop-limit at its trigger when the slipped
price is within the limit, else it rests as a limit; limit-on-open and limit-on-close against the official auction
price, the bar's own where none is stored (counted, as E7); the opposite signal, the side's own exit signal and a Day
session's end cancel a waiting order; a recommendation is what the validated model would do: the ranking orders, it
never filters; the board is computed on request up to the last closed bar (the background run and the notifications
are AG2's).

## The user's answers before AG2 (2026-12-03)

| # | Question | Answer | Round |
|---|---|---|---|
| 34 | Split AG2 in two | No: one round | AG2 |
| 35 | The shekel convention | A dollar sleeve translated for display: the shekel capital is converted to dollars once, at the Bank of Israel's representative rate before the start; the engine counts in dollars as today; the equity in shekels is the equity in dollars times the day's representative rate (the cash too is exposed to the dollar, as a dollar account at an Israeli broker) | AG2 |
| 36 | The two parts of the profit in shekels | The trading at today's rate, the dollar on the amount converted at the start: trading = (E_t − E_0)·X_t, dollar = E_0·(X_t − X_0); they add up to E_t·X_t − E_0·X_0 exactly | AG2 |
| 37 | What a profile's live account trades | Every symbol its model was validated on, at 1/N each (the agent of AG0, equal to the engine); every recommendation is traded, those beyond the board's five too | AG2 |
| 38 | The model's versions | Three sides: long only, short only, long and short (the model picks its side at each bar). The leaderboard walks a third side, short only, so each side is validated as it trades (each counted among the trials); a saved model's name says its side; an account picks a side, then a model of that side (its newest by default) | AG2 |
| 39 | The board's cadence | Scheduled: at each closed decision bar of the profile (Day 5m, Swing 1h, Position daily, Long-term weekly), on the account's model, stored and shown at once with its time; a notification when the five change (a symbol in or out, an action changed). No periodic summaries. A past day (As of) stays on request | AG2 |
| 40 | Notifications | Orders, fills and exits (with their reason), and a change of a board; not problems | AG2 |
| 41 | After a long absence | One summary for all the accounts ("While ChartLab was closed: ..."); the details are in the journals | AG2 |
| 42 | Short only | A third side of the leaderboard (not a model's long side dropped) | AG2 |
| 43 | "Update now" | Yes: one button for all the accounts and boards, the same code as the automatic run (closed bars only, nothing twice); each agent's "Run to the last closed bar" stays | AG2 |
| 44 | The scheduled task | Weekdays from 15:00 to 00:00 Israel time (the New York session in both summer-time regimes), checked every 15 minutes, a backend that fell restarted; installed by `install-agents.ps1` (`-Remove` deletes it), as `install-collector.ps1` | AG2 |
| 45 | Crypto | Later: no model is validated on coins yet; a round of its own (a leaderboard on BTC, ETH and SOL, a task around the clock) | AG2 |
| 46 | Pause | No new entries while paused; a position held keeps its exits (stop, target, trailing, the exit signal); Resume enters again from the next bar. Each is a journal row and part of the deterministic run. Retire stops for good (its last number is the account sold at that moment, kept in the history); Reset starts a new account | AG2 |
| 47 | The account during a session | The engine's number at the last close and a provisional layer over it: positions marked at the live price, a market order due at the open shown filled at the session's first price; all marked provisional until the bar closes and SIP arrives | AG2 |
| 48 | Which profiles decide on the provisional bars | Day and Swing at once (their next bar opens at once); Position and Long-term wait for the final bar (16 minutes after the close: their next open is the next session) | AG2 |
| 49 | How an account opens | The user starts it (a side, a model, the amount, ILS 100,000 by default); it starts flat at the next session, as the engine from that day: its first entry is a new signal of the model | AG2 |
| 50 | The desktop shortcut and the background backend | The shortcut takes over: it stops the background backend, updates and starts as today; after its window closes the task brings the background one back within 15 minutes (the bars closed meanwhile are decided at once and marked late) | AG2 |
| 51 | Where the accounts are | A third tab of the Agents view, Accounts: the four profiles as cards, the chosen account below | AG2 |
| 52 | The band the backtest expected | Left to AG5 (an honest band from the out-of-sample and holdout returns); AG2 draws buy-and-hold only | AG2 |

## The user's answers before AG3 (2026-12-03)

| # | Question | Answer | Round |
|---|---|---|---|
| 53 | When the reconciliation runs | Once a day and on a button: `AgentService` reconciles each account 16 minutes after the session's close, when the day's bars are final; **Reconcile now** runs it at once. It reaches only to 16 minutes ago, so no provisional bar enters it | AG3 |
| 54 | Where it is shown | A fifth tab, Reconciliation, in an account of the Accounts tab (beside Positions, Orders waiting, Closed trades and Journal), and the same tab in a forward agent of Paper agents; not in a replay (it has no provisional bars) | AG3 |
| 55 | A notification | None (as answer 40): the tab's label counts the unexplained differences, "Reconciliation (1)" | AG3 |
| 56 | The closed list and more than one reason | One reason, the first that fits in this order: corporate action (the same decision, its price times a factor that rescaled its bar uniformly, to 1e-6), halt (a halt recorded on the decision's bar or the fill's), missing bar (a bar the deciding run lacked in the span it read, or one the final data lacks), revised (a provisional bar the run read that differs from the final one), late (the same decision exactly, written more than 2 minutes after the open it was for, as AG2's tag); none fits: unexplained. From the strongest evidence to the weakest; late last, as it applies to an identical decision only. (As built: a halt is looked for on the bar before, the bar and the bar after the decision's; `docs/PHASE5_REVIEW.md`.) | AG3 |
| 57 | A difference caused by an earlier one | It inherits the reason of the difference before it (in its sleeve, else in the account, through the size), marked "follows #N"; the summary counts the primary differences and their consequences apart; no difference before it: unexplained | AG3 |
| 58 | The bars a run read | An append-only table beside the journal: from AG3 on, each run of a forward agent writes the bars it read that were not final yet (the provisional tail and each symbol's new bars, and those that were provisional at the last run), only the new or changed ones; the run row's detail keeps the span it read. Rows written before AG3 get revised or missing bar only with a record; without one: unexplained | AG3 |
| 59 | The quote's moment | The fill's: a fill at a bar's open, the quote one second after the open (after the opening auction's print); a stop inside a bar, the second the tape reached the stop; a fill at the close, one second before it. The shortfall is s·(Q − P)/P in bps (positive: reality was worse than the engine assumed) | AG3 |
| 60 | The tape check of the limit orders | Every limit order, filled, expired or cancelled, over the bars it waited: the SIP trades downloaded once from Alpaca in the background, only the verdict kept (through, with the volume traded beyond its price against its units; touched only; not reached; not checked); 20 pages a bar at most, beyond: not checked | AG3 |
| 61 | The cost proposal | A Costs card at the tab's top, a row a kind of fill (market at the open, at the close, a stop or a level, a limit): "Slippage: assumed 1.0 bps, measured 3.4 bps (mean of 14 fills, median 2.9); at the auction −0.4 bps"; from 20 fills "Proposed: slippage 3.4 bps for Position". No button: the setting is changed by hand (a strategy's settings, or the profile's default on request) | AG3 |

## The user's answers before AG4 (2026-12-03)

| # | Question | Answer | Round |
|---|---|---|---|
| 62 | The accounts that exist | Unchanged: only accounts started from AG4 on have limits (an account's hash and numbers never move) | AG4 |
| 63 | Several models on one account | A fifth card in Accounts, Portfolio, beside the four profiles' | AG4 |
| 64 | The weights | Equal (1/N of the sleeves, as today), fixed (a model's % of the equity, shared by its symbols) or risk parity (B5: τ/(Nσ), σ the HAR forecast a year) | AG4 |
| 65 | Where the limits are | The live accounts (a profile's and a portfolio) and the paper agents | AG4 |
| 66 | The defaults | On, a profile's values: maximum exposure 100 % for all; maximum per symbol 25 % (Long-term 30 %); positions 8 (Day), 10 (Swing), 12 (Position, Long-term); a daily loss stop of 2 % (Day) and 3 % (Swing), off for Position and Long-term; a drawdown kill switch of 10 %, 15 %, 20 %, 25 %. 100 % is no leverage, as today | AG4 |
| 67 | An entry over a limit | Trimmed to the limit (blocked only when nothing is left), journaled as trimmed or blocked | AG4 |
| 68 | Several entries on one bar | The room under the exposure split pro rata; the number of positions in order (the models', then the symbols') | AG4 |
| 69 | The daily loss stop | Day and Swing only (an account with a Day or Swing model; as built, any account with the limit set, as ADR 0094 and the guide say): no new entry for the rest of the session once the account is down that much since the last session's close | AG4 |
| 70 | The kill switch | On the trading, in dollars (the account's equity against its peak): flat at the next open and stopped for good; only Reset starts again | AG4 |
| 71 | The board's portfolio | A selector, equal or risk parity, under the profile's default limits: each ticket's allocation, the cash left and what a limit cut | AG4 |
| 72 | How the limits show | A Risk card in the account (each limit, the value now, the blocks and trims counted), journal rows and notifications (the kill switch, the daily loss stop) | AG4 |
| 73 | A portfolio's defaults | The strictest of its models' profiles | AG4 |
| 74 | How many portfolios | Several, each named | AG4 |
| 75 | The paper agents | Like a portfolio: several models, the weights and the limits | AG4 |
| 76 | The scope | All of it in one session | AG4 |

## The user's answers before AG5 (2026-12-04)

| # | Question | Answer | Round |
|---|---|---|---|
| 77 | The record the expectation band is built from | The out-of-sample walk-forward windows stitched and the holdout together: daily returns at the account's weights (each sleeve's own while it has bars), in dollars (the trading only); the band is drawn in shekels times each day's rate, so the dollar's move is shared by the line and the band | AG5 |
| 78 | The bootstrap | A stationary block bootstrap (Politis and Romano), blocks of 21 sessions on average, 1,000 draws from a fixed seed: B4's own (`stationary_index`) | AG5 |
| 79 | The band's width, and "out of the band" | The 5 to 95 % points drawn each day with the median; "out of the band" judged on a simultaneous lower band: the line 95 % of the bootstrap paths never cross over the whole record so far (a known false alarm of 5 % over the record, not 5 % a day) | AG5 |
| 80 | Models saved before AG5 (no returns stored) | Their family walked again once in the background, on the same windows to their holdout (no trial counted again), the returns stored with the model; "Computing the band" until then. The model's own numbers do not move | AG5 |
| 81 | Where it is shown | The band on the account's equity chart; a sixth tab, Evaluation, in an account and in a forward paper agent (not a replay: it is not evidence); in Recommendations, a Forward line in each ticket's Evidence and a calibration line under the board | AG5 |
| 82 | The returns of the forward Deflated Sharpe and MinTRL | Daily returns at the sessions' closes, in dollars (the trading, not the dollar's move); the forward Deflated Sharpe with a trial count of 1 (PSR against 0), and on the excess over buy-and-hold; "about N more months" from the out-of-sample Sharpe (steady from the first day), the record's own MinTRL once it has enough returns | AG5 |
| 83 | When a number is shown instead of "not enough yet" | A Sharpe or a Deflated Sharpe from 60 daily returns; the hit rate and the average win and loss from 20 closed trades; the calibration from 100 independent outcomes (horizons that do not overlap), a bin of the reliability diagram from 10 | AG5 |
| 84 | A record that leaves the band | A note in the tab and its label "Evaluation (below the band)"; a toast once when it crosses below the simultaneous lower band (on final bars) and once when it comes back; above the band a note only. The account runs on as before | AG5 |
| 85 | The calibration's observations | The forecast's P(up) at every decision bar of the account's symbols since its start (the headline), beside the same over the history before it (the forecast refits on the past only, so it is out of sample for the forecast); computed from the bars, no board history stored; the Brier score against the base rate's | AG5 |
| 86 | v1 against v2 on paper | "Compare with" in the Evaluation tab: another forward record (a retired account, a forward paper agent on the other version) over the sessions they share: each one's return and Sharpe, and the PSR of the difference; running both at once is a forward paper agent on the other version (one account a profile stays) | AG5 |
| 87 | The practice sessions (B6) | A card, "You and the model": the sessions kept on the account's symbols at the profile's interval: how often you beat buy-and-hold and the strategy, the median excess, a sign test; beside it the account's forward excess over buy-and-hold; from 5 sessions; marked as replays of the past, not the same period | AG5 |
| 88 | Decay over time | A rolling Sharpe of 63 sessions (annualised) against the out-of-sample Sharpe, as a line | AG5 |

## The user's answers on AG6's model (2026-12-04)

| # | Question | Answer | Round |
|---|---|---|---|
| 89 | One model, or several | Two models, each with the estimation that suits it, and a rule that picks one; no neural network (too little tabular data, high variance, a heavy dependency) | AG6 |
| 90 | Which two | A Bayesian linear logistic regression (rank features, L2 prior, Laplace) and a penalised logistic GAM (P-splines, lambda by the marginal likelihood on the training window); numpy only | AG6 |
| 91 | How the model is chosen | A rule fixed in advance, read from the training window only at each refit: under 50 events of the smaller class no filter; EPV under 10 the linear model, 10 or more the GAM, with hysteresis (12 up, 8 down); a feature in under 30 % of the trades left out; the choice journaled | AG6 |

## The user's answers before AG6 (2026-12-04)

| # | Question | Answer | Round |
|---|---|---|---|
| 92 | Does the filter change the trades of the live accounts and the paper agents? | No: shown only, "with and without". No trade of any account moves. Each of the model's trades has the filter's own log (its refit, the model chosen, the EPV and P(earn)); acting on an account is a later round, and only once the filter beats the null | AG6 |
| 93 | Where it is shown | Recommendations: a "Meta-label filter" card under the board, on the board's model, and a Filter line in each ticket (take or pass, P(earn), the model, the EPV); the board's order does not change | AG6 |
| 94 | How often it is refitted | At the start of each of the leaderboard's out-of-sample windows of the profile (Day a month, Swing a quarter, Position a year, Long-term three years), on every trade before it (an expanding window); the holdout is the last window | AG6 |
| 95 | The embargo | The profile's long horizon H (its reversal window): Day 12 bars (an hour), Swing 70 bars (about 10 sessions), Position 20 sessions, Long-term 12 weeks; a trade enters a refit's training only when its label is known that long before the test window starts | AG6 |
| 96 | The spread as a feature | The median quoted spread (bps) of the last day sampled before the entry's decision day (Alpaca's samples, a day a quarter since 2016, ``SpreadProfiles``); A4b's curve reads later samples and is not causal. No sample before: missing, with its flag | AG6 |
| 97 | What must beat the null | The mean net return of the trades taken: 1,000 random filters that take as many trades in each window (seed 0); p = (1 + #{random >= the filter}) / 1,001; under 0.05, else "no edge found" | AG6 |
| 98 | The penalties | A lambda for each feature of the GAM by the Laplace marginal likelihood (REML, the Fellner-Schall update), and model 1's prior strength by the same evidence; read from the training window only, so no trial is spent | AG6 |
| 99 | The GAM's inputs | Ranks too: each feature as its percentile in the training window, the knots spread over the data; model 1 is then the GAM's limit at a large lambda; a curve is drawn over the feature's own values | AG6 |

Closed without asking (in ADR 0097): the trades are the model's record's (its family walked forward again, the
windows stitched, then the saved model on the holdout, as AG5), one row a trade, its features at the close before
its entry's bar (bars at or before the decision only); the regime enters as the variance ratio's z, the statistic
its label is cut from, so a curve can see what the three labels hide; the label is the engine's net return, so the
threshold's mean win and mean loss are net and no cost is taken twice (take when p W - (1 - p) L > 0, the means
weighted as the fit); uniqueness over every trade of the record in calendar time (raw weights, not renormalised);
a missing flag only for a feature with a value missing in the training window; the same trades with and without:
a trade passed on is flat over its span (the walk's equity with its bars at a return of 0, a reversal's bar to the
trade that holds its close), the daily record as AG5's; the null over the windows where a model was fitted; the
filter's configuration counted as a trial under ``meta:<profile>`` on each symbol, and both curves deflated by the
profile's leaderboard trials plus those (the leaderboard's own rows do not move); the hysteresis starts at 10 at a
first refit and after "no filter"; ten cubic B-splines a feature over [0, 1], a second-difference penalty and a
sum-to-zero constraint; a ticket's line from one more refit at the record's end; AG5's thresholds for every number
shown; computed once a saved model in a background thread and stored for good (a failure tried again an hour later).

## The user's answers before AG7 (2026-12-04)

| # | Question | Answer | Round |
|---|---|---|---|
| 100 | How the Why cites only the card's numbers | Placeholders: Claude writes each number as a fact's name in braces and the app fills it in as the card shows it; a digit anywhere else, or an unknown fact, refuses the answer (one repair round) | AG7 |
| 101 | When a Why is made | An **Explain** button on each ticket; the answer is kept with its ticket and never paid for twice | AG7 |
| 102 | What a Why is not sent | The holdout's row (`holdout_return`, `holdout_hold_return`) and the meta-label filter's line (its P(earn) learnt from the holdout's trades too) | AG7 |
| 103 | The symbol in a Why | Not sent: "the symbol"; no name, no date or time either | AG7 |
| 104 | A review's scope | One profile: its live account, the portfolios that hold its models and its forward paper agents, the board and its calibration | AG7 |
| 105 | How often | On demand (**Review now**), with "Last review N days ago" as the reminder | AG7 |
| 106 | Over what period | Since the previous review (the first: since each record started), with the state in all and the earlier hypotheses | AG7 |
| 107 | Names in a review | Each symbol and each record a letter (no digit: see 100), the legend shown under the review only | AG7 |
| 108 | A hypothesis walked how | An Idea (C3) and a family on the profile's leaderboard, walked forward and counted among its trials | AG7 |
| 109 | When it is walked | At once, or queued until the leaderboard running now ends | AG7 |
| 110 | How many hypotheses | One to three, each as rules; what no rule can test goes to Observations | AG7 |
| 111 | Placeholders in a review | Yes, as in the Why; a hypothesis's rules are exempt (rules are numbers) | AG7 |
| 112 | Where | A fourth Agents tab, **Reviews** | AG7 |
| 113 | Default model | Claude Opus 5.5 at medium effort, for both; the review's model and effort can be chosen | AG7 |
| 114 | Where the guard runs | In every call to Claude (C1 to C3 and B7b too): a key, a `.env` path, and in AG7's calls a holdout field | AG7 |
| 115 | Language | English | AG7 |
| 116 | What of AG5 a review reads | Only what was measured forward: the band's state, the forward Deflated Sharpe, the rolling Sharpe, the record's own MinTRL, the trades and the calibration; not the band's percentiles, the model's Sharpe or the months left | AG7 |
| 117 | What of earlier hypotheses | Their names and rules only, not their results | AG7 |

## The user's answers before AG8 (2026-12-04)

| # | Question | Answer | Round |
|---|---|---|---|
| 118 | The learn pages' shape | Five concept pages in `docs/indicators/` (paper trading and forward testing, backtest vs live, risk limits and the kill switch, meta-labeling, reading a recommendation), each with the planner pages' sections and a symbol table for every formula | AG8 |
| 119 | Links from the screens | None: the pages are reached from the Learn pages index, `Ctrl+K` and the guide | AG8 |
| 120 | A MinTRL lab | No: the formula and text only | AG8 |
| 121 | Reading a recommendation against the guide's "Reading a ticket" | The learn page says what each number says and does not (the statistics); the guide stays where to click and what appears; each links to the other | AG8 |
| 122 | Where running the live accounts is explained | A section of `docs/guide/agents.md` ("Running the live accounts", step by step), and questions in the FAQ | AG8 |
| 123 | The phase review's findings | `docs/PHASE5_REVIEW.md`; small ones fixed in AG8 with a test each, a design change written down for the user's decision | AG8 |
| 124 | Phase 5's terms | In both glossaries: the learn pages' (`glossary.md`) and the guide's (`reference.md`, a line and a link) | AG8 |
| 125 | Backtest vs live | AG3's reasons by the names the app gives them, each with a small numeric example from the code, and what can and cannot be done about it | AG8 |
| 126 | How deep the phase review goes | Against the phase's principles and the safety rules: for each, the test that enforces it and where it could break | AG8 |
| 127 | The pending demos | One list in the order of the screens (AG0 to AG8 and M2 to M5), each step marked with its round, no step twice; in the chat and in `HANDOFF.md` | AG8 |
| 128 | Phase 5 in the roadmap | Done, pending the user's demo | AG8 |
| 129 | The guide's read-through | `docs/guide/agents.md` whole against the code, the FAQ in `troubleshooting.md`, the glossary in `reference.md`, and every link into `agents.md` from the other chapters | AG8 |
