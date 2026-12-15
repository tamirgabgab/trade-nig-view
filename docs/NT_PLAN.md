# Phase NT — Notifications, watchers and research that proposes them (plan)

- Status: **Done (2026-12-15). NT8 done (2026-12-15, ADR 0171); NT1 done (2026-12-13, ADR 0162); NT2 done (2026-12-13, ADR 0165); NT3 done (2026-12-13, ADR 0166); NT4 done (2026-12-14, ADR 0167); NT5 done (2026-12-14, ADR 0168); NT6 done (2026-12-14, ADR 0169); NT7 done (2026-12-14, ADR 0170).** The answers before NT1 to NT7 are at the end.
- Asked for by the user on 2026-12-12, in their words (translated): an alert after a given event, for example
  "the 20/50/200 moving averages line up rising", sent to **Telegram** (WhatsApp is not needed for now); the rule
  either **mine** (including mathematical strategies and expressions I describe) or **proposed by an agent** that does
  the research and the computations; another "bot" that **watches** for the state and updates a table every few
  seconds or minutes; after a set time, a **follow-up alert** that checks in hindsight how much I would have made or
  lost had I followed the alert; and **first research** on specific stocks, ETFs, or a mathematical expression of
  indicators at a given time.
- Order: see "Rounds at a glance". NT1 runs now, before QB8 and beside Phase LP (the user's answer to question 1).

## The asks, mapped to rounds
| # | The ask | Round |
|---|---|---|
| 1 | An alert sent to Telegram | NT1 |
| 2 | An alert on a whole rule (several conditions, e.g. SMA 20 > SMA 50 > SMA 200 and all three rising) over a symbol, a watchlist or the trading universe | NT2 |
| 3 | The user's own mathematical rules: expressions over indicators, prices and time, and the user's strategies | NT3 |
| 4 | A follow-up alert after a set time: what following the alert would have made or lost, net of costs, against a benchmark; each rule's record | NT4 |
| 5 | First research: what happened after a condition, an expression or a time window on a stock, a list, ETFs or the research universe | NT5 |
| 6 | A live table of every watcher and symbol, updated every few seconds (prices) or at each bar's close (indicators) | NT6 |
| 7 | An agent that searches for conditions, tests them honestly and proposes them as alerts | NT7 |
| 8 | The close: the guide, the learn pages, a review, one combined demo | NT8 |

## What ChartLab already has (built on, not rebuilt)
- **Alerts:** `app/data/alerts.py` (G8, DT7, QB5; ADR 0082, 0127, 0149): price, one indicator condition, time of day,
  opening bell, % move, ORB, correlation break (on a watchlist), Alert my plan. One background thread; prices checked
  every 15 s by default and from the live stream (A3) for US stocks; indicator conditions on closed bars of 1m and
  longer; a missed firing while the app was closed fires once at the start, marked late. Delivered as the page's list,
  toasts, sounds and browser notifications (`frontend/src/store/notify.ts`, DEF3).
- **Rules engine:** `app.analysis.conditions` (operands: indicator outputs, prices, constants, `ago`; `lt`, `gt`,
  crosses, `eq`, `in`; the AND of conditions), used by the rule editor, the strategies, the indicator alerts and the
  screener (B5).
- **The user's strategies:** Python files in `strategies/` (`SPEC` + `signals(bars, params, ind)`, ADR 0036), and
  Claude turning a strategy in words into rules (C1, ADR 0039; `app/assistant`, the key only in `.env`).
- **Studies after an event:** DT1's setup history (`app/analysis/setup_history.py`: every past firing played through
  exits and costs, the hit rate against the net break-even with a widened Wilson interval, the random bar), G1's event
  study by regime (`app/analysis/events.py`), the news study, DT2's session clock.
- **Honesty tools:** the trial registry (`app/api/trials.py`), PSR/DSR, purged walk-forward, QB3's family-wise tests
  (Benjamini-Hochberg, Hansen SPA, Romano-Wolf StepM), DT11's calibrated odds, AG5's forward record, DT13's decision
  journal with its calibration.
- **Data:** the trading universe (100 symbols, live prices, intraday bars), QB4's research universe (the S&P 500 since
  2016 and about 25 ETFs, daily bars only), Alpaca's live stream as server-sent events (`GET /api/live`, A3).
- **Running with the app closed:** `install-agents.ps1` keeps a hidden backend running on weekdays in market hours
  (AG2).
- **Background jobs:** `app/api/jobs.py` (progress, time left, stop); QB's worker processes for heavy runs.

## Rules for every round
- **Paper only (CLAUDE.md §10).** Nothing in Phase NT places, routes or prepares an order; no broker, account or order
  endpoint. A message tells the user that a condition was met; the decision and any trade are the user's own.
- **Honest wording.** A message and a screen say "condition met", "candidate", "matched", never "buy" or "sell now".
  Every result is shown gross and net of costs, with its count, its interval and the family it was chosen from; "too
  few" below the minimum, never a rate from three firings. Not financial advice.
- **No lookahead.** A watcher fires on closed bars (or on a price already traded); a follow-up's entry is the first
  price after the firing (question 7), never the firing bar's own close seen in hindsight; research and the agent use
  only bars at or before each decision, and the agent's holdout is never seen by its search. Property tests with
  `check_no_lookahead` wherever a series is computed.
- **Telegram is the only new host** (`api.telegram.org`), outbound only, called only from one module
  (`app/notify/telegram.py`), like `providers/yahoo.py` for yfinance. A safety test fails if the code or the scripts
  name another Telegram host or a Bot API method outside `getMe`, `sendMessage` and `getUpdates` (the setup script
  only). The bot token and the chat id live only in `.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`): never
  committed, logged, recorded in fixtures, sent to the frontend or put in an error (the token is part of the Bot API's
  URL, so every error and log line is redacted, with a test).
- **Tests never hit the network** (the socket blocker): Telegram's answers are recorded fakes.
- **Indicators stay DUTs (CLAUDE.md §6).** A new indicator gets the full harness; an expression (NT3) is checked
  against a scalar golden loop on every bar. No existing id, param, default, numeric result or golden model changes.
- **Multiple testing.** Every search over conditions, parameters, symbols or horizons records its trials in the
  registry, and reports its false-discovery-controlled result (QB3).
- **Performance.** A screen answers from cache within 200 ms; a watcher's check reads a short tail of bars (the warm-up
  plus a few), not the whole history; heavy runs (research, the agent) are jobs in a worker process with progress
  and Stop; a timing test per round for its core computation.
- **Settings go to DEF's frame.** Every default a round adds (check-in times, quiet hours, caps, horizons) is a field
  of a new "Notifications" section of `AppSettings` (and of "Quant" for research), with its guide line.
- Numbers on screen and in messages through `format(value, kind)` / `app.display.fmt` (ADR 0105). The UI and the
  messages are English (CLAUDE.md §1), unless the user decides otherwise for Telegram (question 3).
- **No new dependency** unless the user approves it: Telegram's Bot API is plain HTTPS through the installed `httpx2`.
- The user guide follows the UI (ADR 0087); an ADR per round (the next free number at the time: a parallel session
  may take numbers); `schema.ts` only through `gen-api`.
- One round per session; the start and end of a round as in `CLAUDE.md §9`.

## Rounds at a glance
**Model**: Opus 5.5 for shared code (the alerts engine, the rules engine), statistics whose correctness is hard to
see on the screen, parsers and anything about secrets; Sonnet 5.5 for work that follows a pattern the project
already has (a settings section, a table screen, the docs).

| Round | Theme | Size | Model | Needs |
|---|---|---|---|---|
| NT1 | Telegram: the channel, the outbox, settings and the setup script | M | Sonnet 5.5, high | — |
| NT2 | Watchers: an alert on a whole rule over a symbol, a watchlist or the trading universe | L | Opus 5.5, high | NT1 (optional) |
| NT3 | Mathematical rules: a safe expression language, and the user's strategies as watchers | L | Opus 5.5, high | NT2 |
| NT4 | The follow-up: a shadow trade per firing, check-ins to Telegram, each watcher's record | L | Opus 5.5, high | NT2 |
| NT5 | First research: an event study of any condition, expression or time window | L | Opus 5.5, high | NT3 |
| NT6 | The live board: every watcher and symbol, its state and its distance to firing | M | Sonnet 5.5, high | NT2 |
| NT7 | The research agent: it searches, tests honestly and proposes watchers | XL (may split NT7a/NT7b) | Opus 5.5, high | NT4, NT5 |
| NT8 | The close: the guide, the learn pages, a review of the phase, one combined demo | S | Sonnet 5.5, medium | all |
| NT9 | Future, not scheduled: an always-on host, so alerts work with the computer off | S-M | Sonnet 5.5, high | NT1 |

## Rounds

### NT1 — Telegram
- **Setup:** `scripts/telegram-setup.ps1` (and `.sh`), like `alpaca-keys.ps1`: it opens `.env` in Notepad for the
  token from Telegram's BotFather, then asks the user to send any message to the new bot and reads the chat id once
  with `getUpdates`, and writes it; run again, it checks both with `getMe` and sends a test message.
- **The channel:** `app/notify/telegram.py`, the only caller of the Bot API: `sendMessage` as plain text (no markup to
  escape wrongly), a token bucket under Telegram's limits (one message a second to one chat), backoff with jitter on
  errors, Telegram's `retry_after` on a 429, and a circuit breaker.
- **The outbox:** each message is first stored in `app.db` with a key of its firing (no duplicates after a restart),
  sent in order, retried until a stated age (Settings, 6 hours by default), then marked stale and kept in the log, so
  a message is never lost silently and never sent twice.
- **Settings › Notifications:** Telegram on or off, its state (configured, last sent, last error, the outbox's size),
  **Send a test message**, quiet hours (messages wait, or are dropped, the user's choice), a daily cap with one
  summary message when it is reached, and per alert kind which channels ring (the app, sound, the browser, Telegram).
- **Every existing alert kind** can ring Telegram (price, indicator, time, bell, % move, ORB, correlation break, Alert
  my plan); each alert's form gets a Telegram switch.
- **The message:** the alert's name, the symbol, what was met in words with its values, the price and its time and
  age, and a footer "condition met, not a recommendation; paper only". No account sizes or money amounts unless the
  user turns that on (Telegram's servers see the text).
- **Tests:** the outbox's order, retries, duplicates and staleness; the rate limit; the redaction of the token in
  every error and log line; the safety test of hosts and methods; recorded `getMe` / `sendMessage` / `getUpdates`
  answers, including a 429 and a revoked token.
- Limit stated in the guide: messages go out only while the backend runs (the app open, or `install-agents`'s hidden
  backend); a firing found at the start is sent marked late.
- **As built (the answers of 2026-12-13, ADR 0162):** a private chat found by `getUpdates` in the setup script; English
  messages, one per check; quiet hours 00:00 to 07:00 waiting for one summary at their end (or dropped); a cap of
  50 a day; stale after 6 hours, quiet hours not counted; a "back up after a gap" message and a daily "alive" one;
  every kind rings Telegram at first. The background task runs from the Windows sign-in around the clock
  (Settings › Agents' **Background always**, shown from Notifications); the same task serves the paper accounts.
  A request whose answer was lost is **unconfirmed** and never resent. The money switch (on by default) comes with
  NT4, the first message to carry money. Alert my plan has no switch of its own: its row in the channels decides.

### NT2 — Watchers
- **A watcher** is a rule watched over a scope:
  - **the rule:** the AND of conditions of the rule editor, with any number of indicators (today an indicator alert
    takes one condition and two indicators), on one interval of 1m or longer (an interval from LP8, if built);
  - **the scope:** one symbol, a watchlist, or the trading universe (the research universe has daily bars only:
    question 5);
  - **the firing:** on the closed bar where the rule **becomes** true (its edge), once per symbol until the rule is
    false again for a set number of bars (no ringing on every bar of a long state); `every` and a cooldown as options;
  - **the plan** (for NT4's follow-up): long or short, a horizon in bars or days, an optional stop and target (in
    ATR or %), the benchmark;
  - **the hours:** regular session only by default; extended hours and coins as options;
  - **the channels:** as NT1.
- **The engine:** a watcher is a new kind in `app/data/alerts.py` (one thread, one document in `app.db`), checked when
  each bar of its interval closes for each symbol of its scope, on the tail of bars it needs (each indicator's
  warm-up plus a few bars), not the whole history. A new or resumed watcher takes its state without firing (history
  never fires). The firing names the rule's values at the bar ("SMA 20 231.40 > SMA 50 228.10 > SMA 200 214.90; all
  three up over 5 bars").
- **The user's example as a ready template:** "Moving averages lined up" (20 > 50 > 200, each rising over N bars; the
  type, lengths and N as params), and three more common ones (a golden cross, a new 52-week high on high RVOL, the
  Keltner squeeze releasing), each with its DT1 history a click away.
- **Limits:** a cap on watchers × symbols (Settings), a timing test (e.g. 100 symbols × 10 watchers on 1m bars,
  checked within a stated bound on CI's ubuntu runner), and the latency stated: a 1m bar is known a few seconds after
  it closes (the provider's delay, written in the guide).
- **Screen:** the Alerts panel gets "New watcher": the rule editor's conditions, the scope, the plan and the channels;
  each firing in the log with its values.
- **Tests:** the edge and the re-arm on hand bars, a watchlist that fires per symbol, a restart that fires a missed
  bar once (late), no firing from history, the cap, the timing test.

### NT3 — Mathematical rules
- **Expressions:** a small, safe language for the user's mathematics, used wherever an operand is (the rule editor,
  watchers, the screener, research):
  - the operands: price fields, volume, any registered indicator's output with its params
    (`ema(close, 20)`, `rsi(14)`, `bb(20, 2).upper`), constants, and time (`hour`, `minute`, `weekday`, `month`,
    days to the next calendar event from LP1);
  - the operations: `+ - * / **`, comparisons, `and`, `or`, `not`, and functions over series: `lag(x, k)`,
    `change(x, k)`, `pct(x, k)`, `mean(x, n)`, `std(x, n)` (population, as `TRADINGVIEW_RESEARCH.md §5`),
    `zscore(x, n)`, `highest(x, n)`, `lowest(x, n)`, `slope(x, n)`, `abs`, `min`, `max`, `log`, `sqrt`,
    `rising(x, n)`, `falling(x, n)`, `cross_above(a, b)`, `cross_below(a, b)`;
  - the user's example in one line: `sma(20) > sma(50) and sma(50) > sma(200) and rising(sma(20), 5) and
    rising(sma(50), 5) and rising(sma(200), 5)`.
- **Safety:** parsed by our own grammar into a tree of whitelisted nodes and compiled to numpy; never `eval` or
  `exec`; limits on length, depth and the longest window; errors with the place of the mistake.
- **Correctness:** each function against a scalar golden loop on every bar (`rtol=1e-9`, `atol=1e-12`), NaN during
  warm-up, `check_no_lookahead` on random expressions (hypothesis), and the value at bar t reads only bars ≤ t.
- **The user's strategies:** a Python file in `strategies/` (ADR 0036) can be a watcher: it fires on its entry signal
  on closed bars. A strategy the user describes to Claude in the chat is either written as such a file or, when it
  should serve the chart and the backtester too, built as a built-in indicator with the full harness (Phase 3's way).
- **Saved expressions** by name, reusable in the chart as an "Expression" indicator (one line in a pane or on the
  price), so the user sees what a watcher watches.
- **Tests:** the parser (valid, invalid, limits), every function against its golden loop, the compiled tree against a
  direct numpy evaluation, a Python strategy as a watcher on recorded bars.

### NT4 — The follow-up ("was the alert right?")
- **A shadow trade per firing**, created when a watcher (or any alert with a plan) fires; paper only, nothing sent to
  any account:
  - **entry:** the first price after the firing (the next bar's open, or the next trade for a price alert; question
    7), never the firing bar's close seen in hindsight;
  - **exit:** the first of the plan's stop, target, horizon, or the watcher's exit condition, played on the bars that
    came after, by the backtester's fill rules (a gap through the stop fills at the open);
  - **costs:** Settings' commission and the measured spread where Alpaca has it, else a stated assumption;
  - **size:** one unit and the return in % and in R (a money amount only if the user turns it on).
- **Check-ins to Telegram** at set delays after the firing (Settings; e.g. 1 hour, 1 day, 1 week, and the exit):
  "AAPL, Moving averages lined up, fired 14/12 10:31: entry 231.20; now 236.10, +2.12 % gross, +2.02 % net; SPY
  +0.40 % over the same time; best +3.01 %, worst −0.82 %; stop not hit". At the exit, the final line.
- **Each watcher's record:** the firings, the net return and R with a bootstrap interval, the hit rate with its
  Wilson interval, against the same symbols' buy-and-hold over the same windows and against random entry times
  (DT1's random bar), against what NT5's research expected; "too few" below the minimum (Settings, 20 by default).
  A record that falls outside the research's interval is flagged ("the edge may have decayed").
- **"I took it":** a button on a firing opens a decision in DT13's journal, so the user's real choices and the
  shadow trades sit side by side.
- **Screen:** a Follow-ups tab in the Alerts panel: open shadow trades, closed ones, each watcher's record.
- **Tests:** the entry after the firing (no lookahead, a property test), every exit by hand on recorded bars (a gap
  through the stop, a target and a stop in the same bar resolved as the backtester does), the costs, the check-in
  schedule across weekends and holidays, the record's intervals against hand values.

### NT5 — First research (an event study of anything)
- **The question:** "what happened after X?", where X is a condition of the rule editor, an expression (NT3), a time
  window (a time of day, a weekday, a month, days around a calendar event from LP1), or several of them together.
- **The set:** one symbol, a list, a watchlist, a group of ETFs, or QB4's research universe (daily bars only), with
  the survivorship note and the share of past members missing.
- **The answer:**
  - every occurrence, with the forward return at several horizons (Settings; e.g. 1, 5, 10 and 21 bars), its best
    and worst along the way (MFE, MAE), net of costs;
  - the mean, median, quantiles and hit rate (Wilson) per horizon, **against the unconditional baseline** (every bar
    of the same symbols) and against random times;
  - the honest statistics: occurrences whose windows overlap are not independent (non-overlapping events, or
    Newey-West), occurrences on the same date across symbols are clustered by date; the difference tested by a block
    bootstrap; the result by year (stability) and by regime (G1); QB3's FDR over the family (symbols × horizons ×
    variants) and the trials recorded;
  - a chart of the average path after the event with its band, and the table of occurrences (a click opens the chart
    at that bar).
- **Built on** DT1's setup history, G1's event study and DT2's session clock; a job in a worker process; results
  cached with their inputs' hash.
- **"Watch this":** one click turns a studied condition into a watcher (NT2) with a follow-up plan (NT4) whose
  expected range is the study's.
- **Tests:** hand events with known forward returns, the baseline, the overlap rule, clustering by date against a
  hand computation, `check_no_lookahead`, the FDR count, a timing test on the research universe.

### NT6 — The live board
- **A table** of every active watcher × symbol: the state (met, not met, fired, cooling down, no data), each
  condition's value and its distance to the threshold (in % and in ATR), the last check and the next one, the last
  price and its age, the feed's state (live, polled, delayed), Telegram's state.
- **Updates:** prices from the live stream every few seconds (the existing server-sent events, A3); indicator columns
  at each bar's close; a server-sent event per change, no polling of the whole table.
- **Use:** sort by "closest to firing", filter by watcher, a click opens the chart with the watcher's indicators,
  pause or mute a row.
- **Screen:** a Watch board view (or a tab of Alerts, question 9); long tables virtualised; within the 200 ms budget
  from cache.
- **Tests:** the distances on hand values, the event stream's order and reconnect, the E2E of the board on the
  fixtures.

### NT7 — The research agent
- **What it does:** it searches a bounded space of conditions, tests each candidate as honestly as the project knows
  how, and proposes the few that survive as watchers, each with the evidence for it and against it. It runs as a job
  (nightly or on demand), never on the screen's path.
- **The space** (bounded, so the family is countable): templates over the registry's indicators (an output against a
  level, against another output, a cross, a z-score of an expression, `rising`/`falling`), their parameters on a
  coarse grid, time filters, at most three conditions per candidate, on the user's chosen set and horizons;
  optionally seeded from a goal in the user's words by Claude (as C3, `app/assistant/ideas.py`: never sent a symbol,
  a date, a bar or anything out of sample) and from QB8's ranking features if built.
- **The test** of each candidate, on NT5's engine:
  - a discovery period for the search and a **holdout the search never sees** (the last part of the history,
    Settings), then purged walk-forward;
  - net of costs, and again at double costs;
  - its stability across years, symbols and regimes;
  - the family: every candidate tried is a trial in the registry; the holdout's p-values through Benjamini-Hochberg,
    and Hansen's SPA and Romano-Wolf's StepM against "no rule" (QB3); the Deflated Sharpe Ratio with the true N.
- **The proposal card:** the rule in words and as an expression, the in-sample and holdout numbers side by side,
  what NT4's follow-up would have shown over the holdout, the count of candidates it was chosen from, and "why this may
  be luck"; **Approve** makes it a watcher with a follow-up plan; **Dismiss** keeps it in the log.
- **After approval:** the watcher's live record (NT4) is compared with the holdout's interval; a rule whose record
  falls out of it is flagged for review, never silently kept.
- **Split if needed:** NT7a, the search and the validation engine with its tests; NT7b, the proposals screen,
  Claude's goal-to-space step and the approval flow.
- **Tests:** a planted rule found and a pure-noise space finding nothing past the FDR (a simulation with a stated
  rate), the holdout untouched by the search (a test that fails if the search reads it), the trial count, the double
  costs, a timing test with a stated budget.

### NT8 — The close
- Learn pages: watchers and their edges, the expression language, the follow-up's arithmetic, the event study's
  statistics, the agent's search and why most found rules are luck; the guide's chapter "Notifications and
  watchers"; a review of the phase; one combined demo.

### NT9 — An always-on host (future, not scheduled)
- **Status:** written down on 2026-12-12 at the user's request for later; **not part of the phase's order and not
  started**. It runs only if the user asks for it.
- **Why:** every round above needs the backend running; with the computer off, no alert is checked or sent. NT9 runs
  the backend headless on a machine that is always on, so watchers and Telegram work while the user's computer is off.
- **The host** (the user's choice when it starts): a small computer at home (a Raspberry Pi, a mini PC or an old
  laptop: the keys stay home, ChartLab stays local) or a rented server (more reliable; the keys leave home, so an ADR
  and a locked-down setup: no public port, access over SSH or a private network only). The backend already runs on
  Linux (CI's ubuntu jobs, the `.sh` scripts).
- **The scope:**
  - a setup script for the host (install, `.env` with the keys, start after a restart, restart after a crash);
  - the host is the only place alerts and watchers run; the app on the user's computer reads and edits them there
    (no two copies of `app.db` to keep in sync);
  - Telegram messages "back up after a gap" (when it was down, how many late alerts follow) and an optional daily
    "alive" message, so the user knows when there was no coverage;
  - the guide's chapter on the host; tests of the start and the gap message.
- **Size:** S to M. **Model:** Sonnet 5.5, high (Opus 5.5 if the host is a rented server: secrets and exposure).

## Deferred (not in this phase unless the user asks)
| Idea | Why deferred |
|---|---|
| WhatsApp | The user's decision (2026-12-12): Telegram is enough for now. WhatsApp's official API needs a Business account, a dedicated number and approved templates |
| Email, SMS, Discord, other channels | Telegram covers the need |
| Commands from Telegram (`/status`, `/pause`) | Inbound messages need their own security review (who may command the backend); outbound only first |
| Seconds bars (1s, 5s) for watchers | A rule on moving averages changes only at a bar's close; prices are already checked every few seconds |
| Acting on an alert automatically | Never: paper only (CLAUDE.md §10) |
| Alerts with the computer off | Needs an always-on host: NT9, written down for the future, not scheduled |

## Questions before NT1
1. **When:** after QB8 and QB9, before them, or beside them? And beside LP4 to LP11 (the parallel session; LP5's
   alerts on drawings, LP8's other intervals and LP9's screener touch the same alerts and rules engine)?
2. **Telegram:** one private chat with your bot, or also a group? The setup script (Notepad for the token, then one
   message to the bot for the chat id): fine?
3. **Messages' language:** English like the app (CLAUDE.md §1), or Hebrew in Telegram only (an exception to the
   rule)? Money amounts in messages: off by default?
4. **Running with the app closed:** widen `install-agents`'s hours (weekdays 15:00 to 00:00 Israel time) for the
   watchers, including pre-market and after hours?
5. **The watchers' scope:** the trading universe only (live data, intraday bars), or also the research universe's
   daily bars (a nightly check of about 500 stocks)?
6. **The firing:** once when the rule becomes true and again only after it was false for N bars (N = 3 by default)?
7. **The follow-up's defaults:** entry at the next bar's open (or the next trade); the check-in delays (1 hour, 1 day,
   1 week and the exit?); the default horizon, stop and target; the benchmark (SPY, or the sector ETF)?
8. **Your mathematics:** the expression syntax above, readable enough? Strategies you describe: as Python files in
   `strategies/`, as built-in indicators with the full harness, or both?
9. **Where on screen:** the watchers and follow-ups inside Alerts, or a view of their own ("Watch")? The research
   (NT5) in Research, and the agent's proposals beside it?
10. **The agent:** nightly or on demand only? The size of its search (a budget of candidates)? Claude for turning a
    goal in words into a search space (it costs tokens and needs the key in `.env`)?
11. **Quiet hours and the daily cap:** their defaults?

## Answers (2026-12-13, before NT1)
| # | Question | The user's answer |
|---|---|---|
| 1 | When | Now: before QB8, beside Phase LP (the parallel session) |
| 2 | Telegram | One private chat with the bot. The setup script as planned: Notepad for the token, then one message to the bot, whose chat id `getUpdates` reads once (a private chat only) |
| 3 | Messages' language; money | English, like the app. Money amounts **on** by default (a Settings switch). No alert kind of NT1 carries an amount: the switch comes with NT4's follow-ups, the first messages with one |
| 4 | Running with the app closed | 24/7 from the Windows sign-in, restarted within a minute when it falls: one task, `install-agents.ps1`, whose window gains "Always" (Settings › Agents, beside the existing window, the default); a "back up after a gap" message and a daily "alive" message, both on by default |
| 11 | Quiet hours, the daily cap | Quiet 00:00 to 07:00 (Settings › Dates' time zone): messages wait and go as one summary when they end (quiet time does not count toward the stale age). A daily cap of 50 messages (system messages not counted), one summary message when reached. An unsent message is stale after 6 hours |
| — | Which kinds ring Telegram by default | All of them (price, indicator, time, bell, % move, ORB, correlation break, Alert my plan, drawing); each alert has its own switch |
| — | Several firings in one check | One message per check, a line per firing (under Telegram's 4,096 characters, then "and N more") |

## Answers (2026-12-13, before NT2)
| # | Question | The user's answer |
|---|---|---|
| 5 | The watchers' scope | One symbol, a watchlist or the trading universe, **and** a nightly check of the research universe on daily bars. The research members' daily bars are already re-queued after each NYSE close (QB-D8), so nothing new downloads: at Settings' time (06:00, Settings > Dates' zone, NYSE trading days) the check waits until the members have the newest close (as QB5's `_caught_up`), then runs; a member whose bar is still older is left out and counted (LP9's stale rule). It needs the research universe loaded; it is not counted toward the cap |
| 6 | The firing | On the edge; again only after the rule was false on 3 closed bars in a row (Settings, 1 to 50); `every` (each edge) and a cooldown in bars as options. An undecided bar (a NaN the rule reads) neither fires nor counts as false |
| 9 | Where on screen | A Watchers tab in the Alerts panel; the editor in a wide dialog with LP9's group editor; each firing in the alerts' log |
| — | The rule | LP9's groups: AND, OR or XOR in each group, every group must pass, three-valued logic (the same `ScreenFilters` model) |
| — | Watch this screen | Now: a button on a saved screen opens the watcher editor filled (1D, its groups, its source) |
| — | LP9's fields | On 1D only (Watch this screen works one to one); on an intraday interval indicators, the price and values only, a field refused with the reason |
| — | The cap | 1,000 watcher × symbol pairs (Settings > Notifications); a save over it is refused with the count and how to fix it. A watchlist that grows past it later checks the symbols up to the cap and the watcher shows a note. Each watcher is also one of the 100 alerts |
| — | Templates | All four, on 1D: moving averages lined up (SMA or EMA 20 > 50 > 200, each above its value N = 5 bars ago), golden cross (SMA 50 crosses above SMA 200), a new 52-week high (the bar's high above the Donchian 252 upper band of the bar before) with RVOL 20 above 2, and the Keltner squeeze releasing (its squeeze output from 1 to 0) |
| — | The plan fields for NT4 | Wait for NT4 (no unread fields now) |
| — | Split | One round; the nightly research last, in its own commits |
| — | Not asked, as stated defaults | Regular session only (extended hours a switch on 1m to 30m, as the indicator alert); coins allowed; DT1's history a click away is left to NT5 (DT1 reads a drawing, a watcher has none) |

## Answers (2026-12-13, before NT3)
| # | Question | The user's answer |
|---|---|---|
| — | Split | One round (NT3 is not split into NT3a and NT3b) |
| — | Syntax | Shorthands and words: `sma(20)` = `sma(close, 20)`; `and`, `or`, `not` as words; a dot for an output (`bb(20, 2).upper`); parameters by position (the registry's order) or by name (`ma(20, ma_type="ema")`, the param's own name); an indicator with several outputs and no dot is an error listing its outputs |
| — | Where an expression is written | Both: a field inside the group editor's row, checked as it is typed by the backend (the column and the message; no second parser in TypeScript), and a button opening a full editor with completion |
| — | Which editors | The watchers and the screener (LP9's `ScreenOperand`); the strategies' rule editor (`Operand`, the backtests) does not change now |
| — | `rising(x, n)` | $x_t > x_{t-n}$, as NT2's "Moving averages lined up" template (the user's one line fires on the same bars, a test); `falling` the mirror |
| — | A boolean expression | A row may be one boolean expression (true, false or undecided, Kleene as LP9); a numeric expression may also be a side of an ordinary row |
| — | An expression as an indicator's source | No: named sources only (`close`, `hl2`...), as the registry takes them; `mean` and `std` smooth an expression |
| — | Time fields | Now (`hour`, `minute`, `weekday`, `month` from the `calendar` indicator); `hour` or `minute` on daily or longer bars is refused at the save, with the column |
| 8 | Strategies the user describes | Both, as needed: a Python file in `strategies/` by default; a built-in indicator with the full harness when it should serve the chart and the backtester too |
| — | A strategy watcher's signal | The user picks per watcher: long entry, short entry or both (long entry by default); "long entry rule met", never buy or sell; both on one bar are two lines of one message |
| — | A strategy's tail and lookahead check | An optional `SPEC["lookback"]`, else 5,000 bars (NT2's cap); the prefix lookahead check runs when the watcher is saved and when its file changes, not on every check |
| — | Limits | 500 characters, depth 20, 200 nodes, a composed look-back of at most 250 bars (so NT2's tail of 20 look-backs stays exact) |
| — | Days to the next event | Holidays and early closes only (the exchange calendar, published in advance: no lookahead, no network); earnings, dividends and the Bank of Israel wait for NT5, with the time each became known |
| — | A strategy that hangs or is slow | It runs in the alerts' thread; each run is timed, and a watcher whose one run passes the 5 s budget is paused with a note (as an error is) |
| — | The Expression indicator | Two indicators: "Expression" in its own pane and "Expression (on price)" on the price, each with a text field (or a saved expression); a boolean expression is drawn as 1 / 0 |
| — | Saved expressions inside expressions | Yes, bound when saved: `$trend` inside an expression; a watcher or a screen stores the expanded text, so a later edit of `trend` does not change it silently; a cycle is refused |

## Answers (2026-12-14, before NT4)
| # | Question | The user's answer |
|---|---|---|
| 7 | A price alert's entry | The next trade of the live feed after the firing (US stocks and ETFs); without a feed (TASE, coins, symbols past the stream's 30) the open of the next 1m bar. The exits are played on 1m bars |
| 7 | The plan's defaults (Settings, each watcher may change them) | Long, a horizon of 10 bars of the alert's interval (two weeks on 1D), no stop and no target (a plain fixed-window return, comparable with buy-and-hold and the random bar); the benchmark SPY for US symbols, `^TA125.TA` for TASE stocks, `BTC-USD` for coins (SPY for BTC itself) |
| 7 | The check-in delays | Trading time: 1h is an hour of the symbol's session (a firing at 15:30 New York checks in at 10:00 on the next session); 1d and 1w are the closes of the 1st and the 5th session after the firing, early closes included; coins around the clock |
| — | A rows watcher's exit condition | A choice per watcher in its plan: none (the default), when the rule turns false (on a closed bar, out at the next open; an undecided bar does not count), or an exit expression of NT3 |
| — | R without a stop | Not shown: the % return only; R and the hit rate against the target and the stop appear in the record only for a plan with a stop |
| — | A firing while its shadow trade is open | One at a time per watcher and symbol: a firing while it is open is logged and counted ("fired while open") but opens no trade, so the record's trades never overlap and its Wilson and bootstrap intervals hold (DT1's rule) |
| — | Which alerts take a plan | Watchers, price alerts and indicator alerts (an optional plan, off by default on the two); time, bell, % move, ORB, correlation break and drawing alerts take none; Alert my plan's three are a plan's exits, not entries |
| — | Watchers saved before NT4; firings before NT4 | A watcher without a plan follows Settings' default plan (its stored document does not change), and each watcher has a Follow-up switch. Firings before NT4 get no shadow trade: the plan would be chosen after the outcomes are known (hindsight) |
| — | The research universe's nightly watchers | Shadow trades and a record as any watcher, on the daily bars already loaded at night; their check-ins on screen only, Telegram gets their exit line only |
| — | The spread assumption without a measured spread | Per market, in Settings: half a spread a side of 0.02 % for US stocks and ETFs, 0.10 % for TASE, 0.05 % for coins; shown beside the trade |
| — | The money amount | For one unit, in the symbol's currency (e.g. +$4.90 on AAPL), behind the money switch (on by default) |
| — | After tax | Not shown: gross and net only, as the backtester |
| — | The record's interval of the mean | A short function beside `bootstrap_trades` in `app/backtest/evaluation.py`: the same resampling with replacement, Settings > Calculations' draws and seed, a percentile interval of the mean |
| — | Telegram's volume | As NT1: one message per check with a line per trade due, counted toward the daily cap, held to the summary in quiet hours; a Follow-up row in Settings > Notifications' Channels |
| — | Retention | Closed shadow trades are kept forever by default (Settings: Keep closed follow-ups, in days, 0 = forever); a deleted watcher's trades go with it. They live in a table of their own, not in the alerts' log of 200 |
| — | "I took it" | Opens the Journal's decision form filled from the shadow trade (the symbol, the side, the entry, the plan's stop, target and horizon); what is missing (a stop or a target without a plan, the confidence) is filled by hand. The decision is linked to the trade, and the two are shown side by side |
| — | Dividends and splits | The trade is played on unadjusted bars (real prices: the stored entry never moves); a split while it is open is adjusted by its ratio, and a dividend while it is open is added to the return as a payout (marked); the stop and the target are measured from the entry |
| — | Split | One round (NT4 is not split into NT4a and NT4b); commits in order: the snapshot, the engine and the record, the API, Telegram, the screen |
| — | Not asked, as stated defaults | The stop and the target in ATR (14, at the firing bar) or %; a short pays no borrow (as DT1); a stop and a target in one bar is the stop, a gap through a level fills at the open (the backtester's and DT1's walk); a strategy watcher's side from its `side` and its exit also from `long_exit` / `short_exit`; the record's minimum 20 (Settings); the place for NT5's research left empty until NT5 |

## Answers (2026-12-14, before NT5)
| # | Question | The user's answer |
|---|---|---|
| 9 | Where on screen | An **Events** tab in Research (beside Relations and Universe: the group picker, the research universe and the survivorship note are there); one of Settings' start tabs |
| — | Split | One round (NT5 is not split); commits in order: the snapshot, the engine and its statistics, the job and the API, the link to NT4, the screen, Watch this |
| — | Intervals | 1D on any set; 1h and 5m on the trading universe's and the watchlists' symbols (their intraday bars), where a time-of-day window is allowed; the research universe 1D only; `hour` / `minute` on 1D refused with the reason |
| — | When a calendar event is known | "Before" windows only for what is published in advance: holidays, early closes (the exchange calendar) and the Bank of Israel's decisions (the published schedule; its list starts in 2026, so its studies are "too few" for now). Earnings and dividends from the event on only: day 0 of an earnings report after the close is the next bar, before the open the same day; a dividend's day 0 is its ex date; a Bank of Israel decision (16:00 Israel time) enters at the next bar. No announcement date is stored, so nothing earlier is assumed |
| — | Overlapping windows | Episodes per horizon (G1's rule: an occurrence counts only more than h bars after the last counted one), and the tests on them; Newey-West on every bar shown beside as a check |
| — | Random times | Matched draws: the baseline is every bar of the same symbols, net, through DT1's walk; random times are draws (Settings > Calculations' draws and seed) of the same number of occurrences per symbol and year, and the result is the percentile of the real mean among them |
| — | Costs | As NT4: Settings > Backtests' commission and slippage, and half a spread a side per market (0.02 % US, 0.10 % TASE, 0.05 % coins; the measured spread where there is one); gross always shown beside |
| — | Side and hit | Long or short per study (long by default); a hit is a positive net return of the chosen side (NT4's win rate); no stop and no target: a fixed window with its MFE and MAE |
| — | The FDR family | A run may sweep one number of the condition (up to 10 values, e.g. RSI below 20 / 25 / 30); q over the whole run: (the whole set + each symbol) × horizons × values; every run recorded in the trial registry, and the screen shows how many conditions were already tried on the set, with a warning |
| — | Watch this | The horizon chosen on the screen (10 bars by default, as NT4): the plan is that side and horizon, no stop and no target; the expected range is the interval of the study's mean net return at that horizon; "the edge may have decayed" when the live record's interval (past the minimum of 20) does not overlap it |
| — | Saved studies | Saved by name only on Save (at most 50, deleted by hand); besides, a cache by the inputs' hash of the last 20 results (the oldest leaves first) |
| — | Calendar windows on a large set | From the events cache; the symbols without events are sent to the calendar refresher (`ask`, in the background at Yahoo's rate) and the result says "N symbols have no events yet"; a rerun completes them |
| — | Not asked, as stated defaults | Entry at the next bar's open after the occurrence (NT4's and DT1's, not G1's close-to-close; G1's Learn study is untouched); horizons 1, 5, 10, 21 bars (Settings > Quant); the minimum 20 occurrences (Settings > Quant, "too few" below it); clustering by date: each date's mean of the occurrences minus the baseline that date, the date series into `newey_west` and the stationary block bootstrap (`stationary_index`, Settings > Quant's block); by year and by G1's `regime` at the occurrence bar; the research universe point in time (an occurrence counts only while the symbol was a member) with the share of past members missing; one symbol's failure is a note, not a stop; a study of an earnings or dividend window cannot be watched in NT5 (NT3 has no such field; the button says why); a timing test on a research-universe-sized panel within a written budget on CI ubuntu |

## Answers (2026-12-14, before NT6)
| # | Question | The user's answer |
|---|---|---|
| 9 | Where on screen | A view of its own, **Watch board** (beside the screener: the whole width, Alt+Shift+8, one of Settings' start views); Alerts › Watchers gets an "Open the board" button |
| — | Distance in LP9's groups | AND by its farthest row, OR by its nearest, XOR none; the watcher by its farthest group; "N of M conditions met" always beside it |
| — | The common scale | % for every numeric row, $100\,(\text{threshold} - \text{value}) / \lvert\text{threshold}\rvert$ signed toward firing; ATR (14, the registry's `atr` on the bars the check already read, inside its budget) only when both sides are prices; sorting and AND/OR by the %; a threshold of 0, `sector`, `regime`, `in` and `eq` have no distance |
| — | NT3's expressions, Python strategies | A distance when the expression's top node is one comparison (`expr < number`, also a side of a row); a composite one (`and`/`or`) shows its state and value only; a strategy watcher shows its state only |
| — | Pause and mute | Per row (a symbol inside a watcher). Pause: the symbol is not checked, and a resume takes its state without firing (NT2's rule). Mute: Telegram only; the firing is still logged, toasted and opens its shadow trade. The whole watcher is still paused by its existing button |
| — | Price updates | Every 2 s, batched (one event with every row whose price changed); Settings › Notifications, 1 to 30 s. The indicator columns at each bar's close |
| — | A live distance | No: the state and the distance come from the last closed bar only; the live price and its age are a column of their own |
| — | No data rows | At the end of the table under every sort, each with its reason (no bars, a failed read, not checked yet); the state filter hides them |
| — | Columns and sort | Watcher, Symbol, State, Conditions (N of M), Distance (the deciding row's % and ATR), Last price and age, Feed, Last / Next check, Telegram; a row's arrow opens each condition's value and distance; columns can be hidden (kept per user); the default sort is closest to firing (the missing conditions first, then the distance) |
| — | After a restart | The rows' values and distances are kept in `app.db` (one write per check, no prices), so the first load is from the table within 200 ms; a deleted watcher's rows go with it |
| — | The research universe's watchers | On the same board, filtered by watcher; the last close and its age instead of a live price, feed "nightly"; they take no place in the stream |
| — | Split | One round; commits in order: the snapshot, the distance module, the service and its storage, the API and the SSE, the screen, the guide |
| — | Not asked, as stated defaults | "fired" = the last checked bar fired; "cooling down" = `cool > 0`; while disarmed "re-arms after N more false bars"; met / not met from the last decided verdict, an undecided bar (warm-up NaN) marked "warming up"; "no data" = no bars or a failed read; a cross row's distance is the gap to cross while on the wrong side, and "must cross back first" when already past; prices from one background subscription to the live feed while a board is open, after the alerts' own (never taking a price alert's place under the 30); feed live, polled (past the 30), delayed (no live feed: TASE, no keys), nightly; Telegram per row: the notifier's state (ok, quiet, off, error, not set up), "cap" when today's sent messages reached the cap, "muted" for a muted row, "off" when the watcher's Telegram channel is off; the SSE carries a sequence number and a boot id, a reconnect with an older or foreign id gets a snapshot, and a removed row has its own event |

## Answers (2026-12-14, before NT7)
| # | Question | The user's answer |
|---|---|---|
| 10 | When | Both: on demand from the screen, and a nightly run (a Settings switch, **off** by default) after the research universe's catch-up (Settings' time, NYSE trading days, as NT2's nightly check) |
| 10 | The candidate budget | 1,000 a run (Settings › Quant, 50 to 10,000). Discovery scores each candidate with a cheap statistic (no bootstrap); the full tests run on the survivors only, on the holdout. A larger budget raises N, so the FDR and the Deflated Sharpe get stricter |
| 10 | Claude | Yes, optional: a Goal field on the screen; empty, or no key, runs the plain space. Claude only narrows or steers the space inside the same templates and the same budget. Sent: the goal and the catalogue of templates and indicators. Never sent: a symbol, a date, a bar, a result or anything of the holdout |
| — | Split | One round (NT7 is not split into NT7a and NT7b) |
| — | The holdout | A field of its own in Settings › Quant, 30 % (10 % to 50 %), so a change of Settings › Calculations' backtest holdout does not move the agent's. An embargo of the horizon between discovery and holdout, so no discovery window's forward return reaches into the holdout |
| — | Sets | All of NT5's: one symbol, a watchlist, a group of ETFs, the trading universe and the research universe (with the survivorship note); a small set gets a warning that it is weak |
| — | Interval and horizons | 1D only; one horizon a run, chosen from NT5's `event_horizons` (10 by default, NT4's) |
| — | Templates | All five (an output against a level, against another output, a cross, a z-score of an expression, `rising` / `falling`) and time filters (weekday, month) |
| — | Where on screen | An **Agent** tab in Research beside Events: the run and its progress, the proposal cards, the log of what was dismissed and approved; one of Settings' start tabs |
| — | Side | Chosen per run, long by default (NT5's); the nightly run is long |
| — | A survivor | Every gate, on the holdout: Benjamini-Hochberg's q at most Settings › Quant's `fdr_q`, kept by Romano-Wolf's StepM, a positive net at double costs, and the same sign in most years; Hansen's SPA and the Deflated Sharpe shown on the card as evidence. Most runs will propose nothing, and that is a correct result |
| — | QB8 | Seeding from QB8's ranking features: yes (a switch per run), as conditions in the space |
| — | Telegram | A nightly run that proposes something sends one message ("N proposals"), counted toward the daily cap; a run with none is silent |
| — | Proposals a run | At most 5 (Settings › Quant, 1 to 20); further survivors are counted in the log, not proposed |
| — | Near-duplicates | Among the survivors, a rule whose firings mostly coincide with a better one's (above 70 %) is not proposed twice |
| — | Not asked, as stated defaults | **N accumulates** across runs on the same set, side and horizon: the Deflated Sharpe's N is every candidate ever tried there (the trial registry), BH's family on the holdout is every candidate ever sent to that holdout, and the card says how many runs have already looked at this holdout; the search receives only the discovery slice (the holdout is a separate call on the frozen list, and a test fails if the search reads it); discovery is cut into 4 purged folds (an embargo of the horizon between them) and a candidate needs the same sign in at least 3 of them; it is ranked by the date-clustered t of its edge over the baseline (NT5's: each date's mean of net minus that date's baseline, Newey-West); the 20 best of discovery (Settings › Quant) go to the holdout; the holdout's series for SPA and StepM is each date's edge (0 on a date without an occurrence), Settings › Quant's block and Settings › Calculations' draws and seed; costs and the entry are NT5's (the next bar's open, Settings › Backtests' commission and slippage, half a spread a side per market), and "double costs" doubles all three; episodes per horizon (G1's rule); stability by year, by symbol (the share of symbols with a positive edge) and by G1's regime; Approve makes a watcher on the run's set with the run's side and horizon, no stop and no target, its expected range the holdout's interval (NT5's Watch this); after approval the live record (past NT4's minimum of 20) is compared with the holdout's interval, and a record outside it is flagged for review on the card and in the watcher's follow-up record (amended in NT7: the board is not changed); Dismiss keeps the proposal in the log (it stays counted); a failed symbol is a note on its line, never a stop; the search runs in a worker process and never on the alerts' thread or the screen's path, with a timing test |

**Settled while building NT7 (ADR 0170):** the holdout's first day is set by the first run on a set, side and
horizon and kept (a later run searches only the bars before it, new days join the holdout), so a bar that judged a
finalist is never searched; Settings › Quant's share applies to that first run. Claude's narrowing keeps to the
templates checked. A budget under the space takes its singles from every template in turn. The flag after approval
shows on the proposal's card and in the watcher's follow-up record (NT4's); the board is not changed. The log is at
`GET /api/research/agent/log`.

## Answers (2026-12-14, before NT8)
| # | Question | The user's answer |
|---|---|---|
| — | Learn pages | Four new pages (`watchers`, `follow-up`, `event-study`, `research-agent`), `expression.md` extended to the whole language, and an index page "Notifications and watchers, page by page" (as `quant.md` and `day-trading.md`). One template, LP's (no Evidence or Decay: they describe the app's rules, not published studies), enforced by `test_learn_pages` |
| — | The guide's chapter | A new chapter `docs/guide/notifications.md` that walks the flow end to end and links to the sections where they are (`chart.md`, `research.md`, `settings.md`); nothing is moved, so no anchor, learn link or `controls.json` entry moves |
| — | A finding that moves a number | Every finding that moves no number is fixed (a test that fails first). Those that would move a pinned value (a snapshot, a golden) or a number on screen are collected and asked once, at the end of the review; what the user approves is fixed in NT8 (as LP11) |
| — | NT7's holdout | Approved: the first day is kept per set, side and horizon (ADR 0170) |
| — | The demo | One track in the order of the flow, without repeats (as LP11); each round's track (steps 1028 to 1110) moves as it is to `docs/history/handoff-log.md` |
| — | A real-data script | No (the demo covers a run on the user's data through the screens) |
| — | The review's depth | Claude alone, on the joins between the rounds and a fixed matrix (each round already had its high code review); `docs/NT_REVIEW.md` in QB_REVIEW's format |
| — | Mute (asked during the review, NT-4) | Mute silences everything: a muted board row sends no Telegram message at all, neither the firing nor its follow-up's check-ins and exit. The firing is still logged, and the follow-up still runs and shows in Follow-ups |
| — | NT5's snapshot (asked during the review, NT-5) | Approved: `test_nt5_unchanged` compares the study at `rtol=1e-12` (sums whose last bit moves), not bit for bit |
