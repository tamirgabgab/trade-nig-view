# ChartLab Architecture

> Status: reflects the code on 2026-12-01 (Phases 1–4, H, J, K and A done; Review 3 in progress; Phase E's sector
> universe, backfill queue and sector research I and II in). Design changes require an ADR in [`docs/adr/`](adr/) (index: [`adr/README.md`](adr/README.md)). The
> full, authoritative endpoint list is the generated OpenAPI schema (§4), not this document.

## 1. Goals that drive the design

1. **One indicator implementation** (Python) used by the chart, the learn pages and their labs, strategy rules and
   Python strategies, the backtester and, later, the paper agent (P5).
2. **No lookahead anywhere**: every computation can be truncated at a cursor `until`, and the result at bar `k` equals
   the result computed on `bars[:k+1]`. Strategy signals and backtests obey the same rule.
3. **Correctness is testable**: every number on screen comes from a pure, tested function.
4. **The chart library is replaceable**: all `lightweight-charts` calls live behind `ChartEngine`.
5. **Works offline and in tests without network**: committed fixtures + `OFFLINE=1`; API keys (Alpaca, Tiingo,
   Anthropic) are optional and each feature that needs one is off without it.
6. **Windows-first developer experience**: PowerShell scripts, `uv`, no native build steps.

## 2. Components

```mermaid
flowchart LR
  subgraph Browser["Frontend (React 19 + TS + Vite)"]
    UI["components/<br/>shell · side-panel tabs · Strategy tab · results panel · dialogs · learn drawer"]
    Plan2["planner/<br/>Market · Home · Compare · Withdraw (lazy)"]
    Store["Zustand stores (store/)"]
    Query["TanStack Query<br/>server-state cache"]
    Engine["ChartEngine<br/>(only module importing lightweight-charts)"]
    Draw["DrawingManager<br/>series/pane primitives"]
    API["api/ client<br/>(typed from OpenAPI)"]
    UI <--> Store
    Plan2 <--> Store
    UI --> Query --> API
    Plan2 --> Query
    Store --> Engine
    Draw --> Engine
    Store <--> Draw
  end

  subgraph Backend["Backend (FastAPI, Python 3.13)"]
    Routes["api/: 36 routers under /api<br/>(§4)"]
    BarSvc["data/BarService<br/>cache · providers · validate · adjust · resample · truncate(until)"]
    Cache["data/cache<br/>SQLite bars.db (bars, spread)"]
    Prov["data/providers<br/>Yahoo · Tiingo · Alpaca · Fixtures · Synthetic"]
    Live["data/live<br/>LiveFeeds (IEX + crypto streams)"]
    Spread["data/spread_*<br/>spread from SIP quotes"]
    Macro["macro/<br/>Bank of Israel series"]
    Plan["planner/<br/>market account · mortgage · apartment · scenarios · study · worlds · withdrawals"]
    Ind["indicators/<br/>pure functions + registry"]
    Ana["analysis/<br/>gaps · forecast · volatility · trade plan · risk · regime · lab"]
    BT["backtest/<br/>profiles · signals · engine · metrics · evaluation · research · leaderboard"]
    Asst["assistant/<br/>Claude: rules from text, ideas, families"]
    Store2["storage/<br/>SQLite app.db (documents)"]
    Routes --> BarSvc --> Cache
    BarSvc --> Prov
    BarSvc --> Live
    Routes --> Spread --> Cache
    Routes --> Ind
    Routes --> Ana
    Routes --> BT
    Routes --> Plan
    Routes --> Macro
    Routes --> Asst
    Routes --> Store2
    Ana --> Ind
    BT --> Ind
    BT --> Ana
    BT --> Spread
    Plan --> BarSvc
    Plan --> Macro
    Prov --> Macro
  end

  subgraph Future["Later phase"]
    Agent["P5 Paper agent<br/>(replay cursor + backtester)"]
  end

  API -->|HTTP JSON, SSE| Routes
  Prov -->|HTTPS, throttled| Internet[(Yahoo · Tiingo · Alpaca market data)]
  Live -->|WebSocket| Stream[(Alpaca IEX stream)]
  Macro -->|HTTPS| BoI[(Bank of Israel SDMX)]
  Asst -->|HTTPS, on request| Claude[(Anthropic API)]
  Strat["strategies/*.py<br/>(repo root)"] --> BT
  Agent --> BT
```

Routers load bars through `BarService` and hand them to the pure layers (indicators, analysis, backtest), which never
fetch data themselves. The arrow from the providers to `macro/` is the synthetic provider: a dwelling-price symbol
reads its index from `MacroService` (ADR 0032).

### Repository layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI app (`app/`), `config/universe.toml` (the curated symbol universe, ADR 0064), `fixtures/` (offline CSV snapshots, macro series), `tests/` (`unit`, `api`, `golden`, `property`, `fixtures`) |
| `strategies/` | The user's Python strategies, one file each (`SPEC` + `signals(bars, params, ind)`), in git; contract in [`strategies/README.md`](../strategies/README.md) (ADR 0036) |
| `frontend/` | React app (`src/`), Playwright E2E (`e2e/`, an axe accessibility scan among them, ADR 0063) |
| `docs/` | Roadmap, plans, this file, `adr/`, learn pages (`indicators/`; Phase QB's 18 share one template, `tests/unit/test_learn_pages.py`, ADR 0157) and the user guide (`guide/`: chapters, `img/`, `controls.json`), both served by `/api/learn` |
| `scripts/` | Setup, dev, test, lint, update, gen-api (`.ps1` + `.sh`); fixtures and macro snapshots; the intraday collector and its scheduler; Alpaca keys, probe and recordings (the user's machine only); `check_native.py` (Smart App Control), `check_universe.py` |
| `.github/workflows/ci.yml` | A push to `main` with code (ADR 0174; a push of documents only skips it, ADR 0209): static gates and the script checks, the frontend's tests and build, pytest in 6 shards (`tests/shards.py`, `tests/durations.json`), each on ubuntu and windows; E2E (Playwright, Chromium) on ubuntu in two jobs (`walkthroughs`: demos, guide, accessibility; `screens`: the rest, ADR 0276) and a subset on windows. Nightly and by hand: every E2E spec on windows, coverage with the indicator scoreboard artifact, the random Hypothesis search and the time budgets, each failure an issue |
| `.github/workflows/docs.yml` | A push to `main` that changes Markdown or `docs/` (ADR 0209): `scripts/check_links.py`, every relative link and picture names a file, on ubuntu with the runner's Python |

### Backend modules (`backend/app/`)

| Module | Responsibility |
|---|---|
| `main.py` | App factory `create_app(settings)`: CORS, two middlewares (the local-only Host/Origin check, or the phone's door on its own port, and the JSON number range, §10), problem+json handlers, the services on `app.state`, the 43 routers under `/api`, and a lifespan that stops the background jobs and closes `app.db` and the Claude client on shutdown (ADR 0056) |
| `config.py` | `Settings` (pydantic-settings) from env / repo-root `.env`: `OFFLINE`, `CHARTLAB_DATA_DIR`, `CHARTLAB_CORS_ORIGINS`, `CHARTLAB_ALLOWED_HOSTS`, `DATA_PROVIDERS` (default `yahoo,tiingo`), the Tiingo, Alpaca and Anthropic keys (`SecretStr`), the universe, fixtures, learn, guide and strategies paths, `refresh_ttl_s`, `macro_ttl_s` |
| `errors.py` | `ChartLabError` (status + `code`) and the RFC 9457 handlers (§9) |
| `phone/` | The phone's way in (PH1, ADR 0320): `pairing.py` (the code, the phones and their hashed keys), `door.py` (the refusals and the list of reads) and `page/` (the page that asks for the code) |
| `openapi_export.py` | Writes the OpenAPI schema to `frontend/src/api/openapi.json` (ADR 0008) |
| `api/` | Thin routers: parse/validate, call services, map to response models (§4). `deps.py` gives routers the services and holds the limits `LARGEST` (1e15) and `MEMORY` (2 GB); `trials.py` records the trials of each set of rules (ADR 0047), not a router |
| `models/` | `BarFrame` (column arrays), `Interval` and the base intervals (`bars.py`), `SymbolInfo` (`symbols.py`), pydantic documents for drawings, layouts, watchlists and synthetic definitions |
| `data/providers/` | `DataProvider` protocol (`base.py`) and `yahoo.py` (the only module importing yfinance), `tiingo.py`, `alpaca.py` (SIP intraday bars, trades, quotes and corporate actions over plain HTTP, data only; ADR 0040, 0042), `fixtures.py`, `synthetic.py` (asked directly by `BarService` for `SYN:` symbols, uncached, ADR 0031); `alpaca_stream.py` is the protocol of Alpaca's IEX trade stream (ADR 0060) |
| `data/` orchestration (`bar_service.py`, `resample.py`, `sessions.py`, `trading_calendar.py`, `validate.py`, `adjust.py`, `ratelimit.py`, `universe.py`) | cache → provider → validate; per request: truncate(`until`) → adjust → resample (session-anchored for intraday) → transform → window(`before`, `limit`). Extended hours as separate series (ADR 0045); exchange calendars (NYSE via `exchange_calendars`, Tel Aviv by weekdays; XTAE's sessions only count a daily series' open days with no bar for the Data quality card, ADR 0178). `universe.py` resolves the curated file, then the Tel Aviv securities added from Yahoo (`app.db`, ADR 0187), then the synthetic symbols; `symbols` stays the curated list every whole-universe run reads, `downloaded()` adds the added ones for the backfill |
| `data/seconds.py`, `data/trade_rules.py` | Bars to the second built from SIP trades with the trade-condition rules learned from Alpaca's own 1m bars (ADR 0052) |
| `data/quotes.py`, `data/spread_service.py`, `data/spread_profile.py`, `data/quote_rules.py`, `data/cache/spread_cache.py` | The bid-ask spread from SIP quotes: per-second sums for the spread pane, and the spread by time of day sampled by a background worker (ADR 0055); `backtest/measured.py` charges it to fills (ADR 0061) |
| `data/live.py` | `LiveFeed` (ADR 0060): one websocket per `Venue` (IEX: 30 symbols trade by trade, the rest from a 5 s snapshot; crypto, ADR 0070: each coin's quote midpoint), each symbol's last price and the bars of the newest minutes, which `BarService` lays over the provisional tail; `LiveFeeds` routes a page's symbols to the IEX or the crypto feed and packs their sequence numbers. Nothing is stored |
| `data/corporate_actions.py` | Alpaca's corporate actions compared with Yahoo's dividends and splits, once a day per symbol; a disagreement is shown, never corrected (ADR 0061) |
| `data/scoreboard.py` | Alpaca's bars against Yahoo's on the bars both have (ADR 0042, 0045) |
| `data/collect.py` | `python -m app.data.collect`: refreshes the daily bars of every watchlist symbol and the 1m, 5m and 1h series Alpaca does not keep (the scheduled collector); `--backfill` extends Alpaca series back toward 2016 (ADR 0017, 0042, 0066) |
| `data/order_flow.py`, `data/flow_service.py`, `data/cache/flow_cache.py` | Order flow (ADR 0072): each price-setting trade a buy or a sell against the quote in force (Lee-Ready, the tick test at the midpoint), by A2a's and A2b's own rules; per-minute sums of the marked symbols' recent sessions, downloaded by the backfill queue in five-minute chunks; `BarFrame.flow` gives a bar its buy, sell and unclassified volume, `NaN` where not downloaded |
| `data/auctions.py`, `data/auction_service.py`, `data/cache/auction_cache.py` | Official auctions (ADR 0077): each session's official open and close at its listing exchange, split-adjusted, downloaded by the backfill queue a year a job back to 2016 for every US stock and ETF; `BarFrame.auction` gives a bar the official open and close it opens and closes at (dividend-adjusted with the bars), for the auction fills and the Auction Volume indicator |
| `data/halts.py`, `data/halt_feed.py`, `data/cache/halt_cache.py` | Trading halts (ADR 0078): Alpaca's delayed-SIP statuses of the universe's US symbols on a connection of their own while the app runs, each halt and resumption stored with the prices around it; `BarFrame.halt` says where a halt froze a bar, held its close or jumped inside it, for the engine's no-fill rule |
| `data/news.py`, `data/news_service.py`, `data/cache/news_cache.py` | News (ADR 0080): Alpaca's headlines of every US stock and ETF, downloaded by the backfill queue a year a job back to 2015 (the newest year first) and polled every five minutes while the app runs; each headline counted in the bar whose close first follows it, `NaN` where its window was not downloaded (`BarFrame.news`), for the News indicator, the marks, the News tab and the event study |
| `data/research.py` | The research universe (ADR 0148): the S&P 500's members since 2016 with their stays in the index (`config/research`, refreshed by `scripts/research-universe`), renames joined, `on(day)` point in time, the load order round-robin over the sectors, and the 90% coverage rule against reused tickers; the backfill's research lane loads their daily bars after Sectors › Universe › Load, with Alpaca's adjusted daily bars when no provider has them |
| `api/relations_run.py`, `analysis/relations.py`, `analysis/breaks.py`, `analysis/factors.py` | The relationships lab (QB5, ADR 0149): the panel from the bars cache, the Marchenko-Pastur denoised matrix, clusters and MST, the correlation breaks against a split-conformal range with BH, factor exposure with Newey-West; the run in a spawned process pool as a Planner job, stored with `computed_at` and its inputs' hash (`relations.npz` and a summary in `app.db`), and a thread that starts it after a close once the stocks' bars have it |
| `api/ranking_run.py`, `analysis/ranking.py`, `agent/ranking_board.py` | The ranking across stocks (QB8, ADR 0155): the point-in-time panel streamed from the bars cache, four features' rank-IC by horizon with Newey-West and BH, quantiles net of costs, the trials; the composite, each candidate's DT11 odds with the regime sources, the Ledoit-Wolf limit, DT4 and DT5 (shown only); a Planner job in a spawned worker, stored in `app.db` with its hashes and each night's board for the forward record, and a nightly thread |
| `data/alerts.py` | Alerts (ADR 0082): a price crossing a level, or a rule-editor condition on the chart's indicators at a bar's close (`last_closed`), checked by one thread while the app runs (live trades of a streamed US symbol, else the newest 1m close); the alerts, their state and the last 200 firings are one document in `app.db`. LP5 (ADR 0154): a drawing's line or zone (`app.analysis.drawing_line`), read at each check and on each save of the drawings (`follow`). QB5's correlation break in a watchlist (`BreakCheck`) remembers a broken stock only while it is in the watchlist (QB9) |
| `analysis/follow_up.py`, `data/follow_ups.py`, `storage/follow_ups.py` | Follow-ups (ADR 0167): a paper shadow trade per firing of a watcher (or a price or indicator alert with a plan), entered at the next bar's open (a price alert: the next trade) and played by DT1's walk to its stop, target, horizon or exit condition; replayed from its frozen entry inside the alerts check's budget; check-ins and exits through NT1's outbox; each alert's record (bootstrap and Wilson intervals, buy-and-hold, DT1's random bar); the trades in `app.db`'s `follow_ups` table |
| `api/event_research.py`, `analysis/event_research.py` | Event studies (ADR 0168): X as a watcher's condition (`watch.verdicts`, `watch.step`), a time window as expression rows, a window around an event from when it was known; the job reads the bars (adjusted for dividends; research: cached daily bars, point in time), the study in a spawned worker (episodes, the edge over each symbol's baseline, a date-clustered ratio bootstrap, Newey-West, random times, QB3's FDR over the run's family); kept by a hash of every input, saved in `app.db`'s `event_studies`; Watch this makes a watcher with a follow-up and a `ResearchLink` |
| `analysis/agent_space.py`, `analysis/agent_search.py`, `api/agent.py`, `assistant/agent_goal.py` | The research agent (ADR 0170): the closed space of NT3 atoms and its candidates; the discovery search (episodes, purged folds, double costs) and the holdout's judgement (BH over the ledger, StepM, SPA, the Deflated Sharpe with the trials' N) in a spawned worker fed through a Manager's queue and event; the holdout's first day kept in the ledger of each set, side and horizon; runs, proposals and ledgers in `app.db`'s `agent_runs`; Approve makes a watcher with a follow-up and a `ResearchLink`; Claude's goal-to-space step; a nightly thread |
| `analysis/board.py`, `analysis/missing.py`, `data/board.py`, `api/board.py` | The live board (ADR 0169, 0219): each watcher × symbol's row read off the check's own arrays (`board.read_rule`; ATR 14 for price rows, cached by the bars read), an expression's gates opened into their parts, each distance in its own units, in σ and in ATR, and what the rule still needs with the condition that blocks (`missing.need`, on the rule as one tree), N of M and its state; written at the end of a check for watchers still active (`AlertService._flush_board`) to `app.db`'s `watch_board`; `BoardService` numbers every change (rows, removals, prices, Telegram) for the server-sent events and reads the live prices (ranked after the pages' and the alerts') while a board is open |
| `analysis/lanes.py`, `api/lanes.py` | The Logic analyzer (ADR 0221): a watcher's rule or an expression on every bar as 0/1 lanes, read off `watch.verdicts`' arrays and `board.read_rule`'s conditions, and its firings from `watch.step`, with what it swallowed and why; the user's buses put in their lanes' place (ADR 0224); the bars it fired on over the whole history, for Find (ADR 0258) |
| `analysis/plane.py`, `api/plane.py` | The phase plane (ADR 0227): the numbers a watcher's rule or an expression compares (the same values are one number), and the region of two of them where the rule is true with its other conditions held as on the last bar, worked out on a grid by the language's own evaluation and the rule's gates |
| `analysis/schematic.py`, `api/schematic.py` | The gate schematic (ADR 0233): a watcher's rule or an expression cut into blocks and pins, each block with its places in the text and its own part's value on a window of bars, all from one run of the whole; a draft of an expression being edited, with its empty pins and its loose parts |
| `analysis/schematic_edit.py`, `analysis/blocks.py` | A drawn expression changed (ADR 0237): one change to a draft's blocks, and its texts written again from them; the blocks that can be added, each a text with empty pins, their parameters and what each can become |
| `models/machines.py`, `analysis/machine.py`, `analysis/machine_watch.py` | A watcher's state machine (ADR 0240): the states as they are saved and what makes them whole; the run over closed bars (cancel, rows, limit, one step a bar) with what it remembers, from the first bar on which every way it could have gone has come together; a watcher's check of it, its message and its row on the Watch board |
| `analysis/machine_history.py`, `api/machines.py` | A state machine over the history (ADR 0243): one run on a symbol's closed bars, kept by a hash of what it read, and cut into a window's states and steps, the Logic analyzer's lane, and the counts of each state, each row, the cancel and the limits; what followed each state's entries, a job on the Event study's engine (`EventResearch`) on one symbol or on all of the watcher's, recorded among the set's trials |
| `data/backfill.py` | The backfill queue: one job at a time (asked daily bars, every symbol's daily bars, corporate-actions checks, the official auctions, the news, then intraday bars back to 2016), resumable by the cache's coverage, behind a lock file; `python -m app.data.backfill` runs it without the app (ADR 0066, 0077) |
| `notify/telegram.py`, `notify/service.py` | Telegram (ADR 0162): the only Bot API client (`getMe`, `sendMessage`, and `getUpdates` in the setup command only), its log redaction, and the `Notifier`: the outbox in `app.db` (one row per firing, `alert:<seq>`, handed over by `AlertService` in one transaction), one message per check, retries until stale, unconfirmed never resent, quiet hours, the daily cap, the gap and alive messages |
| `storage/backtest_runs.py`, `api/backtest_runs.py` | Saved backtest runs (XY2, ADR 0173): every finished `POST /backtest` (not a replay's cut) in `app.db`'s `backtest_runs` table, its request, a summary and the response as JSON compressed with zlib, returned as saved (not validated again); keyed by a hash of the request and the response; the newest 50 Recent runs within 100 MB, kept runs outside them; a delete marks the row for an hour (Undo) |
| `data/synthetic.py`, `data/synthetic_returns.py`, `data/synthetic_shuffle.py`, `data/pairs.py`, `storage/synthetic.py` | Synthetic symbols (ADR 0031 to 0034, 0158): definitions in `app.db` (a lab scenario, a dwelling price index, a parametric symbol, a shuffled copy of a market symbol, a pair of two market symbols), attached to the `Universe` (`with_extra`) so every `resolve` sees them; hourly bars that aggregate to each kind's daily bars; a pair (`SymbolInfo.legs`) is built by `BarService` from its legs' `get_bars` (adjusted and cut as asked), an inner join on time, a shekel leg in dollars at the rate before each bar's day; `get_bars(positive=True)` refuses a spread with a bar at or below zero (`pair_not_positive`), the chart, the indicators and the alerts pass False; a pair's sessions follow its first leg's calendar (`SymbolInfo.calendar`, read by `calendar_for`; `never_closes` for sessions, `always_open` for the data and the live feed, ADR 0164) |
| `data/cache/` | `BarCache` (SQLite `bars.db`) and its coverage bookkeeping (ADR 0005), a series read as one row (ADR 0292: never row by row, `sqlite3` waits for the GIL at each); `SpreadCache` in the same file |
| `indicators/` | One file per indicator (pure function) + `registry.py` (spec dataclasses, param validation; `on_common_bars`, a benchmark read on the periods both symbols have, ADR 0159) + `catalog.py` (the 55 registered specs) + `benchmark.py` (the benchmark param of beta, correlation and relative strength, ADR 0152) + `ma.py` (`MA_TYPES` dispatcher) + `core.py` (sources, filters and rolling primitives) |
| `analysis/` | Filter response (`response.py`), Heikin Ashi (`transforms.py`), gaps (`gaps.py`); the learn lab: synthetic scenarios (`synthetic.py`), rule conditions (`conditions.py`), event studies (`events.py`); the Phase 3 engines: OHLC forecast (`forecast.py`, ADR 0010), volatility (`volatility.py`, ADR 0011; the realized variance of the 5m bars and its HAR-RV forecast, `realized.py`, ADR 0071), trade plan (`trade_plan.py`, ADR 0012), the news event study (`news_study.py`, the excess return over SPY around the unusual news days, ADR 0080), VaR/ES (`risk.py`, ADR 0013), market regime (`regime.py`, ADR 0014); the meta-label filter's two models, a Bayesian logistic regression and a P-spline logistic GAM with REML penalties (`meta_models.py`, ADR 0097); sector research (`sectors.py`: period returns, two calendars on their common days, relative strength and its trend, ADR 0067; correlation of log returns, the rotation formula, breadth and the advance/decline line, ADR 0068) |
| `macro/` | Bank of Israel series (USD/ILS, CPI, dwelling prices, rates): `boi.py` (the only module talking to the BoI SDMX API), `fixtures.py` (offline), `series.py`, `service.py` (`MacroService` + `MacroCache` in `bars.db`); ADR 0018 |
| `planner/` | The Home-vs-Market planner (Phase H) and withdrawals (Phase J), pure arithmetic on arrays: deposits, fills inside a bar (`fills.py`, precomputed `fill_table.npz`), the market account, inflation, mortgage tracks, the apartment, two-option scenarios, rolling-history study, simulated worlds (`paths.py`), risk metrics, explanation, tax presets, withdrawals and their many-realization study, XIRR; `data.py`/`home_data.py`/`scenario_data.py` load the inputs (ADR 0019 to 0030, 0035); the tax by year as the law takes it (`capital_gains.py` with each rule's source, `tax_years.py`) and the study fund and provident fund beside the account (`vehicles.py`, ADR 0096); both phases on every realization, the switch handing over parts (`retire.py`), and worlds spliced onto history (`paths.py`, ADR 0099); employee equity: its rules with their official documents (`equity_rules.py`), the year's income tax (`income_tax.py`), the ESPP and RSU lots linked to the dollar or the CPI (`equity_lots.py`) and their worlds (`equity_worlds.py`) (ADR 0106, 0113, 0116, 0275); a mortgage repaid early: the loan after it, the fee by the 2002 order and the return from which investing wins (`prepay.py`), on a rate that stays or drawn ones (`prepay_data.py`), with the Bank of Israel's average rates (`average_rates.py`, `config/mortgage_rates`), and lots held already, whose tax a repayment brings forward (ADR 0300, 0301), and the same repayment from every start in history (`prepay_history.py`, ADR 0302) |
| `hindsight/` | The most a group of stocks could have left had the best decisions been known (Phase MX, ADR 0279 to 0289), pure arithmetic on `planner`'s `AssetData`: the dates one may decide on (`dates.py`), every purchase and sale net of its costs and tax (`legs.py`), the route by dynamic programming and its bound (`route.py`), the same route run day by day with units, lots and a tax year, which checks the search (`replay.py`), its final numbers (`summary.py`), the days a graph is drawn from and the net profit between deposits or by period (`line.py`), and an equal split to set it against (`split.py`). The limits (MX4): `search.py` picks a method for the ones that are on and refuses those that clash; `split.py` splits a purchase or follows a standing order, `account.py` counts switches, `subset.py` picks a few stocks, `free.py` the days, `kept.py` keeps a range on every switch day, `mix.py` runs fixed weights and finds the best, all on every stock's legs (`table.py`). `compare.py` (MX5) runs the plan again with one thing changed: the ladder of what was known, the rhythms and months, each input left out, and the ways to deposit one sum. `timing.py` (MX6) picks the best days to deposit, and `periods.py` runs the plan from other starts and for other lengths. `known.py` (MX7) runs ways that do not see the future and random routes, and `repeat.py` asks whether a winner goes on winning. It knows the future, so a test fails if anything but its own tab imports it |
| `backtest/` | Phase 4: trader profiles (`profiles.py`), the strategy model (`strategy.py`, rules or a Python file loaded by `python_loader.py` from `strategies/`), causal signals with context intervals (`signals.py`; ADR 0036, 0038), the engine (`engine.py`, `runs.py`, `metrics.py`, ADR 0037), sizing and costs (`sizing.py`, `market.py`, `measured.py`; ADR 0046, 0061), honest evaluation (`evaluation.py`, ADR 0047), research in depth (`research.py`, ADR 0041), the ideas' hold-out (`holdout.py`, ADR 0043), the watchlist portfolio and what each sleeve added to it (`portfolio.py`, ADR 0048, 0069), the leaderboard's families and walk (`families.py`, `leaderboard.py`; ADR 0050, 0051), the interest idle cash earns (`cash.py`) and a model's symbols as one account judged by its role (`account.py`; ADR 0259), one account of many assets by trend (`trend_portfolio.py`, ADR 0261), a row's robustness check (`passport.py`, ADR 0262), built-in examples |
| `agent/` | Phase 5's paper agent (AG0, ADR 0086): the definition and its hash (`definition.py`), the append-only journal table (`journal.py`), the run to a cursor: the engine on each sleeve and `portfolio.combine` for the account, nothing of its own (`runner.py`), or a trend portfolio's plan (`trend.py`, BT4, ADR 0264); each profile's board of order tickets from what a sleeve leaves at the cursor (`recommend.py`, AG1b, ADR 0089); a live account's clock, pauses and shekels (`accounts.py`) and `AgentService`, the thread that runs the accounts and the boards on the real clock and makes their notes (`service.py`, AG2, ADR 0090); the reconciliation of a forward agent's journal against a run on the final data, its fills against SIP's quotes and auctions and its limit orders against the tape (`reconcile.py`, AG3, ADR 0092); weights, limits and the kill switch (`definition.py`, `runner.py`, `accounts.LIMITS`; the gates in `backtest/portfolio.admit`, AG4, ADR 0094); a model's record and the evaluation of a forward record against its band (`record.py`, `evaluate.py`, AG5, ADR 0095); the meta-label filter on a model's trades (`meta_filter.py`, AG6, ADR 0097); Claude's Why and reviews live in `assistant/` and `api/` (AG7, ADR 0098). Paper only: no broker adapter, no order sent anywhere |
| `assistant/` | Claude (Anthropic SDK, only when `ANTHROPIC_API_KEY` is set): the system prompt (`prompt.py`), a described strategy turned into rules (`translate.py`, ADR 0039), ideas toward a goal on in-sample results only (`ideas.py`, ADR 0043), strategy families for a leaderboard (`families.py`, ADR 0051); `claude.py` holds the call, its errors, one repair round and the cost estimate |
| `tools/` | Claude's read-only tools over the app's own API (XY7, ADR 0179): `catalog.py` defines each tool once (name, description, input model, one endpoint, limits, number kinds) and `call` sends its one request through an injected `send`, writing `display` beside the numbers with `app.display.fmt`; `http.py` is that `send` to 127.0.0.1:8000 with no proxy; `mcp_server.py` serves exactly the catalogue over stdio (the only module importing the `mcp` package, which the app never imports). The chat (XY9, ADR 0180) uses the same catalogue in-process |
| `assistant/chat.py`, `api/chat.py`, `storage/conversations.py`, `learn_links.py` | The chat (XY8 and XY9, ADR 0180): `chat.py` streams each round with `AsyncAnthropic.beta.messages.stream` (adaptive thinking, `drop_block`, the fallbacks, cache breakpoints on the frozen system prompt and the history), runs Claude's tool calls through `catalog.call` with an in-process `Send` (`httpx2.ASGITransport` on the app), quotes each answer inside `<tool_data>` after `guard`, and meters every round once (a stopped one from its snapshot); `api/chat.py` checks the key, the budget and a busy conversation before the first byte, runs the answer as a task feeding a queue that becomes server-sent events (`start`, `text`, `tool_call`, `tool_result`, `cost`, `error`, `done`), and Stop cancels the task; `conversations.py` keeps the newest 200 in `app.db`'s `chat_conversations` (schema version 2), the messages as sent (append-only, thinking blocks included) and as shown, zlib JSON, a delete undoable for an hour; `learn_links.py` holds the guide's heading anchors and checks an answer's `learn:` links. XY10 (ADR 0183) adds `assistant/proposals.py`: the six proposal tools and their checks, the cards (`ChatProposal`) and the evidence check; XY11 (ADR 0185) three more (a research run, an untested watcher, an agent variant) and `agent/variant.py`, the variant's records against the agent's |
| `storage/` | SQLite `app.db`: `DocumentStore` (named JSON documents, one table per kind, optimistic revisions, `migrate()` per schema version), `DrawingsRepository`, `SyntheticSymbols` (§8 lists the stores) |
| `storage/schema.py`, `storage/backup.py` | `app.db`'s schema version (AB3, ADR 0176): `PRAGMA user_version`, ordered `MIGRATIONS`, `ensure()` before any store opens the file (`create_app`, `settings_live.started`) in one `BEGIN IMMEDIATE` transaction that is also the lock; a backup before an upgrade, a newer file refused naming the commit in `schema_log`; the backups (ADR 0091) and `rollback`, which pins the code to the commit that opened the pre-upgrade backup and then puts the file back (the code moved back if it cannot, AB5) |

### Frontend modules (`frontend/src/`)

| Module | Responsibility |
|---|---|
| `main.tsx`, `App.tsx` | Entry and shell: top toolbar, drawing toolbar, chart workspace (one to four charts, ADR 0085), right sidebar, bottom bar, the backtest results panel under the chart when open (ADR 0044), and the planner, lazy-loaded over the chart, which stays mounted (ADR 0062). The chart mounts with its first visit too, or when something on a page asks for its bars (`store/chartLoad.ts`, ADR 0292) |
| `api/` | `client.ts` (fetch + problem+json → `ApiError`), the generated `openapi.json` and `schema.ts` (ADR 0008), and one module per API area with its TanStack Query hooks; `live.ts` reads the `/api/live` event stream |
| `chart/` | `ChartEngine` (create/destroy chart, panes, series, scale modes, crosshair and pointer events, time conversion, compare lines, watermark, zoom box), `theme.ts` (canvas colours from the CSS tokens); primitives and helpers: `drawingLayer`, `alertLines` (the active price alerts, dragged through `DrawingManager`'s `PaneGrip`, ADR 0251), `cursorLayer` (the cursors A and B, a `PaneGrip` too), `barsByTime` (the bar that holds a time; an earlier period's bars and their scaled values, ADR 0260), `gapLayer`, `replayLayer`, `forecastLayer`, `tradeLayer` (a backtest's trades), `laneLayer` (the Logic analyzer's lanes, in a pane of their own), `signalMarkers`, `backgroundLayer`, `bandFill`, `timeZone`, `visibleRange`, `seriesData`, `chartTypes`, `rafLatest`; `syncTime` (bars and visible ranges of charts of other intervals and markets on one UTC clock, ADR 0085). The canvas is transparent over a DOM `ChartBackdrop` (ADR 0015) |
| (indicators) | No folder of its own: `components/IndicatorsDialog`, `IndicatorLegend`, `IndicatorSettingsPanel` (generated from the registry `params` schema), `useChartIndicators`, `indicatorActions`; `api/indicators.ts`; `store/indicatorStore.ts` |
| `drawings/` | Pure TS, unit-tested: `anchors`, `fib`, `geometry`, `manager` (`DrawingManager`: tools, eraser, zoom box), `measure`, `returnStats`, `patterns` (XABCD/ABCD ratios), `iconPaths`, `render`, `shapes` (hit-testing), `snap`, `types`. Tool definitions live in `components/drawingTools.ts`; properties UI = `DrawingFloatToolbar`, `DrawingSettingsPanel`, `FibLevelsTable` (ADR 0004, 0016) |
| `components/` | Shell: `TopToolbar`, `DrawingToolbar`, `ChartWorkspace` (the grid of `ChartArea`s, the toast and the learn drawer; `chartSync` shares the crosshair and the time span, `ChartLayoutMenu` picks the grid and the syncs; ADR 0085), `ChartArea`/`ChartView`, `BottomBar`, `ReplayBar` (with `PracticeControls`, ADR 0049), `SymbolSearchDialog`, `SyntheticSymbolDialog`, `CommandPalette`, `LayoutMenu`, `SettingsDialog`, `ChartBackdrop`. `RightSidebar` tabs: Watchlist (the symbol card, the list or its heatmap; live prices through `useLivePrices`, state in the bottom bar's `LiveBadge`), Object tree, Data window, Gaps, Statistics, Forecast, Volatility, Trade plan, Risk, Regime, Strategy (lazy) and Data quality (series, Yahoo scoreboard, corporate actions, spread by time of day; ADR 0045). The Strategy tab: editor, Claude assistant, signals, backtest (with research), Evaluate, watchlist run and screener, the Research area with ideas, the leaderboard, saved research. `BacktestPanel` shows the results under the chart. `LearnDrawer` (lazy: `LearnPage` renders Markdown + KaTeX, ADR 0009; `lab/` holds the live widgets) |
| `markets/` | `MarketsPage` (the full-window Markets view): `IndexTiles`, `MarketMap` (the shared `research/SectorTreemap`), `Movers`, `BreadthCard`, `NewsCard`, `MacroCard`; `api/markets.ts` merges the live prices (`liveTick`) and finds each market's day (`marketDay`) (ADR 0084) |
| `research/` | `ResearchPage` (the full-window Research view): the sectors' returns heatmap, the sector map (a squarified treemap, `components/treemap.ts`, drawn by `SectorTreemap`), relative strength, correlation matrix, rotation map with its player and breadth, on one `LineChart`; the survivorship warning (ADR 0067, 0068, 0083); the Universe tab (ADR 0148) |
| `agents/` | `AgentsPage` (the full-window Agents view): `Recommendations` (a profile's board, `TicketView` and `ticketText`), `Accounts` (the four profiles' live accounts and the portfolios, `AccountDetail`, `StartAccountPanel`, ADR 0090; `ReconciliationTab`, ADR 0092; `StartPortfolioPanel`, `RiskCard`, `LimitsFields`, `WeightingFields`, ADR 0094; `EvaluationTab`, `RollingSharpe`, ADR 0095; `StartTrendDialog`, `TrendAssets`, `StopRuleField`, `StopRuleLine`, ADR 0264 and 0265), `AgentsHome` (what waits, a row an account; ADR 0269) with `Stages` (every rule by its stage and the failure log, ADR 0266), the research agent's `AgentTab` (in `research/`) and `PaperAgents` (the list, `NewAgentPanel`, `AgentDetail`); the board's portfolio (`BoardPortfolio`, ADR 0094) and forecast calibration (`BoardCalibrationLine`, ADR 0095); the meta-label filter's card (`FilterCard`, `FeatureCurve`, ADR 0097); a ticket's Why (`TicketWhy`) and the `Reviews` tab (ADR 0098); the agent's trades reach the chart through `strategyStore.agentTrades` (ADR 0089) |
| `planner/` | `PlannerPage` and its tabs Market, Hindsight (`planner/hindsight/`, ADR 0281 to 0289), Home, Mortgage (`planner/mortgage/`, ADR 0301 to 0304), Compare, Withdraw, Equity and Track (forms, results, charts, CSV export, saved scenarios through `/api/planner/scenarios`; ADR 0024) |
| `store/` | Zustand stores: `chartStore` (the active chart's symbol, interval, chart type, scale, compare, earlier periods; persisted to localStorage), `workspaceStore` (the grid, the active chart, the syncs and every chart's settings and indicators; ADR 0085), `chartDataStore` (what the chart shows, for the side panels), `indicatorStore`, `drawingStore`, `historyStore` (undo/redo), `layoutStore` + `layoutSync`, `replayStore`, `findStore` (Find's condition and the bar it is on, not kept; ADR 0258), `cursorStore` (the cursors A and B as times, not kept; ADR 0260), `practiceStore`, `strategyStore` (the Strategy tab's strategy and results), `settingsStore`, `structureStore`, `forecastOriginStore`, `volatilityStore`, `themeStore`, `panelWidthStore`, `backdropImageStore`, `uiStore` (view, sidebar tab, dialogs), `watchlistStore`, `plannerStore` + `plannerHomeStore` (the planner's forms, persisted); `windowRole` (a window's part, from its address) and `windowLink` (the windows' channel, and the lock that the main one holds; DH7, ADR 0297; it also says that the settings or the ledger changed, and each window reads them again, DH9, ADR 0299) |
| `wall/` | `WallPage` (the wall of charts, WV4, ADR 0267): `useWallList` (where its list comes from), `WallCard` (asks for its chart only near the screen, `useNear`), `WallDrawing` (SVG) and its geometry `wallView.ts`; `api/wall.ts` joins the cards' requests |
| `styles/` | CSS custom properties (design tokens, `tokens.css`), global reset; component styles are CSS Modules (ADR 0007) |
| `test/` | Test setup, `render` helper, a fake `ChartEngine` and `EventSource`, sample response bodies |

## 3. Data flow

### 3.1 Loading a chart

```mermaid
sequenceDiagram
  participant UI as React UI
  participant Q as TanStack Query
  participant B as GET /api/bars
  participant S as BarService
  participant C as BarCache (SQLite)
  participant P as Provider (Yahoo, Alpaca, ...)
  UI->>Q: useBarHistory(AAPL, 1D, adjusted, transform)
  Q->>B: /api/bars?symbol=AAPL&interval=1D&limit=5000
  B->>S: get_bars(...)
  S->>C: coverage of (AAPL, 1D base)?
  alt no coverage (first request)
    S->>P: fetch full history   (throttled, retry/backoff)
  else coverage older than refresh_ttl_s (900 s)
    S->>P: fetch last 10 days (1D) / 5 days (1h)
    Note over S: overlap disagrees with the cache → full re-download
  end
  P-->>S: raw bars
  S->>S: validate → store into cache
  S->>C: read history
  S->>S: truncate(until) → adjust (if adjusted) → resample (1W/1M; 4h session-anchored) → transform (Heikin Ashi) → window(before, limit)
  S-->>B: BarsResult
  B-->>Q: {symbol, interval, adjusted, transform, timezone, bars:[...], has_more_before, source, stale, warnings, ...}
  Q-->>UI: bars → ChartEngine.setBars()
```

Intraday series of US stocks and ETFs come from Alpaca when it is configured; the provisional tail and the live bars
are described in §8. A coin's intraday series come from Alpaca's crypto endpoints on UTC days, its tail from Alpaca's
own minutes a minute behind (ADR 0070).

The bars are not kept in a store: `ChartArea` passes them through `ChartView` to `ChartEngine` and publishes what the chart shows
(`store/chartDataStore.ts`) only for the side panels (Data Window, Gaps).

**Lazy history (R2b).** The first page is the newest `limit` bars. When the visible range comes within 50 bars of the
oldest loaded bar, the frontend asks for the next page with `before=<epoch seconds of the oldest bar>` (a daily bar
counts as 00:00 UTC of its date) and prepends it; `ChartEngine.setBars` shifts the logical range by the number of
prepended bars, so the same candles stay under the mouse. Pages are TanStack `useInfiniteQuery` pages keyed by
`(symbol, interval, adjusted, transform)`. Transforms (Heikin Ashi) run on the full history **before** windowing, so a
page equals the same slice of the full-history result (tested).

**Range buttons.** Each button switches to an interval that fits the span (1D → 1m, 5D → 5m, 1M → 30m, 3M → 1h, 6M → 4h, YTD/1Y → 1D,
5Y → 1W, All → 1M), loads older pages until the span's start is covered (or history ends), then sets the visible
range once (`chart/visibleRange.ts`, pure and unit-tested).

### 3.2 Indicator compute

`POST /api/indicators/compute` → BarService loads bars for `[start - lookback(params), end]` ∩ `≤ until` →
registry function runs on the full loaded window → response is clipped to `[start, end]`.
The lookback guarantees that values inside the requested range are fully warmed-up and identical to a full-history
computation (verified by test). For recursive filters the seed influence after $k$ bars is $(1-\alpha)^k$: EMA
($\alpha=\frac{2}{n+1}$) gives $\approx e^{-2k/n}$, RMA ($\alpha=\frac1n$) gives $\approx e^{-k/n}$. Lookback = `max(25·n, 250)` bars
→ RMA residual $\approx e^{-24}\approx 3.8\times10^{-11}$ (the RMA seed sits at bar $n-1$ of the loaded history; see `registry.py`), below the $10^{-9}$ test tolerance. When the data start is reached,
the true series start is used (identical to full history by construction).

The lookback is **per spec** (`IndicatorSpec.lookback(params)`, R3b); the default is `max(25·n, 250)` with n = the
longest `*length*` parameter. Filters whose seed fades more slowly define their own:

| Indicator / MA type | Lookback | Why |
|---|---|---|
| T3 | `max(50·n, 250)` | six cascaded EMAs |
| KAMA | `max(25·n, 25·((S+1)/2)² + n, 250)`, S = `slow` (`fast > slow` is rejected) | the slowest smoothing is $s^2$, seed fades like $(1-s^2)^k$ (≈ 6,000 bars for S = 30) |
| Composites (MA Cross, Ribbon, Envelope, generic MA, Bollinger basis, ATR) | max over their averages' lookbacks | |
| MACD, RSI with smoothing (R3c) | lookback of the first stage + lookback of the average applied to it | the second average is seeded on the first stage's not-yet-converged values |
| OBV (R3c) | `10**9` (whole history) | a running sum from the first bar: any later start shifts every value |
| Previous Period High/Low/Close (`prev_hlc`) | `10**9` (whole history) | the values depend on where the first period of the loaded data starts |

On top of that, `IndicatorSpec.total_lookback` adds the spec's plot shift (`IndicatorSpec.shift`, the `offset`
param of MAs that call `core.shift`; LSMA's regression `offset` is not a shift): a shift of k bars shows the value of bar
t − k at bar t, so k more bars are needed. The API reports and uses `total_lookback`. A test computes every registered
indicator over a window with large offsets and compares it with the full history.

**Lookback contract with lazy history (E5, defined in R2b, consumed in R3a).** The chart asks for indicator values over
exactly the bars it has loaded: `start = time of the oldest loaded bar`, `end = time of the newest`. The backend, not
the frontend, adds the warm-up: it loads `lookback` extra bars before `start` (per spec, see above; at least
`max(25·n, 250)` with n = the longest length parameter, plus the plot offset). When older history is prepended, the frontend recomputes the indicator for the new
`[start, end]` and replaces its series (no client-side stitching of two computations). Values for bars that were
already shown therefore do not change, except within floating-point tolerance, which the R3a harness asserts.

### 3.3 Replay

The frontend holds a single `replay.cursor` (bar time, `store/replayStore.ts`). During a replay it keeps the bars it has
already loaded, shows `bars[0..cursor]` and cuts the indicator and gap results (computed over all loaded bars) at the
cursor; no request carries `until` per step. This is exact because every indicator is free of lookahead
(`tests/golden/test_replay_no_lookahead.py`; details in §5.4). The backend `until` parameter, which truncates
**before** any computation, remains for API clients and the backtester. A backtest follows a replay of its own symbol
and interval through `cursor` (`/api/backtest`), and practice by hand runs the user's orders through the same engine
up to the cursor (`/api/practice/run`); ADR 0049. With several charts (G9, ADR 0085) the active chart replays and
publishes `replay.cutoff`, the time its cursor bar ends; the other charts show only their bars closed by then.

### 3.4 Strategies and backtests

- **A strategy** (ADR 0036) belongs to one of four trader profiles (Day, Swing, Position, Long-term: decision
  interval, context intervals, trade-cap period, overnight holding). It is either rules (indicators plus condition
  groups, stored in `DocumentStore("strategies")`) or a Python file in `strategies/` (`SPEC` + `signals(bars, params,
  ind)`, re-imported when it changes). Both reach indicators through the same registry; `ind(...)` with a context
  interval delivers a value only once its bar has closed (`backtest/signals.py`).
- **Signals** (`POST /api/strategies/signals`) are computed on the whole history up to `until` (at most 250,000 bars,
  ADR 0053) and shown as chart markers.
- **A backtest** (`POST /api/backtest`, `backtest/runs.py` + `engine.py`): signals read at the close of bar t fill at
  the open of t + 1 (same-bar fills only for calendar rules, ADR 0038), with sizing and the cost model (ADR 0046) and,
  on intraday bars, the measured spread (ADR 0061); optionally a session's open and close at its official auctions
  (ADR 0077); and never during a recorded trading halt (ADR 0078). The answer has the strategy's metrics, buy-and-hold
  over the same bars and the hindsight ceiling (ADR 0037).
- **Every configuration run is a trial**, recorded per rules structure and symbol (`api/trials.py`), so the Deflated
  Sharpe knows how many were tried (ADR 0047).
- The same engine serves research in depth (ADR 0041), Claude's ideas on a 70/30 hold-out (ADR 0043), sweeps,
  walk-forward and the luck check (ADR 0047), a strategy over the watchlist and the screener (ADR 0048), practice
  (ADR 0049) and each profile's leaderboard, a background job that resumes (ADR 0050, 0051).
- **A paper agent** (AG0, ADR 0086, `app/agent/`): saved strategies on their symbols, frozen by a hash at the first
  run, run to a cursor (a moment): each sleeve on the bars closed by then (`close_times`), its signals on those bars
  only, the engine deciding at its last close too; the account is `portfolio.combine` at 1/N on the sleeves' close
  moments, sold at the cursor. Each run appends to an append-only journal what became known since the last run, and
  says when what it computes again before that differs (`diverged`: late or gone events). Each series is read from
  the bar its first run began at (`frozen.firsts`, AG9, ADR 0330), not by count as a backtest's. The version of each
  indicator it read and of the engine is written with its run, outside the hash: one that changed is a `version` row
  and a mark on the account, which goes on (AG11, ADR 0332).
- **Priced entry orders** (AG1a, ADR 0088): a strategy's `entry` order (market, limit, stop, stop-limit,
  limit-on-open or -close) with a time in force; the engine fills it only when a bar trades through its price,
  counts the expired and cancelled ones, and adds a break-even stop and a scale-out. The market order is the
  default, and every earlier result is unchanged.
- **Recommendations** (AG1b, ADR 0089, `app/agent/recommend.py`): a profile's saved model run as an agent's sleeve
  on each of its symbols to the cursor; the order waiting (or the position held) is the ticket, sized and given its
  exits by the engine's own `position_at`, with the forecast's expected value after costs, the context and the
  evidence stored with the model at its save (Deflated Sharpe, MinTRL, holdout). The frontend's Agents view shows
  the board and the paper agents.
- **Live paper accounts** (AG2, ADR 0090, `app/agent/accounts.py`, `service.py`): an agent with an account block in
  shekels (a dollar sleeve translated at the Bank of Israel's rate), run by `AgentService` on the real clock on
  closed bars only (Day and Swing at once, Position and Long-term 16 minutes later), pause and retire in its
  journal, its notes as toasts and browser notifications, and each profile's board stored at each closed bar.
- **Reconciliation** (AG3, ADR 0092, `app/agent/reconcile.py`): each live run stores the bars it read that were not
  final (`agent_seen`); once a day after a session's bars are final, or on request, the agent runs again on the
  final data, every difference gets one reason from a closed list or is unexplained, the fills are priced against
  SIP's quotes and the auctions (implementation shortfall) and the limit orders checked on the tape; the report is
  stored beside the journal (`agent_reconciliation`) with a slippage proposal it never applies.
- **A trend portfolio's account** (BT4, ADR 0264, `app/agent/trend.py`): a definition with a `trend` plan in place of
  strategies, frozen from a row of the Portfolio board; its run is `backtest.trend_portfolio.follow` to the cursor, its
  decisions the exchange calendar's, its journal an `order` and a `fill` an asset.
- **The stop rule** (BT4, ADR 0265): `AgentService`'s daily check of the band also pauses a live account that has the rule
  (`stop_below_band` in the definition, or a later `rule` row), from 60 sessions on.
- **Portfolios and limits** (AG4, ADR 0094): a definition's `weighting` (equal, fixed, risk parity) and `limits`;
  `portfolio.admit` gates a bar's entries (positions, a symbol's share, the exposure: trimmed or blocked), a daily
  loss stop blocks the rest of the session's entries, and a drawdown on final bars kills the account for good
  (`block` and `kill` rows; a run's `risk`). Each profile's default limits (`accounts.LIMITS`); a portfolio account
  runs several models under the strictest of their profiles'. Without limits every result is as before.
- **Honest evaluation** (AG5, ADR 0095, `app/agent/record.py`, `app/agent/evaluate.py`): each saved model's record
  (its family walked forward again to its holdout, then the holdout: daily returns), computed once in a background
  thread (`Records`, `model_records`); a forward record's daily final returns against the stationary block bootstrap
  of its models' records (`evaluation.band`: 5/50/95 % and a simultaneous lower band), the forward Deflated Sharpe,
  MinTRL, a rolling Sharpe, calibration of the forecast, practice sessions and a comparison, each shown only from
  its threshold. `AgentService` notes a crossing below the band and the return. Nothing is written but the records.
- **The meta-label filter** (AG6, ADR 0097, `app/agent/meta_filter.py`, `app/analysis/meta_models.py`): the same
  walk's trades (`record.walk_model`), their features at the close before each entry and their net return as the
  label; refitted at each out-of-sample window and the holdout on the trades known an embargo before it, a model by
  a fixed rule (none, linear or GAM); with and without, the null of 1,000 random filters, computed once in a
  background thread (`Filters`, `meta_filters`; each stored document keeps the saved model's fingerprint). Shown
  only: the tickets' `filter` line on a board read now; no account, agent or stored board changes.
- **Claude as a research assistant** (AG7, ADR 0098, `app/assistant/why.py`, `review.py`, `app/api/why.py`,
  `reviews.py`): a ticket's facts by name (no symbol, date, holdout or filter line) or a profile's records and
  symbols as letters go to Claude, which writes every number as a `{fact}` the app fills (`check_placeholders`; a
  digit is refused). Explanations are kept by ticket (`explanations`), reviews by profile (`reviews`); a review's
  hypotheses become Ideas and leaderboard families (`family_of`, `add_families`), resumed now or queued
  (`Jobs.walk`). `claude.guard` reads every call to Claude first: a key, a `.env` path, or in AG7 a holdout field
  stops it.

### 3.5 The chat (XY8 and XY9, ADR 0180)
```
panel (liveChat.ask) ──POST /api/assistant/chat {text, conversation_id?, screen?}──► api/chat.py
   checks before any byte: key 503 · meter.check 402 · busy 409 · guard(question + screen)
   asyncio task: assistant/chat.run ──► AsyncAnthropic.beta.messages.stream (round 1..12)
        text deltas ─► queue ─► SSE `text`        a round's usage ─► meter.record ─► SSE `cost`
        tool_use ─► catalog.call (worker thread) ─► in-process Send (ASGITransport) ─► GET /api/...
                    ◄─ render ─► guard ─► <tool_data> as a tool_result ─► SSE `tool_call` / `tool_result`
   finally: fix_links ─► conversations.save (app.db chat_conversations) ─► SSE `done`
Stop: POST /api/assistant/chat/{id}/stop ─► task.cancel() ─► the request to Anthropic closes; kept as it was
```
The history is append-only (thinking blocks echoed as received), the system prompt frozen per conversation, and the
screen's context goes in the user's turn, so each round reads the cache of the last.

**Proposals (XY10, ADR 0183).** Six chat-only tools (`assistant/proposals.py`: `propose_drawing`, `_indicator`,
`_alert`, `_screen`, `_strategy`, `_page`) check their input with the screen's own models in a worker thread and
return a card, writing nothing:
```
tool_use propose_* ─► proposals.check (the Drawing model + bar opens, the registry, AlertIn + alerts.check,
                      screens.check, translate.check_run, the learn pages) ─► ChatProposal ─► SSE `proposal`
   tool_result: a fixed "shown as a card" (or the refusal, fix once); five an answer
card Apply (chat/proposals.ts) ─► drawingStore.add · addIndicator · POST /api/alerts · screenerDraftStore ·
   strategyStore ─► historyStore.pushStep (one step; `action` steps; hooks ─► the card's state)
   ─► PUT /api/assistant/conversations/{id}/proposals/{card} (kept in its display; 409 while it streams)
```

**Watchers and agent variants (XY11, ADR 0185).** The SDK has no deferred tool result, so a research run is started,
not awaited; an agent is frozen at its first run, so a variant is a new agent:
```
propose_research_run ─► AgentRequest ─► ResearchAgent.start(run_id, chat=True) (a job: agent_runs, trials)
   card {run, job} ─► ResearchRunCard polls /planner/jobs/{job} (progress, Stop) and /research/agent/log
   survivor Apply ─► PUT /research/agent/proposals/{id} approved (Undo: proposed, the watcher deleted)
   next question ─► <research>: each run's state and survivors (from the log)
propose_watcher ─► AlertIn + WatcherRule + alerts.check, "Untested:" and no ResearchLink ─► POST /api/alerts
propose_agent_change ─► AgentDefinition (models, equal or fixed weights; a live account's `account` dropped)
   + agents.check_definition ─► variant.compare on the models' records (Records.get: none ready, no card)
   card Apply ─► POST /api/agents {origin} (one trial under agents.VARIANTS) ─► POST /agents/{id}/run
      (its `start` row carries the origin; Undo: DELETE /agents/{id})
```
The next question carries the cards' states (`<cards>`); a basis number keeps its tool only when that tool's answer
in the conversation holds it.

## 4. API contract (JSON, prefix `/api`)

**The authoritative endpoint list is the generated OpenAPI schema**: `GET /api/openapi.json` (interactive docs at
`/api/docs`), exported to `frontend/src/api/openapi.json` and turned into `frontend/src/api/schema.ts` by
`scripts/gen-api.ps1` / `gen-api.sh` (`python -m app.openapi_export`, then `npm run gen:api`). Tests fail when either
committed file is stale (ADR 0008). This section gives the rules and the map of the routers only.

**Cross-cutting rules**

- REST, JSON bodies and responses (one exception: `/live` is `text/event-stream`), snake_case fields.
- Errors are RFC 9457 `application/problem+json` with a machine-readable `code` (§9).
- Times as in §6: daily and longer bars as `'YYYY-MM-DD'`, intraday as UTC epoch seconds; `start`, `end` and `until`
  are **inclusive** (session dates for intraday `/bars`); the paging cursor `before` is exclusive.
- Saved documents use **optimistic revisions**: PUT carries the `revision` the client last read (0 = create), DELETE
  takes `?revision=`; a stale revision is `409 revision_conflict`. Used by drawings, layouts, watchlists, planner
  scenarios, synthetic symbols, strategies, research and ideas. A leaderboard answers 409 while a run of its profile
  is busy.
- A JSON number beyond ±1e15 or not finite is a 422; a request whose memory estimate exceeds 2 GB is a 422 that says
  what to lower; another `Host`, or a change from another origin, is refused (§10, ADR 0056).
- Research tools (forecast, volatility, trade plan, risk, regime, backtests) are research, not advice.

**Routers** (`backend/app/api/`, all mounted in `main.py`)

| Router | Path prefix | Purpose |
|---|---|---|
| `health` | `/health`, `/status` | Liveness, version, offline flag, configured providers, and how many background services need attention at the monitor's last look; every one of them now, with its state, times, error and what to do. `app/status.py`: `Monitor` looks once a minute (`STATUS_THREAD=0`: only when asked) at each loop's `Pulse` (`app/pulse.py`) and at what the service knows of itself, and writes one message a fault to the notification centre (DH8, ADR 0298) |
| `symbols` | `/symbols` | Search the curated universe and the synthetic symbols |
| `bars` | `/bars` | Validated OHLCV bars: intervals `1s` … `1M`, `adjusted`, `transform`, `until`, `before`/`limit` paging, `extended` hours (ADR 0017, 0042, 0045, 0052) |
| `quotes` | `/quotes` | Last price, daily change, sparkline and ranges for the watchlist, read from the cache; `pending` while the queue downloads (ADR 0066) |
| `wall` | `/wall` | Many symbols' daily history over 1M to 5Y for the wall of charts: candles at 1M and 3M, else at most about 260 closes, dividends reinvested, with the period return of `/sectors`; `points=false` gives the numbers alone; read from the cache, `pending` while the queue downloads (WV4) |
| `sectors` | `/sectors` | Sector research: returns by sector and period with each row against its reference (`/returns`), one pair's relative strength and trend (`/strength`), a correlation matrix and a pair over time (`/correlation`), the rotation map (`/rotation`; a `watchlist` against SPY too, ADR 0214) and breadth (`/breadth`); read from the cache (ADR 0067, 0068) |
| `markets` | `/markets` | The market overview (`/overview`): index tiles with their ETF, every sector's stocks with the day's change, their returns by period and volume against the 20 sessions before, each stock's last 20 closes (`spark`), each market's breadth and the US stocks' news of the day, read from the cache with `/sectors`' functions; the Bank of Israel's rate (as decisions), yearly inflation and dollar rate (`/macro`) (ADR 0084) |
| `backfill` | `/backfill` | The backfill queue's table (each symbol's depth, its auctions' and its news' depth, state and last error), `start`, `pause`, the 1m mark of a symbol (ADR 0066) and its order-flow mark, `flow` (ADR 0072, 0077) |
| `halts` | `/halts` | The recorder's state and delay, and each halt still open and each just resumed, for the badges (ADR 0078) |
| `news` | `/news` | A symbol's headlines by bar (the newest bars, or one `at`) and its unusual bars for the marks, on the chart's interval and `extended` hours, cut at a replay `origin`; the event study (`/news/study`) on its daily bars (ADR 0080) |
| `notify` | `/notify` | Telegram's state for Settings › Notifications (set up, on, last message and error, the outbox's counts; never a token or chat id); `POST /notify/test` sends a test message now (ADR 0162) |
| `alerts` | `/alerts` | The alerts and the log of firings (`seq` counts them); create, one or several at once, all or none (`POST /alerts/batch`, ADR 0263), change an active price alert in place (`PATCH`, ADR 0251), pause or resume (`PUT {active}`), delete, clear the log (`/alerts/log`) (ADR 0082); a `drawing` rule follows a saved drawing, and `PUT /drawings/{symbol}` arms, pauses or resumes its alerts (ADR 0154) |
| `follow_ups` | `/follow-ups` | The shadow trades and each alert's record (ADR 0167); `POST /follow-ups/{id}/decision` records DT13's decision for a trade (I took it) and links it |
| `event_research` | `/research/events` | Start a study (a Planner job; the result at `/research/events/jobs/{id}`), the saved studies by name (`/research/events/saved`), Watch this (`POST /research/events/watch`, ADR 0168) |
| `agent` | `/research/agent` | Start a run (a Planner job; the result at `/research/agent/jobs/{id}`), the log of runs and proposals (`/research/agent/log`), Approve or Dismiss with a `reason` (`PUT /research/agent/proposals/{id}`, ADR 0170), and `POST /research/agent/proposals/{id}/test` (its rule becomes a family of the Position leaderboard, ADR 0266) |
| `lanes` | `/lanes` | The Logic analyzer (ADR 0221): `POST` a symbol, a watcher (its id) or an expression with the chart's bars, the window, the lanes turned by hand and the lanes read as one bus (ADR 0224); the rule's lanes (a character a bar: `1`, `0`, `-`), the values of each and the marks of its firings |
| `occurrences` | `/occurrences` | Find (ADR 0258): `POST` a symbol and a watcher or an expression, as `/lanes` takes them; the closed bars it became true on (a watcher: fired, or would have) over the whole history, and how many bars were read |
| `plane` | `/plane` | The phase plane (ADR 0227): `POST` a symbol, a watcher, an expression or a pair of numbers with an optional condition, which two of the rule's numbers, how many bars and a replay's bar; the two axes with their values and thresholds, the rule on each bar, the region's rectangles, what was held and what was kept at its value |
| `schematic` | `/schematic` | The gate schematic (ADR 0233): `POST` a watcher or an expression, a symbol (none: the drawing alone), the first and the last bar, and a replay's bar; the rule's lines, its blocks with their pins, places and values, and which block is the whole rule. `draft`: the loose parts of an expression being edited, with what can be changed in each block. `POST /schematic/edit`: one change to a draft, its texts after it (ADR 0237). `GET /schematic/blocks`: the blocks that can be added on an interval |
| `board` | `/board` | The live board's snapshot, its server-sent events (`/board/events`: `snapshot`, then `changes`; id `boot:seq`, resumed by `Last-Event-ID`), and a row's pause or mute (`PUT /board/{alert_id}/{symbol}`) (ADR 0169) |
| `live` | `/live` | Live prices as server-sent events; each tick has `day`, the session it is of (New York's date, a coin's UTC date); 204 without Alpaca or offline (ADR 0060, 0070) |
| `spread` | `/spread` | The spread pane per bar to the second, and the spread by time of day (`/spread/profile`; `utc`: a coin's table, hourly marks of the UTC day) (ADR 0055, 0070) |
| `quality` | `/data-quality` | Cached series of a symbol, the Alpaca-vs-Yahoo scoreboard, corporate actions, and the stored check of every US symbol (`/actions/all`) (ADR 0045, 0061, 0066) |
| `indicators` | `/indicators` | Registry metadata, `compute` (§3.2), `response` (filter view) |
| `learn` | `/learn` | Learn-page index and pages (Markdown from `docs/indicators/`, and the user guide's chapters from `docs/guide/` with their pictures at `/learn/guide/img/{name}`, ADR 0087), the lab (`/learn/lab`), and the forecast, volatility, risk and regime widgets (ADR 0009) |
| `analysis` | `/analysis/gaps` | Price gaps and their fill status |
| `forecast` | `/forecast` | Probabilistic OHLC forecast with walk-forward validation (ADR 0010) |
| `volatility` | `/volatility` | Volatility cone, HAR forecast, squeeze, estimator scores (ADR 0011); `estimator=realized_5m`: the cone of the realized variance with its HAR-RV forecast (ADR 0071) |
| `trade_plan` | `/trade-plan` | Chances of an entry, target and stop over h bars (ADR 0012) |
| `risk` | `/risk` | VaR and ES by four methods, both tails, with backtests (ADR 0013) |
| `regime` | `/regime` | Trending, random or mean-reverting, with significance (ADR 0014) |
| `seasonality` | `/seasonality` | A symbol's daily returns by month, weekday and turn of the month, each cell against the rest with Holm over every cell, on its daily bars up to `origin` (ADR 0186) |
| `drawings` | `/drawings/{symbol}` | A symbol's drawings document (§5.2) |
| `added_symbols` | `/symbols/tase`, `/symbols/tase/{symbol}`, `/symbols/added`, `/symbols/added/{symbol}` | Yahoo's search of Tel Aviv shares and ETFs, a result's preview (bars, unit, decimals, unpriced and dropped bars), adding one (read from Yahoo again, kept in `app.db`'s `added_symbols`, schema version 4) and removing it (409 with its uses); `data/tase_search.py`, `storage/added_symbols.py` (ADR 0187) |
| `ledger` | `/ledger/accounts`, `/ledger/transactions`, `/ledger/holdings`, `/ledger/import/preview`, `/ledger/import`, `/ledger/imports`, `/ledger/mappings`, `/ledger/splits`, `/ledger/chart` | The real portfolio's ledger: accounts and transactions (each write checked against the whole ledger: an oversell 422, a delete, a change or an undo a later sell rests on 409; `PUT /ledger/transactions/{id}` changes one in its place, answers with what was said until then of the trades it touches, and takes it back as an Undo's `restore`, ADR 0256), holdings at their first-in-first-out cost (the Planner's `first_in`) in the transaction's currency and in shekels, a CSV's preview and import (one `import_id`, undone as one; a row the ledger has already is `known` and left out unless in `keep`), saved column mappings, splits proposed from Yahoo, and the employer's symbols' in words (RM10); `ledger/book.py`, `ledger/csv_import.py`, `storage/ledger.py` (schema version 6; `ledger_edits`, what a file gave for a row changed since, version 19); `/ledger/chart` gives each real account's trades of a symbol and its average cost for the chart (XY16); Claude reads it only with XY16's switch on (ADR 0190, ADR 0197) |
| `ledger_overview` | `/ledger/overview` | The Portfolio's face (QW4, ADR 0253): of every real account together and of each, the value today, the last session's change (`ledger/day.py`: its prices' part, its dollar's, what it is a percent of and who is not in it), the gain since the start (Performance's) and on what is held, the closes' days, and what is said of these numbers (`warnings`, which the page shows once above its tabs, DP1, ADR 0335); and each holding's price, day, value, weight and gain. 422 with dollars held and no Bank of Israel rate. Personal: no Claude tool reads it |
| `ledger_explain` | `/ledger/explain` | Where a number of `/ledger/overview` or `/ledger/if-sold` comes from: a tree of facts (`app/explain.py`) down to the transactions, the closes, the rates and the settings, built from the same state as the number (`ledger_explain_tax.py` for the tax and the fees). 404 for a number the page does not show, 500 `explanation_mismatch` when the tree does not make it. Personal: no Claude tool reads it (WV8, ADR 0273) |
| `ledger_month` | `/ledger/month` | A month of an account or of every real one, for the printed report: Performance's `period` and Decisions' `way` and `contributions` over the days up to its end, each day's value, and its transactions by date. Personal: no Claude tool reads it (DH8, ADR 0298) |
| `ledger_one_day` | `/ledger/day` | One day of an account or of every real one: Performance's own value, flows and return, cut at the day, and what moved it by cause (`ledger/decisions.causes`: each holding, fund, cash, costs and the dollar's move), adding up to it, with the day's transactions. Personal: no Claude tool reads it (WV6, ADR 0270) |
| `day` | `/day` | The rest of a day: which exchanges traded, the indexes and today's watchlists' largest moves (symbols with a bar of the day only), what fired and since when messages are kept, the decisions recorded and ended on it and, apart, what later days added, the paper accounts' fills, the calendar, the headlines from the close before to the day's own, and the nearest days with something. Computed only. It holds the Journal and the symbols held: no Claude tool reads it (WV6, ADR 0270) |
| `symbol_page` | `/symbol-page` | What a symbol's page needs beside its parts' own answers: the names the ledger and the theses spell the symbol by, resolved as Holdings resolves a holding, what fired on it (the newest 200 and the count) and since when messages are kept, and the board's rows of the watchers that cover it. Computed only. Personal: no Claude tool reads it (WV7, ADR 0272) |
| `ledger_performance` | `/ledger/performance`, `/ledger/baskets/{account}`, `/ledger/prices/{symbol}`, `/ledger/price-file/{symbol}`, `/ledger/price-days/{symbol}` | The real portfolio's value by day (securities at the split-adjusted close times the account's later splits, a fund's balances moved by its basket), the time- and money-weighted returns by period against a benchmark and the shekels' split into the prices and the dollar's move, the five deepest falls of its growth (`ledger/falls.py`, ADR 0290); a fund's basket and the user's own prices, typed or from a CSV that is seen first (`ledger/price_file.py`, ADR 0293); `ledger/performance.py`, `storage/ledger.py` (schema version 7); no Claude tool reads it (ADR 0191) |
| `ledger_allocation` | `/ledger/terms`, `/ledger/accounts/{id}/terms`, `/ledger/allocation`, `/ledger/allocation/days` (each group by day, ADR 0295), `/ledger/targets/{dimension}`, `/ledger/plan`, `/ledger/income`, `/ledger/carried-loss`, `/ledger/securities` | The real portfolio on its last day: the allocation by one dimension against its targets (100%, one set active), a rebalancing plan in whole units with fees and each sale's tax from its first-in-first-out lots (a list, nothing sent), dividends received and announced, the capital-gains tax by year with the Planner's set-offs, by the loss rules of Settings › Tax (the foreign tax credited whole or by its part, and what is left of it, ADR 0250) and each security's issuer (`data/issuers.py`, `ledger/securities.py`; the user's word in `ledger_securities`, schema version 10, ADR 0216); `ledger/allocation.py`, `ledger/income.py`, `ledger/tax.py`, `storage/ledger.py` (schema version 8); `/ledger/start` (a Planner plan from the accounts picked, XY16); Claude reads it only with XY16's switch on (ADR 0194, ADR 0197) |
| `ledger_sale` | `/ledger/sale`, `/ledger/if-sold` | A sale of a real holding tried out (units, or the shekels wanted after the fee and the tax): its first-in-first-out lots, the fee, what it adds to this tax year and to the next, and the same amount from every holding; and the portfolio if all were sold today. Computed only, nothing written; `ledger/sale.py`, `ledger/tax.py` (`Taxed.added`, the surtax); Claude's `portfolio_sale` only with XY16's switch on (ADR 0218); `at_risk` and `tax_without` for a loss bought back (ADR 0221) |
| `ledger_mortgage` | `/ledger/repay-mortgage`, `/ledger/mortgage-history/job` (and `/jobs/{id}`) | `/planner/mortgage` with the money taken out of a real holding: the units that leave the repayment and its fee after the sale's fee and tax, against the same units kept; and the repayment from every start, the money in today's portfolio since 2000. Computed only, in no Claude tool (ADR 0301, 0302) |
| `ledger_papers` | `/ledger/tax-papers`, `/ledger/advances/{year}/{half}`, `/ledger/advance-due` | The sales with no Israeli tax withheld by Form 1325's columns, the year's income from abroad by Form 1324's lines (`ledger/form1324.py`, RM11, ADR 0247), each half-year's report with its advance, the half-years marked as reported (`PUT`, `DELETE`), and the report Today reminds of (no amount). Files and sends nothing; no Claude tool reads them (RM3, ADR 0225) |
| `ledger_decisions` | `/ledger/decisions` | An account or every real one from a day on: what made the profit (each holding, fund, the cash and the costs, adding up to Performance's), the same flows in an index (its dividends taxed for the taxed accounts) and in the portfolio of the day before left untouched, both after tax since the start, the yearly gap with its 95% range on full months, and every calendar year; `way` is the value by cause (put in, prices, the dollar, dividends and interest before tax, fees, tax paid) and what a sale of everything today would take, `/if-sold`'s own numbers (WV5, ADR 0268). Computed only; `ledger/decisions.py` over `ledger/performance.py`, `ledger/book.py` and `ledger/tax.py`. No Claude tool reads it (RM7, ADR 0234) |
| `ledger_sales` | `/ledger/sales` | Every sale of an account or of every real one, 1, 3, 6 and 12 months on: the symbol sold, what its money bought within 30 days (the rest cash) and an index, with the commission and the tax it added; the mean gaps from 10 sales with an interval for overlapping months; gains sold against losses sold with the chance of a random pick. Computed only; `ledger/after_sale.py`. No Claude tool reads it (RM8, ADR 0238) |
| `ledger_costs` | `/ledger/costs`, `/ledger/fund-fees` | What every real account costs by calendar year, in shekels: commissions, conversions against the Bank of Israel's rate, account fees, the funds' fees and the management fees of the accounts of balances, with the tax apart; each fund's yearly fee, suggested by `config/fund_fees.toml` (`data/fund_fees.py`) or as the user confirmed it (`ledger_fund_fees`, schema version 15). `ledger/costs.py`. No Claude tool reads them (RM8, ADR 0238) |
| `ledger_rules` | `/ledger/theses`, `/ledger/reviews`, `/ledger/rules`, `/ledger/answers`, `/ledger/trades` | Why each symbol was bought and what would make the user sell it, in versions, and the ones due a look; the user's own rules with the trades that kept and broke each since it was set and before it, what breaking it cost against an index, and each trade that broke one with its reason; the rules a trade not saved yet would break (`POST /ledger/rules/check`, writes nothing); a trade saved with its words. `ledger/rules.py` over `ledger/after_sale.py`; `ledger_theses`, `ledger_rules` and `ledger_answers` (schema version 17). No Claude tool reads them, and no field of theirs is in a route one reads (RM9, ADR 0242) |
| `ledger_employer` | `/ledger/employer`, `/ledger/awards`, `/ledger/awards/proposed` | The RSU grants and ESPP purchases held with a trustee, in no account: what is held, what has not vested, section 102's tax if sold today and the exposure table; the ones the Planner's Equity plan would have given, as a proposal (`POST /ledger/awards/proposed`, writes nothing). `ledger/employer.py` over `planner/equity_lots.py`; `ledger_awards` (schema version 18). `/ledger/stress?employer=true` adds what vested. No Claude tool reads them (RM10, ADR 0244) |
| `ledger_goals` | `/ledger/goals`, `/ledger/goals/{id}/path` | The goals, each with its odds by history and by a cautious mean, the range of the ends and the monthly deposit that gives Settings' odds: 2,000 worlds of 12-month blocks of today's mix with the dollar and the CPI, after the tax on the day; and the way to one, the same worlds sold at each of 24 steps (RM11, ADR 0247). `ledger/goals.py` over `ledger/stress.py`'s paths; `ledger_goals` (schema version 18). No Claude tool reads it (RM10, ADR 0244) |
| `ledger_worth` | `/ledger/net-worth`, `/ledger/assets`, `/ledger/loans`, `/ledger/mortgage` | The net worth by its parts, each by day: the accounts, an apartment of the Planner (its request is in the body), the assets and the loans typed here, and the bank's balances of its mortgage (`ledger/worth.py`; `storage/ledger.py`, schema version 21). No Claude tool reads it (ADR 0294) |
| `ledger_guard` | `/ledger/risk`, `/ledger/health`, `/ledger/guard/check` | VaR and ES from `portfolio_risk` (`ledger/risk.py`), the portfolio's rules against their thresholds with each one's message, the US assets against $60,000 and the idle cash; what in the ledger makes its numbers wrong, a split the employer's shares may not count included (RM10); and the daily check run now. `ledger/guard.py`: `GuardService` checks once a New York session after its close (`GUARD_THREAD=0`: only by hand), writes one message per crossing to the notification centre (and a count to Telegram, off at first) and keeps its state in `ledger_guard` (schema version 13, with the accounts of US brokers) (RM4, ADR 0228) |
| `ledger_stress` | `/ledger/stress`, `/ledger/stand-ins/{symbol}` | Today's real portfolio through past episodes and a period of the user's, a month's shock of SPY and the dollar (all the months, and SPY's worst fifth), the volatility with the dollar hedged or not, and whose prices each holding's path takes; the user's stand-ins (`ledger_stand_ins`, schema version 14). `ledger/stress.py`: one growth path a holding, relations on overlapping months. `reverse`: the likeliest scenario that loses `loss` (`loss_unit`) `over` a month, a quarter or a year, SPY's and the dollar's moves that would do it alone, its chance and how often it happened (`ledger/reverse.py`, RM6, ADR 0236). No Claude tool reads it (RM5, ADR 0232) |
| `ledger_var` | `/ledger/var` | The real portfolio's VaR and ES a week and a month ahead, and the day's, week's and month's walked over the past: `past=long` (since 2000, with stand-ins) or `recent` (the last 1,000 trading days of own prices) for today's holdings, and the portfolio as it was; Kupiec, Christoffersen, Acerbi-Szekely and a verdict each. `ledger/tail.py` over `ledger/stress.py`'s paths; its last day's forecast is `/ledger/risk`'s. Computed only; no Claude tool reads it (RM6, ADR 0236) |
| `ledger_tax_year` | `/ledger/tax-year` | One tax year (`year`, this one at first): the year of `/ledger/income`, its tax split into each account with tax withheld closed by itself, the accounts with none and what only a yearly return settles (`ledger/tax_year.py`), the losses not used, the gain that adds no tax, the room until the surtax, the year whose income the surtax counts (`tax.income_of`, TX5, ADR 0313), and each place's last days to sell (`ledger/tax_dates.py`, by `trading_calendar.year_end_sessions` and the bank's answer in the settings). Computed only; no Claude tool reads it (TX2, ADR 0310) |
| `ledger_wait` | `/ledger/wait` | Each holding sold whole today beside the same sale on the next day of each kind that changes its tax (1 January, 1 July for an account with no tax withheld, the day no loss is near a buy): what stays on both sides, what waiting is worth, the price that leaves the same with how often the daily closes moved that far, and the interest of an advance put off (`ledger/wait.py` over `ledger_sale.Desk`); `holding` and `units` ask for one, or a part. Computed only; no Claude tool reads it (TX3, ADR 0311) |
| `ledger_year_end` | `/ledger/year-end` | The holdings at a loss and what selling each whole one today takes off this year's tax, the lines not in `left_out` together, the others with a reason, the days left and the last day safe by the settlement. Computed only; `ledger/year_end.py`, and `ledger/bought_back.py` (a loss whose symbol was bought again within some days: counted, marked or not counted), which every sold piece passes before `ledger/tax.py`; Claude's `portfolio_year_end` only with XY16's switch on (ADR 0222) |
| `symbol_notes` | `/symbol-notes`, `/symbol-notes/{symbol}` | The user's note per symbol: every note, `PUT` replaces, `DELETE` (204 when none); not read by Claude (ADR 0186) |
| `calendar` | `/calendar`, `/calendar.ics` | The calendar's dated events (ADR 0150): both exchanges' days off, the US releases of `config/us_macro_events.toml` and the days each kind is known for (ADR 0293) among them, and the same as an iCalendar file to download (ADR 0186) |
| `layouts` | `/layouts` | Named layouts of one to four charts (§5.3) |
| `templates` | `/templates`, `/templates/{name}`, `/templates/{name}/rename`, `/templates/import` | Named indicator templates: each item's id, registry version, every param, styles, visibility and pane height; a save is strict (422), a list gives each template's `problems` against today's registry, an import merges by name (ADR 0156) |
| `screens` | `/screens`, `/screens/{name}`, `/screens/{name}/rename`, `/screens/import`, `/screens/fields`, `/screens/run`, `/screens/jobs/{id}` | The free screener (LP9, ADR 0161): groups of `Condition` rows (AND, OR or XOR each, all groups needed) over the fields of each symbol's last closed daily bar and indicator outputs (daily, 1W or 1M), on a watchlist or the trading universe, as a Planner job (Stop: partial); each symbol that passes with its values and its last 20 closes (`spark`); left-out symbols with their reason; saved screens with their last whole result, an import merged by name |
| `watchlists` | `/watchlists`, `/watchlists/holdings` | Named watchlists; an unsaved `Default` until the first save; a `Sectors` list seeded once (ADR 0064); each real account's holdings as a read-only list, the screen's read only (XY16, ADR 0197) |
| `synthetic` | `/synthetic` | Synthetic symbol definitions, previews and references (ADR 0031 to 0034); `POST /synthetic/pairs` opens or saves the pair of two market symbols, `{a, b, op: ratio\|spread}` (ADR 0158) |
| `macro` | `/macro/series` | Bank of Israel series (ADR 0018) |
| `planner` | `/planner/assets`, `/planner/market` | Ticker history depth; the market account (ADR 0019), its path with the value in shekels of the first deposit's day (`real`, ADR 0255), its tax by year and the savings vehicles (ADR 0096) |
| `withdraw_retire` | `/planner/withdraw/retire/study`, `/planner/withdraw/retire/simulate` | Both phases of a retirement plan on every start and world, each vehicle alone, and the months drawn past the data (ADR 0099) |
| `home` | `/planner/home`, `/planner/tax-presets` | The apartment and mortgage; built-in tax tables (ADR 0020, 0025) |
| `mortgage` | `/planner/mortgage` | A part of a mortgage repaid today or later, shorter or lower, beside investing the money: the three ways, the fee by its parts, the return that decides, the difference by the return, each track by itself, and on demand its range over drawn worlds (ADR 0301, 0302) |
| `mortgage_history` | `/planner/mortgage/history` (and `/job`, `/jobs/{id}`) | The repayment against the Market tab's mix from every start there is history for, a sweep per length (ADR 0302) |
| `mortgage_refinance` | `/planner/mortgage/refinance` (and `/history`) | Tracks of a mortgage replaced by new ones: the gain after the fee and where it comes from, the rate that decides, the later days on which the fee is lower; and a track taken in every month of the published averages and refinanced after 1 to 10 years (ADR 0303, 0304) |
| `scenario` | `/planner/run`, `/planner/study` | Two options on the same money; every start in history (ADR 0021, 0023) |
| `hindsight` | `/planner/hindsight`, `/planner/hindsight/job`, `/planner/hindsight/jobs/{id}` | The best route in hindsight on typed deposits: the final numbers beside an equal split and the S&P 500, the way from the deposits, what each stock made, every action by date (ADR 0281), the money over time with what was held, and the net profit between deposits (ADR 0282), under the limits typed and beside the same plan without them (ADR 0283); no Claude tool reads it |
| `hindsight_compare` | `/planner/hindsight/compare`, `/planner/hindsight/compare/job`, `/planner/hindsight/compare/jobs/{id}`, `/planner/hindsight/deposits` | A run's plan with one thing changed at a time (`of`: `ladder`, `often`, `costs`, `schedules`, `timing`), a job of its own each; every deposit of a form before a run (ADR 0284) |
| `hindsight_periods` | `/planner/hindsight/periods`, `/planner/hindsight/periods/job`, `/planner/hindsight/periods/jobs/{id}`, `/planner/hindsight/period`, `/planner/hindsight/period/job`, `/planner/hindsight/period/jobs/{id}` | The plan over other periods (`of`: `map`, `starts`), and one of them by itself with the best days to deposit in it (ADR 0285) |
| `hindsight_known` | `/planner/hindsight/known`, `/planner/hindsight/known/job`, `/planner/hindsight/known/jobs/{id}`, `/planner/hindsight/lists` | What the plan's days would have left somebody who did not know the future, among random routes, and whether a winner repeats; the lists its stocks may be picked from (ADR 0286) |
| `hindsight_fund` | `/planner/hindsight/fund`, `/planner/hindsight/fund/job`, `/planner/hindsight/fund/jobs/{id}` | A run's deposits in a study fund first, up to its yearly ceiling, and the rest in the account, beside the account alone (ADR 0288) |
| `market_goal` | `/planner/market/goal` | What reaches a net goal in the market account: the deposits, a constant return and the first day (ADR 0278) |
| `scenario_constant` | `/planner/constant` | An apartment against the market with every rate constant: the parts of the difference and the difference along one input (ADR 0277) |
| `simulate` | `/planner/simulate` | A scenario over simulated worlds (ADR 0022) |
| `jobs` | `/planner/withdraw/retire/{study,simulate}/job`, `/planner/simulate/job`, `/planner/jobs/{id}` (GET, DELETE), `/planner/withdraw/jobs/{id}`, `/planner/simulate/jobs/{id}` | The long runs in the background: the share done, the time left, a stop, and the result or the error as the synchronous endpoint gives it; one at a time (ADR 0102) |
| `scenarios` | `/planner/scenarios` | Saved planner scenarios, stored as the page sends them (ADR 0024) |
| `withdraw` | `/planner/withdraw` | A withdrawal plan at its cost share and the two tax bounds, and the constant return it needs to last (ADR 0026, 0027, 0029, 0278) |
| `withdraw_study` | `/planner/withdraw/study`, `/planner/withdraw/simulate` | One withdrawal plan over every start or over simulated worlds (ADR 0028) |
| `tracked` | `/planner/tracked` (GET), `/planner/tracked/{name}` (GET, POST, DELETE), `/planner/tracked/{name}/balances/{month}` (PUT, DELETE), `POST /planner/tracked/{name}/today` | A withdrawal plan saved with its fan, the actual balances put down month by month, and the plan again from today (TY10, ADR 0211); `app.db` only, no Claude tool reads it |
| `demo` | `/demo/steps` (GET), `/demo/day` (GET, POST, DELETE), `/marks` (GET, PATCH) | The demo centre (ADR 0276): the open steps of `HANDOFF.md`, `scripts/demo_day.py` run by the app with its report as it grows, and what the user marked (a result, a note, a bank check); no Claude tool reads them |
| `withdraw_risk` | `POST /planner/withdraw/model-risk`, `POST /planner/withdraw/model-risk/job`, `GET /planner/withdraw/model-risk/jobs/{id}` | Model risk: one withdrawal plan on every start of history and the six world methods side by side, with the spread between them (TY11, ADR 0212) |
| `strategies` | `/strategy-profiles`, `/strategies` | Trader profiles; saved strategies, examples and Python files; saving a proposed Python file (never replacing one); `/strategies/signals` (ADR 0036) |
| `assistant` | `/assistant` | Whether a Claude key is set and the models to choose from; `/assistant/translate`: a described strategy into rules (ADR 0039) |
| `chat` | `/assistant/chat`, `/assistant/conversations` | `POST /assistant/chat` streams one answer as `text/event-stream` (problem+json before the first byte: 503 no key, 402 budget, 409 busy, 404 unknown); `POST /assistant/chat/{id}/stop`; the conversations' list, one, rename, delete and restore (XY8, ADR 0180) |
| `backtest` | `/backtest` | Run a strategy on a symbol's history, optionally cut at a replay `cursor` (ADR 0037, 0044, 0049); `settings.auction_fills` and the `auction_note` (ADR 0077); the `halt_note` (ADR 0078) |
| `research` | `/research` | Research in depth (`/research/run`), Claude's explanation, saved research (ADR 0041) |
| `research_universe` | `/research-universe` (GET), `/research-universe/load` (POST) | The research universe's counts, missing members with the reason and the share of past members missing; Load starts its backfill lane (ADR 0148) |
| `relations` | `/relations` (GET), `/relations/run` (POST), `/relations/jobs/{id}`, `/relations/map?group=`, `/relations/series?symbol=`, `/relations/factors?symbol=`, `POST /factors` | The relationships lab (ADR 0149): the stored run (matrix, clusters, breaks) with its stale flag and groups, the run as a Planner job, a group's MST, a stock's rolling correlation against its range, and factor exposure of a stock or a strategy's equity (an account's: `/accounts/{id}/factors`) |
| `ranking` | `/ranking` (GET), `/ranking/run` (POST), `/ranking/jobs/{id}` | The ranking across stocks (ADR 0155): the stored run with its stale flag and the run in progress, the run as a Planner job, a run's result |
| `ideas` | `/ideas` | Claude's ideas toward a goal, backtested in and out of sample and saved; delete hides (ADR 0043); a review's hypotheses too (`source="review"`, ADR 0098) |
| `reviews` | `/reviews?profile=`, `/reviews/{profile}` | Claude's reviews of a profile's paper records, each hypothesis with its walk's status; `POST` makes one (ADR 0098) |
| `evaluate` | `/evaluate` | Numbers a sweep may move, sweeps, walk-forward, the luck check (ADR 0047) |
| `watchlist_runs` | `/watchlist` | One strategy over the open watchlist with a portfolio, and the same runs by sector: each sector's share of it and its stocks alone against its ETF (`/watchlist/run`); the screener (`/watchlist/screen`) (ADR 0048, 0069) |
| `practice` | `/practice` | Trading by hand in a replay, and the ended sessions (ADR 0049) |
| `agents` | `/agents` | Paper agents (ADR 0086): create a draft, read, edit a draft (`PUT`, 409 once started), delete (with its journal); the journal (`/agents/{id}/journal`); a run to a cursor (`POST /agents/{id}/run`: a replay's day or moment, a forward agent's now), refused when the definition, a copy or a Python file changed since it started; `GET /agents/{id}/run` shows what the last run left, writing nothing (ADR 0089); `POST /agents/{id}/reconcile` (Reconcile now) and `GET` (the last report, ADR 0092) |
| `accounts` | `/accounts` | The live paper accounts in shekels, one a profile (ADR 0090): list and start (409 when the profile has one), `/accounts/{id}` (the account at its last run with the session's provisional layer), pause, resume and retire, `/accounts/update` (Update now: the service's step), `/accounts/notes?since=`, `/accounts/boards/{profile}` (the stored board), `/accounts/models/{profile}` (the models an account can run, with their side and edge); `POST /accounts/portfolio` (a portfolio account: several models, named, ADR 0094) and `/accounts/limits?profile=` (the strictest of the profiles' default limits); `/accounts/fills?symbol=` (every account's entries and exits of a symbol, LP2's markers, ADR 0150) and `/accounts/lessons` (the paper trades' returns by strategy with the family test, LP4, ADR 0153); `POST /accounts/trend` (an account on a row of the Portfolio board, ADR 0264), `POST /accounts/{id}/rule` (the stop rule from now on, ADR 0265); `/accounts/{id}/retire` takes the user's `reason` |
| `lifecycle` | `/lifecycle` | Every rule by its stage (idea, tested, paper, retired) with what it lacks to move on, whether it waits for the user and the sessions left until its record can be judged (ADR 0269), read from the boards, the saved models, the research agent and the accounts, and the failure log (`app/api/failures.py`, one document beside the boards; ADR 0266) |
| `journal` | `/journal` | The decision journal (DT13, ADR 0133): record a decision (`POST`), every decision with its outcome joined once, the calibration and the rules (`GET`), a note and a void; its tags (`/journal/tags`, `PUT /journal/{id}/tags`, LP3, ADR 0151); `GET`'s `lessons`: each tag against the decisions without it with the family test, the mean R by weekday and hour and each day's R in the exchange's clock, from the same entries (LP4, ADR 0153) |
| `evaluation` | `/agents/{id}/evaluation`, `/recommendations/{profile}/calibration` | A live account's or forward agent's record against its models' band, with each statistic and what it needs (`?compare=` another forward record; 422 for a replay), and a board's forecast calibration (ADR 0095) |
| `recommendations` (why) | `/recommendations/{profile}/why` | A ticket's explanation by Claude: `POST` makes it from the card's facts, `GET` reads the kept one (ADR 0098) |
| `recommendations` (filter) | `/recommendations/{profile}/filter` | The meta-label filter of the profile's model (`?model=`): ready, computing (walked once in the background) or failed with why (ADR 0097) |
| `recommendations` | `/recommendations/{profile}` | A profile's board of up to five order tickets from its saved model (`?model=`, `?capital=`, `?as_of=` a past day), or its "no edge" state (ADR 0089); the capital over its tickets, equally and by risk parity, under the profile's limits (`portfolios`, ADR 0094); each ticket's meta-label line on a board of now (`filter`, ADR 0097) |
| `leaderboard` | `/leaderboard/{profile}` | Each profile's final models: run, stop, save, Claude's families (ADR 0050, 0051; `DELETE /leaderboard/{profile}/families/{id}?reason=` keeps why one was dismissed, ADR 0266); `?sector=` reads the stored rows on a sector's symbols (ADR 0069); `/leaderboard/{profile}/passport` checks a row's robustness in the same background runner, `/passport/stop` ends a check (ADR 0262) |
| `trend_portfolio` | `/trend-portfolio` | The Portfolio board: the last run of one account of many assets, three ways side by side (ADR 0261); `/run` (409 while the runner is busy), `/stop`, `/passport` (a row's robustness check, ADR 0262); `fallen` says which of its ways fell before (ADR 0266) |

Contract details other sections rely on: `/bars` returns `{symbol, interval, adjusted, transform, timezone, bars,
has_more_before, source, stale, warnings, history_start, provider_window_days, regular_hours, provisional_from}`;
`/indicators/compute` returns column arrays aligned with `time` (`null` = warm-up/NaN) plus `warmup`, `lookback`
(= `total_lookback`), `display_shift` (§3.2, §5.1), `offsets` (bars each named output is drawn right or left of its
bar, ADR 0177), `note` (why the values are empty for good: a symbol without the volume the indicator reads, or no automatic
benchmark for it; the alert form and the CSV leave the indicator out) and `benchmark_note` (why nothing is drawn against
the benchmark there is: its bars could not be loaded, or too few of them are on the chart's; it can pass, so both keep
the indicator). With `indicator_interval` (LP8, ADR 0160: one of 1h, 4h, 1D,
1W, 1M, longer than `interval`, on an indicator whose registry entry has `higher_interval`) the indicator runs on
that interval's bars closed by now and each chart bar gets the last of them closed by then (`align_context`, the
backtester's context rule): `lookback` 0, `warmup` in bars of that interval, a marker on the first chart bar of
its longer bar only; anything else is a 422. Layouts, the default chart, templates and my defaults keep an
indicator's `interval` (left out of the JSON when null).

## 5. Schemas

### 5.1 Indicator registry entry

```python
@dataclass(frozen=True, slots=True)
class ParamSpec:
    name: str                    # "length"
    type: Literal["int", "float", "bool", "enum", "source"]
    default: int | float | bool | str
    label: str                   # shown in the settings panel
    min: float | None = None
    max: float | None = None
    step: float | None = None
    options: tuple[str, ...] = ()  # enum/source; sources: close, open, high, low, hl2, hlc3, ohlc4, hlcc4
    option_labels: tuple[str, ...] = ()  # R3b: display names of `options`, e.g. "HMA (Hull)"; empty = ids
    requires: str | None = None  # bool/enum param that switches this one on

@dataclass(frozen=True, slots=True)
class OutputSpec:
    name: str                    # "upper"
    label: str
    plot: Literal["line", "histogram", "area", "markers", "background"]
    color: str                   # default color, e.g. "#2962FF"
    line_width: int = 2
    style: Mapping[str, str] = field(default_factory=dict)  # frontend style keys, see below
    requires: str | None = None  # as ParamSpec.requires: the line exists only while switched on

@dataclass(frozen=True, slots=True)
class IndicatorSpec:
    id: str                      # "bb" — stable, used in layouts & tests
    version: int                 # bump when output semantics change
    name: str                    # "Bollinger Bands"
    short_name: str              # "BB"
    category: Literal["moving_averages", "bands", "oscillators", "volatility", "volume", "structure"]
    overlay: bool                # True: price pane; False: own pane
    inputs: tuple[Literal["open","high","low","close","volume"], ...]
    params: tuple[ParamSpec, ...]
    outputs: tuple[OutputSpec, ...]
    warmup: Callable[[Params], int]  # NaN bars at the start of the output that starts last
    compute: Callable[[BarFrame, Params], dict[str, np.ndarray]]  # pure
    learn_slug: str              # "bollinger-bands" -> docs/indicators/bollinger-bands.md
    description: str = ""
    levels: tuple[float, ...] = ()        # e.g. (70, 50, 30)
    level_fill: tuple[float, float] | None = None  # U1a: shade between two levels, e.g. (30, 70)
    lookback: Callable[[Params], int] = length_lookback  # R3a/R3b, see section 3.2
    shift: Callable[[Params], int] = no_shift          # plot offset (core.shift), adds to total_lookback
    display_shift: Callable[[Params], int] = no_shift  # bars the chart draws outputs to the LEFT (pivots)
    offsets: Callable[[Params], Mapping[str, int]] = no_offsets  # per output, right (> 0) or left (ADR 0177)
    needs_volume: Callable[[Params], bool] = reads_volume_ma     # the no-volume note (ADR 0177)
    intraday_only: bool = False      # values only on intraday bars (VWAP); all NaN on daily and longer
    regular_session: bool = False    # anchored to the regular open: NaN on pre-market bars (extended hours)
    for_symbol: Callable[[Params, SymbolInfo], Params] | None = None  # params taken from the chart's symbol (calendar)
```

`GET /indicators` serialises everything except `warmup`/`compute`/`lookback`/`shift`/`display_shift`/`for_symbol`
(`display_shift` is sent in the compute response instead; R3a: `ParamSpec` also has `label`, `step`, `options`;
`OutputSpec` has `label`, and `readable` (ADR 0177: false for an output drawn left of its bar, which no rule may
read; `IndicatorSpec.rule_outputs()` is the list every rule check uses); `offset` is limited to `>= 0` so a plotted value never reads a later bar; R3b:
`ParamSpec.option_labels`; G7, ADR 0076: `category_label`, the category's UI name from `CATEGORY_LABELS`, also on
the learn index's indicator pages). Moving-average types live in one dispatcher, `app/indicators/ma.py` `MA_TYPES` (15 types
with warm-up, lookback and minimum length), used by every MA indicator and composite. A `markers` output is drawn by
`ChartEngine` as arrows on the main price series (`createSeriesMarkers`: +1 = `arrowUp` below the bar, −1 =
`arrowDown` above it); legends skip it. A `background` output tints the chart behind the bars (the regime label,
ADR 0014). The frontend builds the settings dialog purely from `params` + `outputs` → adding an indicator needs no
frontend change.

R3c adds the output `style` keys the frontend reads: `fill_to` + `fill` (shade between this output and the named one,
a `BandFill` series primitive: BB, RSI bands); histogram colours `up` / `up_weak` / `down` / `down_weak` (MACD: rising or
falling, above or below zero); `price_scale: "volume"` (drawn on the volume histogram's scale: Volume SMA) and
`format: "volume"` (legend in K/M/B: OBV). Later rounds add marker colours `up` / `down` (MA Cross), `line_type: "step"`
(Previous Period High/Low/Close) and `shape: "circle"` + `position: "above"` | `"below"` (Pivots: a circle above the high
or below the low bar). `overlay: false` gives each instance its own pane below the price (stretch
0.3, removed with its last series), with `levels` as dashed price lines and a legend at the top of the pane.
U1a: `level_fill` (RSI 30–70, Stochastic 20–80) is shaded in the line's colour at 8% by the same `BandFill` primitive.
Pane separators are resizable (`layout.panes`); auto-fit changed on the price axis is reported back to the UI.
`ParamSpec.requires` / `OutputSpec.requires` name the bool or enum param that switches them on (true, or not `"none"`):
the settings panel greys such inputs out, and the legend and chart leave such inputs and lines out (RSI smoothing and
its Bollinger Bands). VWAP needs the bar's `session` (`BarFrame.session`, intraday only) and is NaN on daily bars.

### 5.2 Drawings document (schema version 1)

```jsonc
{
  "schema_version": 1,
  "symbol": "AAPL",
  "revision": 7,
  "drawings": [
    {
      "id": "9b1d6c2e-...",             // UUID, client-generated (crypto.randomUUID())
      "type": "fib_retracement",        // tool id from the frontend tool registry
      "points": [                        // anchors in data space, never pixels
        { "time": 1730073600, "price": 226.15 },   // UTC epoch seconds of the anchor bar's open
        { "time": 1732579200, "price": 237.81 }
      ],
      "style": { "line_color": "#787B86", "line_width": 1, "line_style": "solid" },
      "props": {                         // tool-specific, validated per type
        "levels": [ { "value": 0.618, "visible": true, "color": "#089981" } ]
      },
      "locked": false, "hidden": false, "z": 3,
      "created_at": "2026-11-22T19:00:00Z", "updated_at": "2026-11-22T19:05:00Z"
    }
  ]
}
```

Rules: anchors store the **UTC epoch second of the bar open**; when rendered on another interval the anchor maps to the
bar containing that instant (logical index), with fractional interpolation inside the bar and linear extrapolation beyond
the last bar using the bar spacing. `props` is one pydantic model, `DrawingProps` (`extra="forbid"`: `text`, `font_size`,
`fill`, `levels`, `unit`, `returns`, `basis`); `ALLOWED_PROPS` lists the ones each tool may set, checked in `Drawing` (`app/models/drawings.py`).
Migrations: `schema_version` bump + a pure migration function `v1 → v2`, tested.

R4a implementation: `GET/PUT /api/drawings/{symbol}` (PUT body `{revision, drawings}`; a stale revision is 409
`revision_conflict`), SQLite `app.db` (`storage/drawings.py`), `props` per tool: `text` {text, font_size}, `rectangle`
{fill}; R4b adds `fib_retracement` / `fib_extension` {levels: [{value, color, visible}], at most 24} and the
`parallel_channel` (3 anchors: base line A–B, C on the parallel line), `price_range`, `date_range` and
`date_price_range` tools (no props). P3 adds `return_range` {unit: year|month|week|day|bar: the equivalent compound
return $(P_2/P_1)^{1/m} - 1$ per unit, $m$ = the span in calendar days / days per unit, or in bars} and `stats_range`
{returns: log|simple, basis: close|open}, whose statistics (histograms of the bar returns and of their change, normal
curve, mean, std, annualised with the range's own bars per year) the Statistics side-panel tab computes from the
chart's bars (`drawings/returnStats.ts`). Fib levels are prices placed through the price scale (correct on log scale);
retracement $p(r) = p_1 - r(p_1 - p_0)$, extension $p(r) = C + r(B - A)$. Lightweight Charts maps only whole logical
indexes to x (a fraction returns 0), so `anchors.logicalToX` interpolates between the two neighbouring bars. Frontend: `drawings/` holds the pure parts (geometry, anchor mapping, magnet, `shapes.ts` shared by the hit test and
the canvas renderer, `DrawingManager` for pointer/keyboard interaction); `chart/drawingLayer.ts` is one series
primitive that projects every anchor at paint time; `store/drawingStore.ts` + `useDrawingsSync` load and save (debounced
600 ms, flushed on a symbol switch).

### 5.3 Layout document

Schema v2 (G9, ADR 0085): `{schema_version: 2, name, revision, updated_at, grid: "1x1"|"1x2"|"2x1"|"2x2", active,
sync:{symbol, interval, crosshair, time}, charts:[chart]}`, at most four charts (the hidden ones too, in grid order;
the grid's charts must exist and `active` must be a shown one). A chart is `{symbol, interval, chart_type, scale_mode,
auto_scale, adjusted, indicators:[{uid, id, params, styles:{<output>:{color, line_width}}, visible, pane_stretch}],
visible_range:{from, to, ahead?}|null, compare:[symbol]}` (R6; `ahead`, the empty bars right of the newest one, only
when the view ended on it (QW7-9); `compare` from U3; `chart_type` also `baseline` and
`scale_mode` also `indexed` from LP7, ADR 0158; `backdrop`, the chart's own background, from ER5, ADR 0235, left
out when it has none), the whole of a v1 layout: a stored v1
document is read as that chart alone in the 1x1 grid (`layout_v1_to_v2`, a `DocumentStore` upgrade step), and a v1
`PUT` body is saved so. A hidden chart whose symbol left the universe is dropped on `PUT`. The list's summaries carry
the active chart's symbol and interval and the grid. Stored with watchlists (`{name, revision, sections:[{title, symbols}]}`) in
`app.db` through one generic `storage/documents.py` (a table per kind, optimistic revisions, `migrate()` per schema
version). The frontend keeps the open layout's name in localStorage, loads it on start and autosaves it a second after
any change (and on `pagehide` with `keepalive`); on a 409 the window's chart wins on top of the newer revision. A window
that has not shown its chart yet (a page on a second screen) saves nothing (ADR 0245).
Drawings stay per symbol (§5.2), not in the layout.

Undo/redo (R6) is one history of **snapshots** per chart (`store/historyStore.ts`; the active chart's is in the
store, the others' are kept aside and swapped in with their chart, G9), not commands: chart (symbol + interval),
indicator instances, or the drawings of one symbol, each with its state before and after. The stores' own changes are
recorded by subscription; changes of one kind closer than 600 ms merge into one step; opening a layout clears it.

### 5.4 Bar replay (R7)

The chart shows `bars[0..cursor]`; indicators, pivots and previous-period levels are **not** recomputed per step: the
values computed over all loaded bars are cut at the cursor. That is exact because every registered indicator satisfies
`compute(bars)[k] == compute(bars[:k+1])[k]` (tested for all of them, daily and intraday); a pivot is stored at its
confirming bar, so one confirmed after the cursor is cut too. Gaps: those after the cursor are dropped, and a fill after
the cursor is shown as still open. The cursor is a bar time (stable when older pages load); the interval is locked.
With several charts (G9) the replay runs on the active chart; the grid and the active chart are locked, and every
other chart shows its bars closed by the end of the cursor bar (`syncTime.closedBy`), the same no-lookahead rule.

## 6. Time conventions

- **Storage**: bars keyed by `ts` = UTC epoch seconds of the bar open; daily bars use the session date at 00:00 UTC as
  `ts` (no separate date column); the symbol's exchange timezone (`America/New_York` for US, `Asia/Jerusalem` for Tel
  Aviv) is in the symbol metadata.
- **API → chart**: daily and above → business-day string `"YYYY-MM-DD"` (session date; week bars keyed by the first
  trading day of the week, month bars by the first trading day of the month). Intraday → UTC epoch seconds.
- **Sessions (R1b)**: every intraday bar belongs to a trading session identified by its session date, the same date as
  that session's daily bar: `date(wall + 24h - session_start)` when the symbol has `session_start` (CME futures
  `18:00`, ICE DXY `20:00`, forex `17:00`, all New York time), else the exchange-local calendar date
  (`app/data/sessions.py`). 4h bars are anchored to the session's first bar (US stocks 09:30/13:30; futures
  18/22/02/06/10/14). Intraday dividend adjustment uses the factor of the session's daily bar.
  `BarService` puts these session day numbers on intraday frames as the optional `BarFrame.session` column (R3c; kept
  by `take`/slicing, `None` for daily+ and synthetic frames); session-anchored indicators (VWAP) read it and return
  all-`NaN` without it.
- **Display**: Lightweight Charts has no time-zone support. `ChartEngine` converts intraday UTC timestamps to
  "wall-clock seconds" in the display TZ (`utc + offset(tz, utc)`, `chart/timeZone.ts`) before `setData`. The display
  TZ defaults to `Asia/Jerusalem` and is configurable in Settings (a fixed zone or the symbol's exchange zone;
  `store/settingsStore.ts`, `components/useDisplayTimeZone.ts`); offsets come from `Intl.DateTimeFormat`, cached per UTC day and
  computed per bar on DST days, so the shift is exact. The crosshair reports a bar index, never a shifted time, so no
  reverse conversion is needed. Only the chart layer knows about this shift; the bottom-bar clock shows the same zone.
- `until` / `start` / `end` of `GET /bars` and `GET /analysis/gaps` (`until`) are ISO dates (`2026-11-20`),
  interpreted as **inclusive**. For intraday intervals they are session dates and select whole sessions. `/bars?before=`
  is UTC epoch seconds (exclusive). In `POST /indicators/compute`, `start`/`end` are UTC epoch seconds of bar starts
  (inclusive) and `until` an ISO date. `GET /spread` takes `start`/`end` as UTC epoch seconds (inclusive).

## 7. Indicator verification harness

Treat every indicator like a DUT:

| Layer | What | Where | Tolerance |
|---|---|---|---|
| Directed tests | Hand-computed vectors (5–30 bars), edge cases: constant series, `n=1`, `n > len`, NaN in input, zero volume, flat high=low | `tests/unit/indicators/test_<id>.py` or by family (`test_ma.py`, `test_composites.py`, `test_core.py`, ...) | exact or `1e-12` |
| Golden model | Independent scalar loop implementation of the Pine semantics (`tests/golden/models.py`), compared on all fixture symbols, **every bar** including warm-up NaN positions | `tests/golden/test_golden_*.py` (grouped by family: MA, bands and oscillators, structure, volatility, calendar, forecast signal) | `rtol=1e-9, atol=1e-12` |
| Second reference | TA-Lib on the converged region (per-indicator documented offset) | `tests/golden/test_talib_ma.py`, `test_talib_bands_oscillators.py` | `rtol=1e-9` (looser only with a written reason) |
| Properties | hypothesis-generated OHLCV (valid by construction): bounds, monotonicity, constant-input, scale/shift equivariance (SMA(a·x+b)=a·SMA(x)+b), **prefix invariance (no lookahead)** | `tests/property/` | `1e-9` relative |
| Scoreboard | Golden runs write a CSV report (max abs/rel error per indicator×symbol) to `backend/.reports/` | CI artifact | — |
| Manual cross-check | 3 AAPL 1D dates per indicator vs TradingView values typed by the user | `tests/golden/tv_crosscheck.json` | display precision (2 decimals) |

A shared `check_no_lookahead(spec, bars, k)` helper (`tests/golden/harness.py`) asserts
`compute(bars)[k] == compute(bars[:k+1])[k]` for random `k` — used by the property tests and by
`tests/golden/test_replay_no_lookahead.py` (every registered indicator, daily and intraday: the R7 replay DoD).

The backtest engine is verified the same way: a scalar golden model (`tests/golden/backtest_model.py`,
`test_backtest_golden.py`) and property tests of the engine and the signals (`tests/property/test_backtest_properties.py`,
`test_signals_properties.py`). Its numbers are also recorded (`tests/engine_runs.py`, `tests/api/test_engine_snapshot.py`,
ADR 0331): a round moves them only on purpose, with `scripts/engine_snapshot.py`'s table of before and after.

## 8. Caching & rate-limit policy

- **Files**: everything the app writes lives in `CHARTLAB_DATA_DIR` (default `data/`, gitignored): `bars.db` (market
  and macro data, disposable) and `app.db` (the user's documents).
- **Bar cache** (`bars.db`, SQLite, WAL; `app/data/cache/bar_cache.py`, ADR 0005): table `bars(symbol, interval, ts,
  open, high, low, close, adj_close, volume, source)`, PK `(symbol, interval, ts)`; table `coverage(symbol, interval,
  start_ts, end_ts, fetched_at, source)`, PK `(symbol, interval)`; table `meta(key, value)` (schema version). Only the
  base intervals are stored: `1s` (Alpaca only, from SIP trades, ADR 0052), `1m`, `5m`, `1h`, `1D`. On read, `5s`/`10s`/
  `15s`/`30s` are resampled from `1s`, `2m` from `1m`, `10m`/`15m`/`30m`/`90m` from `5m`, `4h` from `1h`, `1W`/`1M` from
  `1D` (cheap, always consistent; ADR 0017). Extended-hours series are separate series under the key `<base>+ext`
  (`1m+ext`, `5m+ext`; ADR 0045).
- **Refresh policy** (`BarService`): the first request for a symbol and base interval downloads the full available
  history (intraday: the last 729 / 59 / 29 days Yahoo allows for 1h / 5m / 1m; older cached bars are kept, so the
  history grows). Later requests are served from the cache for `refresh_ttl_s` (900 s; 60 s for 1s, 1m and 5m); after
  that the last 10 days (1D) / 5 days (1h) / 2 days (5m, 1m) are re-downloaded (late corrections, the still-forming
  bar). If that overlap disagrees with the cache (a new split or dividend changed the adjusted history), the full
  history is downloaded again and replaces the cache; intraday bars older than the download are kept, rescaled to the
  new adjustment. `1s` bars start with the newest half hour of trades and then fetch only the trades since the last
  cached second. `python -m app.data.collect` (`scripts/collect-intraday.ps1`, scheduled by `install-collector.ps1`)
  refreshes once a day what cannot be recovered later: Yahoo's 1m, 5m and 1h windows of the watchlist symbols
  Alpaca does not serve, so their minute history has no gaps (and every symbol's daily bars).
- **The backfill queue** (ADR 0066, `app/data/backfill.py`): `/api/quotes` and the sector views read the cache only
  (`BarService.cached`) and ask the queue for what is missing or stale; the queue downloads every symbol's daily
  bars at every start, and after Start the US symbols' 1h and 5m bars back to 2016 (1m for the symbols marked),
  the shallowest series first. Its Alpaca calls wait while a chart loads. `OFFLINE=1` runs no queue.
- **Alpaca series** (ADR 0042, with `alpaca` in `DATA_PROVIDERS` and both keys set): US stocks and ETFs take 1m, 5m and
  1h from Alpaca's SIP (1h built from 30Min, regular hours only, bars that ended 16 minutes ago at the latest). An
  intraday series is refreshed only by the provider that filled it; Alpaca replaces a Yahoo-collected series on its
  first refresh. The first download is 60 days of 1m, a year of 5m and 1h since 2016; scrolling back downloads older
  chunks to 2016 (`collect --backfill` ahead of time). During the session `/bars` appends Yahoo's newest bars,
  unstored, and marks them with `provisional_from` (drawn faded). With the live feed on (ADR 0060) the minutes built
  from IEX's trades are laid over that tail: a bar's range and close follow the trades, and a bar Yahoo has not served
  yet is added without volume.
- **Spread cache** (`bars.db`, `app/data/cache/spread_cache.py`, ADR 0055): `spread` (per-second sums), `spread_chunks`
  (the five-minute chunks stored whole), `spread_marks` (the time-of-day samples). Quote history never changes, so
  nothing expires.
- **Macro series** (ADR 0018): `MacroService` keeps Bank of Israel series in `bars.db` (`macro`, `macro_fetch`), serves
  them for 6 h, then downloads the whole series again; the same rate limit, backoff, circuit breaker and
  stale-while-error rules as the bars; `OFFLINE=1` reads `backend/fixtures/macro/` (`scripts/make_macro_fixtures.py`).
- **`app.db`** (`storage/`): drawings (`DrawingsRepository`), synthetic definitions (`SyntheticSymbols`), and
  `DocumentStore` tables `layouts`, `templates` (ADR 0156), `screens` and `screen_results` (ADR 0161), `watchlists`, `seeds` (what was seeded once, ADR 0064), `scenarios`, `strategies`,
  `research`, `ideas`, `trials`, `practice`, `leaderboard`, `agents`; the agents' journal (`agent_journal`,
  append-only by triggers, ADR 0086), the bars each live run read (`agent_seen`, append-only) and the last
  reconciliation (`agent_reconciliation`, ADR 0092). Every connection opens in WAL mode and waits 30 s for a
  writer (the leaderboard writes from a thread; ADR 0056).
- **Throttling**: each provider owns a token bucket (Yahoo `TokenBucket(rate=2.0, capacity=4)`: 2 req/s, burst 4;
  Tiingo 50/h, burst 10; Alpaca 190/min, burst 10, under the free plan's 200; the Bank of Israel 1/s, burst 2) +
  exponential backoff with full jitter on rate limiting (`retry_with_backoff`, base 2 s, max 60 s, 3 tries per fetch) +
  a circuit breaker per provider (skipped for 10 min after 2 consecutive failures; the next provider in
  `DATA_PROVIDERS`, default `yahoo,tiingo`, is tried).
- **Stale-while-error**: if every provider fails, cached data is served with `stale: true` in the response and the
  reason in `warnings` (no header); with no cache the request fails with 503 `data_unavailable`.
- **Frontend**: TanStack Query `staleTime` 60 s for bars and indicator values (minute charts re-fetch every 60 s); quotes 30 s with a 60 s
  `refetchInterval`; `Infinity` for symbols, watchlists, the indicator registry and learn pages.
- **Offline**: `OFFLINE=1` → only the `fixtures` provider is registered (no live feed, no corporate actions). It reads
  CSV snapshots from `backend/fixtures/{daily,1h}/` (and `5m/`, `1m/` where present; the intraday window does not apply
  offline), which `scripts/make-fixtures.ps1` (`make_fixtures.py`) generates and commits on the user's machine; until
  that has run, only the small synthetic test fixtures in `backend/tests/fixtures/` are committed.
- **Symbol universe**: `backend/config/universe.toml` (order = watchlist order; `group` = section of the unsaved
  Default, except the sector and Tel Aviv groups, which make the Sectors watchlist saved once at start-up and
  remembered in `app.db`'s `seeds` table, ADR 0064; each symbol may carry `sector`, `industry` and `about`).

## 9. Error handling

- Backend raises typed domain errors, subclasses of `ChartLabError` (`app/errors.py`, and one per router where needed,
  e.g. `LayoutNotFoundError`, `InvalidStrategyError`), each with an HTTP status and a `code` (`symbol_not_found`,
  `revision_conflict`, `interval_unavailable`, `data_unavailable`, `invalid_params`, `invalid_plan`,
  `not_enough_history`, ...). One handler maps them to problem+json (`type`, `title`, `status`, `detail`, `instance`,
  plus `code`; a planner date error also names its input, `field`, and the date that clears it, `fix`, ADR 0081).
  Provider failures (`ProviderError`, `RateLimitedError`) stay inside `BarService`. Unexpected errors →
  500 `internal_error` with a correlation id logged.
- Validation errors from pydantic → 422 problem+json `validation_error` with the field errors; the number-range
  middleware answers the same way. The Host/Origin middleware answers 400 `invalid_host` / 403 `foreign_origin`.
- Claude errors (no key, rate limit, an answer that fails its checks after one repair round) are problem+json from
  `assistant/claude.py`; the frontend shows them in the Strategy tab.
- Data validation (R1): bars are sorted by time; duplicates (the last one is kept), non-finite or non-positive prices,
  `high < max(open, close)`, `low > min(open, close)`, negative volume → bar dropped; the number of dropped duplicate/invalid bars is reported in the response's `warnings`
  (`app/data/validate.py`). A price at or below zero stays dropped for futures too (the user's decision, 2026-12-26):
  crude oil has no bar on 2020-04-20 and 2020-04-21. Calendar-gap warnings (missing sessions) are not implemented (backlog).
- Frontend: `api/client.ts` turns a problem+json into an `ApiError` (`status`, `code`, `detail`, `field`, `fix`); load errors (chart,
  watchlist, panels) are shown as inline states with a Retry button; toasts are used for undo, confirmations and save
  failures. Lazy-loaded parts (planner, Strategy tab, learn drawer) sit behind a `LazyBoundary`.

## 10. Security & safety

- Single-user local app. Both servers listen on `127.0.0.1`; no auth.
- **The phone's door** (PH1, ADR 0320): a third port on `127.0.0.1` (8473), opened by `app.serve` only after `scripts/phone-setup`, and told from the
  others by the socket a request came on. One host name, nothing from the internet, our own origin, a paired phone (a one-time code for a key in a
  `__Host-` cookie, its SHA-256 in `data/phone/paired.json`), and a closed list of what may be read (`READS` of `app/phone/door.py`): every other
  route is a 403, a new one too. `tests/api/test_phone_door.py` asks for every route of the app and compares `app.db` before and after. Only what
  installs the app (its manifest and icons) needs no key, and answers at the door alone are compressed (PH2, ADR 0321). The phone keeps what it read for
  seven days and shows it only while the computer does not answer (PH4, ADR 0323; `src/phone/kept.ts`, `public/phone-sw.js`); the page it gets without a
  key deletes all of it. The review is [PH_REVIEW.md](PH_REVIEW.md).
- **This machine only** (ADR 0056): a request whose `Host` is not in `CHARTLAB_ALLOWED_HOSTS` (default `localhost`,
  `127.0.0.1`, `::1`) is a 400 (DNS rebinding); a POST/PUT/DELETE whose `Origin` is not the app's own page (an allowed
  host on a port of `CHARTLAB_CORS_ORIGINS`, or the backend's own `/api/docs`) is a 403 (CSRF). Requests without an
  `Origin` (scripts, tests) pass.
- **What a page may do** (DH1, ADR 0291): every answer carries a Content-Security-Policy (the page runs and loads only what
  this server gives and speaks to it alone; `style` attributes, `data:` and `blob:` pictures and fonts are allowed), no
  framing by another site, no guessed types and no referrer. `/api/docs` has a policy of its own for Swagger's host. An E2E
  test fails on anything the policy blocks (`failOnBlocked`).
- **The second folder's backups** are encrypted with `BACKUP_PASSWORD` (`storage/sealed.py`: scrypt, AES-256-GCM). A test
  fails on a key, an `.env` or a real database in git (`test_no_secrets.py`), and the nightly run opens an issue on a known
  vulnerability (`scripts/audit_deps.py`).
- **Bounded inputs** (ADR 0056): every number in a JSON body must be finite and within ±1e15 (`LARGEST`); requests with
  a large memory footprint (simulations, sweeps) are estimated and refused above 2 GB (`MEMORY`); calendar-building
  dates stop at 2200-12-31. Time is not capped.
- **Keys** only via `.env` (`SecretStr` in `Settings`; never committed, logged, recorded in fixtures or sent to the
  frontend).
- **Market data only** (CLAUDE.md §10, ADR 0040): Alpaca is used through `data.alpaca.markets` and
  `stream.data.alpaca.markets` over plain HTTP/WebSocket, no SDK; no trading, account or order endpoint is called, and
  `tests/unit/test_alpaca_safety.py` fails if code or scripts name another Alpaca host. No broker integration, no
  order routing, no real money; the P5 agent is paper-only by construction (no broker adapter interface exists).
- **Claude** (ADR 0039): called only on the user's request from the Strategy tab, the Research area and the
  leaderboard; what is sent is stated per call (`assistant/*.py`), and out-of-sample results are never sent (ADR 0043).
- **Python strategies** run in the backend process: they are the user's own files in `strategies/`. The API can save a
  proposed file as a new file but never replaces one; the Origin check keeps other sites from doing so (ADR 0056).

## 11. Extensibility hooks for Phase 5

Phases 2 (learn pages), 3 (built-in indicators and tools designed with the user) and 4 (strategies and backtesting,
plan in `docs/PHASE4_PLAN.md`) are complete. What Phase 5 (the paper agent, planned in `docs/PHASE5_PLAN.md`:
recommendations per trader profile and live paper accounts) builds on:

| Need | Already present |
|---|---|
| No lookahead | `BarService.get_bars(until=...)` truncates before adjusting and resampling; every indicator passes `check_no_lookahead` (value at bar t uses bars ≤ t); a Python strategy is re-run on shorter histories and refused if an early signal changes; the replay cursor is the same clock |
| Signals | Pure indicator functions over numpy arrays (one implementation for chart, learn pages, backtester, agent); rules strategies and Python strategies (`backtest/signals.py`, `python_loader.py`) |
| Execution model | The backtest engine (next-open fills, stops, sizing, costs, measured spread, trade caps per profile) and its cut at a replay `cursor`; practice by hand in a replay |
| Validation | Trials per rules structure, Deflated Sharpe, sweeps, walk-forward, the luck check, the 70/30 hold-out, each profile's leaderboard and saved final models |
| Probabilities | The forecast (quantiles k bars ahead), the volatility engine (HAR forecast), VaR/ES and the regime label are causal and per-bar: usable as filters or sizing inputs |
| Synthetic markets | `analysis/synthetic.py` scenarios and the synthetic symbols (parametric, shuffled copies) for known-answer tests |
| Live data | The IEX live feed and the provisional tail (prices only, never stored) |
| P5 | No broker interface by design; the agent runs on replay windows and, forward, on closed bars as they arrive, with virtual money only |
| The frame (AG0, ADR 0086) | An agent document frozen by a hash, the journal, `close_times` / `open_times`, the engine's `orders`, `executions`, `marked` and `decide_last`, `combine`'s `opens`, `sold` and `scale`, `/api/agents` |
| Order types (AG1a, ADR 0088) | `EntryOrder` in the strategy model, fills through a bar, expired and cancelled orders counted, break-even and scale-out, the order type as a leaderboard number, orders in the journal |
| Recommendations (AG1b, ADR 0089) | `engine.position_at`, `Run.held`, `evaluation.min_track_record` (MinTRL), `SavedModel.evidence`, `/api/recommendations`, `GET /agents/{id}/run`, the Agents view |
| Live accounts (AG2, ADR 0090) | `Shekels`, the `pause` / `resume` / `retire` rows, a fixed `bars_per_year`, `AgentService` and its notes, `BarService.history(fresh_after=...)`, `/api/accounts`, the short-only leaderboard side, the background backend (`install-agents.ps1`) |
| Reconciliation (AG3, ADR 0092) | `agent_seen` and the run's `detail.seen`, the final run, the closed list of reasons, the shortfall against SIP and the auctions, the tape check of limit orders, the slippage proposal, `AlpacaProvider.trade_pages`, `/api/agents/{id}/reconcile` |
| Portfolios and limits (AG4, ADR 0094) | `weighting`, `target_volatility_pct`, a strategy's `weight` and `limits` in the definition, `portfolio.admit` and `Gates`, the daily loss stop, the kill switch on final bars, the `block` and `kill` rows, `RiskOut`, `accounts.LIMITS` and `strictest`, `POST /accounts/portfolio`, `/accounts/limits`, `BoardOut.portfolios` |
| Honest evaluation (AG5, ADR 0095) | `SavedModel.walk`, `record.ModelRecord` and `Records` (`model_records`), `evaluation.band` and `simultaneous` (B4's `stationary_index` with `n`), `evaluation.reliability` (shared with B3), `evaluate.EvaluationOut`, `/agents/{id}/evaluation`, `/recommendations/{profile}/calibration`, the service's `bands` state and notes, `EquityChart`'s band |
| The meta-label filter (AG6, ADR 0097) | `SymbolRun.trades`, `Held.trades`, `record.walk_model`, `record_of` and `Background`, `meta_models` (IRLS, Fellner–Schall REML, P-splines, the rule), `meta_filter` (features, uniqueness, the purged walk, the null, `Filters`, `meta_filters`), `meta:<profile>` trials, `SpreadProfiles.daily`, `Ticket.filter`, `/recommendations/{profile}/filter`, `FilterCard` |
| A bot's life (BT4, ADRs 0264 to 0266) | `TrendPlan` and `stop_below_band` in the definition, `agent/trend.py`, `POST /accounts/trend`, the `rule` row and the `below_band` pause, `/api/lifecycle`, the `failures` document, `Seen` and `fold`, `agent.strategy_of`, `ReasonDialog` |
| Agents' Home (BT5, ADR 0269) | `Bot.waiting` and `Bot.left` in `/api/lifecycle`, `AgentsHome`, `useAccountViews`, `ordersText`, `routes.MOVED` (the old addresses), settings v6 |
| An asset that stops trading (BT6, ADR 0271) | `models.bars.ENDED`, `trend.answered` and `_ended`, `TrendLeg.ended`, the bar cache's `clear`; a model in use: `AgentService.running`, `deps.get_running`, 409 `model_in_use` |
| Claude as a research assistant (AG7, ADR 0098) | `claude.guard` and `ClaudeGuardError`, `Settings` secrets in `app.state.secrets`, `why.check_placeholders`, `/recommendations/{profile}/why` (`explanations`), `/reviews` (`reviews`), `Idea.source="review"`, `leaderboard.family_of`, `add_families`, `Jobs.walk` and `resume_run`, `TicketWhy`, `Reviews` |
