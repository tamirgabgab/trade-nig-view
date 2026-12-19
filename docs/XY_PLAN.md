# Phase XY — Reports, classic indicators, Claude inside the interface, and my real portfolio (plan)

- Status: **done 2026-12-19.** Planned 2026-12-14; XY1 done 2026-12-17 (ADR 0172); XY2 and XY3 done 2026-12-17 in one session (ADR 0173); XY4 done 2026-12-17 (ADR 0175); XY5 and XY6 done 2026-12-17 in one session (ADR 0177); XY7 done 2026-12-17 (ADR 0179); XY8 and XY9 done 2026-12-18 in one session (ADR 0180); XY10 done 2026-12-18 (ADR 0183); XY11 done 2026-12-18 (ADR 0185); XY11b done 2026-12-18 (ADR 0187); XY12 done 2026-12-19 (ADR 0190); XY13 done 2026-12-19 (ADR 0191); XY14 and XY15 done 2026-12-19 in one session (ADR 0194); XY16 done 2026-12-19 (ADR 0197); XY17, the close, done 2026-12-19 (ADR 0198); XY18, two of its known limits, done 2026-12-19 (ADR 0201).
- Asked for by the user on 2026-12-14: research open-source projects like ChartLab, then build the ideas the user
  picked out of fifteen proposals (1, 2, 3, 4, 6, 7, 9, 13, 14 and 15), with two of them widened: the chat with Claude
  inside the interface (14), which answers questions about the interface and proposes changes to the watchers and
  the paper agents, and the real portfolio (15), split into sub-plans. The user named the phase "Phase XY".
- The proposals left out (5 a chart image kept with each decision, 8 seasonality, 10 volume profile, 11 shaded
  extended hours, 12 the fired alerts' count in the tab's title) stay outside the phase, unless the user adds them.
- The research behind the proposals: the READMEs and docs of QuantStats, backtesting.py, vectorbt, FreqUI and
  freqtrade, Jesse, StockSharp, TradeNote, Ghostfolio, Wealthfolio, Lightweight Charts' plugin examples, KLineChart,
  DXcharts, trading-vue, OpenBB, Fincept Terminal, OpenAlgo, TradingAgents and ai-hedge-fund, each idea checked
  against ChartLab's code so nothing built is proposed again.

## The ten picks, mapped to rounds
| # | The proposal | Source | Rounds |
|---|---|---|---|
| 1 | Drawdown periods (the five deepest: start, trough, recovery, days) and an underwater curve | QuantStats | XY1 |
| 4 | Rolling Sharpe, volatility and beta of a backtest (today only in Agents › Evaluation) | QuantStats | XY1 |
| 2 | Saved backtest runs, and two runs side by side | FreqUI | XY2 |
| 3 | A one-page report to print or save as PDF | QuantStats | XY3 |
| 7 | Columns to choose in the watchlist, from the screener's fields | FreqUI, Ghostfolio | XY4 |
| 6 | A daily note in the journal, on the Lessons' month calendar | TradeNote | XY4 |
| 9 | Ichimoku, Parabolic SAR, Aroon, CCI, MFI, Williams %R, ROC | KLineChart | XY5, XY6 |
| 13 | An MCP server over ChartLab's API | Jesse, Ghostfolio | XY7 |
| 14 | A chat with Claude beside the screen, which reads the app and proposes | OpenAlgo | XY8 to XY11 |
| 15 | My real portfolio, entered by hand: a ledger, performance, targets, tax | Ghostfolio, Wealthfolio | XY12 to XY16 |

## What ChartLab already has (built on, not rebuilt)
- **Backtest results:** `app/backtest/metrics.py` (`Metrics`, `TradeStats`), the results panel (`BacktestPanel.tsx`:
  Overview with the equity and the drawdowns, Performance, Trades), the net return by calendar month, and LP10's CSV.
- **Rolling statistics:** `app/agent/evaluate.py` and `agents/RollingSharpe.tsx` (the live accounts' evaluation).
- **The screener's fields:** `app/analysis/screen.py` (`FIELDS`: price and its age, change, gap, volume and its ratio,
  the 52-week distances, ATR %, the volatility's percentile, the regime, the sector), computed on the last closed bar.
- **The journal:** DT13's decisions, LP3's tags, LP4's Lessons with the month calendar (`JournalPanel.tsx`).
- **Claude:** one client (`app/assistant/claude.py`: models, efforts, one repair round, the estimated cost), six
  tasks in Settings › Claude (`ClaudeTaskId`), a monthly budget (`assistant/meter.py`), the keys check before a
  prompt goes, and the Anthropic row of Settings › Keys & privacy (`app/privacy.py`). No streaming and no tool use
  yet: the chat adds both.
- **The skills:** eighteen `.claude/skills/chartlab-*` over the app's API through the standard-library
  `chartlab_api.py` (declared endpoints, a write only with `--yes`, the screen's number format).
- **The research agent (NT7, ADR 0170):** a closed space of conditions, a holdout it never reads, the family test,
  survivors proposed as watchers; Claude narrows the space from a goal in words and never reads data.
- **The Planner's money code:** `planner/xirr.py`, `capital_gains.py`, `income_tax.py`, `tax_years.py`,
  `vehicles.py` (study and provident funds), the dollar rate of each day (`app/macro`).
- **Portfolio risk (QB2):** `analysis/covariance.py`, `portfolio_risk.py` (covariance, ERC, HRP, a portfolio's VaR).
- **Your trades on the chart (LP2):** `placeMarks` and `setEventMarks`, the journal's and the paper accounts' markers.

## Rules for every round
- **Nothing existing changes its numbers:** indicators, backtests, the journal, the Planner, the paper accounts. Ids,
  params and defaults stay; golden models untouched; a round that touches a shared path records a snapshot first.
- **One implementation:** a number on a new screen comes from the function that already computes it (the rolling
  Sharpe is `evaluate`'s, the money-weighted return is `xirr`'s, a tax is the Planner's), never a second formula.
- **Statistics honest as everywhere else:** every rate with its count and its interval; "too few" below the minimum.
- **Safety:** paper only for anything that trades. No broker API, no account or order endpoint, no credential. The
  real portfolio (XY12 to XY16) is a ledger the user types or imports from a file: it places nothing, and a
  rebalancing plan is a list to read. CLAUDE.md §10 gets an amendment for it in XY12, with an ADR.
- **Claude never acts alone:** a chat proposal is a card the user confirms, with Undo; no tool trades; what a tool
  returns (a headline, a note, a file's text) is data, never an instruction; the monthly budget and the keys check
  cover the chat as they cover every task.
- **The real portfolio is private by default:** no Claude tool (chat or MCP) reads it until the user turns on its
  switch in Settings › Keys & privacy (off at first; the user's answer).
- **No new dependency** unless the user approves it. Approved for this phase: the official `mcp` package, as an
  optional group the app itself does not need (the user's answer). The print report uses the browser's print (CSS).
- **Numbers on screen** only through `format()` / `app.display.fmt`; exports keep full precision.
- **The user guide follows the UI:** every control's line in `docs/guide`, its entry in `controls.json`, screenshots.
- **Performance:** a screen answers within 200 ms from cache; anything longer is a background job with progress and
  Stop; nothing new runs on the chart's render path per bar.
- `schema.ts` and `openapi.json` only through `./scripts/gen-api.sh`; an ADR per round whose design is new (the next
  free number at the push: a parallel session may take numbers).

## Rounds at a glance
**Model** (as Phase NT): Opus 5.5 for statistics whose correctness is hard to see on the screen, shared code, money
and tax, anything about secrets, privacy or what Claude may do; Sonnet 5.5 for work that follows a pattern the
project already has (a table screen, a settings section, print styles). **Join with:** rounds that can be built in one
session, because they touch the same code and together stay within one session's size.

| Round | Track | Theme | Size | Model | Needs | Join with |
|---|---|---|---|---|---|---|
| XY1 | A | The backtest report: drawdown periods, underwater, rolling Sharpe, volatility and beta | M | Opus 5.5, high | — | — |
| XY2 | A | Saved runs, and two runs side by side | M | Opus 5.5, high | — | XY3 |
| XY3 | A | A one-page report to print or save as PDF | S | Sonnet 5.5, medium | XY1 (XY2 optional) | XY2 |
| XY4 | A | Watchlist columns and the journal's daily note | M | Sonnet 5.5, high | — | — |
| XY5 | B | Ichimoku, Parabolic SAR, Aroon | M | Opus 5.5, high | — | XY6 |
| XY6 | B | CCI, MFI, Williams %R, ROC | M | Opus 5.5, high (Sonnet 5.5, high alone) | — | XY5 |
| XY7 | C | One tool catalogue over the API, and a read-only MCP server on it | M | Opus 5.5, high | — | — |
| XY8 | C | The chat panel: streaming answers, questions about the interface from the guide | M | Opus 5.5, high | — | XY9 |
| XY9 | C | The chat reads the app: XY7's tools and the screen's context | M | Opus 5.5, high | XY7, XY8 | XY8 |
| XY10 | C | The chat proposes on the chart: drawings, indicators, alerts, screens, a strategy draft | L | Opus 5.5, high | XY9 | — |
| XY11 | C | The chat and the bot: watchers and paper agents, through the existing gates | M | Opus 5.5, high | XY10 | — |
| XY11b | D | Find a Tel Aviv security by Yahoo's search and add it to the universe | M | Opus 5.5, high | — | — |
| XY12 | D | The ledger: accounts, transactions, CSV import, holdings, cost basis | L | Opus 5.5, high | — | — |
| XY13 | D | Value and performance: the daily value, TWR and MWR, shekels and dollars, price against the dollar | M | Opus 5.5, high | XY12 | — |
| XY14 | D | Allocation, targets and a rebalancing plan with its tax and fees | M | Opus 5.5, high | XY13 | XY15 |
| XY15 | D | Risk, income and tax by year | M | Opus 5.5, high | XY13 | XY14 |
| XY16 | D | The portfolio in the rest of the app: the chart, the Planner, net worth, Claude behind the switch | M | Opus 5.5, high | XY14, XY15 (XY9 for Claude) | — |
| XY17 | — | The close: a review of the phase, the guide, the learn pages, one combined demo | M | Opus 5.5, high | all | — |

### Sessions, with the joins (14 instead of 18)
| Session | Rounds | Why together, or why alone | Size |
|---|---|---|---|
| 1 | XY1 | New statistics on the results panel; XY3 prints them | M |
| 2 | XY2 + XY3 | Both about a run kept and shown again; the report prints a saved run too | M–L |
| 3 | XY4 | Two small features on two screens that need no other round | M |
| 4 | XY5 + XY6 | One harness for seven indicators; MFI, CCI and %R follow the pattern XY5 sets | L |
| 5 | XY7 | A new dependency and a safety test; the catalogue must be right before the chat uses it | M |
| 6 | XY8 + XY9 | The chat's loop is built once, with its tools: streaming and tool calls share one request path | L |
| 7 | XY10 | Proposals, Apply and Undo on the chart: the largest round of the chat | L |
| 8 | XY11 | The gates of NT7 and the paper agents: kept apart, so a skipped gate is easy to see | M |
| 8b | XY11b | The universe stops being only a fixed file: kept apart from the ledger, before it | M |
| 9 | XY12 | The ledger and the safety amendment: everything in track D stands on it | L |
| 10 | XY13 | TWR and MWR, each against a scalar model | M |
| 11 | XY14 + XY15 | Both read the holdings and the Planner's tax; one review covers the tax code once | L |
| 12 | XY16 | The portfolio across the app and the privacy switch | M |
| 13 | XY17 | The close | M |

Not joined, on purpose: XY1 with XY2 (two large changes to the same panel in one review), XY7 with XY8 (the MCP
server ships on its own, useful before the chat), XY10 with XY11 (a gate is the part not to rush), XY12 with XY13
(the ledger's lots must be settled before values are built on them).

The four tracks do not depend on each other (except XY16's Claude part), so they can run in parallel sessions.

## Rounds

### Track A — reports and everyday use

#### XY1 — The backtest report
- **Drawdown periods:** a table of the five deepest drawdowns of the equity (start, trough, recovery or "not yet",
  depth, days down and days to recover) and the underwater curve under the equity; the same for buy-and-hold beside it.
- **Rolling:** Sharpe, volatility and beta against the benchmark over a window (the window a setting), from the
  functions `agent/evaluate.py` already has; a window longer than the run says so.
- **Tests:** hand vectors for the periods (a drawdown that never recovers, two equal troughs, a flat equity), the
  rolling series against `evaluate`'s on the same returns, a snapshot that the existing metrics did not move.
- **Risks:** a period that straddles the run's end; intraday runs (days from sessions, not from bars).

#### XY2 — Saved runs, and two runs side by side
- **Saved:** each finished backtest kept in `app.db` (strategy, parameters, symbol, interval, window, costs, the
  code's hash, metrics, trades, the equity), listed by date, named, deleted with Undo, with a size limit.
- **Compare:** two runs side by side: the metrics with their differences, both equities on one chart, what differs in
  the parameters. A run on other bars (the cache grew) says so.
- **Tests:** round trip, the limit, a run whose strategy was deleted, the comparison's differences.
- **Risks:** storage growth (equity curves), the same run saved twice, the trial count of the Deflated Sharpe (a saved
  run is not a new trial).

#### XY3 — A one-page report
- **Print:** "Print report" on a backtest: the verdict card, the metrics, the equity with buy-and-hold, the drawdown
  periods, the months, the costs and the first trades on one page, through the browser's print (a print stylesheet);
  "Save as PDF" is the browser's. A saved run prints the same way.
- **Tests:** the print view's content (E2E with print media), numbers through `format()`.
- **Risks:** the chart canvas in print (a snapshot image), page breaks, the dark theme on paper.

#### XY4 — Watchlist columns and the journal's daily note
- **Columns:** a chooser on the watchlist's header: change %, volume against its 20-day mean, distance from the
  52-week high, ATR %, the regime and the rest of `FIELDS`; sortable; saved per watchlist. Values come from one
  request for the whole list, cached like the screener's, never per row.
- **Daily note:** a few lines per day, opened from the Lessons' month calendar and from a button beside the
  decisions; shown on the day's cell; in the journal's CSV as its own file; in `app.db`, so the backup holds it.
- **Tests:** the columns' request count, sorting with empty values last, the note's round trip and its CSV.
- **Risks:** a long watchlist (one batched request, a background refresh), a narrow side panel (horizontal scroll).

### Track B — indicators

#### XY5 — Ichimoku, Parabolic SAR, Aroon
- Each one a pure function with its registry entry, learn page and the full harness (hand vectors, a golden scalar
  loop, TA-Lib where it has one, hypothesis properties with `check_no_lookahead`).
- **Risks:** Ichimoku's spans are drawn shifted forward and the lagging span backward: the values stay causal and the
  shift is display only (as `pivots`' `display_shift`), blocked from rules where a shifted line would read the
  future; Parabolic SAR is recursive (a loop, stated in its docstring, with a written reason if it is not
  vectorised); the conventions (seeding, defaults) follow `TRADINGVIEW_RESEARCH.md §5`.

#### XY6 — CCI, MFI, Williams %R, ROC
- The same harness. **Risks:** MFI needs volume (a symbol without it gets the reason, never zeros); CCI's mean
  deviation and its constant 0.015; Williams %R's sign convention; ROC against the existing `momentum`.

### Track C — Claude inside the interface

#### XY7 — One tool catalogue and the MCP server
- **Catalogue:** each tool once: a name, a description, an input schema and one call of the app's own API (read
  only at first: quotes, a bars summary, an indicator's values, a backtest's result, the journal, alerts and
  watchers, the screener, the calendar, the paper accounts, the guide's pages). The skills' declared endpoints are
  the starting list. One catalogue serves the MCP server, the chat (XY9) and a test that every tool answers.
- **MCP:** a server on the official `mcp` package (stdio), started by a script, that talks only to
  `127.0.0.1:8000`; `scripts/install-mcp` writes Claude Desktop's config entry; numbers come back at full precision
  with the screen's format beside them.
- **Tests:** every tool against the app's `TestClient`, no tool outside the catalogue, no write tool, no host but
  the local one (a safety test like `test_alpaca_safety`).
- **Risks:** the package on the user's Windows (Smart App Control: `uv run python -m`), the app not running (one
  clear line), a tool's answer too long for a model's context (summaries, limits).

#### XY8 — The chat panel
- **Panel:** a rail button and a shortcut open a chat beside any view; answers stream; a conversation is kept in
  `app.db` (listed, renamed, deleted), stopped with a button; the model and effort are a new task in Settings ›
  Claude, counted in the monthly budget; Keys & privacy lists what a chat sends.
- **Questions about the interface:** answered from the guide (`docs/guide`) and the learn pages, with a link that
  opens the page at its section; "I do not know" when the guide does not say, never a guessed control.
- **Tests:** the stream (recorded responses, no network), the budget stop, the keys check, a guide answer's links
  resolve (`test_guide`'s map), the conversation's storage.
- **Risks:** streaming is new here (server-sent events through the proxy and the local-only middleware); the guide's
  size against the prompt (the chapters' index first, a chapter on request, prompt caching); cost shown per answer.

#### XY9 — The chat reads the app
- **Tools:** the chat calls XY7's catalogue; each call shows in the conversation ("read: AAPL 1D, the last backtest")
  and can be opened. **Context:** the active symbol, interval, indicators, the open tab and the selected drawing go
  with a question when the user leaves "this screen" on.
- **Tests:** the tool loop with recorded responses, a tool error shown and survived, a limit on calls per answer,
  the real portfolio's tools absent while its switch is off.
- **Risks:** injected text in a tool's result (a headline that says "ignore your instructions"): results are quoted
  as data, and no tool in this round changes anything.

#### XY10 — The chat proposes on the chart
- **Proposals as cards:** a level or a line (a drawing marked as Claude's, removed in one click or all at once), an
  indicator with its parameters, an alert, a screen's rows, a strategy draft (the existing translate), a page to
  open. Nothing is applied until the user clicks Apply; each apply is one undo step and says what it changed.
- **Tests:** every proposal kind validated by the same models the screen uses (a refused one shows its reason), Undo,
  a proposal for a symbol that is not on screen.
- **Risks:** a proposal that reads well and is wrong: the card shows the numbers it rests on and their source tool;
  drawings' anchors in bars (LP5's rule); twenty indicators at most.

#### XY11 — The chat and the bot
- **Watchers:** "find me a condition for…" starts NT7's research run (its space, holdout and family test) and the
  survivors arrive as watcher proposals; a watcher typed by Claude outside that run is marked untested.
- **Paper agents:** a proposal to change a paper agent (its strategy, limits or profile) is a card with the
  walk-forward and holdout result of the change beside the current one; applying it is the existing form's save, on
  paper only, written to the account's journal.
- **Tests:** a proposal cannot skip a gate (no card without its test's result), paper only (no account kind but
  paper), the journal line.
- **Risks:** many proposals in one conversation count as trials (the Deflated Sharpe's count grows with them).

### Track D — my real portfolio

#### XY11b — Find a Tel Aviv security (added 2026-12-18, the user's answer 3 before AB5)
- **Why here:** XY12 to XY15 value holdings from the bars, and a Tel Aviv security the user holds may not be one of
  the universe's symbols (AB4 added ten funds by hand). Out of Phase AB as an M of its own (AB4's answer 6).
- **What:** a search of Tel Aviv securities by Yahoo's search (name, number or ticker), its first and last bar, its
  unit (agorot read in shekels through `in_agorot`) and its unpriced days, and adding it to the universe, which today
  is a fixed file (`config/universe.toml`).
- **Asked before the round (2026-12-18):** the answers are in "Answers (2026-12-18, before XY11b)": kept in
  `app.db`, Tel Aviv shares and ETFs only, by an English name or ticker (Yahoo finds no TASE number), from the symbol
  search, a symbol as a synthetic one is (no whole-universe run), the group "Added" and a watchlist picked on Add, a
  removal refused while the symbol is used, the bond funds' opens still dropped (the card counts them).

#### XY12 — The ledger
- **Accounts and transactions:** accounts (a name, a currency, a kind: brokerage, study fund, provident fund, cash)
  and their transactions: buy, sell, dividend, deposit, withdrawal, fee, tax paid, a split (proposed from the
  corporate actions, confirmed by the user). Entered in a form or imported from a CSV with a column mapping and a
  preview; every import can be undone.
- **Holdings:** units, cost basis (first in, first out, the Planner's rule), the average cost, in the account's
  currency and in shekels at each day's rate; a symbol outside the universe is kept with the user's own prices.
- **The screen:** a page of its own on the rail, marked "real", apart from Agents' paper accounts.
- **Safety:** CLAUDE.md §10's amendment and an ADR: a ledger typed or imported from a file; no broker, no
  credential, no order; a test fails on any broker host or import.
- **Tests:** the lots (partial sells, a split between a buy and a sell, a sell of more than held refused), the CSV
  import's mapping and undo, the rates' days.
- **Risks:** brokers' CSV formats differ (a mapping the user saves, not a parser per broker); dividends net or gross;
  a transaction on a non-trading day.

#### XY13 — Value and performance
- **Value:** the portfolio's daily value from the bars (unadjusted prices, dividends as cash), per account and
  together, in shekels and in dollars.
- **Returns:** time-weighted (deposits neutralised) and money-weighted (`planner/xirr.py`), by period (YTD, 1Y, since
  the start), against a benchmark the user picks, and split into what the prices made and what the dollar's move
  made (as the paper accounts show).
- **Tests:** hand portfolios (a deposit mid-period, a dividend, a currency move with flat prices), TWR against a
  scalar model, MWR against `xirr`.
- **Risks:** a holding with no price that day (carried, flagged), a symbol's history shorter than the holding.

#### XY14 — Allocation, targets and rebalancing
- **Allocation:** by holding, asset type, sector, currency and account, with each one's weight.
- **Targets:** a target weight per holding or group; the drift from it; a rebalancing plan: either with new money
  only (no sale, no tax) or with sales, in whole units, each sale with its fee and its capital-gains tax from the
  Planner's engine, and the total cost of the plan. The plan is a list; nothing is sent anywhere.
- **Tests:** plans that reach the targets within a unit, the tax of each sale against `capital_gains`, a target that
  does not sum to 100 % refused.
- **Risks:** tax lots across accounts; the rate's day; a fund account whose money cannot move.

#### XY15 — Risk, income and tax by year
- **Risk:** QB2's covariance and VaR on the real weights, the largest positions' share, and plain rules that warn
  (one holding above a share, one currency above a share), each with its number.
- **Income and tax:** dividends received by month and year and the ones the calendar expects for the holdings;
  realised gains and losses by tax year with the estimated tax, losses set against gains as the Planner does. A
  summary to read, not a filing.
- **Tests:** the year's sums against the ledger, a loss carried within a year, the rules' thresholds.
- **Risks:** tax facts still read from secondary sources (the open item of Phase K): the screen says estimated.

#### XY16 — The portfolio in the rest of the app
- **The chart:** the real buys and sells as markers (LP2's layer, their own toggle, off for the paper accounts'
  default) and the average cost as a line. **The watchlist:** a "Holdings" list kept in step with the ledger.
- **The Planner:** a Market or Withdraw plan that starts from the actual holdings; **net worth:** the portfolio with
  the apartment and the mortgage of the Planner's scenario.
- **Claude:** the portfolio's read tools in the catalogue, absent until the switch in Keys & privacy is on; the
  chat then answers on the real holdings, and proposes nothing that trades.
- **Tests:** the switch (no portfolio tool, no portfolio text in a prompt while off), the markers, the plan's start.

### XY17 — The close
- One review of the phase at `high` over its commits and the seams between the tracks (the catalogue against the
  chat and the MCP server, the ledger against the Planner's tax, saved runs against the trial count); the guide
  against the screen; learn pages for the seven indicators, the report's statistics and the portfolio's returns, each
  worked example tested; one combined demo in the order of the screens; a script the user runs on real data.

## The user's answers (2026-12-14, while planning)
| # | Question | Answer |
|---|---|---|
| 1 | Which proposals | 1, 2, 3, 4, 6, 7, 9, 13, 14 and 15; 15 split into sub-plans; the chat (14) widened: questions about the interface and proposals to the bot |
| 2 | What "the bot" is (XY11) | Watchers and the paper agents, each through its existing gates, confirmed by the user |
| 3 | May Claude (chat and MCP) read the real portfolio | Only behind a switch in Settings › Keys & privacy, off at first |
| 4 | The MCP server | The official `mcp` package (a new dependency, approved), as an optional group |
| 5 | When | After NT8 |
| 6 | The name | Phase XY, rounds XY1 to XY17 |

## Answers (2026-12-17, before XY1)
| # | Question | Answer |
|---|---|---|
| 1 | Where the drawdown periods and the rolling charts go | One new tab of the results panel holds both (the table above, the three charts below); Overview's drawdown strip marks the periods |
| 2 | Which returns the rolling charts read | Session returns (the equity at each session's last bar), annualised by 252 sessions (365 for a coin), with Settings › Calculations' sigma and risk-free rate, as the headline Sharpe; Agents' function takes both, its defaults keeping Agents' numbers as they are |
| 3 | The rolling beta's benchmark | The symbol itself: the run's buy-and-hold on the same bars (no other data; Tel Aviv shares and coins too) |
| 4 | The window and the periods | A picker on the tab: 63, 126 or 252 sessions (63 at first, as Agents); the server returns all three, so the switch is instant; the table shows five periods |
| 5 | How a period's length is counted | Both: trading days in the table (the symbol's calendar), calendar days in each cell's tooltip |
| 6 | Buy-and-hold on the new tab | Yes, in both parts: its own periods table beside the strategy's, and its line on the Sharpe and volatility charts (its beta against itself is 1, not drawn) |
| 7 | The learn page | A new page, "Drawdowns and rolling statistics", on the LP template, its worked example checked by a test |

## Answers (2026-12-17, before XY2 and XY3)
Asked in Hebrew before any code of the two rounds, which run in one session.

| # | Question | Answer |
|---|---|---|
| 1 | When a backtest is saved | Every finished run goes into a Recent list on its own; **Keep** with a name keeps a run outside the cap, as Saved research |
| 2 | The cap | 50 Recent runs; a new run pushes out the oldest, without asking (kept runs are not counted) |
| 3 | Where the list and the comparison go | A Saved runs list in the Strategy tab's Backtest section (open, name, delete with Undo, pick two); the comparison opens as a Compare tab of the results panel |
| 4 | What a saved run holds | The whole response as it was (metrics, every trade, the full equities, the months, XY1's periods and rolling statistics), compressed with the standard library's zlib; reopening shows exactly what was seen, without running again |
| 5 | Which two runs compare | Any two, other symbols or capitals too: both equities as a cumulative % return on a shared time axis, the metrics with a difference column, and the settings that differ |
| 6 | The one-page report (XY3) | Everything: a header (symbol, interval, dates, strategy, costs), the key numbers against buy-and-hold, the equity with the drawdown strip, the Performance table, the 5 drawdown periods, the months, the first 10 trades, and XY1's rolling Sharpe and volatility; a second page is accepted |
| 7 | On paper | The SVG charts print as vectors (no image); the page is always dark on white, whatever the app's theme; A4 portrait |
| 8 | Where Print report is | In the results panel's header beside Download CSV, on every run tab, a saved run's too; it prints the report, not the tab |

## Answers (2026-12-17, before XY4)
Asked in Hebrew before any code of the round.

| # | Question | Answer |
|---|---|---|
| 1 | Which new columns are on at first | None: the watchlist looks as it does today until columns are picked, each list its own pick |
| 2 | The columns there already, and the fields that repeat them | Sparkline, Last, Chg and Chg% join the chooser, on at first (they can be hidden for room); `FIELDS`' `price` and `change_pct` are not offered, so two Chg% with different numbers (the forming bar's and the last closed one's) never show side by side |
| 3 | Sorting and the sections | Within each section: a header's click sorts up, a second down, a third back to the list's own order; empty values go last in each section; dragging is off while sorted, and the order set by dragging never changes |
| 4 | Is the sort kept | Yes, with the columns, per watchlist, in its document in `app.db` (after F5 and in the backup) |
| 5 | The daily note's tags | None: only text (LP3's tags count against decisions' R in Lessons, and a day's tag would not join that count) |
| 6 | The note's length | 2,000 characters, a field of a few lines that grows with its text |
| 7 | The month calendar | Every day is a button: a click picks the day (filters the decisions as before, when it has any) and opens its note below the calendar; a day with a note has a small mark, its first line in the tooltip |
| 8 | The button beside the decisions | **Day note** in the Decisions heading, beside the filters and the CSV: the day picked on the calendar, else today; shown also before any decision |

## Answers (2026-12-17, before XY5 and XY6)
Asked in Hebrew before any code of the two rounds, which run in one session. The defaults were shown first beside
TradingView's: all seven are the same (Ichimoku 9/26/52/26, SAR 0.02/0.02/0.2, Aroon 14, CCI 20 on hlc3, MFI 14 on
hlc3, %R 14, ROC 9), so no default was asked.

| # | Question | Answer |
|---|---|---|
| 1 | Which Ichimoku lines rules may read (rules, screener, watchers) | Tenkan, Kijun, the leading Span A and Span B as computed on the bar (drawn 25 bars ahead), and two outputs that are not drawn, Cloud A and Cloud B: the cloud under the bar (the spans of 25 bars before), so a simple rule says "close above the cloud". The Lagging Span (Chikou) is refused: drawn 25 bars back, it shows a price the bar it sits on did not know |
| 2 | The cloud past the last bar | Drawn, 25 bars ahead as TradingView: a primitive in `frontend/src/chart` (ADR), green where Span A is over Span B, red under |
| 3 | Parabolic SAR's look | Dots: a new line style in `ChartEngine` (a point on each bar, no line), open to any indicator |
| 4 | ROC against `momentum_12_1` | A separate indicator `roc`, in percent, TradingView's length 9; one function with the expressions' `pct(x, k)`; `momentum_12_1` unchanged |
| 5 | CCI's deviation | The mean absolute deviation and Lambert's 0.015, on hlc3, as TradingView and TA-Lib; a flat window (deviation 0) is NaN |
| 6 | CCI's moving average | On at first, as TradingView: SMA 5 of the CCI, its type (or None) and length in the settings |
| 7 | The levels | With the middle and the band shaded: CCI +100/0/−100, MFI 80/50/20, %R −20/−50/−80; ROC a 0 line; Aroon none |
| 8 | MFI on a symbol without volume | Its values are NaN (never zeros), and the legend says why, for every indicator that reads volume (no number changes) |

## Answers (2026-12-17, before XY7)
Asked in Hebrew before any code of the round. Checked first: `mcp` 2.3.0 is the current release (FastMCP is now
`MCPServer`; the low-level `Server` takes each tool's JSON schema as data); `POST /backtest`, `/setup-history` and
`/evaluate/luck` write a trial to `app.db`.

| # | Question | Answer |
|---|---|---|
| 1 | The first list of tools | About twelve core tools, as the plan names them: quotes, bars, an indicator's values, saved backtest runs, the journal, alerts and watchers, the screener's fields, the calendar, the news, the paper accounts, the guide and learn pages (with the watchlists); the skills' other endpoints join in XY9 if the chat needs them |
| 2 | Do the skills move onto the catalogue | No, they stay as they are (standard library, copied to `~/.claude/skills`); a test checks that the catalogue and the skills agree on what writes |
| 3 | How `mcp` is added | A separate dependency group `mcp`, pinned, which the app never imports; installed by `uv sync` so the tests run |
| 4 | What counts as read only | An explicit allowlist of endpoints, and `app.db` unchanged by every tool (its tables compared before and after); a POST that only computes may join, the three that write a trial do not, and a backtest's result is read from the saved runs |
| 5 | The guide and learn pages | As a tool only: the list of pages without a slug, one page with it |
| 6 | Size limits | A `limit` parameter with a default and a hard cap per tool (the newest rows first, and the answer says how many were cut); an answer over 100 KB is cut with a note |
| 7 | Numbers | The API's value at full precision, and beside it `display` as the screen writes it (`app.display.fmt` with Settings › Numbers and the symbol's tick, ADR 0105) |
| 8 | When ChartLab is not running | One line, as the skills: nothing is started |

## Answers (2026-12-18, before XY8 and XY9)
Asked in Hebrew before any code of the two rounds, which run in one session. Checked first: `anthropic` 2.14.0 is
installed (`client.beta.messages.stream`, its `close()`, `eager_input_streaming` on a tool, top-level `cache_control`);
Ctrl+K is the command palette and Ctrl+/ is free; the right sidebar's rail is on every view.

| # | Question | Answer |
|---|---|---|
| 1 | The chat's language | The language the user wrote in (Hebrew or English); each message is laid out by its own direction (`dir="auto"`: Hebrew right to left), the panel's controls stay English |
| 2 | How long conversations are kept | Up to 200; a new one past the cap deletes the oldest without asking; they are a table of `app.db`, so the daily backup holds them |
| 3 | The chat task's default model and effort | Claude Opus 5.5 at medium (as the other tasks), in Settings › Claude |
| 4 | Where the panel is, and its shortcut | A drawer on the right: a new tab of the right sidebar's rail, which pushes the view as the Watchlist does (floating on a narrow screen); Ctrl+/ |
| 5 | The "this screen" context | On at first, and kept: the open view, the symbol, the interval, the indicators with their parameters, the open tab and the selected drawing (its kind and anchors); a description, no data and no prices |
| 6 | The tool calls of one answer | Eight; the ninth gets an error result that says the limit is reached, Claude answers from what it read, and the conversation shows "Tool limit reached (8)" |
| 7 | How a tool call shows | A folded row ("read: AAPL 1D bars") that opens to its input and its answer as JSON; a failed call is marked red with its error line |
| 8 | Journal notes and paper accounts reaching Anthropic through the tools | No new switch: Keys & privacy's Anthropic row lists what a chat sends (the questions, the screen's context, the tools' answers, the journal and the paper accounts among them); every call shows in the conversation; the real portfolio stays behind its own switch (XY16) |

## Answers (2026-12-18, before XY10)
Asked in Hebrew before any code of the round (eight questions, then three that the design raised).

| # | Question | Answer |
|---|---|---|
| 1 | Which proposal kinds, and a split | All six in this round, no split: a level or a line, an indicator, an alert, a screen's rows, a strategy draft, a page to open |
| 2 | May a reversible proposal apply without a click | No: nothing applies until Apply is clicked, a drawing neither |
| 3 | How a drawing of Claude's is marked | A new field on the drawing (`author: "claude"`), drawn dashed with a small "Claude" label by its line (the colour stays the user's to change); "Remove Claude's drawings" works on the symbol on screen only, one undo step |
| 4 | A proposal for a symbol not on screen | A drawing's card has an "Open <symbol>" button (a plain symbol switch, its own undo step) and Apply opens once the symbol is on screen; an alert applies to its own symbol without a switch; an indicator belongs to the chart, not a symbol |
| 5 | What the card shows | What will change (one line), the numbers it rests on each with the tool it came from (a number no tool of the conversation returned is marked "not from a tool"), and Claude's reason in one line |
| 6 | Limits | Five proposals an answer (the sixth gets an error, as the tool limit); an indicator past twenty on the chart is refused with its reason, and Apply checks again |
| 7 | An alert's channel | The condition only: `telegram` stays null (its kind's default in Settings > Notifications), changed after Apply in the usual form |
| 8 | An invalid proposal | Both: a grey card with the reason and no Apply, and Claude gets the error and may fix it once; a second refusal tells it not to try again and to explain in words |
| 9 | A strategy draft | Rules only, written by the chat's Claude and checked as the translate checks its answer (`RulesStrategy` and the run); Apply opens it in the Strategy tab as "Use this strategy" does; no Python, no second call |
| 10 | Which alerts | Price, indicator and % move; no watcher (XY11's gate), no follow-up, no drawing alert (added from the drawing after Apply, as today) |
| 11 | Is opening a page an undo step | No: it changes nothing; the button is Open, as a link, and the card stays open |

## Answers (2026-12-18, before XY11)
Asked in Hebrew before any code of the round (eight questions, then two that the design raised). Checked first:
`anthropic` 2.14.0 has no deferred tool result (a `tool_use` is answered in the next user turn); a started paper
agent is frozen (`PUT /agents/{id}` is a 409, a change is a new agent) and a live account is only retired; the only
walk-forward and holdout returns of an agent are its saved models' records (`app.agent.record`) at its weights, which
ignore limits, capital and the profile; an NT7 run takes seconds on two symbols and minutes on a universe, one
`agent` job at a time (shared with the nightly run and Research > Agent).

| # | Question | Answer |
|---|---|---|
| 1 | Which parts of a paper agent the chat may propose to change | Its models and weights: a saved model swapped, added or removed (on the symbols it was validated on) and equal or fixed weights; not the limits, capital or profile (their change moves no walk-forward or holdout number) |
| 2 | A research run from the chat | In the background: the tool starts NT7's job and answers at once; the conversation shows a run card with the progress and Stop; when it ends its survivors appear in that card as watcher cards, and Claude gets the run's summary with the next question |
| 3 | Counting trials | Runs from the chat count as every NT7 run does (the trials and the holdout's ledger); an agent proposal is recorded among the trials of that agent (`agent-change`) on Apply, not by the tool (no tool writes); the card says how many variants were proposed for the agent and shows the Deflated Sharpe with that N |
| 4 | A watcher Claude typed outside a run | May be applied, marked untested: a grey "Untested: no research run" card; Apply makes the watcher through `AlertIn` with no `ResearchLink`, its title starting "Untested:" |
| 5 | What an agent's card shows | A table (out of sample and holdout: return, Sharpe, the deepest drawdown, days) of the current and the proposed, and one equity chart with both lines and the holdout's first day marked |
| 6 | Limits | One research run an answer and ten a day from the chat; one job at a time (shared with the nightly run and Research > Agent); three agent proposals an answer, within the five proposals |
| 7 | A live account (AG2) | Never changed: the proposal is a forward paper agent beside it (as AG5's Compare with, answer 86); the account runs on |
| 8 | Undo of an agent change | Apply creates the new agent and starts it; its journal's `start` row names the agent and the proposal it came from; Undo deletes it with its journal (as Delete does), Redo creates it again |
| 9 | Undo of a researched watcher | Deletes the watcher and sets NT7's proposal back to proposed (a new transition, also on Research > Agent); it stays counted, and Redo approves it again |
| 10 | A model with no record yet | The card is refused with "Computing the record: ask again in a few minutes", and the record's computing starts in the background as the Evaluation tab starts it (a cache written by its job, not by the tool) |

## Answers (2026-12-18, before XY11b)
Asked in Hebrew before any code of the round (eight questions). Checked first from this session against Yahoo's
search (`query2.finance.yahoo.com/v1/finance/search`, the call `yfinance.Search` 1.8.0 makes): an English name or a
ticker finds Tel Aviv securities (`Harel Sal`, `Tel Bond`, `Leumi`, `KSM-F74`, `TA-125`); a TASE security number
(`1146356`, KSM ETF TA-125) and Hebrew find nothing; results mix other exchanges and Tel Aviv indices (`765.TA`,
INDEX, in ILS). The chart's meta gives the unit: `ILA` (agorot) for a share or an ETF, `ILS` for an index;
`priceHint` is 2 for `HRL-F4.TA` too, so it cannot set the decimals: the closes can (whole agorot on `KSM-F74.TA`,
`LUMI.TA`, `TEVA.TA`; fractions of an agora on the bond funds `HRL-F4.TA` and `MTF-F115.TA`).

| # | Question | Answer |
|---|---|---|
| 1 | Where an added symbol is kept | `app.db`, a document table of its own (as the synthetic symbols), a migration by AB3's rule, in the daily backup; `config/universe.toml` stays as it is |
| 2 | Which securities may be added | Tel Aviv shares and ETFs only: exchange TLV, type EQUITY or ETF, a `.TA` symbol, quoted in agorot (`ILA`); not indices, not other exchanges |
| 3 | A search by TASE security number | An English name or ticker only (a Yahoo symbol may be pasted); the guide says a number finds nothing |
| 4 | Where in the interface | In the symbol search dialog: a search of Yahoo on an explicit action, a card for the picked result (its first and last bar, its unit, its unpriced days) and Add |
| 5 | What an added symbol takes part in | As a synthetic symbol: everywhere a symbol is typed (the chart, a watchlist, an alert, a backtest, a paper agent, XY12's ledger), and the backfill downloads its history; not the whole-universe runs (the universe screener, Relations, Ranking, the benchmark's options, the Default), so no existing number moves |
| 6 | Its group and watchlist | The group "Added"; Add offers a watchlist to put it in (the open one by default) or none |
| 7 | Removing an added symbol still in use | Refused, with the list of where it is used (watchlists, alerts, drawings, paper agents, pairs); unused, it is removed with Undo, and its bars stay in `bars.db` as any cache |
| 8 | A bond fund's open outside its range | Still dropped (`validate_bars` unchanged); the card shows how many bars are dropped beside the unpriced days; the change itself is still decided before XY12 |

## Answers (2026-12-19, before XY12)
Asked in Hebrew before any code of the round (twelve questions in three groups). Checked first: the Planner has no
function that returns each lot's cost; it has `capital_gains.first_in(units, sold)` (the units each lot gives up,
oldest first) and takes a lot's cost in proportion to the units sold (`tax_years.pieces`), and the ledger uses the
same two. `first_in` clips a sale larger than the lots without a word, so the oversell check runs before it. The
dollar rate of a day is the Bank of Israel's (`official_usd_ils`), the last one published on or before the day
(`FxSeries.on`). Yahoo's own actions (`YahooProvider.fetch_actions`) give a split's date and ratio without Alpaca.
No official description of an Israeli bank's or broker's export was found; `openpyxl` is not installed.

| # | Question | Answer |
|---|---|---|
| 1 | The study fund, provident fund and pension | A manual balance by date at first; any account may also hold securities (a self-managed provident fund, an IRA) as a brokerage does |
| 2 | The brokers' files | The user gives a masked sample (a header and a few rows, account numbers and amounts changed); it becomes a test fixture |
| 3 | Excel files | CSV only (saved from Excel as UTF-8 or Windows-1255); no new dependency; the guide says how to save |
| 4 | History before the first import | Opening lots (a transaction of its own: units, cost and the buy date of each lot, no cash), and a full history may be imported too |
| 5 | A dividend | Gross, with the tax withheld on the same row (0 by default); the cash received is the net |
| 6 | A buy's and a sell's commission | A field of the trade's row: added to a buy's cost, taken off a sell's proceeds (as the Planner, form 1325); the `fee` transaction is for the account's own fees |
| 7 | A sell of more than held, a transaction on a day without trading | The oversell is refused (a 422 in the form, an error row in the import, a deleted buy that would leave a later sell oversold); a day without trading is kept with a warning |
| 8 | A symbol outside the universe | Allowed, marked "no bars"; a `.TA` symbol not known links to Find a Tel Aviv security (XY11b); XY12 shows units and cost only, the user's own prices come with XY13 |
| 9 | A bond fund's open outside its range | The portfolio holds no bond fund: the question is closed, `validate_bars` unchanged |
| 10 | The shekel rate of a dollar transaction | The Bank of Israel's representative rate of the trade day (the last published on or before it); a value date may be kept on the row and does not enter the computation |
| 11 | The currency | Per transaction (ILS or USD), the account's currency for display; cash is held per currency, and a currency conversion is a transaction kind of its own |
| 12 | Undo of an import a later hand-entered sell rests on | Refused (a 409 naming the transactions that depend on it); the saved column mapping is not part of the undo |

## Answers (2026-12-19, before XY13)
Asked in Hebrew before any code of the round (fourteen questions in four groups). The user added a request first: a
study fund, an investment provident fund or a model portfolio may be described by a basket of securities, so its
value moves every day with their prices between the balances the fund reports. Checked first: the bars' `close` is
split-adjusted (`auto_adjust=False`; `adj_close` adds the dividends), so a holding's units before a split the ledger
records are scaled by its later ratios; `planner/xirr.py` is the money-weighted return; the paper accounts split a
profit into the trading and the dollar's move with `agent.accounts.parts`; the Planner takes a yearly management fee
`μ` as `1 − (1 − μ)^(1/12)` a month and a deposit fee off each deposit; `^SP500TR` and `^TA125.TA` are in the universe.

| # | Question | Answer |
|---|---|---|
| 1 | How a basket is described | Weights in percent per security (and cash), summing to 100; a fund that tracks one index is one security at 100% |
| 2 | A new real balance | Every balance re-anchors the value; between balances the basket moves it; the gap at each anchor is shown |
| 3 | The basket's weights over time | Fixed weights, rebalanced daily: the day's return is the weighted mean of the members' returns |
| 4 | Which accounts may have a basket | The funds with a manual balance, and a model portfolio with no real money, marked Model and out of the real totals |
| 5 | The management fee | Both: a yearly percent of the balance (taken daily) and a percent of each deposit |
| 6 | Deposits between balances | A deposit transaction adds to the value on its day and is an external flow |
| 7 | The gap at an anchor | The return of the anchor's day, shown per anchor in percent (how well the basket tracks the fund) |
| 8 | The default benchmark | S&P 500 Total Return (`^SP500TR`); any symbol can be picked |
| 9 | Prices of a symbol outside the universe | Typed by date in a form; carried between rows and flagged; with none, the holding counts at its cost, flagged |
| 10 | How a period's return is shown | Cumulative, and also yearly for a period longer than a year; the money-weighted return is yearly by nature |
| 11 | The screen | A Performance tab on the Portfolio page with a chart of the value and the returns |
| 12 | A holding bought before its first bar | At its cost until the first bar, flagged; that day takes the return since the buy |
| 13 | An account with securities and a manual balance | The securities decide the value; a balance is a check, shown beside the computed value with the gap |
| 14 | A dollar member in a shekel fund's basket | A hedged share per basket (0% by default: the member's shekel return with all of the dollar's move) |

## Answers (2026-12-19, before XY14 and XY15)
Asked in Hebrew before any code of the two rounds, which run in one session (eighteen questions in five groups: the
twelve of the request and six the code raised). Checked first: `book._sell` takes the lots first in, first out but
returns no sold pieces, so the tax by year needs it to report them (a shared path: a snapshot first);
`capital_gains.taxable` and `settle` are the tax, `CpiPath` (the monthly CPI of `app/macro`) indexes a shekel lot and
the Bank of Israel rate a dollar one, as the Planner's `TaxBase.LAW`; QB2's VaR runs on a daily or a weekly grid
(`covariance.grid`), so a month would be a second formula and was not offered; the calendar keeps each dividend's ex
date and amount, and its refresher asks for symbols in no watchlist.

| # | Question | Answer |
|---|---|---|
| 1 | Targets per holding or per group | By one dimension the user picks: holding, asset type, sector, currency or account |
| 2 | Is cash a target line | Yes: cash is a line that counts in the 100% |
| 3 | Study, provident and pension funds in the plan | In the allocation and the targets (a fund with a basket by its basket), with no trade in them: the plan moves the brokerage accounts so the whole portfolio nears the targets |
| 4 | Which account trades | New money goes to the account picked in the plan, and the buys are there; sales from any account in the sale order (6); money never moves between accounts; a shekel-dollar conversion is a line of the plan |
| 5 | The fee | A minimum plus a percent, `max(min, pct x amount)`, per account (the side table `ledger_account_terms`, so the accounts table is unchanged), in the trade's currency |
| 6 | The smallest trade | Both conditions: at least ₪1,000 and a fee of at most 1% of it, both settable; a dropped trade's drift stays on the screen |
| 7 | The sale order across accounts | The lowest tax first: an exempt account, then the account whose first-in sale gives a loss or the least tax per shekel sold, the reason beside each sale; within an account the lots go first in, first out |
| 8 | The plan's modes | Both, with a switch: New money only (buys, no sale, no tax) and With sales, each with the amount of new money |
| 9 | The tax base | Both, picked in Settings: by the law (CPI for a shekel security, the Bank of Israel rate for a dollar one, with `capital_gains.taxable`'s caps) by default, or nominal |
| 10 | Exempt accounts | By the account's kind (study fund, provident fund, investment provident fund and pension exempt; brokerage and cash not), with a Tax exempt flag per account that overrides it (in `ledger_account_terms` too) |
| 11 | A loss carried from before the ledger | One manual field: a shekel amount and the year it enters, carried forward from there as any carried loss |
| 12 | The tax withheld on a dividend | By its currency: in shekels all Israeli; in dollars the withheld tax is foreign and Israel's part is what is missing up to 25% (usually 0) |
| 13 | Warnings and thresholds | Five: a holding above 20%, a currency above 70%, a sector above 40%, a holding whose component VaR is above 30% of the VaR, and the five largest holdings above 60% of the portfolio; all thresholds settable |
| 14 | VaR's level, horizon and method | 95% a day, Normal and filtered historical simulation side by side as QB2, on a 252-day window; the level settable |
| 15 | The risk's weights | In shekels: everything counts (a dollar security with the dollar's move, a fund with a basket by its basket, shekel cash as a riskless asset, dollar cash moving with the dollar); a Model portfolio out |
| 16 | Expected dividends | Only what the calendar knows (announced: ex date and amount), times the units held; no estimate |
| 17 | The screen | Three new tabs: Allocation (with the targets and the plan), Risk (with the warnings), Income & tax |
| 18 | Where the settings live | A new Portfolio section in Settings (thresholds, the smallest trade, the VaR level, the tax base); the fee and the exempt flag in each account's dialog; the carried loss on the Income & tax tab |
| 19 | One set of targets or one per dimension | One set per dimension, one of them active; within a group a buy or a sale is split by the group's holdings' current weights; cash is a group of its own (in the currency dimension, inside its currency) |
| 20 | A symbol with no type or sector | The asset type from the universe's `type`, the sector from its `sector`; anything missing goes to "Unclassified", with no editing |

## Answers (2026-12-19, before XY16)
Asked in Hebrew before any code of the round.

| # | Question | Answer |
|---|---|---|
| 1 | Whose trades the chart marks | A toggle per real account (a Model portfolio out), in the chart's settings |
| 2 | The average cost line | One line per account that holds the symbol, with its name: the first-in-first-out cost of the units held today, in the symbol's currency |
| 3 | The real trades' marks at first | On; the paper accounts' marks stay off by default |
| 4 | The "Holdings" watchlist | One list per account, read-only, kept in step with the ledger |
| 5 | A Market plan from the portfolio | Today's value as a one-off deposit on the first day, the mix the holdings by weight (a symbol with no bars left out, with a warning); everything editable in the form afterwards |
| 6 | A Withdraw plan from the portfolio | The capital is today's value and the cost share the real cost of the lots over the value, so the tax on the withdrawals reads the real gain; the mix from the holdings as in Market |
| 7 | Which accounts a plan starts from | The accounts the user picks; at first the accounts of securities are picked, not the exempt funds whose tax differs |
| 8 | Where net worth shows | On the Portfolio page: the portfolio today and over time with the apartment and the mortgage's balance of the Planner's saved scenario |
| 9 | The switch | One switch in Settings › Keys & privacy, off at first, for the chat, the MCP server and the skills; while off the portfolio's tools do not exist in any of them |
| 10 | The tools while it is on | Every read: holdings, value and returns, allocation against the targets, risk, income and tax by year, and the rebalancing plan (computed, nothing written) |
| 11 | The transactions themselves | Readable too: a tool lists the ledger's transactions, without their notes |
| 12 | Proposals on the ledger | None: the chat reads and explains, and proposes no change to the ledger, the targets or the portfolio's settings |

## Answers (2026-12-19, before XY17)
Asked in Hebrew before any work of the round. Checked first: the seven indicators (XY5, XY6) already have learn pages
with tested worked examples (`test_xy5_learn_examples.py`), and so do the report's statistics
(`drawdowns-rolling.md`) and the money-weighted return (`xirr.md`); the portfolio's returns, risk and tax have none.

| # | Question | Answer |
|---|---|---|
| 1 | The phase's review | One `code-review` at high per track (A reports, B indicators, C Claude, D the portfolio), and one of the seams the plan names (the catalogue against the chat and the MCP server, the ledger against the Planner's tax, saved runs against the trial count); each finding fixed with a test |
| 2 | The learn pages | Two new, with worked examples tested in pytest: `portfolio-returns` (TWR, MWR, the prices against the dollar, a basket anchored at a balance) and `portfolio-risk-tax` (component VaR, the warnings, the year's set-offs, the first-in-first-out cost); the guide links to them |
| 3 | The combined demo | One list in the order of the screens that replaces the rounds' steps; the rounds' steps move to `docs/history`; it goes under "דמו שממתין לסוף" (UT9 is still open) |
| 4 | The script on real data | `scripts/xy_real_run.py`, ChartLab running: every catalogue tool against the API, the seven indicators on real bars against TA-Lib, a saved run reopened, and the user's own ledger (performance, allocation, risk, tax); reads only, writes `data/xy-real-run.txt` (not in git) |
| 5 | The known limits left by the rounds | Written down and left: in the guide, in the close's ADR, and as later items in the ROADMAP |
| 6 | The guide's screenshots | Only those that no longer match the screen, after guide-coverage and a read of the XY chapters against the screen |

## Answers (2026-12-19, before XY18)
XY18 was added after the close, at the user's request: the three known limits XY17 left (ADR 0198), each with the
options laid out.

| # | Question | Answer |
|---|---|---|
| 1 | A research run started while its answer is stopped | Shield the research proposal's check from the Stop: it finishes, the card and its tool result are kept, then the answer stops |
| 2 | A weekly or monthly run's drawdown before 1990 | Count the trading days by the same symbol's daily bars from the cache; with none for a period, by weekdays (`np.busday_count`) |
| 3 | PSAR's lookback by its factors | Left as a documented limit |
| 4 | How the round is recorded | XY18 in the ROADMAP and this plan with a new ADR; ADR 0198 points to it; new demo steps in HANDOFF |

## Questions still open (each asked before its round)
- None (XY18 answered above).
