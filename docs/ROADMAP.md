# ChartLab Roadmap

> One round per session. A round ends with: full test/lint/typecheck green, HANDOFF.md updated, demo checklist, and
> the user's approval. Checkboxes are updated at the end of each round.
>
> **Session order, model/effort per session and the moving-average maths: [PLAN.md](../PLAN.md)** (2026-11-22). R3 is
> split into R3a (engine + SMA/EMA/WMA/RMA), R3b (generalised MA family), R3c (bands & oscillators); L1 (learn pages
> for the MA family, pulled forward from Phase 2) and U1 (UX pass) are inserted before R4.

| Round | Title | Size | Status |
|---|---|---|---|
| Stage A | Research, architecture, docs | M | ✅ Done (2026-11-22) |
| R0 | Scaffolding & quality gates | M | ✅ Done (2026-11-22) |
| R1 | Market data layer | L | ✅ R1a + R1b done (2026-11-22); real fixtures pending on the user's machine |
| R2 | Chart core | L | ✅ R2a + R2b done (2026-11-22) |
| R3 | Indicator engine v1 (R3a, R3b, R3c — see PLAN.md) | L | ✅ R3a, R3b, R3c (2026-11-23) |
| L1 | Learn v1 for the MA family (from Phase 2) | M | ✅ (2026-11-23) |
| U1 | UX pass (U1a polish + motion + half screen; U1b watchlist, palette, theme; U1c structural cleanup) | L | ✅ U1a + U1b + U1c (2026-11-23) |
| R4 | Drawing tools v1 (R4a core + lines/shapes/text; R4b Fib, channel, ranges) | L | ✅ R4a + R4b (2026-11-23) |
| R5 | Market structure & reference values | M | ✅ (2026-11-23) |
| R6 | Persistence, layouts & UX polish | L | ✅ (2026-11-23) |
| R7 | Bar Replay | M | ✅ (2026-11-23) |
| Review | Phase-1 review, Phase-2 plan | S | ✅ (2026-11-23) |
| P2 | Education: a learn page for every indicator, labs, glossary, exercises | L | ✅ P2a–P2d (2026-11-24) |
| P3 | Built-in indicators and tools designed with the user (Return, Statistics, Forecast, Volatility, Trade plan, VaR/ES, Regime) | L | ✅ (2026-11-24 – 2026-11-25) |
| U2 | Appearance: theme presets, accent, text size, chart backgrounds, heatmap (ADR 0015) | M | ✅ (2026-11-25) |
| U3 | Chart tools: compare, patterns, icons, eraser, zoom box, Go to date, forecast pointer, animated backgrounds (ADR 0016) | L | ✅ (2026-11-26) |
| Review 2 | Docs refresh after Phases 2–3, versions and limits, the Phase-4 plan | S | ✅ (2026-11-26) |
| D0 | Minute intervals 1m–90m, accumulated intraday history, daily collector (ADR 0017) | M | ✅ (2026-11-26) |
| PH | Home vs Market: apartment (mortgage tracks, rent, dwelling index) vs the stock market, A/B and A+B, history and statistics, rounds H0–H5 ([HOME_VS_MARKET_PLAN.md](HOME_VS_MARKET_PLAN.md)); before P4 | XL | H0–H5 ✅ (2026-11-26) |
| PJ | Withdrawals: a starting capital (an account, an apartment or both), a fixed or a percent withdrawal rule, what is left over time, the unknown-basis tax bounds, history and simulated worlds, rounds J0–J4 ([WITHDRAWAL_PLAN.md](WITHDRAWAL_PLAN.md)) | L | ✅ J0–J4 (2026-11-27): Phase J closed |
| PK | Synthetic symbols (a dwelling-price symbol, a parametric one, a shuffled copy of a real one) and the open completions of Phases H and J, rounds K0–K4 (below); after PJ, before P4 | L | K0 ✅, K1 ✅, K2 ✅ (2026-11-27), K3 ✅, K4 ✅ (2026-11-28, approved; ADR 0031 to 0035): Phase K closed; open for the user: the run on real data, regulation 5 |
| PA | Market data from Alpaca (data only): years of minute bars, bars to the second from trades, quotes and spreads, live prices; rounds A0–A4 ([ALPACA_PLAN.md](ALPACA_PLAN.md)); recommended before P4 | XL | ✅ A0–A4 (2026-11-28 – 2026-11-30; ADR 0040, 0042, 0052, 0055, 0060, 0045, 0061): Phase A complete |
| P4 | Strategies and backtesting by trader profile (Day, Swing, Position, Long-term), rounds B0–B7 ([PHASE4_PLAN.md](PHASE4_PLAN.md)) | XL | B0 ✅, B1 ✅ (2026-11-28, ADR 0036, 0037); C0 ✅ (ADR 0038); C1 ✅ (ADR 0039); C2 ✅ (ADR 0041); C3 ✅ (ADR 0043); B2 ✅ (ADR 0044); B3 ✅ (ADR 0046); B4 ✅ (ADR 0047); B5 ✅ (ADR 0048); B6 ✅ (ADR 0049); B7a ✅ (ADR 0050); B7b ✅ (ADR 0051): Phase 4 complete |
| R3V | Review 3: a broad review of the whole app that finds problems and fixes them, rounds V0–V8 ([REVIEW3_PLAN.md](REVIEW3_PLAN.md)); before P5 | XL | done (2026-12-01): V0 and V1a reviewed (2026-11-29, [REVIEW3.md](REVIEW3.md)); V1a's 15 findings closed (ADRs 0053, 0054) and approved (2026-11-30); V4's 17 findings and V0-1 closed (ADR 0056) and approved (2026-11-30); V1b reviewed, fixed (ADR 0057) and approved (2026-11-30); V2 reviewed, fixed (ADR 0058) and approved (2026-11-30); V3 reviewed, fixed (ADR 0059) and approved (2026-11-30); V5a, V5b and V5c reviewed, fixed (ADR 0062) and approved (2026-11-30); V6 reviewed, fixed (ADR 0063) and approved (2026-11-30); V7 and V8 reviewed and fixed in one session (ADR 0065, 2026-11-30) and approved (2026-12-01) |
| PG | Look and feel: a review of the whole UI (2026-12-01) and rounds G0–G9: foundations, the shell, verdict cards, backtest KPIs, Research at full width, a market overview, the planner's results, the indicators dialog, alerts, several charts ([DESIGN_PLAN.md](DESIGN_PLAN.md)) | XL | G0 to G9 done (2026-12-01 to 2026-12-02, ADR 0073 to 0085); G5 and G9 approved (2026-12-02); the date round awaits its demo |
| P5 | The paper agent: recommendations for each trader profile and live paper accounts with their profit and loss over time, rounds AG0–AG8 ([PHASE5_PLAN.md](PHASE5_PLAN.md)); paper only | XL | in progress: AG0 (ADR 0086, backend only), AG1a (ADR 0088) and AG1b (ADR 0089) done 2026-12-02, AG2 (ADR 0090), AG3 (ADR 0092) and AG4 (ADR 0094) 2026-12-03, AG5 (ADR 0095), AG6 (ADR 0097) and AG7 (ADR 0098) 2026-12-04; AG8 next |
| PU | The user guide inside the app: every button, tab and field, how-tos (a strategy, a backtest, the backfill), the concepts and limits of each tool, automatic screenshots and a coverage test against the UI, rounds UG0–UG7 ([GUIDE_PLAN.md](GUIDE_PLAN.md)); in parallel with P5 | L | done (2026-12-03): UG0–UG7 |
| PM | Israel's money and keeping the data safe: backup and restore of `app.db`, E2E on Windows in CI, the Israeli rate and inflation in Markets and as Planner scenarios, tax across the years, the savings vehicles compared (a plain account, a study fund, an investment provident fund), retirement in two phases; rounds M0–M8 ([PHASE_M_PLAN.md](PHASE_M_PLAN.md)); beside P5 | XL | done (2026-12-03 and 04, ADR 0091, 0093, 0096, 0099, 0102; review in PHASE_M_REVIEW.md) |

---

## R0 — Scaffolding & quality gates

**Goal**: An empty but runnable monorepo with every quality gate wired, so that every later round only adds features.

**In scope**: backend skeleton with `/api/health`; frontend shell layout (static, no chart); scripts; lint/format/type
/test for both sides; CI; `.env.example`; `.editorconfig`; `.gitattributes` (LF in repo, CRLF-safe on Windows).
**Out of scope**: any data, chart or indicator code.

Tasks
- [x] `backend/pyproject.toml` (uv, Python ≥3.12, ruff, pyright strict — replaced mypy, see ADR 0001 am. 2 — pytest, hypothesis config), `uv.lock`, `.python-version` = 3.13
- [x] `backend/app/main.py` (`create_app`), `config.py` (pydantic-settings), `api/health.py`, problem+json error handler
- [x] `backend/tests/api/test_health.py`; pytest plugin/fixture that **blocks network sockets** in all tests
- [x] `frontend/` via Vite React-TS template: TS 6.0.x strict, ESLint flat config + typescript-eslint + react-hooks, Prettier, Vitest + RTL (jsdom)
- [x] Shell components with CSS Modules + `tokens.css` dark theme: `TopToolbar`, `DrawingToolbar`, `ChartArea` (placeholder), `RightSidebar`, `BottomBar`; icon buttons with tooltips, keyboard focusable
- [x] Health badge in the bottom bar (calls `/api/health` via TanStack Query; Vite dev proxy `/api → :8000`)
- [x] `scripts/dev.ps1` + `dev.sh` (backend + frontend together, Ctrl+C stops both), `test.ps1`/`test.sh`, `lint.ps1`/`lint.sh`, `setup.ps1`/`setup.sh`
- [x] `.github/workflows/ci.yml`: backend (ruff, pyright, pytest) + frontend (eslint, prettier --check, tsc, vitest, build) on ubuntu + windows
- [x] README quick start verified on Windows (CI `windows-latest` runs `setup.ps1` + `test.ps1` under PowerShell 5.1 — green)

DoD
- `scripts/setup.ps1` then `scripts/dev.ps1` brings up both apps; `http://localhost:5173` shows the shell; health badge green.
- `scripts/test.ps1` green (≥1 backend test, ≥1 frontend component test); lint + typecheck clean; CI green.

Demo: run setup → dev → open browser → see the 5-region dark shell → hover icons for tooltips → Tab through the toolbar → stop backend, badge turns red.

Risks: PowerShell execution policy (`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`), running two processes from one PowerShell script (use `Start-Process`/jobs), CRLF issues (`.gitattributes`).

---

## R1 — Market data layer

**Goal**: Validated, cached daily (and best-effort hourly) bars for the whole universe, offline-capable.

In scope: `DataProvider` protocol; `YahooProvider` (yfinance, throttling, retry/backoff, circuit breaker, clear errors);
`TiingoProvider` (key); `FixtureProvider`; SQLite `BarCache` with coverage tracking and incremental fetch; validation;
dividend adjustment; `1W`/`1M` resampling; `1h` best effort (730-day limit enforced with a clear error);
`config/universe.toml` + `/api/symbols`; `/api/bars` with `limit`/`before` paging; fixtures + `OFFLINE=1`.
Out of scope: UI, Twelve Data/Massive/Stooq providers (optional stretch), intraday < 1h.

Tasks
- [x] Domain models: `Interval`, `BarFrame` (numpy-backed columns), `SymbolInfo`
- [x] `backend/config/universe.toml` (stdlib `tomllib`, no YAML dependency): Indices / ETFs / Stocks / Futures / Forex with name, exchange, type, timezone, `has_volume`, `decimals`
- [x] `providers/base.py` protocol, `TokenBucket`, `retry_with_backoff` (exp. + full jitter), `CircuitBreaker`
- [x] `providers/yahoo.py` (only module importing yfinance), `providers/tiingo.py` (httpx2; split-adjusts raw OHLC), `providers/fixtures.py`
- [x] `cache/bar_cache.py` (SQLite WAL, upsert, coverage, schema version); refresh = tail re-download + full reload when a split/dividend changes adjusted history
- [x] `validate.py` (OHLC sanity, duplicates, monotonic, negative volume) — calendar-gap warnings were planned for R5 but not implemented there; moved to the Phase 2 backlog (needs an exchange calendar)
- [x] `resample.py` (W: ISO week, keyed by first trading day; M: calendar month; O=first, H=max, L=min, C=last, V=sum)
- [x] `adjust.py` (adjusted OHLC = raw × adjClose/close)
- [x] `bar_service.py` orchestrating the chain + `until` truncation (applied before adjust/resample)
- [x] `scripts/make_fixtures.py` → `backend/fixtures/daily/<SYMBOL>.csv` (2015-01-01 → 2026-10-30)
- [ ] Fixtures generated on the user's machine (the cloud sandbox cannot reach Yahoo) and committed
- [x] API: `/api/symbols`, `/api/bars`, `/api/quotes` (moved forward from R2); problem+json errors
- [x] Watchlist shows live last / change / change % from `/api/quotes` (moved forward from R2)
- [x] R1b: `1h` interval (Yahoo, 730-day limit: first fetch 729 days back, the cache keeps older history) and `4h`
  resampled per trading session (`app/data/sessions.py`); intraday dividend adjustment from the session's daily bar
- [x] R1b: OpenAPI → generated TS types (`frontend/src/api/schema.ts`, ADR 0008) with freshness gates
- [x] R1b: GOLD/SILVER/USOIL shown as what they are: continuous futures `GC1!`, `SI1!`, `CL1!`
- [x] R1b: `scripts/make-fixtures.ps1` (download daily + 1h, test, commit, push) and universe-wide fixture tests
- [x] Tests: recorded Tiingo response + fake Yahoo history (no network), cache and refresh scenarios, resampling (hand vectors incl. holidays, year boundary, partial weeks + hypothesis no-lookahead), validation, adjustment, API tests in offline mode

DoD: `/api/bars` returns validated data for every universe symbol (live and `OFFLINE=1`); tests cover cache, resampling,
validation; network socket blocker proves no test touches the network; coverage ≥ 90% for `data/`.

Demo: `OFFLINE=1` → `curl /api/bars?symbol=AAPL&interval=1W` → JSON; delete `data/bars.db`, run live, request twice → second call served from cache (log shows no fetch).

Risks: Yahoo 429 during fixture generation (mitigate: throttle, retry later, commit partial set); yfinance API change
(pin version); adjusted-price semantics differ per provider (normalise in provider layer, test with recorded samples).

---

## R2 — Chart core

**Goal**: A TradingView-like chart for any universe symbol with smooth interaction.

In scope: `ChartEngine` wrapper; candles + volume (overlay with own scale, direction colored); OHLC legend synced to
crosshair; symbol search dialog (also opened by typing a letter on the chart); interval switcher (`1h`, `4h`, `1D`, `1W`, `1M`);
chart types (candles, bars, hollow candles, line, area, Heikin Ashi via backend transform; the baseline stretch was dropped, not built); range
buttons (1D 5D 1M 3M 6M YTD 1Y 5Y All) + fit content; scale modes (normal/log/percent) + ADJ toggle; watchlist with
sections, last price, change % (`/api/quotes`); lazy loading of older history on scroll left; dark theme (light theme
added in U1b); time-zone
shift for intraday.
Out of scope: indicators, drawings, saving layouts.

R2a (basic candlestick chart) — delivered 2026-11-22
- [x] `chart/ChartEngine.ts` (create/dispose, `setBars`, volume on its own scale, crosshair → bar index once per frame), `chart/theme.ts` (reads `tokens.css`)
- [x] `LegendOHLC` synced to the crosshair (O/H/L/C, change vs previous close, volume)
- [x] Interval switcher `1D`/`1W`/`1M`; watchlist row click/Enter selects the symbol; Zustand `chartStore` remembered in localStorage
- [x] Unit tests: series mapping, volume coloring, initial visible range, crosshair index, price format, rAF throttle, `ChartEngine` against a mocked lightweight-charts
- [x] Measured: first chart in 0.6 s (3,362 daily bars, headless Chromium, local backend)

R2b (remaining)

Tasks
- [x] `chart/ChartEngine.ts`: setChartType, setScale (normal/log/%, auto-fit), setVisibleRange, visible-range events, viewport kept when older bars are prepended (panes move to R3c with the first oscillator)
- [x] Unit tests for pure helpers (hollow-candle coloring, range-button → visible range math in `chart/visibleRange.ts`, `prependedCount`)
- [x] `SymbolSearchDialog` (type on the chart, arrows, Enter, Esc, grouped), `ChartTypeMenu`, range buttons and scale toggles wired in `BottomBar`
- [x] `analysis/transforms.py` Heikin Ashi + tests; exposed via `/api/bars?transform=heikin_ashi` (computed on full history before paging)
- [x] Lazy loading: `subscribeVisibleLogicalRangeChange` → fetch `before=<first bar>` page, prepend, keep viewport stable
- [x] Playwright setup + smoke test (`frontend/e2e`, synthetic fixtures in `frontend/e2e/data`, CI job `e2e`)
- [x] Perf check (headless Chromium, dev build): 5,000 daily bars painted 0.36–0.85 s after the response; 60 zoom steps over 5,000 bars in ~2 s incl. test-driver round trips (recorded in HANDOFF)

DoD: Playwright smoke test opens AAPL 1D, switches to NVDA 1W, toggles log scale, checks legend values against the
fixture data (runs with `OFFLINE=1`). Unit + lint + typecheck green.

Demo: open AAPL → hover candles (legend updates) → type "nv" → NVDA → 1W → log → 5Y → change to Heikin Ashi → scroll far left (older bars load).

Risks: legend re-render cost on crosshair move (throttle to rAF, keep legend state outside React tree hot paths if needed); lazy-load viewport jumps.

---

## R3 — Indicator engine v1

**Goal**: Correct, verified indicators rendered TradingView-style; adding one requires no frontend change.

In scope: core primitives (`sma`, `ema`, `rma`, `wma`, rolling `stdev`, `highest`, `lowest`, `true_range`); indicators
SMA, EMA, WMA, MA Cross (markers), Bollinger Bands, VWAP (intraday), RSI, MACD, Stochastic, ATR, OBV, Volume SMA;
registry + `/api/indicators` + `/api/indicators/compute` (lookback + `until`); frontend Indicators dialog (search,
categories), legend rows (values under crosshair, show/hide, settings, remove), generated settings dialog (inputs +
style), oscillator panes (resizable) with level lines, multiple instances; golden harness; learn-page stubs.
Out of scope: learn-page content (P2), user plugins (P3).

Tasks
- [x] `indicators/core.py` primitives with docstring formulas; `registry.py`; one file per indicator (R3a: sma/ema/wma/rma + registry ✅; R3b: 11 more MAs, generic MA, MA Cross/Ribbon/Envelope ✅; R3c: stdev/highest/lowest/true_range, BB, RSI, MACD, Stoch, ATR, OBV, VWAP, Vol SMA ✅)
- [x] `tests/golden/models.py` scalar-loop reference models; TA-Lib comparison tests (converged region); hand vectors; hypothesis properties incl. `check_no_lookahead` (R3a)
- [x] Scoreboard report writer (CSV in `backend/.reports/`, uploaded by CI) (R3a)
- [x] API + tests (param validation from `ParamSpec`, unknown id → 404, `until` truncation) (R3a)
- [x] Frontend: `IndicatorsDialog`, `IndicatorLegend`, `IndicatorSettingsPanel` (generated), pane management in `ChartEngine`, markers via `createSeriesMarkers` (R3a: dialog, legend rows, live settings panel, price-pane lines ✅; R3b: markers ✅; R3c: panes with legends and level lines, band fills, coloured histograms, volume scale ✅; pane drag-resize is lightweight-charts' own)
- [x] `docs/indicators/<slug>.md` stub per indicator (formula, defaults, warm-up, TV differences); full pages for the MA family (L1)
- [ ] TV manual cross-check list (3 AAPL 1D dates) → `tests/golden/tv_crosscheck.json` filled with the user's numbers (template + test ✅, numbers pending)

DoD: all indicators pass golden + property tests at `rtol=1e-9` (deviations documented); adding a new indicator = 1
Python file + 1 registry entry + tests; Playwright: add RSI + BB, change BB length, remove RSI.

Demo: Indicators → search "rsi" → add → pane with 70/30 → hover → legend values → gear → length 21 → OK → add a second BB with 2.5σ → hide/show → remove.

Risks: EMA seeding vs TradingView on short histories (documented; cross-check decides); float drift in rolling sums; pane layout jitter when adding/removing panes.

---

## R4 — Drawing tools v1

**Goal**: Persistent, data-anchored drawings with TradingView-like interaction.

In scope: `DrawingManager` on series primitives: create (click-click / drag), hover, select, handles, drag
move/resize, `Del`, `Esc`, double-click opens the live settings side panel (`DrawingSettingsPanel`; a floating
toolbar sits on the selected drawing), `Shift` angle snap. Tools: horizontal line, horizontal ray,
vertical line, trend line, ray, extended line, parallel channel, rectangle, text label, price range, date range,
date & price range, Fib retracement, trend-based Fib extension. Magnet (weak/strong snap to O/H/L/C), stay-in-drawing
mode, lock all, hide all, remove all. Persistence per symbol (`/api/drawings/{symbol}`, versioned schema, revision).
Out of scope: undo/redo (R6), the other ~70 TradingView tools.

Tasks
- [x] `drawings/geometry.ts` (distance-to-segment/ray/line, rect hit, clipping, 45° snap), `snap.ts` — pure + unit tests (R4a); `fib.ts`, `measure.ts`, channel in `shapes.ts` (R4b)
- [x] `DrawingManager`, one `DrawingLayer` primitive, shape module per tool (`shapes.ts`), tool registry for the toolbar (R4a)
- [x] Properties: floating toolbar + live side panel (R4a); Fib level table (R4b)
- [x] Tools: Fib retracement + trend-based extension, parallel channel, price/date/date-and-price range, trash menu (remove drawings / indicators / all, confirm + undo) (R4b)
- [x] Playwright: draw a Fib, reload, switch to 1W (same saved anchors, drawn on the weekly bars), remove it from the trash menu (R4b)
- [x] Backend `storage/drawings.py` + API + pydantic models per tool type + migration scaffold + tests (R4a)
- [x] Anchor mapping across intervals (time → logical index, interpolation/extrapolation) + tests (R4a)

DoD: draw a Fib from a swing low to a swing high on AAPL 1D, reload → still there with the same levels; switch to 1W → anchors at the same time/price; geometry/hit-test unit tests; Playwright: draw, move, delete a trend line.

Risks: hit-testing performance with many drawings (spatial pre-filter by visible range); anchor mapping on non-trading days.

---

## R5 — Market structure & reference values

**Goal**: Objective structure annotations computed and tested in the backend.

In scope: gap detection (full + optional partial, min size %, fill tracking) drawn as zones (pane primitive) with
filled/unfilled styling + a gap list panel (click → scroll to gap); previous day/week/month H/L/C lines; 52-week high/low;
pivot highs/lows (N-bar fractals, confirmed `R` bars later) as markers; data window panel.
Out of scope: auto trendlines, auto Fib, volume profile.

Tasks
- [x] `analysis/gaps.py` + hand vectors, golden scalar model, properties (no lookahead, fill monotonicity); previous-period levels and pivots are **registry indicators** (`prev_hlc`, `pivots`) so they get the indicator harness, legend, settings and replay for free
- [x] `GET /api/analysis/gaps` + tests; `display_shift` on `/indicators/compute` (pivots are stored at the confirming bar, drawn on the pivot bar)
- [x] Frontend: `GapLayer` primitive, Gaps panel, step lines, dot markers, Data window; right-sidebar tabs (Watchlist / Data window / Gaps); "Structure" menu
- [ ] NVDA 1D gap list → `tests/golden/nvda_gaps.json`: generated from the committed (synthetic) e2e fixture; the hand check against TradingView needs the real fixture from `make-fixtures.ps1` (user)
- User decision: no 52-week high/low lines (the symbol card already shows the 52-week range)

DoD: gaps on NVDA 1D match the hand-checked list; all analysis functions tested; toggles in a "Structure" menu.

Demo: NVDA 1D → enable Gaps (min 1%) → zones appear, filled ones end at fill bar → open Gaps panel → click a gap → chart scrolls.

Risks: split-day artifacts in unadjusted data (use split-adjusted always); index symbols show few meaningful gaps.

---

## R6 — Persistence, layouts & UX polish

**Goal**: Closing and reopening restores the exact workspace; the app feels finished.

In scope: named layouts (symbol, interval, chart type, scale, indicators with params/style, pane sizes, visible range);
autosave of the current layout; multiple watchlists (CRUD, add/remove symbols, sections); undo/redo (built as one
history of snapshots, not the planned command pattern) for chart, drawings and indicator changes; keyboard shortcuts (table below); settings dialog (theme dark/light, time zone,
candle colors); loading/empty/error states everywhere; PNG snapshot; simple object tree.
Out of scope: multi-chart grids, cloud sync.

Proposed shortcuts (TradingView-like): typing a letter → symbol search; `Alt+H` horizontal line; `Alt+V` vertical line;
`Alt+T` trend line; `Alt+F` Fib retracement; `Alt+R` reset chart view; `Ctrl+Z`/`Ctrl+Y` undo/redo; `Del` delete
selection; `Esc` cancel/deselect; `/` indicators dialog; `Shift+→` replay step (R7); `Alt+Shift+H` hide all drawings.

DoD: Playwright: configure a workspace (symbol, interval, 2 indicators, 3 drawings, pane resize), reload → identical; undo/redo round-trip tests.

Done (2026-11-23, one round by the user's choice):
- [x] Backend `storage/documents.py` (one SQLite table per kind, revisions) + `/api/layouts`, `/api/watchlists` + tests
- [x] Layout menu with autosave (debounced, flushed on page hide), rename / copy / open / delete, `Ctrl+S`; pane sizes and visible bars restored once the bars are in
- [x] Watchlists: lists, sections, add via search, drag to reorder, right-click menu; a built-in Default until one is saved
- [x] Undo/redo: one history of snapshots (user's choice: symbol and interval switches included), quick changes of one kind merged; `store/historyStore.ts`
- [x] Settings dialog (time zone incl. "exchange", candle colours, last-price line, volume); theme toggle and PNG snapshot came in U1
- [x] Object tree tab; fullscreen; `Alt+R`
- [x] Playwright `e2e/workspace.spec.ts`; every e2e test starts from an empty backend workspace (`freshStart`)

Risks: schema drift between layout versions (migration functions + tests).

---

## R7 — Bar Replay (foundation for Phase 4)

**Goal**: Step through history with zero information leakage.

In scope: Replay button → pick start bar (click or date picker) → step (`Shift+→`), play/pause, speeds (0.5/1/2/5/10
bars/s), jump to end/exit; single `replay.cursor` in the store; values computed over the loaded history are cut at the
cursor (no `until` per request, exact by the no-lookahead test);
drawings stay visible and editable; replay HUD showing the cursor date.
Out of scope: paper trading during replay (P4/P5).

Tasks
- [x] Backend: `until` on bars, indicators and gaps (done earlier). Quotes stay live by the user's choice (only the chart replays). No `replay/` helpers needed: see below
- [x] Parametrised test over **every registered indicator and the gap analysis**, 1D and 1h: value at bar k == value on `bars[:k+1]` (`tests/golden/test_replay_no_lookahead.py`)
- [x] Frontend `replayStore`, controls bar, start by click / date / random; instead of recomputing per step, the full-history values are cut at the cursor, which the test above makes exact (a gap filled after the cursor shows open). Stepping re-sends the series data (fast enough at 10 bars/s); `series.update` not needed
- [x] Playwright: start replay on AAPL 2024-01-02, step 5 bars, legend shows bar 5 values (`e2e/replay.spec.ts`)
- User choices: interval locked during replay; drawings made in replay are saved as usual

DoD: no-lookahead test passes for every registered indicator and analysis function.

Risks: per-step recompute latency at 10 bars/s — moot: nothing is recomputed per step (values are cut at the cursor).

---

## Phase-1 review session
Update all docs, re-verify provider limits and library versions, re-evaluate ADR 0004 (drawing library), propose the
Phase-2 plan.

---

## Later phases (epics)

### Phase 2 — Education
- Already delivered by L1 (Phase 1): in-app learn pages (`docs/indicators/<slug>.md` rendered with KaTeX in the learn
  drawer), a "frequency response" view for linear filters ($|H(e^{j\omega})|$, group delay/lag, step and impulse) and
  an MA-vs-MA compare.
- P2a (learn platform): learn index, interactive widgets inside the pages on a random stock (scenarios) or any symbol
  (move a parameter, event studies, combine rules), a Try it tab, exercise cards that start the replay, template v2 and
  the MA family's pages rewritten to it.
- P2b (oscillators): full pages for RSI, Stochastic and MACD (MACD's measured band-pass response as a figure inside
  the page) and the "Combining indicators" concept page.
- P2c (bands, volatility, volume): Bollinger Bands, ATR, OBV, VWAP and Volume SMA pages; hourly lab data in sessions,
  an accumulation scenario where volume leads price, rules on past values.
- P2d (structure, concepts, exercises): pivots, previous-period levels and gaps; concept pages (bars and sessions,
  adjusted prices, warm-up, lookahead and replay, lag and noise); a glossary with definitions on hover, linked from
  every page; links between pages; guided Replay exercises. **Phase 2 is complete.**
- Backlog: calendar-gap warnings (need an exchange holiday calendar).

### Phase 3 — Custom indicators and tools (designed with the user)
- Reframed (user, 2026-11-24): instead of a plugin API the user writes in, each new indicator or tool is specified in a
  discussion with the user (written spec: formulas, params, edge cases, a hand example), then implemented as a built-in
  with the full test harness, a learn page where it fits, and a demo.
- [x] Return tool: two points, the change and the equivalent compound return per year (default), month, week, day or
  bar.
- [x] Statistics tool: a dragged range; the Statistics tab shows the histograms of the bar returns and of their change
  (curvature) with the normal curve, mean, standard deviation, annualised mean and volatility.
- [x] F1: OHLC forecast backend (ADR 0010): k bars ahead as probabilities, models A (OLS) and C (ridge + HAR),
  walk-forward validation and auto-tuning. [x] F2: on the chart (fan, median candles), the Forecast tab, the replay
  freeze, the Forecasting OHLC learn page with a live widget.
- [x] V1: volatility engine (ADR 0011): Historical Volatility (OHLC) with five estimators and Volatility Percentile;
  the Volatility tab (cone per calendar horizon, HAR forecast, squeeze probability, overnight and downside shares,
  estimator scores); the Historical Volatility learn page with a live widget.
- [x] T1: Trade plan tool (ADR 0012): target / stop / fill probabilities from normalised historical paths with the
  Brownian bridge, EV and position size, EV heat map, walk-forward calibration; the Trade plan learn page.
- [x] R2: VaR and ES (ADR 0013): four methods, three levels, three horizons, both tails, backtests; VaR Bands on
  the chart with breach markers; the Risk tab and the Value at Risk learn page.
- [x] G1: market regime (ADR 0014): Variance Ratio (Chow-Denning), Hurst (DFA) and a regime tint on the chart;
  the Regime tab with the wild bootstrap, MF-DFA, the regime map and an event study by regime; the learn page.
- Deferred: the Python plugin API (`plugins/` folder, hot reload, `chartlab test-indicator`), if ever needed.

### Phase H — Home vs Market (before Phase 4)
- Compare buying an apartment with investing in the market on the same money: deposit schedules with or without
  USD/ILS, a table per deposit with gross and net gain, a mortgage mix of up to three tracks (Spitzer, equal
  principal, grace, balloon; fixed, CPI-linked or prime), the rent switch (live in it or rent it out), the dwelling
  index or an assumed appreciation, net worth = assets − liabilities, modes A, B and A+B.
- Statistics over rolling historical windows, block bootstrap and Monte Carlo: histograms of the final net worth or
  the net XIRR, P(a ≤ X ≤ b), P(A > B), CVaR, drawdown, certainty equivalent.
- Data from the Bank of Israel (USD/ILS daily from 1976, CPI from 1951, the CBS dwelling index from 1994, mortgage
  rates by track). The round plan is in [HOME_VS_MARKET_PLAN.md](HOME_VS_MARKET_PLAN.md) (H0–H5).
- [x] H5: eight learn pages for the planner (ADR 0025), each formula with its symbol table and a worked example
  pinned to the engine by a test; one notation for all of them; a learn link in every section of the planner; the
  interest stress test of the apartment (the Bank of Israel rate 1, 2 and 3 points higher); and a UX pass
  (2026-11-26).
- [x] H4: two options with forms of their own (ADR 0024): one set of forms until "Option B is the same as option A"
  is unticked, what each option contains set in the Compare tab, scenarios saved by the backend
  (`/api/planner/scenarios`), every results table as CSV, and an apartment's own volatility in a simulation
  (2026-11-26).
- [x] H3c: what the answer depends on (ADR 0023): the apartment's return by source (Shapley), a sensitivity tornado,
  who leads over the exit months with a chart, liquidity and a forced sale, the correlation of dwelling prices with
  the market, and the same money split between the two options (2026-11-26).
- [x] H3b: the simulation (ADR 0022): worlds by block bootstrap of the shared history or with a modelled market,
  layer 2 of the metrics (the bad tail, regret, risks along the path, stochastic dominance, the certainty
  equivalent), `/api/planner/simulate`, and a histogram with two handles in the Compare tab (2026-11-26).
- [x] H3a: scenarios (ADR 0021): two options on the same money (an apartment, a market account or both on each
  side), rolling windows of history with the effective-sample count, layer 1 of the metrics (P(A > B), XIRR,
  breakeven rates, the win map, time-averaged net worth), `/api/planner/run` and `/api/planner/study`, and the
  Compare tab of the Planner (2026-11-26).
- [x] H2: the mortgage and the apartment (ADR 0020): tracks and amortization tables, the purchase, owner and sale
  costs, rent, the value path, purchase and betterment taxes with saved tables, `/api/planner/home`, and the
  Apartment tab of the Planner (2026-11-26).
- [x] H1: the market account (ADR 0019): fill models and their table, the CPI model, deposit schedules, XIRR, the
  account with fees, dividend tax and three tax bases, `/api/planner`, and a basic Planner page (2026-11-26).
- [x] H0: macro series from the Bank of Israel (`app/macro`, `/api/macro`, ADR 0018), the Benchmarks group and
  USD/ILS in the universe (2026-11-26).

### Phase 4 — Strategies & backtesting
- Organised by **four trader profiles** set by trade frequency (Day: trades counted a day, Swing a week, Position a
  month, Long-term a year; the cap, 10 or 12 by default, is a parameter the sweeps may raise); the final models are
  one validated set per profile (B7).
- [x] B0: trader profiles, the strategy document (rules as OR-of-AND groups for long and short, or a Python file in
  `strategies/`), causal signals with context intervals, `/api/strategies`, the Strategy tab with the signals on the
  chart (ADR 0036, 2026-11-28).
- [x] B1: the backtest engine (fills at the next open, stops and targets inside the bar, the trade cap per period,
  a cost per fill, whole-equity compounding, the Day session end, reversal and conflict decisions learned from the
  past, the hindsight ceiling), the net metrics against buy-and-hold, `POST /api/backtest` and a results table in the
  Strategy tab (ADR 0037, 2026-11-28).
- [x] B2: the results panel under the chart (the equity against buy-and-hold with the drawdowns, the metrics and the
  trades by side, every trade with a click to it, the monthly heat map) and the trades on the chart as boxes and
  markers (ADR 0044, 2026-11-28).
- [x] B3: position sizing in the strategy (a share of the equity, units, money, a fixed risk at the stop, a HAR
  volatility target, a VaR cap; no leverage; whole shares), the full cost model (commission, slippage, borrow), the
  Day profile's early closes from the exchange calendar and the metrics from the capital (ADR 0046, 2026-11-29).
- [x] B4: honest evaluation: the Evaluate section (a sweep of one or two numbers as a heat map with PBO, a
  walk-forward with rolling or anchored windows, the luck check by two bootstraps), the Deflated Sharpe against a
  persistent count of the trials of each set of rules on each symbol, the chosen points saved as ideas, a
  Walk-forward button on each idea and C2's trades by volatility tercile (ADR 0047, 2026-11-29).
- [x] B5: the strategy over the watchlist open in the app (a sortable table of each symbol, each counted in its
  trials), its portfolio on one capital (each entry takes 1/N or its risk-parity share of a target volatility of the
  equity at the last close; no leverage) against buy-and-hold in equal weight, and the screener on each symbol's last
  closed bar (signals, regime, volatility percentile, P(up) on request; a click opens the chart) (ADR 0048,
  2026-11-29).
- [x] B6: a backtest in replay (the results panel at the cursor, an open trade growing with it), practice by hand in
  the replay bar (orders filled at the next open, a stop each, the strategy hidden until the end, then you against
  the strategy and buy-and-hold; sessions kept) and the learn pages Backtesting honestly, Position sizing and one per
  profile (ADR 0049, 2026-11-29).
- [x] B7a: the leaderboard of each profile: Position and Long-term families (the Donchian Channels indicator for
  breakouts), each long only and long and short, walked forward on a fixed set of symbols together as a background
  job; ranked by the median out-of-sample Deflated Sharpe over every trial of the profile; the top row run once on a
  holdout of the last 30 %; Save as "<Profile> — vN" (ADR 0050, 2026-11-29).
- [x] B7b: Swing and Day families on Alpaca's bars, the Opening Range and Forecast indicators, a forecast family in
  every profile, and the families Claude proposes (ADR 0051, 2026-11-29).
- [x] C0: the `calendar` indicator (exchange calendars), `eq` and `in`, same-bar fills for calendar rules, the rule
  editor in the tab (ADR 0038, 2026-11-28).
- [x] C1: a strategy in free text through Claude (structured output, confirm before running, the model and effort
  chosen in the tab, one automatic repair, corrections in the same conversation, the cost shown; ADR 0039,
  2026-11-28).
- [x] C2: research in depth (years, costs, variations, the watchlist, regimes, shuffled copies) with a summary,
  Claude's reading and saved research (ADR 0041, 2026-11-28).
- [x] C3: the Research area and Ideas (a goal, Ideas with out-of-sample results, Claude's ideas, the count of
  ideas tried; ADR 0043, 2026-11-28).
- [x] D0: minute intervals (1m, 2m, 5m, 10m, 15m, 30m, 90m), accumulated intraday history and the daily collector
  (ADR 0017, 2026-11-26).
- The round-by-round plan is in [PHASE4_PLAN.md](PHASE4_PLAN.md) (2026-11-26): intraday data for the Day profile (D0),
  profiles, strategy model and signals (B0),
  the backtest engine (B1), the results tab and trades on the chart (B2), costs, sizing and risk exits (B3), honest
  evaluation: walk-forward, parameter sweeps and multiple-testing corrections (B4), portfolio and screener (B5), the
  strategy learn pages and the replay link (B6).

### Phase J — Withdrawals (done)
- The plan is in [WITHDRAWAL_PLAN.md](WITHDRAWAL_PLAN.md) (2026-11-27): a Withdraw tab in the Planner, rounds J0–J4.
- [x] J0: the withdrawal engine for an account and the Withdraw tab (ADR 0026): a starting capital with a cost
  share, a fixed net amount or a percent sold, the Market tab's mix or an assumed yearly return, the plan at the two
  tax bounds, `/api/planner/withdraw` (2026-11-27).
- [x] J1: an owned apartment in the balance (ADR 0027): its cash and its worth through `run_home`, kept, sold on a
  date, sold when the account runs out, or a forced sale; one mortgage track; betterment tax on its own cost and
  purchase day (2026-11-27).
- [x] J2: the plan over many realizations (ADR 0028): every start of history and simulated worlds through one
  vectorised engine; the histogram of what is left, the share still paying, the income fan, the sustainable
  amount, the months in reverse; `/api/planner/withdraw/study` and `/simulate` (2026-11-27).
- [x] J4: lot-exact tax from the Market tab's plan, first in first out, and two plans side by side (ADR 0029;
  2026-11-27, before J3 at the user's request).
- [x] J3: three learn pages (`withdrawals`, `cost-basis`, `sustainable-withdrawals`), both options' Withdraw
  settings in saved scenarios, and the tab's polish: learn links, folded sections, the order of the results, framed
  results tables (ADR 0030; 2026-11-27). Phase J is closed.

### Phase K — Synthetic symbols and open completions (after Phase J, before Phase 4)
Asked for by the user on 2026-11-27. **The order he set: Phase J, then Phase K, then Phase 4.** A note of scope,
not yet a round-by-round plan; his answers to the first questions are under "Decided" below.

**Three kinds of symbol that are not market data.** Each is a symbol like any other, so the chart, the indicators,
Compare, the Planner's mix and (later) the backtester use it with no change of their own.
- [x] **K0: the frame.** A `SyntheticProvider` behind the `DataProvider` interface (no network, deterministic by a
  seed), a naming scheme, the definitions saved in `app.db`, and a "synthetic" mark wherever the symbol is shown, so
  an invented series is never read as a market. Done with the lab's scenarios as the first kind (ADR 0031,
  2026-11-27): 1h bars that aggregate to the scenario's daily bars, `/api/synthetic`, the dialog.
- **Decided by the user before K1 (2026-11-27):** K0 approved. A **causality** field: interpolated between the
  month dates (the default, as the Planner does, not causal) or causal (each value held from its publication,
  an assumed lag, default two months, since the data carries no publication dates); **noise** 0.2 % a day by
  default; bars **Monday to Friday**; a **first price** to choose (default 100); the **national index and the six
  districts** now (the districts from 2017-10); **1h and 4h too**, invented like K0's; a **learn page** on the
  synthetic symbols, linked from the dialog.
- [x] **K1: dwelling prices as a symbol** (ADR 0032, 2026-11-27: interpolated or causal, the national index and six
  districts, the `synthetic-symbols` learn page). The **close** is the CBS dwelling price index (national and by district),
  scaled to 1 on its first date. The index is monthly: on its month dates the close is the index exactly; between
  them it is interpolated geometrically, as the Planner already does, with optional noise that returns to the index
  on every month date. Open, high and low are drawn around the close (the recipe of `app/analysis/synthetic.py`);
  no volume.
  - To say on the page: only the close carries information. The range inside a day is invented, and the index is
    smoothed, so its volatility is far below a single apartment's.
- **Decided by the user before K2 (2026-11-27):** K1 approved. **μ is the expected simple yearly return**
  (E[P₁/P₀] = 1 + μ; the median path grows about σ²/2 slower). **Exactness is a field**: in the distribution (the
  default: one path wanders around μ and σ) or exact in the path (the drawn returns shifted and scaled so the path's
  own mean and standard deviation are the targets). The skewed family is **skew-normal** (Azzalini) only. Beyond the
  family: **memory (AR(1))**, **Merton jumps** and **volatility clustering (GARCH(1,1))**, μ and σ kept in each; the
  overnight gap and the range stay K0's. A **preview** in the dialog: the histogram of the drawn daily returns under
  the family's density, and the realized mean, standard deviation, skewness and kurtosis. The formulas in a **new
  part of the `synthetic-symbols` page**. Hours **as in K0** (a bridge from the open to the close, so the daily
  return is exactly the family's). Defaults **μ 7 %, σ 18 %, normal**.
- [x] **K2: an independent synthetic symbol** (ADR 0033, 2026-11-27: five families, in the distribution or exact in
  the path, AR(1) memory, Merton jumps and GARCH(1,1) keeping μ and σ, a preview in the dialog, the formulas on the
  `synthetic-symbols` page). The user sets its statistics: expected yearly return, yearly
  volatility, and what shapes the bars: the overnight gap's share, the day's range, fat tails, memory (trend or
  mean reversion), jumps; plus the seed, the first price, the first date and the length.
  - Open, high, low and close cannot each have a distribution of their own: a bar needs low ≤ open, close ≤ high.
    So the parameters describe the close-to-close return, the gap and the range, from which the four are built.
    `app/analysis/synthetic.py` already does this for the lab's fixed scenarios; K2 opens its parameters.
- **Decided by the user before K3 (2026-11-28):** K2 approved. **Blocks of a length in trading days** (21 by
  default; the last block may be shorter), **a permutation only** (each block exactly once: the total return and the
  set of daily returns are the source's). **A chosen range, frozen**: a first and a last date (by default the whole
  history up to the creation day), stored, so the copy never changes by itself. **The source's dates**: the same
  trading days, so the copy and the source line up in Compare bar for bar. **1h and 4h invented** and landing
  exactly on the real daily open, high, low and close. The copy **starts at the source's first price**. **Whole bars
  only** (no separate shuffle of open, high, low and close). **Dividend-adjusted** prices (total return; splits are
  always adjusted). The dialog shows **a small chart of the source against the copy and sequence measures** (total
  return, the deepest drawdown, the worst calendar year, the longest losing streak, in both). **Market symbols
  only** as sources. After creation, **the copy opens with the source in Compare**. A **new part of the
  `synthetic-symbols` page**, with a worked example.
- [x] **K3: a shuffled copy of a real symbol** (ADR 0034, 2026-11-28: blocks of a length in days, a permutation,
  a frozen range on the source's dates, hours that land on the real daily bar, a preview with sequence measures).
  The bars are cut into k blocks, the blocks are put in a random order (a seed) and joined again.
  - The join is on **returns**, not on prices, or every joint would be a jump: each bar is kept as its ratios to
    the previous close, and the path is rebuilt from the first price.
  - It is a permutation, so the whole period's return and the set of daily returns are the real ones; only their
    order changes. That makes it a test of sequence risk and of a strategy fitted to one history. (The Planner's
    block bootstrap, `paths.block_index`, is the same idea with replacement.)
  - Shuffling open, high, low and close each in its own order is possible only with a repair (high = the largest
    of the four, low = the smallest), and it breaks what the four have in common inside a bar. Offered as an
    option, marked as such.

**Open completions gathered here** (K4, each small).
- **Decided before K4 (2026-11-28):** K3 approved. The user asked for K4 without questions, each choice the
  recommended one: **each apartment sold on its own "Sold on"** (the comparison ends on the later sale; an earlier
  sale's proceeds go into that option's mix until then); **loading a scenario reruns the basic comparison**; **a
  chart of both options' net worth along the plan**, month by month (two market accounts included), next to the
  lead chart's exit values; **the Planner charts' text at a fixed size** (the chart measures its width); **the
  flaky `U3: compare` end-to-end test fixed**; **the tax facts checked against official sources**; the run on real
  data **prepared as a guide** for the user's machine (it cannot run in the cloud).
- [x] From H4 (K4, ADR 0035, 2026-11-28): the second apartment sold on its own day (today both must be bought on
  the same day of the month); loading a saved scenario reruns the comparison; a chart of the net-worth paths of two
  market accounts.
- [ ] A run of Phase H on real data on the user's machine (`make-fixtures.ps1`, `make_macro_fixtures.py`), and a
  pass over anything it shows. *K4: the steps are in `HANDOFF.md`; open until the user runs them.*
- [ ] Tax facts still read from secondary sources, to check against the Tax Authority: the order of sale of
  identical securities (first in, first out), the surtax threshold, the rent exemption ceiling. *K4 (2026-11-28):
  the surtax (3 % above ILS 721,560 a year, plus 2 % on capital income) and the rent ceiling (ILS 5,654 a month)
  verified in the Tax Authority's 2026 withholding booklet, unchanged; the regulation behind first in, first out
  could not be read from the cloud session (its hosts are blocked): still secondary sources, now five that agree
  (docs/WITHDRAWAL_PLAN.md). Open: read regulation 5 itself.*
- [x] From the J3 UX audit (K4, 2026-11-28): the Planner's SVG charts scale their text with the chart, so in the
  narrow results column at 960 px it reads at about 8 px. Draw their text at a fixed size (measure the chart's
  width).

**Decided by the user (2026-11-27):**
- **The dwelling symbol** is the national index first; the districts later, where a series exists.
- **Noise around the dwelling close:** a small one by default (a field; 0 gives the plain interpolation).
- **A synthetic symbol is a symbol like any other:** it enters a watchlist and a saved layout. It also carries
  **its own parameters**, which a market symbol does not have (the seed and, by kind: the noise; the return,
  volatility and bar-shape parameters; the source symbol and the number of blocks). So a definition is stored with
  the symbol and can be opened and edited from wherever the symbol is shown.
- **Before Phase 4.** The shuffled symbol (K3) is then there for the backtester's honest evaluation (B4).

**Decided by the user before K0 (2026-11-27):**
- **No plan document** for Phase K: K0 starts directly. **K0's first kind** is the learn lab's scenarios
  (`random_walk`, `uptrend`, ... from `app/analysis/synthetic.py`), to prove the frame end to end.
- **Editing:** a dialog opened from the symbol search, from a pencil in the legend and from the watchlist row's
  context menu (Edit, Delete). It edits the definition **in place**, with a warning that lists what points at the
  symbol (layouts, compared symbols, watchlists, drawings, Planner scenarios), plus a "Save as copy" button.
- **Name:** a fixed `SYN:` prefix and a ticker-like part the user chooses (A–Z, digits, `.`, `-`, `_`, 1–12
  characters, starting with a letter, upper-cased, unique), so it can never shadow a real ticker (the Planner
  accepts any Yahoo ticker, not only the universe); plus a free full name. Definitions persist in `app.db`.
- **Dates:** a fixed first date, a first price and a length in bars (100–10,000, default 2,500); the dialog
  pre-fills a first date so the series ends on the last trading day before today; the last bar is never after
  today. No series that moves with the calendar.
- **Intervals:** 1h and 4h too. The hourly bars are the base (US stock hours, 09:30–16:00 New York, seven bars a
  session, 4h at 09:30 and 13:30) and the daily bar is built from them, so the two agree; 1W and 1M by resample;
  minute intervals stay disabled. The lab keeps its own generator unchanged (the same seed gives a different path).
- **Currency:** a field, USD or ILS, default ILS (the Planner then adds no real exchange-rate noise).
- **Deleting:** a confirmation that lists what points at the symbol; then it leaves every watchlist, its
  drawings are deleted, a layout on it opens on AAPL (a compared one is dropped), a Planner scenario shows an error.
- **The mark:** the `SYN:` prefix, a muted "SYN" badge in the watchlist, the search, the legend and Compare, and a
  "Synthetic" watermark on the chart.
- **Watchlists:** synthetic symbols get their own "Synthetic" group in the search; after creating one the chart
  opens on it; adding it to a watchlist is manual (the search's "+").
- **Defaults:** the scenario's volume is kept (OBV, VWAP); bars are generated on each request, not cached; no
  market status, exchange "Synthetic", the intraday collector skips them; at most 100 definitions.
- **K2's bar-shape defaults** start from the recipe in `app/analysis/synthetic.py` (asked again at K2).
- **K2's return distributions** (user, 2026-11-27): the user picks the family of the daily return, and the yearly
  mean and standard deviation they set hold exactly whatever the family: **normal, Student-t** (degrees of freedom
  set the tails), **uniform, Laplace**, and a **skewed** one (skew-normal or a skewed t), each with its formulas on
  the page. (Mixtures and Merton jumps were not picked as families; the roadmap's jumps are asked again at K2.)
- **Refined while building K0 (ADR 0031):** the bars are never stored in `bars.db` but are memoised in memory by
  the whole definition (an edit still applies at once); the last bar must be *before* today (today's hours are not
  over); the first date is 1970-01-01 or later; a stored symbol keeps its name (Save as copy gives another); in the
  watchlist the SYN badge stands for the prefix, under a name cut to the column's width.

### Phase A — Market data from Alpaca (done)
Asked for by the user on 2026-11-28: deeper and finer US data than Yahoo, historical and live. The plan, the facts
with their sources and the questions are in [ALPACA_PLAN.md](ALPACA_PLAN.md). **Data only**: it needs the user's
approval of an amendment to CLAUDE.md §10 ("no broker APIs or credentials") before A0.
- [x] A0 — the safety rule and its hosts test, settings, the full probe (bars, trades, quotes, snapshots; the
  streams moved to A3), local recordings (ADR 0040). The first probe (2026-11-28) showed SIP history on the free
  paper account
- [x] A1 (ADR 0042) — 1m/5m/1h bars from SIP since 2016, one source per series (no splice into Yahoo's bars), the newest 15
  minutes as a provisional tail, backfill, a scoreboard against Yahoo
- [x] A2a (ADR 0052) — bars to the second (1s–30s) from SIP trades, by the trade rules learned from Alpaca's own 1m
  bars (every regular-hours minute of a blind check day rebuilt exactly)
- [x] A2b (ADR 0055) — SIP quotes: a spread pane on bars of 1s to 30s (time-weighted, in cents and bps, off by
  default) and the spread by time of day per symbol (quoted and paid, the last 20 sessions and one a quarter since
  2016) in the Data quality tab; the backtester's use of it stays in A4b
- [x] A3 (ADR 0060) — live prices: one IEX stream (30 symbols, the chart's first) and a 5 s snapshot for the rest
  of the watchlist, over server-sent events; a trade moves the chart's forming bar and the watchlist's price, the
  closed minutes of the newest 15 stay Yahoo's, and nothing live is stored (SIP replaces it 15 minutes later)
- [x] A4a (ADR 0045) — a data-quality tab (source, depth, freshness of each cached series; the scoreboard against
  Yahoo on request) and extended trading hours (ETH, 1m to 30m, shaded)
- [x] A4b (ADR 0061) — the measured spread charged on intraday backtest fills (quoted or paid, by time of day,
  scaled to the fill's year), indicators over the provisional bars, Alpaca's dividends and splits checked against
  Yahoo's (Data quality section, legend warning) and the bars' span and source in a run's note

### Phase E — Equities by sector, and more of Alpaca's market data (in progress)
Asked for by the user on 2026-11-30, after Phase A: the 11 sector ETFs, about five leading stocks in each and the
leading Tel Aviv shares, with the data and the research views to compare them. The plan, the user's answers and the
proposed symbols are in [SECTORS_PLAN.md](SECTORS_PLAN.md). Rounds E5–E10 (added 2026-11-30, the user's request) take
more of Alpaca's market data: crypto, realized volatility, auctions, halts, news and order flow; data only (ADR 0040).
E11 (implied volatility from options) was taken out of the plan by the user on 2026-12-01.
- [x] E0 — the sector universe: `sector`, `industry` and a one-line description on each symbol (97 in all, the TA-35
  shares in shekels), a "Sectors" watchlist, a check script (ADR 0064)
- [x] E1 — data at scale: a resumable backfill queue (daily for all, 1h and 5m from 2016, 1m for marked symbols),
  quotes read from the cache, a corporate-actions table of every symbol, `scripts/backfill` (ADR 0066)
- [x] E2 — sector research I: a full-window Research view with returns by sector and period (total or price) and
  relative strength against a benchmark with its trend; Tel Aviv against its index, or SPY in dollars (ADR 0067)
- [x] E3 — sector research II: a correlation matrix and a pair over time, a rotation map by a formula of our own
  (relative strength against relative momentum, with trails), breadth and an advance/decline line, with the
  survivorship warning on every view of members (ADR 0068)
- [x] E4 — backtests by sector: a watchlist run split by sector (each sector's share of the one portfolio, and its
  stocks alone on the full capital against its ETF) in a "Sectors" results tab; the leaderboard read on a sector's
  symbols and filled from one (ADR 0069)
- [x] E5 — crypto: BTC, ETH and SOL on UTC days; daily bars from Yahoo, intraday bars, seconds from the quotes'
  midpoints and the live midpoint from Alpaca's crypto data; the spread hourly; live tiles first on Markets (ADR 0070)
- [x] E6 — realized volatility from the 5m bars and a HAR-RV forecast, a choice in the Volatility, Risk and Trade
  plan tabs and in a strategy's volatility size; every default as it was (ADR 0071)
- [x] E7 — opening and closing auctions: each session's official open and close back to 2016 in the backfill queue,
  fills there as a cost setting (off by default), the Auction Volume indicator (ADR 0077)
- [x] E8 — trading halts and LULD: recorded from Alpaca's delayed statuses while the app runs, no fill during a halt
  in backtests and practice, a badge in the watchlist and the legend (ADR 0078)
- [x] E9 — news: Alpaca's headlines back to 2015, counted per bar; marks under the unusual bars, a News tab with
  the headlines and an event study against SPY, a news indicator for the rule editor (ADR 0080)
- [x] E10 — order flow: each trade a buy or a sell against the quote in force, buy and sell volume and their
  imbalance per bar as an indicator, for the symbols marked in the Backfill table (ADR 0072)

### Review 3 — a broad review of the whole app (done: V0–V8 approved by the user, 2026-12-01)
Asked for by the user on 2026-11-29, after Phase 4 and before Phase 5. The plan, the recommended and the economical
model and effort of each round, and what each round checks are in [REVIEW3_PLAN.md](REVIEW3_PLAN.md).
- [x] V0 — baseline and map: coverage, dependencies, dead code, slow and flaky tests, run times, `HANDOFF.md`
  shortened, the findings register `docs/REVIEW3.md` (measured and registered 2026-11-29; `HANDOFF.md` shortened
  and V0-1 fixed in V4, 2026-11-30; V0-2 to V0-6 belong to later rounds)
- [x] V1a — the backtest core (reviewed 2026-11-29: 15 findings in `docs/REVIEW3.md`, all closed 2026-11-29:
  V1a-1 to V1a-5 in ADR 0053, the whole history, the luck window, a ruin's returns, the trades counted, a faster
  forecast; V1a-6 to V1a-15 in ADR 0054, the opening range's last bar, windows at midnight, the CAGR's last bar, a
  week's year, a cursor refused, the costs' text, no idea without a metric, a golden PBO; V1a-13 and V1a-15 kept and
  documented; approved by the user 2026-11-30)
- [x] V4 — API, storage and security (reviewed and fuzzed 2026-11-29: 17 findings in `docs/REVIEW3.md`, closed
  2026-11-30 in ADR 0056: answer this machine only (Host and Origin), numbers within ±1e15, bounded seeds and
  dates, 2 GB of memory at most, a lifespan that closes the stores, one step for a check and its write, app.db in
  WAL; the trials' cost measured and kept; the cleanup pipeline's review closed eight more; approved by the user
  2026-11-30)
- [x] V1b — the Planner core (reviewed and fixed 2026-11-30: 10 findings in `docs/REVIEW3.md`, closed in ADR 0057:
  a timed deposit bought on the exchange's date and after the close at the next open, a shekel mix without the
  dollar rate, a horizon of whole months, a bracket table that moves with the tax, a warning for deposits left out,
  stronger golden and property tests; XIRR's 365.25-day year and the Bank of Israel rate held a month kept and
  documented; the cleanup pipeline's review closed three more; approved by the user 2026-11-30)
- [x] V2 — indicators and analysis (reviewed and fixed 2026-11-30: 12 findings in `docs/REVIEW3.md`, closed in ADR 0058:
  a year's bars counted as intervals (annualised HV was up to 4 % high on monthly bars), the regime map's month in
  the chart's bars, an EMA that restarts after a gap as Pine's, the opening range from the regular open on extended
  hours, VWAP's lookback back to the session open, the volatility rank and the regime bootstrap in blocks, a fast
  filter view, no RuntimeWarning (V0-2) and Hurst DFA the same bits on a prefix; the learn pages quote a rule's
  edge as the lab shows it; the cleanup pipeline's review closed five more; approved by the user 2026-11-30)
- [x] V3 — the data layer (reviewed and fixed 2026-11-30: 9 findings in `docs/REVIEW3.md`, closed in ADR 0059:
  5s-30s bars on the clock, so the A2b spread pane matches them; a paused 1s refresh no longer keeps Alpaca's
  breaker open; trade slices to their last nanosecond; a malformed provider response is a provider failure, not a
  500; the safety scan reaches everything that runs; three nits; the collector's extended hours kept and
  documented; the cleanup pipeline's review closed two more; approved by the user 2026-11-30)
- [x] V5a — the frontend core (reviewed and fixed 2026-11-30: 8 findings in `docs/REVIEW3.md`, closed in ADR 0062:
  indicator lines that stay while their next values load, with a key per instance (no duplicate-query warning);
  1D and 5D on the exchange's sessions; drawings saved for the symbol they were made on; overlays only on their own
  symbol's bars; a minute refresh kept through an older page; seconds on the axis for any two close bars)
- [x] V5b — the Phase 4 screens (reviewed and fixed 2026-11-30: 4 findings, ADR 0062: a failed run runs again; an
  explanation stays with its research; a later choice wins over a slow load; End practice and Delete wait)
- [x] V5c — Planner, learn and settings UI (reviewed and fixed 2026-11-30: 1 finding, ADR 0062: the Combine rules
  lab keeps each rule's edge while it reloads; with V0-3, the Planner and the Strategy tab load on demand, and with
  V0-5, 29 exports used only in their own file are gone; the cleanup pipeline's review closed six more, among them
  an error boundary for the panels loaded on demand; V5a to V5c approved by the user 2026-11-30)
- [x] V6 — UX and accessibility (reviewed and fixed 2026-11-30: 20 findings in `docs/REVIEW3.md`, closed in ADR 0063:
  text tokens that keep 4.5:1 in every theme and accent, a focus ring at 3:1; worded buttons named by their word;
  nothing under the planner in the Tab order; confirmed deletes of a practice session and a saved tax table; a Reload
  button for a panel that cannot load; no text under 12 px; an axe-core scan of every screen in E2E; the cleanup
  pipeline's review closed five nits; approved by the user 2026-11-30)
- [x] V7 — tests and CI (reviewed and fixed 2026-11-30, with V8 in one session: 8 findings in `docs/REVIEW3.md`,
  closed in ADR 0065: the Windows CI job red for 113 commits on two platform-bound tests, and a round now closes on
  the CI run of its pushed commit; Vitest shuffled every run; directed tests where 5 of 48 sampled mutations were
  caught only end to end; no Hypothesis deadline; a learn-page formula marked again once the fonts load; `test.ps1`
  without coverage; V7-8, whole-unit sizing losing a unit to float rounding in the engine and its golden model)
- [x] V8 — docs and scripts (reviewed and fixed 2026-11-30: 8 findings, closed in ADR 0065: `ARCHITECTURE.md`
  refreshed against the code, the ADR index with what amended each ADR, `update` tries a failed install again, the
  collector's log in UTF-8 with its errors, `lint.ps1` fails on what it cannot fix, `CLAUDE.md`'s end of a round in
  one ordered list; V7 and V8 approved by the user 2026-12-01)

### Phase G — Look and feel (in progress)
Asked for by the user on 2026-12-01, after Review 3: a broad UX/UI review of the whole app, to upgrade how it looks and
add interesting elements. The review, the open questions, the constraints (`.ux-profile.md`, no numeric change) and
the models per round are in [DESIGN_PLAN.md](DESIGN_PLAN.md). G0 first; G0 and G1 in one session (the user's request).
- [x] G0 — foundations: a headline type tier, the native controls styled from tokens, number fields with separators
  and units, a sector colour palette, empty-state and skeleton components (2026-12-01, ADR 0073)
- [x] G1 — the shell: identity, a view switch, the chart's tools only on the chart, the right rail in labelled groups,
  the learn drawer narrows the chart (2026-12-01, ADR 0073)
- [x] G2 — verdict cards for Regime, Forecast, Risk, Volatility and Trade plan (2026-12-01, ADR 0074)
- [x] G3 — backtest results: a KPI strip, equity and drawdown redrawn, a calendar heatmap of returns
  (2026-12-01, ADR 0075)
- [x] Dates — DD/MM/YYYY everywhere, and one date field: typed, or picked on a calendar of the days it offers
  (the user's request between G3 and G7, 2026-12-01, ADR 0079)
- [x] G7 — indicators dialog: categories, favourites, recently used, descriptions, a preview (2026-12-01, ADR 0076)
- [x] G6 — Planner: a guide before a run, a date error under its field with a one-click fix, a headline with three
  groups of results (2026-12-01, ADR 0081)
- [x] G8 — alerts: price and indicator conditions, a toast and a browser notification (2026-12-01, ADR 0082)
- [x] G4 — Research at full width: colour per sector, quadrant tints, an animated rotation trail, a sector treemap
  (2026-12-01, ADR 0083)
- [x] G5 — Market overview, a fourth view: index tiles, the sector map, movers, breadth, news and Israel's macro
  values, one Period for the map and the movers (2026-12-01, ADR 0084)
- [x] G9 — several charts at once (1, 2 side by side, 2 stacked or 4), each its own symbol, interval and indicators,
  the crosshair and the time span synced by time, one replay cursor, layouts of every chart (2026-12-02, ADR 0085)

### Phase 5 — Paper trading agent (done 2026-12-04, demo pending)
Planned on 2026-12-02 with the user; the plan, the design principles and the user's answers are in
[PHASE5_PLAN.md](PHASE5_PLAN.md). **The user's two bottom lines:** the agent recommends future investments for each
trader profile (Day, Swing, Position, Long-term), and it runs live on a paper account that starts with an amount of
money, so its profit or loss shows over time. **Paper only — no broker adapter exists**, no order is sent anywhere,
and a recommendation is a model's output with its evidence, not financial advice. Real trading would be a separate,
newly designed phase that the user must explicitly start. Evaluated only with P4 tooling.
- [x] AG0 — the frame: an agent document frozen by a hash, a paper account, an append-only journal, the runner on
  the backtest engine (equal to a backtest on the same bars) — done 2026-12-02 (ADR 0086)
- [x] AG1a — order types in the strategy model and the engine: limit, stop and stop-limit entries with a time in
  force, conservative fills inside a bar, unfilled orders counted; every earlier result as it was — done
  2026-12-02 (ADR 0088)
- [x] AG1b — recommendations per profile as an order ticket: the entry order with its type and prices, the stop
  loss and the take profit, the size, P(up) and the expected move, the model's evidence, a "no edge" state; the
  Agents view — done 2026-12-02 (ADR 0089)
- [x] AG2 — live paper accounts: the agent on the real clock (closed bars only), profit and loss over time against
  buy-and-hold, notifications; the live accounts start counting time here — done 2026-12-03 (ADR 0090)
- [x] AG3 — reconciliation: the journal against a fresh run on the final data, each difference with its reason;
  execution realism against the quotes and the auctions; three UI texts the guide found wrong (the shortcuts
  dialog's redo and Cmd, a ticket's "No size", the Amount ₪ field's width) — done 2026-12-03 (ADR
  0092)
- [x] AG4 — a recommended portfolio per profile and a risk manager (exposure limits, a daily loss stop, a drawdown
  kill switch); several models on one account (the Portfolio card, the paper agents) at equal, fixed or risk
  parity weights — done 2026-12-03 (ADR 0094)
- [x] AG5 — honest evaluation: the expectation band, the minimum track record length, calibration of the
  recommendations, v1 against v2 on paper (any two forward records compared) — done 2026-12-04 (ADR 0095)
- [x] AG6 — ML: a meta-labeling filter on the recommendations (a Bayesian linear logistic regression or a
  penalised logistic GAM, picked by a fixed rule from the training window), walked forward with purging and an embargo;
  shown only, with and without, against 1,000 random filters — done 2026-12-04 (ADR 0097)
- [x] AG7 — Claude: each recommendation explained, a periodic review whose hypotheses become Ideas (each a
  leaderboard family walked forward and counted); every number a placeholder of a fact, a guard on every call to
  Claude — done 2026-12-04 (ADR 0098)
- [x] AG8 — learn pages and the phase's close, with a read-through of the guide's agent chapter; the phase's
  review against its principles, its bugs fixed (`docs/PHASE5_REVIEW.md`) — done 2026-12-04 (ADR 0100)
- [x] AG9 — an agent's bars start where its first run read them, not at the newest 250,000: a past decision no longer
  changes when the history grows or older bars arrive (the review's Open 3) — done 2027-01-01 (ADR 0330)
- [x] AG10 — the backtest's numbers recorded for Day, a coin, every exit, priced orders and costs; a round moves them
  only on purpose, with a table of before and after (the review's Open 5) — done 2027-01-01 (ADR 0331)
- [x] AG11 — an account says when an indicator it reads, or the engine, was changed under it: a journal row with the
  version before and after and a mark on its card, while it goes on; every indicator's numbers recorded with its
  version, so none moves without one (the review's Open 4) — done 2027-01-01 (ADR 0332)
- [x] AG12 — HRP's weights are the same on every computer: where all the correlations are equal the names decide the
  order, as documented, and not the processor's rounding (the review's Open 11) — done 2027-01-02 (ADR 0333)
- [x] AG13 — a restore or a rollback of `app.db` keeps the hidden backend and the desktop icon off until it ends; the
  Capital split names every limit that cut an entry, a Close shows its fee by name, and "No edge found" says the rule
  and where the model failed it (the review's Open 1, 7, 8, 9) — done 2027-01-02 (ADR 0334)

### Phase PU — The user guide (done, 2026-12-03)
Planned on 2026-12-02 with the user ([GUIDE_PLAN.md](GUIDE_PLAN.md)): the guide inside the app, in English, every
control with a line, screenshots taken automatically, the concepts and limits of each tool; in parallel with P5.
- [x] UG0 — the frame: guide chapters served as learn pages (a Guide group first in the Learn pages list), a `?` on
  the sidebar tabs and dialogs that have a section, `docs/guide/controls.json` and the coverage test
  (`e2e/guide-coverage.spec.ts`), the screenshot script, the DoD rule; chapter 1, Getting started (ADR 0087)
- [x] UG1 — The chart: the top toolbar, chart settings, the drawing toolbar, the chart area, the bottom bar, the
  sidebar's Market tabs, shortcuts and the command palette
- [x] UG2 — Indicators and analysis: the indicators dialog, panes, levels and settings, the families with links to
  the 42 learn pages, and each analysis tab (what it is for, its controls, how to use it, what it does not tell you)
- [x] UG3 — Data: the sources and their delays, what is kept, offline mode, Data quality and the backfill, corporate
  actions, gaps, live prices, seconds and the spread, ETH, crypto, auctions and halts, order flow, the scripts
- [x] UG4 — Strategies: the profiles, the three ways to build a strategy, the backtest (fills, exits, sizing,
  costs), Research, Evaluate (sweep, walk-forward, luck, the trial count and the Deflated Sharpe), the watchlist run,
  portfolio, sectors and screener, ideas, the leaderboard, replay and practice, and the limits; the walk runs them
- [x] UG5 — Markets, Research and the Planner: the market overview, the six Research tabs and survivorship, the
  Planner's four sides with where each tax number comes from, and the synthetic symbols; a `?` on each view that
  follows its tab
- [x] UG6 — The paper agent: the Agents view's three tabs, reading a ticket and its evidence, starting an account,
  its profit and loss in shekels split between the trading and the dollar, pause, retire and reset, the journal and
  notifications, the hidden market-hours backend, paper agents, and what "paper only" means; a `?` that follows the
  tab; the walk runs a board, a paper agent and an account's whole life
- [x] UG7 — Closing: Troubleshooting and FAQ, Reference (a glossary and the shortcuts table, built from the
  shortcuts dialog's registry and tested against it), a read-through of the whole guide (fixes in GUIDE_PLAN), and
  no "todo" left in `controls.json` (a test refuses one)

### Phase M — Israel's money, and keeping the data safe (done 2026-12-04, demo pending)
Asked for by the user on 2026-12-03 ([PHASE_M_PLAN.md](PHASE_M_PLAN.md)); beside P5, no round of either needs the
other. Every tax and pension number with its source and date; no advice wording.
- [x] M0 — Backup and restore: `app.db` daily (tiers of 7 days, 4 weeks, 12 months, a copy to `BACKUP_DIR`) and
  `bars.db` weekly by the backend's online backup, Settings › Data with Back up now and a warning, a restore script
  that keeps the replaced file (ADR 0091)
- [x] M1 — E2E on Windows in CI: a subset on every push, every spec nightly and by hand (ADR 0091)
- [x] M2 — Rates and inflation in Markets: each Israeli series' history on a small chart, the real rate on the CPI
  known that day (from the 16th of the next month; no lookahead) (ADR 0093)
- [x] M3 — A rate and inflation scenario in the Planner (steps, or a period of history moved), through one seam
  every reader of the CPI and the rate takes, the quotes following it, and Compare with and without it (ADR 0093)
- [x] M4 — Tax across the years for a market account: each year's sales taxed on its last month end, a loss set
  against the year's dividends then carried, "By the law" (the CPI or USD/ILS, with its caps), the tax withheld
  abroad credited, an optional yearly rebalance and tax shield, through Compare and the Withdraw handover (ADR 0096)
- [x] M5 — The savings vehicles compared: the market account, a study fund and an investment provident fund on the
  same deposits and prices, 2026's ceilings moved by the CPI, every number with its source (ADR 0096)
- [x] M6 — Retirement in two phases: the deposits, then the withdrawals from their own lots, on every start of
  history and every world, each vehicle alone (a study fund's lock, a provident fund untaxed from 60); the months
  past the data drawn (a bootstrap, or a model estimated or typed) and reported as assumptions, the mean's
  uncertainty as a choice (ADR 0099)
- [x] M7 — Learn pages, the guide and the close: the real rate's learn page, the docs checked against the code, the
  phase's review ([PHASE_M_REVIEW.md](PHASE_M_REVIEW.md))
- [x] M8 — The review's open decisions, as the user decided them (2026-12-04, ADR 0102): the provident ceiling a
  field at 81,711, ceilings on 1 January with the 2025-2027 freeze, a lump sum or an annuity, a study fund's 3
  years at retirement age, the real rate by Fisher, the rules kept marked as the user's choice, the long runs in
  the background with their progress, time left and Cancel, and an issue for a failed nightly E2E

### Phase UX — Usability and look (done 2026-12-05)
Asked for by the user on 2026-12-04 ([UX_PLAN.md](UX_PLAN.md)): uniform data entry with every value seen whole, a
more professional look, the TradingView logo moved to an About tab, and a broad usability scan. Presentation only:
no number moves.
- [x] UX0 — Quick fixes and the logo: the stale pane legend, learn images, Reviews padding, the Planner under 900 px,
  toasts above every view, neutral sparklines, the attribution in Settings › About
- [x] UX1 — Whole numbers visible: field widths by kind, right-aligned, no silent fallback; the drawing price; labels
  on the Agents dates
- [x] UX2 — Units, validation and labels: an explicit unit on every field, one validation pattern, labels above
- [x] UX3 — Shared primitives: Button, SegmentedControl, Badge, Kpi, Notice, EmptyState; one profile order
- [x] UX4 — Numbers, dates and colour: one formatter, DD/MM/YYYY everywhere, P&L tones, a correlation palette
- [x] UX5 — Pages and the shell: page headers, view names, pages keep their state, the width used, the palette on
  every view, a root error boundary
- [x] UX6 — From a model to an account: links after a save, empty states with a way on, the renames
- [x] UX7 — The Planner: cards, errors that lead to the field, undo, Compare with saved scenarios
- [x] UX8 — The Strategy workspace in sections; results and drafts kept across a reload (ADR 0110)
- [x] UX9 — Links and the keyboard: hash routes and Back, one Tabs component, skip links
- [x] UX10 — Type, tables and charts: type roles, sticky headers, units in headers
- [x] UX11 — Small screens and the chart grid: one-line legends and no watermark on a grid's small charts, a More
  menu in the top bar, the side panel docked from 1,024 px, draggable grid lines (ADR 0115)
- ~~UX12 — A Strategies view~~ (out: the user's answer before UX8; the sections answer U-4 in the sidebar)
- [x] UX13 — The close: the guide read whole against the new UI (strategies.md in the Strategy tab's order, the top
  toolbar in one section), every screenshot retaken, a last pass at 1,280 and 1,440 px in both themes and its fixes,
  the combined demo

### Phase DEF — One Settings place for the whole app (done 2026-12-10, demo pending)
Asked for by the user on 2026-12-04 ([DEF_PLAN.md](DEF_PLAN.md)): one Settings page behind the gear for every
general setting: digits and rounding, dates and currency, the look, chart defaults, data and memory, calculation
defaults, agents, Claude's models, the Planner. Display settings never move a number; calculation defaults apply to
new runs only and are recorded in each run.
- [x] DEF0 — The frame: `AppSettings` in `app.db` with `/api/settings`, one store, sections, search, reset, export and
  import; today's four tabs moved in; My defaults and Save as my default on the Risk tab (ADR 0119)
- [x] DEF1 — Numbers: digits per kind and the rounding mode (`Intl` `roundingMode`), one `format(value, kind)`;
  separator, negative style, "+", compact, zero, prices by tick or fixed, coloured gains, a live preview; the
  backend's text alike (ADR 0120)
- [x] DEF2 — Dates, time and currency: date format, 12/24 h, week start, seconds, relative event times, the
  shekel's and dollar's sign and its place (the home currency moved to DEF5) (ADR 0121)
- [x] DEF3 — The interface: start-up view, toasts, sounds, notifications, confirmations, density, motion, P&L colours,
  focus ring, fonts, text and chart text sizes (ADR 0123)
- [x] DEF4 — Chart defaults for a new chart, and a default chart (its indicators, type, scale, interval) (ADR 0125)
- [x] DEF5 — Data, storage and memory: providers, refresh times, backfill, cache size, backups, limits, one dollar-rate
  source; the home currency, the other in brackets, € and £ (ADR 0129)
- [x] DEF6 — Calculations and backtest defaults: annualisation, risk-free rate, VaR, σ, resampling, capital and costs
  (ADR 0131)
- [x] DEF7 — Agents and Claude: account and kill-switch defaults, model and effort per task, a monthly budget
  (ADR 0134)
- [x] DEF8 — Planner, alerts and news defaults (ADR 0138)
- [x] DEF9 — Employer equity: the defaults of a new Equity plan (ESPP, RSU, Worlds, Compare, Sweep), each copied value one constant first (added 2026-12-06)
- [x] DEF10 — My indicators and drawings: Save as my default on the indicator panel and drawing tools, listed in Settings (added 2026-12-06)
- [x] DEF11 — Keys, privacy, diagnostics and the close: each key set or not, what leaves the machine, the log level,
  About's versions and Copy diagnostics; the guide read whole, every screenshot retaken, one combined demo (ADR 0141)
- [x] DEF12 — Knobs added after DEF (added 2026-12-18): the chat's limits, the recent symbols, the volume profile's
  rows, value area and width, the background checks' interval, the .ics event length and horizon
- [x] DEF13 — Calculation defaults added after DEF (added 2026-12-18): seasonality, relations, the research agent's
  space and the board's calibration bins, each recorded in its run (ADR 0188)

### Phase DT — Ideas from the Day Trader skill pack (planned 2026-12-05, after DEF; done 2026-12-10)
Asked for by the user on 2026-12-05 ([DT_PLAN.md](DT_PLAN.md)): the Day Trader skill pack (MIT) read as inspiration
for predicting entries and exits and sizing positions; everything that fits ChartLab, paper only, never a broker.
- [x] DT1 — The setup's own history (every past firing to target, stop or neither), by regime and volatility, with
  MAE/MFE, R gross and net of costs, the survivorship limit stated, and a verdict against break-even (ADR 0122)
- [x] DT2 — The session clock: the Trade plan's paths from the same time of day, ending at a flat-by time (ADR 0124)
- [x] DT3 — Exit rules in the Trade plan drawing: opening-range, %, ATR and price stops, R targets, stops and targets
  from MAE/MFE, a spread floor (ADR 0124)
- [x] DT4 — Sizing: the binding limit named, the fresh-price re-size, Kelly from the edge's lower bound, an evidence
  ladder with size caps, a budget split by weights (ADR 0126)
- [x] DT5 — The pre-trade check: PASS or BLOCK with the reasons, the day's risk at the stops, correlated positions,
  the entry window (ADR 0126)
- [x] DT6 — Setups: the five daily rules as strategies and the intraday opening-range scan and trigger (ADR 0127)
- [x] DT7 — Alerts from the plan (stop, target, flat-by), time and % move rules, the opening bell (ADR 0127)
- [x] DT8 — News before the trade: tags, new since you looked, the move, an earnings date inside the trade (ADR 0128)
- [~] DT9 — Optional: earnings from SEC filings (a new source): moved to QB7 (2026-12-11, the user's decision), deferred with it (2026-12-12)
- [~] DT10 — Optional: Congress's disclosed trades (a new source): dropped (2026-12-11, the user's decision)
- [x] DT11 — One calibrated probability from the models and the setup, and conformal ranges for the move (ADR 0130)
- [x] DT12 — The "why" card (the decision's formula with its numbers) and what would change the decision (ADR 0132)
- [x] DT13 — The decision journal and the calibration of the user's own confidence (ADR 0133)
- [x] DT14 — The day-trade desk: one screen through the steps, each the tab's own part, with no hand-off (ADR 0135)
- [x] DT15 — Claude skills over ChartLab's own API, like the pack's (DT15a over today's API, DT15b over DT's tools; ADR 0136)
- [x] DT16 — The close: learn pages, the guide, a review, one combined demo (2026-12-10, ADR 0140): the DT learn pages deepened and an index page, the guide's "Day trading: where to start" and four new pictures, [DT_REVIEW.md](DT_REVIEW.md) (DT-1 to DT-23 fixed; the eleven number-changing decisions the user approved fixed, D7 and D12 open), one combined demo. **Phase DT done** (DT9 and DT10, optional, not built).
- [x] DT17 — The open items of DT16's review (2026-12-11): the desk's Odds step, the odds' test against the constant (D12) and each source's (D7), a gap's MFE (DT-22), the scan's expiry, wording, the History tab's and the skills' small gaps (ADR 0144)
- [x] DT17 follow-up — The combined review of DT16 and DT17 (2026-12-11): eight findings fixed; the realized month per bar, a closed trade no duplicate (ADR 0146)

### Phase QB — The quant bot: relationships between stocks, fundamentals, portfolio risk (done 2026-12-12; QB7 deferred)
Asked for by the user on 2026-12-10 ([QB_PLAN.md](QB_PLAN.md), the research in
[QUANT_RESEARCH.md](QUANT_RESEARCH.md)): methods and repos for a bot that finds relationships between stocks and uses
fundamentals, ordered critical first, the riskiest last, filtered to the rounds that add real value to the agent;
the interface must not get slower. The deferred ideas are listed in the plan.
- [x] QB1 — Beta and residuals against SPY and the sector ETF; residual mean reversion (OU s-score, half-life, a rule
  family, a DT11 source) (critical) — ADR 0142
- [x] QB2a — Covariance (sample, Ledoit-Wolf, EWMA, a Yang-Zhang hybrid), the closed-form optimal weights and the
  efficient frontier, true risk parity and HRP, portfolio VaR/ES and component VaR (critical) — ADR 0143
- [x] QB2b — Weights under constraints solved numerically (long-only, L1, L2, turnover, MAD); an ETF against the
  optimum of its parts, walked forward net of costs, with style analysis and every setting as trials (high) — ADR 0145
- [x] QB3 — Family-wise tests: Benjamini-Hochberg FDR, Hansen SPA, Romano-Wolf StepM (critical) (ADR 0147)
- [x] QB4 — The research universe: all of the S&P 500 since 2016 (point in time) and 25 ETFs (industry, factor,
  cross-asset), daily bars only, apart from the trading universe, loaded by sector in turn (high) (ADR 0148)
- [x] QB5 — The relationships lab: denoised clusters, the MST map, correlation breaks, exposure to factor ETFs (high)
  (ADR 0149)
- [x] QB6 — Indicators: ADX/DMI, Supertrend, Keltner and the squeeze, 12-1 momentum, 52-week high, RVOL, anchored
  VWAP; beta, correlation and RS against a benchmark (high) (ADR 0152)
- [~] QB7 — Point-in-time fundamentals from SEC EDGAR: the store, DT9's report, the ratios (high; DT9 widened):
  deferred (2026-12-12, the user's decision; the reason and when it comes back are in QB_PLAN.md)
- [x] QB8 — Ranking across symbols for the paper agent, limited by the covariance, shown only first (high)
  (ADR 0155)
- [x] QB9 — The close: learn pages, the guide, a review, one combined demo (ADR 0157; the review register is
  [QB_REVIEW.md](QB_REVIEW.md), its 27 findings that change a number wait for the user in QB10)
- [x] QB10 — The review's decisions that change a number: 21 fixed, 6 kept, QB-26 not asked yet (ADR 0159;
  each item's outcome in [QB_REVIEW.md](QB_REVIEW.md))

### Phase LP — More for the interface: calendar, the journal's lessons, chart and screener (done 2026-12-13)
Asked for by the user on 2026-12-12 ([LP_PLAN.md](LP_PLAN.md)): ten of fifteen proposals that improve the interface,
picked by the user, split into rounds; built on what exists (the exchange calendar, corporate actions, the decision
journal, alerts, drawings on the backend, synthetic symbols, the rules engine). The questions before LP1 are at the
end of the plan.
- [x] LP1 — The calendar: one event store (holidays, half days, earnings, dividends, splits, Bank of Israel dates) and
  the Calendar tab
- [x] LP2 — Markers on the chart: the calendar's events and your trades (the decision journal, the paper accounts)
- [x] LP3 — Tags on decisions and paper trades (setup, mistake, emotion)
- [x] LP4 — The journal's lessons: R by tag with the family's test, weekday × hour, a month calendar
- [x] LP5 — Alerts on drawings (horizontal line and ray, trend line, ray, extended line, channel edges, rectangle)
- [x] LP6 — Named templates of indicators (indicators only, the user's answer; ADR 0156)
- [x] LP7 — Ratio and spread symbols, an indexed scale (to 100), the Baseline chart type (ADR 0158)
- [x] LP8 — An indicator from another interval (the chart, strategies, alerts), on the higher interval's closed bars only (ADR 0160)
- [x] LP9 — The free screener: filters over computed fields in AND/OR/XOR groups, saved screens, a background job (watchlists, trading universe; ADR 0161)
- [x] LP10 — CSV export of the backtest's trades, the chart's bars, the journal, the paper accounts, the alerts, the screener's results, the leaderboard and the ranking (in the browser, full precision; ADR 0163)
- [x] LP11 — The close: a review of the phase, the guide, the learn pages, the demo (ADR 0164, [LP_REVIEW.md](LP_REVIEW.md))

### Phase NT — Notifications, watchers and research that proposes them (planned 2026-12-12)
Asked for by the user on 2026-12-12 ([NT_PLAN.md](NT_PLAN.md)): alerts on whole rules and the user's own mathematics,
sent to Telegram (WhatsApp deferred), a live board, a follow-up that checks in hindsight what following an alert would
have made or lost, first research on any condition, and an agent that searches, tests honestly and proposes watchers.
Paper only. The questions before NT1 are at the end of the plan.
- [x] NT1 — Telegram: the channel, the outbox, Settings › Notifications and the setup script (ADR 0162, 2026-12-13)
- [x] NT2 — Watchers: an alert on a whole rule over a symbol, a watchlist, the trading universe or, nightly, the research universe (ADR 0165, 2026-12-13)
- [x] NT3 — Mathematical rules: a safe expression language, and the user's strategies as watchers (ADR 0166, 2026-12-13)
- [x] NT4 — The follow-up: a shadow trade per firing, check-ins to Telegram, each watcher's record (ADR 0167, 2026-12-14)
- [x] NT5 — First research: an event study of any condition, expression or time window (ADR 0168, 2026-12-14)
- [x] NT6 — The live board: every watcher and symbol, its state and its distance to firing (ADR 0169, 2026-12-14)
- [x] NT7 — The research agent: it searches, tests honestly and proposes watchers (ADR 0170, 2026-12-14)
- [x] NT8 — The close: the guide, the learn pages, a review, one combined demo (ADR 0171, 2026-12-15)
- [x] NT8 follow-up — Two fixes that move numbers, found in LK15 and decided by the user (2026-12-23): a follow-up
  entered outside the regular hours pays Settings' assumed spread and not 0 (ADR 0167 amended); the event study and the
  research agent read the research universe adjusted for dividends (ADRs 0168 and 0170 amended)
- NT9 — Future, not scheduled: an always-on host (a small computer at home or a rented server), so alerts work with
  the computer off; written down for later at the user's request (2026-12-12)

### Phase XY — Reports, classic indicators, Claude inside the interface, my real portfolio (done 2026-12-19)
Asked for by the user on 2026-12-14 ([XY_PLAN.md](XY_PLAN.md)): ten of fifteen proposals from a look at open-source
projects like ChartLab, in four tracks that do not depend on each other; the chat with Claude and the real portfolio
widened into several rounds each. It starts after NT8. The real portfolio is a ledger typed or imported from a file:
no broker, no order. The questions before each round are at the end of the plan.
- [x] XY1 — The backtest report: drawdown periods, the underwater curve, rolling Sharpe, volatility and beta
- [x] XY2 — Saved backtest runs, and two runs side by side
- [x] XY3 — A one-page report to print or save as PDF
- [x] XY4 — Columns to choose in the watchlist (the screener's fields) and the journal's daily note
- [x] XY5 — Ichimoku, Parabolic SAR, Aroon
- [x] XY6 — CCI, MFI, Williams %R, ROC
- [x] XY7 — One tool catalogue over the API, and a read-only MCP server on it (the official `mcp` package)
- [x] XY8 — The chat panel: streaming answers, questions about the interface from the guide (ADR 0180)
- [x] XY9 — The chat reads the app: the catalogue's tools and the screen's context (ADR 0180)
- [x] XY10 — The chat proposes on the chart: drawings, indicators, alerts, screens, a strategy draft, each confirmed
- [x] XY11 — The chat and the bot: watchers and paper agents, through the existing gates (ADR 0185)
- [x] XY11b — Find a Tel Aviv security by Yahoo's search and add it to the universe (the user's answer before AB5) (ADR 0187)
- [x] XY12 — My real portfolio, the ledger: accounts, transactions, CSV import, holdings, cost basis (ADR 0190)
- [x] XY13 — Value and performance: the daily value, TWR and MWR, shekels and dollars; a fund moved by its basket (ADR 0191)
- [x] XY14 — Allocation, targets and a rebalancing plan with its tax and fees (ADR 0194)
- [x] XY15 — Risk, income and tax by year (ADR 0194)
- [x] XY16 — The portfolio in the rest of the app: the chart, the Planner, net worth, Claude behind its switch (ADR 0197)
- [x] XY17 — The close: a review of the phase (19 findings fixed), the portfolio's learn pages, a real-data run,
  one combined demo (ADR 0198)
- [x] XY18 — Two of XY17's known limits fixed: a weekly or monthly run's drawdown before 1990 in trading days (the
  daily bars, then weekdays), and a Stop while a research run is proposed keeps its card (ADR 0202)
- [ ] Later (left by the user's answer before XY18, ADR 0198): PSAR's lookback by its factors (very small ones need
  ~600 bars)

### Phase AB — A fast and steady CI, a safe app.db, Tel Aviv funds, the snapshot fix (done 2026-12-18)
Asked for by the user on 2026-12-17 ([AB_PLAN.md](AB_PLAN.md)): the critical list of the research for the phase after
XY ([NEXT_PHASE_RESEARCH.md](NEXT_PHASE_RESEARCH.md)), proposals 1, 2, 8 and 13, and a defect found on the way. AB3
and AB4 come before XY12. The questions before each round are at the end of the plan.
- [x] AB0 — The chart's PNG snapshot holds the drawings, without the editing marks
- [x] AB1 — A fast gate: static jobs apart, pytest in shards, one CI run per commit
- [x] AB2 — Determinism: Hypothesis derandomized in CI, budgets on counted work, float snapshots, a flake register
- [x] AB3 — `app.db`'s schema version, ordered migrations, a backup before a new version, rollback (ADR 0176)
- [x] AB4 — Tel Aviv ETFs and bond funds as symbols, with their unpriced days (ADR 0178)
- [x] AB5 — The close: a review of the phase, the docs, one combined demo (rollback moves the code first; the
  nightly search's four cases; the universe check)

### Phase UT — Using the screen: home, notifications, the side panel, page charts (done 2026-12-19)
Asked for by the user on 2026-12-18 ([UT_PLAN.md](UT_PLAN.md)): a broad look at how the app looks and works, then nine
of twelve proposals picked by the user. Presentation only: no number moves, `.ux-profile.md` holds. Its place
against XY10 to XY17 is the user's call. The questions before each round are at the end of the plan.
- [x] UT1 — Polish: KPI cards on one line, page charts' clipped axis, the Strategy panel, the Lessons table, the rail
  at 800 px, Settings' cut list, the Watchlist's gap, empty pages (ADR 0181)
- [x] UT2 — The right rail with names and pinned tabs; transitions between views and of the side panel (ADR 0182)
- [x] UT3 — The side panel wide (half the window) and split (two tabs at once); two-column layouts when wide (ADR 0184)
- [x] UT4 — The notification centre: a bell with unread messages, every message kept with a link to its place
  (ADR 0189)
- [x] UT5 — The Today view: what changed in your own things since the last look, pulled, never pushed
  (ADR 0192)
- [x] UT6 — One kit for the page charts: the axis, a hover readout, a crosshair, zoom, PNG
  (ADR 0193)
- [x] UT7 — The Planner's results as a story: a sentence, the chart, the numbers; the assumptions folded
  (ADR 0195)
- [x] UT8 — A navigator under the chart: the whole history, the visible window as a box to drag
  (ADR 0196)
- [x] UT9 — The close: a review of the phase, the guide, one combined demo (2026-12-19: the audit's four fixes and the review's two; no ADR, ADR 0192 amended)

### Phase SA — Small additions (planned 2026-12-18)
Asked for by the user on 2026-12-18 ([SA_PLAN.md](SA_PLAN.md)): six of eight small proposals, in one round. No
existing number changes.
- [x] SA1 — Recent symbols in search; the next drawing in the last style and a pinned default; a note per symbol;
  the calendar as `.ics`; seasonality in Statistics; the volume profile (visible range, fixed range, per session)
  (2026-12-18, ADR 0186: `app.db` schema version 3)

### Phase TY — Trinity and yield: withdrawal rules, deposits, distributions, Home vs Market compared (planned 2026-12-19)
Asked for by the user on 2026-12-19 ([TY_PLAN.md](TY_PLAN.md)): 22 of 34 proposals for the Withdraw tab (the
"Trinity" research), the tracking of the user's own sum and the Home vs Market comparison. No existing number moves:
every rule, deposit kind, world model and metric is new and off by default. Its place against XY17 and UT9 is the
user's call. The questions before each round are in the plan.
- [x] TY0 — The objective: one choice for every study (the end value, the area under the net worth, the total
  withdrawals, PV of income plus a bequest, CRRA utility, the worst year, P(goal))
- [x] TY1 — The rule engine opened; the target-balance rule with negative withdrawals (injections) and its caps
- [x] TY2 — Guardrails (Guyton-Klinger), VPW, a floor and a ceiling on the yearly change
- [x] TY3 — Events and needs by age (one-off withdrawals and inflows, a pension, a personal inflation); the reverse
  solver widened (the capital for an income, the largest target)
- [x] TY4 — Deposits that follow the path: value averaging, buy the dip, a glide path
- [x] TY5 — A distribution from a chosen symbol (range, interval, iid / block / stationary bootstrap, permutation,
  rescaled); a synthetic twin
- [x] TY6 — K2's and K3's generators and TY5's sources in the Planner's worlds, several assets jointly; stress
  scenarios at the start of the plan
- [x] TY7 — Three to four options
- [x] TY8 — The options' fan over time with P(A > B) by month; the scatter of the worlds with a click to a path
- [x] TY9 — The waterfall of where the money went; the two-dimensional breakeven map
- [x] TY10 — The plan against reality: the actual balance on the saved fan, its percentile, P(success) from today
- [x] TY11 — Model risk (one plan on several world methods); the close: learn pages, the guide, one combined demo

### Phase OP — Operation: one process, a CI that skips docs, the demo debt (planned 2026-12-20)
Asked for by the user on 2026-12-20 ([OP_PLAN.md](OP_PLAN.md)): three of the proposals of a research from another
angle. No number moves and no screen changes: how the app starts, how CI runs and how the demos are checked.
- [x] OP1 — One process and a smaller bundle: the backend serves the built page on http://localhost:5173 beside the
  API on 8000, rebuilt when its code changed; the desktop shortcut and the background task start it; the first
  download about half (ADR 0207)
- [x] OP2 — A CI that skips docs-only commits: a push of documents only (the root's Markdown and `docs/`, not the
  learn pages or the guide) runs a short check of their links, never in place of the last code push's full run; the
  link check is a static gate too (ADR 0209)
- [x] DC1 — The demo centre: the pending steps in a floating window with marks, notes and a report, the demo day from the app,
  the bank checks of December, and the ubuntu E2E in two CI jobs (2026-12-26, ADR 0276)
- [x] OP3 — The demo debt: the 953 pending demo steps sorted (227 closed by a test, CI, a duplicate or a removal,
  moved to `docs/history/demo-archive.md`; 726 left, each marked with how it is checked), the phases' walkthroughs
  on the E2E data recorded by `scripts/demo-videos` (TY and UT first), the demo day on real data
  (`scripts/demo-day`), and one demo at each phase's end (ADR 0210)

### Phase LK — Looking differently: new indicators, gates and the conditions seen (planned 2026-12-21; done 2026-12-23, approved 2026-12-24)
Asked for by the user on 2026-12-21 ([LK_PLAN.md](LK_PLAN.md)): 13 of 19 proposals. New indicators to look at a
stock another way, logic gates and mathematics over indicators in the expression language and the watchers, and the
conditions seen as lanes, a phase plane and a gate editor. Every existing number stays as it is.
- [x] LK1 — Money flow: Chaikin Money Flow, A/D line, Force Index, Klinger, and the Chaikin Oscillator (2026-12-21)
- [x] LK2 — Squeeze, Choppiness Index, Vortex, Efficiency Ratio (2026-12-21)
- [x] LK3 — Classic momentum: Stochastic RSI, TRIX, KST, Coppock, CMO, Ultimate Oscillator, Chandelier Exit (2026-12-21)
- [x] LK4 — Rolling statistics: skew, kurtosis, autocorrelation, volatility of volatility, rolling Sharpe, drawdown (2026-12-21, ADR 0213)
- [x] LK5 — Relative rotation: a watchlist on the Sectors › Rotation map with trails, distances in each symbol's own moves, and the Rotation indicator (2026-12-21, ADR 0214)
- [x] LK6 — Time and sequence in the expression language: bars_since, count, within, then, if, percentile_rank,
  sign, clip (2026-12-21, ADR 0215)
- [x] LK7 — Gates and hysteresis: at_least (k of n), a weighted score, a Schmitt trigger and "held for k bars", in the
  expressions and in the form (2026-12-22, ADR 0217)
- [x] LK8 — What is missing to fire: each condition's distance on the Watch board in its own units, σ and ATR, the
  one that blocks named, a gate's score and an expression's parts (2026-12-22, ADR 0219)
- [x] LK9 — A logic analyzer under the chart: a 0/1 lane per condition of a watcher or an expression and its gate,
  the firings marked and the reason one did not fire (2026-12-22, ADR 0221). LK9b: the lanes as waveform lines,
  names and colours of your own, and several lanes read as one bus (ADR 0224)
- [x] LK10 — A phase plane: two numbers of a rule against each other in a side panel tab, the region where it is
  true shaded, the last bar's point and its trail (2026-12-22, ADR 0227)
- [x] LK11 — Memory and events in the expression language: the SR, JK, T and D flip-flops, the extreme and the count
  since an event, edges, a delay range and a guard in a sequence (2026-12-22, ADR 0230)
- [x] LK12 — The gate schematic: a watcher's rule or an expression as gates and wires, each with its value under the
  crosshair, 1:1 with its text, beside the chart and in the expression editor (a view, 2026-12-22, ADR 0233)
- [x] LK13 — The gate schematic edited: blocks added, connected, changed and removed in the full editor with one undo
  over the drawing and the text; a watcher edited as a copy (2026-12-23, ADR 0237)
- [x] LK14 — State machines: a watcher of named states with their rows, time limits, a cancel and prices remembered on
  the way; it fires on entering a state, and the Watch board shows each symbol's (2026-12-23, ADR 0240)
- [x] LK15 — State machines seen and checked: the drawing with the state on a bar and how often each row moved it, a lane
  of states, what followed each state as the Event study measures it, and the machine changed in its drawing in the
  watcher's form (2026-12-23, ADR 0243)
- [x] LK16 — The close: the review of the whole phase (`docs/LK_REVIEW.md`: 16 findings fixed, 10 kept with their reason),
  a learn page to start from (Rules and logic) and the 23 indicators' pages in the enforced template, the guide's table of
  what is new and where, one combined demo of 8 steps (2026-12-23, ADR 0246)
- [x] After the phase, by the user's decision: Stochastic RSI is empty while the price stands still, and an intraday
  watcher measures the year of an annualised Historical Volatility on 5,000 bars, as a Rolling Sharpe's (2026-12-24, ADR 0252)

### Phase RM — Real money: decisions on the real portfolio (planned 2026-12-21; done 2026-12-23, demo pending)
Approved by the user on 2026-12-21 ([RM_PLAN.md](RM_PLAN.md)): 27 additions in 12 rounds that answer "what if I sell",
"is something wrong today" and "did my trades help" on the real portfolio. A list to read, an estimate, never an order.
- [x] RM0 — The tax ground: a year's losses by where they came from, each security's kind and issuer, and Settings ›
  Tax with the rules strict, by the law or lenient (2026-12-21, ADR 0216)
- [x] RM1 — The sale simulator, and the portfolio if sold today; the surtax, the rebalancing plan on the year's added
  tax, and the Planner on each security's confirmed issuer (2026-12-22, ADR 0218)
- [x] RM2 — The year-end list: the holdings whose loss saves tax this year, alone and together, and a loss bought back
  counted, marked or not counted (2026-12-22, ADR 0222)
- [x] RM3 — Papers and dates: the sales with no tax withheld by Form 1325's columns, the half-year report with its
  advance, its dates in the Calendar and Today, and the CPI by the form's rule (2026-12-22, ADR 0225)
- [x] RM4 — The portfolio's guard: rules that speak once, US assets against $60,000, the ledger's health, idle cash
  (2026-12-22, ADR 0228)
- [x] RM5 — Stress: past episodes and a month's shock on today's holdings, a named stand-in for a young one, and hedging
  the dollar (2026-12-22, ADR 0232)
- [x] RM6 — Reverse stress: the likeliest way to lose an amount; and the portfolio's VaR a day, a week and a month ahead,
  tested on its past (2026-12-22, ADR 0236)
- [x] RM7 — Did my decisions add value: the same deposits in the index, the frozen portfolio, contributions, evidence
  (2026-12-22, ADR 0234)
- [x] RM8 — After each sale, the disposition measure, and what it all costs (2026-12-23, ADR 0238)
- [x] RM9 — A thesis per holding, and rules of one's own with what breaking them cost (2026-12-23, ADR 0242); the link to the
  Trade plan's journal was left out by the user and is on the list of proposals
- [x] RM10 — The whole exposure with the employer's shares, and dated goals (2026-12-23, ADR 0244)
- [x] RM11 — The close: interest in the ledger, Form 1324, the way to a goal on a chart, the review of the whole phase, a learn
  page, the guide, one short demo (2026-12-23, ADR 0247)
- [x] After RM11, by the user's decision: the whole foreign tax credited against Israel's tax on what a loss left of the dividends, the
  stricter part in Settings › Tax, and the foreign tax left for five years (2026-12-24, ADR 0250)

### Phase ER — Appearance and backgrounds (planned 2026-12-22; done 2026-12-23, demo pending)
Asked for by the user on 2026-12-22 ([DESIGN_PLAN.md](DESIGN_PLAN.md), its Phase ER): a UX/UI review of how the app
looks and of its backgrounds (findings ER-F1 to ER-F8), with fixes and additions. No number moves; the backgrounds
stay behind the chart canvas unless Q1 says otherwise. The models per round and the questions before each are in
the plan.
- [x] ER0 — Groundwork: `.ux-profile.md` brought up to date with the tokens, one selected state across the app, a
  look matrix spec (every theme and background at 1440 × 900) for each round's before and after (2026-12-22, ADR 0220)
- [x] ER1 — The chart's backgrounds fixed: the ticker clipped to the plot area in a band free of bars and volume, one
  tape per grid; Gradient and Candles up to the 12 % cap; Ghost softened and described as decorative (2026-12-22,
  ADR 0223)
- [x] ER2 — A gallery of background thumbnails in groups by kind (a click applies, no hover preview); four static
  backgrounds (dots, blueprint grid, grain, hatch); Regime as a background (2026-12-22, ADR 0226)
- [x] ER3 — Themes: an accent of the theme's own, Follow Windows (a dark and a light preset), High contrast and True
  black presets (2026-12-22, ADR 0229)
- [x] ER4 — Where am I: the open page named in a chip after the view switch (no pressed state in the rail, which lies
  under the page); Today's empty cards folded into one line; the pages' empty states as G0's 5A; the pages checked on
  real data (2026-12-22, ADR 0231)
- [x] ER5 — The chart's extras: a replay watermark, a background per chart (in the layout), a snapshot with its
  background (2026-12-22, ADR 0235)
- [x] ER6 — A background behind Today and Markets (the still kinds, between the cards, at half strength); Amber
  terminal's Terminal mode, monospace numbers and amber candles (2026-12-23, ADR 0239)
- [x] ER7 — The close: the guide checked, the demo walkthrough complete, a review of the phase with the look matrix
  before and after ([ER_REVIEW.md](ER_REVIEW.md)); a column for the tick in the menus, and a menu opened at the
  pointer kept inside the window (ADR 0241); the page chip keeps the focus after a pick (2026-12-23)

### Phase FL — Flow: one name, one menu, the keys (planned 2026-12-23)
Asked for by the user on 2026-12-23 ([FL_PLAN.md](FL_PLAN.md)): a second UX/UI review, all of it in one round without
the two findings that need his real data. No number moves.
- [x] FL1 — One short name a symbol on every screen; the same symbol menu in every list; the watchlist flipped by the
  keys; a live title and a window of its own, and any page in a second window; the rule row and the Screener's header;
  Settings with headings, a mark on what was changed and a Reset for each; Sectors' tabs in groups; sparklines in the
  movers and the Screener; a term's definition on hover; Recent in Ctrl+K; the longest explanations shortened (2026-12-23, ADR 0245)

### Phase QW — Gains in your colours, alerts on the chart, the portfolio's face (planned 2026-12-24; done and approved 2026-12-24)
Asked for by the user on 2026-12-24 ([QW_PLAN.md](QW_PLAN.md)): all the fixes and additions of the third UX/UI review, and
gain and loss colours of their own. No calculated number moves. The models and the questions of each round are in the plan.
- [x] QW1 — Gain and loss colours: two of your own in Settings beside the three pairs (green and red stay the default),
  readable in every theme, for numbers and tinted cells and not for the candles; every gain and loss coloured, in percent
  and in money, the Portfolio's too (2026-12-24, ADR 0248)
- [x] QW2 — Fixes across the app: the top bar at every width, one note while the server does not answer (the Portfolio
  too), the Screener's numbers, the alert's date and errors, pages that jump while loading, the Desk's badges, and four
  small ones (2026-12-24, ADR 0249)
- [x] QW3 — Alerts on the chart: a line for each active price alert, dragged to change it in place with Undo; Create alert
  at a price on a right-click, and Edit, Pause and Delete on the line (2026-12-24, ADR 0251)
- [x] QW4 — The portfolio's face (after RM11): a headline, a total row, sorting and columns, dates, selects, a tab's address
  (2026-12-24, ADR 0253)
- [x] QW5 — The portfolio seen, and private: Hide amounts, a map, Allocation as bars, the day's total in Today
  (2026-12-24, ADR 0254)
- [x] QW6 — Quick look and keys: a symbol's card on hover, a market strip in the pages' top bar, the interval by keys
  (2026-12-24, ADR 0257)
- [x] QW7 — The close: the guide checked, the look matrix before QW1 and after QW6 with My colors in the eight themes, a
  review of the phase ([QW_REVIEW.md](QW_REVIEW.md)) whose seven findings are fixed, three wide tables of the Portfolio
  in their own frame (2026-12-24). After the user's approval: a chart opened again keeps the room right of its newest
  bar

### Phase UI — Results you can trust at a glance, and the ledger easier to work with (planned 2026-12-24)
Asked for by the user on 2026-12-24 after a review of the interface ([UI_PLAN.md](UI_PLAN.md)): three fixes and seven
additions that Phase QW does not have. No calculated number moves.
- [x] UI1 — The Planner and the Strategy tab: results of other inputs marked, dimmed and run again (Ctrl+Enter too), the
  difference from the previous run or a kept baseline, a chart of the account and of the apartment along the plan, a row a
  year in the monthly tables, the section menu's mark, Run backtest as the main button (2026-12-24, ADR 0255)
- [x] UI2 — The Portfolio, Today and the Screener: a transaction changed in its place with Undo, filters and a row a year,
  a file's rows the ledger has already marked and left out, a row of a tab's sections in the five long tabs, one line for an
  import in Today, four ready-made screens (2026-12-24, ADR 0256)

### Phase BT — Bots that stand up to a test (planned 2026-12-24; done 2026-12-25, approved 2026-12-26)
Asked for by the user on 2026-12-24 after a second review, which also ran the leaderboard's walk-forward on real data
([BT_PLAN.md](BT_PLAN.md)). Paper only. What it measured and what its
review found: [BT_REVIEW.md](BT_REVIEW.md).
- [x] BT0 — The leaderboard's tables no longer cut at 1280 to 1600 px (Phase WV's F1 too), and a script that runs the four
  profiles on the user's real bars, beside the board and with no number of the holdout (2026-12-24, ADR 0259)
- [x] BT1 — A fair yardstick: interest on idle cash, a row judged as one account by a role chosen before the run, the result
  after tax for information, a ready list of 20 diversified ETFs (2026-12-24, ADR 0259)
- [x] BT2 — A trend portfolio: a fifth board with one account of many assets, three ways side by side: fixed times, times and
  rhythm searched again in every window, every choice at once (2026-12-25, ADR 0261)
- [x] BT3 — A robustness check of a leaderboard row: six tests before the holdout, kept with the row and its models, and a
  warning to tick before an account on a model without it (2026-12-25, ADR 0262)
- [x] BT4 — A life cycle for a bot: a trend portfolio's paper account, a stop rule set before the start, every rule by its
  stage with what it lacks, a log of what fell and why, and a research agent's proposal tested as a strategy (2026-12-25,
  ADRs 0264 to 0266)
- [x] BT5 — A home screen for Agents: what waits for you, every account in a row, every rule by its stage; the research agent
  moved in; a recommendation's proof beside its expected value; one line in place of empty tables (2026-12-25, ADR 0269)
- [x] BT6 — The close: the rules measured again on real daily bars, a review of the whole phase with 27 findings, all fixed
  (an asset that stops trading is sold and its account goes on; five small inaccuracies), the phase's terms in
  the glossary, one demo of five steps (2026-12-25, ADR 0271)

### Phase WV — Find it, see it whole, know where it came from (planned 2026-12-24)
Picked by the user on 2026-12-24 out of 14 proposals ([WV_PLAN.md](WV_PLAN.md)): twelve of them, and four small faults.
No calculated number moves, but those WV9 corrected (ADR 0274). The models, the efforts and the questions of each round are in the plan.
- [x] WV1 — Find a condition on the chart and jump between its occurrences; a bar replay that runs until it; four faults (2026-12-24, ADR 0258)
- [x] WV2 — Two cursors with the difference between them; one period of a symbol over another; the top bar with a run in it (2026-12-25, ADR 0260)
- [x] WV3 — Ctrl+K reaches tabs, settings, notes, watchers and saved things, with a calculator; an action on several symbols (2026-12-25, ADR 0263)
- [x] WV4 — A wall of small charts for a watchlist, the Screener's results, Holdings, the Movers or picked rows (2026-12-25, ADR 0267)
- [x] WV5 — The portfolio's calendar, and the way of the money from the deposits to today's value (2026-12-25, ADR 0268)
- [x] WV6 — A page for a day (2026-12-25, ADR 0270)
- [x] WV7 — A page for a symbol (2026-12-26, ADR 0272)
- [x] WV8 — Where a number comes from (2026-12-26, ADR 0273)
- [x] WV9 — The close: a review of the phase ([WV_REVIEW.md](WV_REVIEW.md)), one number on every screen of the portfolio, the guide, one combined demo (2026-12-26, ADR 0274); the user's approval is awaited

### Phase ES — Employee equity: ESPP and RSU (planned 2026-12-04, later)
Asked for by the user on 2026-12-04 ([ES_PLAN.md](ES_PLAN.md)): one employer stock for ESPP and one for RSU, their
plans' parameters, and the Israeli tax under section 102 (the work-income part at the marginal rate, the rest a 25 %
capital gain, everything work income on a sale before the trustee period).
- [x] ES0 — The rules from the secondary sources and the user's answers (section 102, National Insurance, 2026
  brackets), each `verified=False` with its source (2026-12-05, ADR 0104: `app/planner/equity_rules.py`)
- [x] ES1 — An income-tax engine: brackets, credit points, surtax, National Insurance and health, the marginal tax
  (2026-12-05, ADR 0106: `app/planner/income_tax.py`, 2022–2026 from the official tables, each `verified=False`)
- [x] ES2 — The employer's stock and the Planner's Equity tab (2026-12-05, ADR 0107: the badges, the salary and
  the year's tax through `/api/planner/income-tax`)
- [x] ES3a — Employee equity on the chart: the `espp_price` indicator (the rolling lookback price, the RSU's
  30-day line) and a panel comparing a regular buyer, an ESPP buyer and an RSU holder from one day, gross and net
  (2026-12-05, ADR 0109)
- ~~ES3b — Many tickers~~: dropped by the user (2026-12-05); its purchase-day sweep engine moved to ES3c
- [x] ES3c — The sweep: the purchase day, the holding, the marginal rate or the vesting stepped; a histogram for
  one parameter, a heatmap for two, the statistics, over the employer's stock (or its two stocks) (2026-12-05,
  ADR 0111)
- [x] ES3 — ESPP: offerings, the lookback price, contributions, lots, the 102 and 3(i) tax, the sale rules; one lot
  engine taxed a year over all the lots, which ES4's RSU joins (2026-12-05, ADR 0113)
- [x] ES4 — RSU: grants, vesting, refreshers, lots, the 102 split, sell at vest against hold; both plans' lots
  taxed together on the Equity tab's ESPP, RSU and Together tabs (2026-12-05, ADR 0114)
- [x] ES5 — Worlds, the concentration risk, and the proceeds into the Market plan and Withdraw: every start of
  history or simulated worlds (block bootstrap or a model), hold against diversify with P10 to P90 bands, and the
  lots' money as the Market plan's deposits (2026-12-05, ADR 0116)
- [x] ES6 — Learn pages, the guide and a review of the phase: the ESPP, RSU and Section 102 pages in full with
  worked examples, registered with Income tax and linked from the Equity tab; the guide's overview; the phase
  reviewed against the rules; one combined demo (2026-12-05, ADR 0118)
- [x] ES7 — The rules read in official documents, `verified=True`; a lot's cost linked to the dollar or to the CPI; the track
  without a trustee under its right name; a study fund's real gain above its ceiling, with a strict switch (2026-12-26,
  ADR 0275)

### Phase CR — The apartment against the market at constant rates (2026-12-26; done and approved 2026-12-27)
Picked by the user on 2026-12-26 out of a check of a 28-item list against the code: most of it was there. The four rounds
offered were approved in two steps, CR1 and CR2, then CR3 and CR4.
- [x] CR1 — One model of the comparison when every rate is constant (returns, loan, inflation, taxes and account fees), equal
  to the engine to rounding; the three engines held to each other by a test; a breakeven gives every solution, and none
  between identical options (2026-12-26, ADR 0277)
- [x] CR2 — Compare's section at constant rates: sliders from the plan, the parts of the difference, one chart against any
  input, the special cases, the surtax and a refinancing; the loan to value's chart (2026-12-26, ADR 0277)
- [x] CR3 — What was missing of the inverse questions: the deposits, the constant return and the first day that reach a net
  goal in a Market plan; the apartment's price and the equity at which a comparison is even; the return a withdrawal plan
  needs to last (2026-12-27, ADR 0278)
- [x] CR4 — The law's caps in Withdraw, lot by lot, in both engines, both phases and Track, with the numbers before and
  after; the day a capital was bought links its cost from then (2026-12-27, ADR 0278)

### Phase MX — Hindsight: what the best decisions would have earned (2026-12-27 to 2026-12-28; done, approved by the user)
Asked for by the user on 2026-12-27 ([MX_PLAN.md](MX_PLAN.md)): the most money a group of stocks could have left, net of tax and inflation,
under the constraints typed, how often one may decide among them. History only: a ceiling, never a forecast. The algorithm was checked in a
prototype outside the repo; the models, the efforts and the questions before MX1 are in the plan.
- [x] MX1 — The search: every buy and sell priced net of its tax, dynamic programming over a decision calendar, costs in percent, the
  currency, cash in a money-market fund at a typed yield, deposits on any dates and in any amounts; no screen (2026-12-27, ADR 0279)
- [x] MX2 — The replay: a day-by-day account for any route, with flat and minimum fees, whole shares and the losses set off by the law; the net
  money on every day, a name for every shekel and the final numbers; no screen (2026-12-27, ADR 0280)
- [x] MX3a — The Planner's Hindsight tab: amounts in; the final sum, the equivalent yearly return and the other final numbers out; every purchase,
  sale and stay in cash by date; beside an equal split and the S&P 500 (2026-12-27, ADR 0281)
- [x] MX3b — The net money over time, linear or log, painted by what was held, a colour a name; the net profit between deposits (2026-12-27, ADR 0282)
- [x] MX4 — The limits and the weights of the portfolio: a range for each stock, one's own fixed weights or the best ones, four ways to keep them, a standing order, a number of
  switches or of stocks, the best days, always invested; each exact, a range, or found, and beside it the plan without it (2026-12-27, ADR 0283)
- [x] MX5 — The ladder of what was known in advance, how often and in which month, what each input costs, deposit plans of one total, each on its own click; the
  deposits drawn before a run (2026-12-27, ADR 0284)
- [x] MX6 — Other periods and lengths: a map, and every start in history with how few of them are separate; the best days to deposit (2026-12-28, ADR 0285)
- [x] MX7 — Could it have been known: the last winner and loser, an equal split and the S&P 500 among random routes, whether a winner goes on winning; stocks picked from today's S&P 500 and
  Nasdaq-100, and whole ETFs (2026-12-28, ADR 0286)
- [x] A whole index in one choice: today's S&P 500 or Nasdaq-100 added at once to Hindsight, up to 600 stocks (2026-12-28, ADR 0287; in place of MX7b and MX8, which the user dropped)
- [x] MX9 — The surtax in the replay, off until ticked, and the same deposits in a study fund first, on a click (2026-12-28, ADR 0288)
- [x] MX10 — The close: the learn page with an example to solve by hand, the guide, a review of the whole phase, one demo of eight steps (2026-12-28, ADR 0289; no Claude skill, the user's choice)

### Phase DH — What the review of 2026-12-28 found missing (built 2026-12-30; waits for the user's demo)
Asked for by the user on 2026-12-29 ([DH_PLAN.md](DH_PLAN.md)): every proposal of a wide review of the interface, in ten rounds.
- [x] DH0 — Quick fixes in the portfolio: its deepest falls, the carried prices in one line, a plan with no trade that says why, the Apartment tab's
  name (2026-12-29, ADR 0290)
- [x] DH1 — Security: the second folder's backups encrypted and restored from there, a Content-Security-Policy, scans for keys in git and for
  vulnerable libraries (2026-12-29, ADR 0291)
- [x] DH2 — Speed: the portfolio's numbers kept until something changes, bars read in one step, pages that do not load the chart under them
  (2026-12-29, ADR 0292)
- [x] DH3 — Data: Tel Aviv's holidays, macro events of the US, prices from a CSV (ADR 0293)
- [x] DH4 — The whole net worth: loans and other assets, and what it is made of over time (ADR 0294)
- [x] DH5 — The portfolio's charts: the allocation over time, dividends by month (ADR 0295)
- [x] DH6 — Today as a home page: the portfolio's chart, what is ahead and the goals, in cards the user picks and orders (ADR 0296)
- [x] DH7 — A second window whose chart follows the first one's symbol, in its own look (ADR 0297)
- [x] DH8 — A status page of the background services, and a monthly report of the portfolio to print (ADR 0298)
- [x] DH9 — The close: the rounds read together, the numbers measured again, windows that keep up with each other (ADR 0299, `docs/DH_REVIEW.md`)

### Phase MG — Repay the mortgage early, or invest (planned 2026-12-30; done 2026-12-31, approved 2027-01-01)
Asked for by the user on 2026-12-30 ([MG_PLAN.md](MG_PLAN.md)). In theory: there is no real mortgage behind it. Five rounds; no number of another screen moves.
- [x] MG1 — The early-repayment fee by the law, and the return at which investing equals repaying, proved (ADR 0300; the engine only, no screen)
- [x] MG2 — The Planner's Mortgage tab: repay (a shorter term or a lower payment) or invest, with new money or money of the portfolio (ADR 0301)
- [x] MG3 — The breakeven against history: a mix, or today's portfolio, on every start, as a histogram; the rate a point up and down; which track to repay first; a histogram in Compare's Run history (ADR 0302)
- [x] MG4 — Refinancing: what the fee leaves of a lower rate, track by track, from which rate it pays, now or later, and every month in history (ADR 0303)
- [x] MG5 — The close: two learn pages with an example and three exercises to solve by hand, a review whose four corrections move numbers of later days and of history, the guide, one demo (ADR 0304, `docs/MG_REVIEW.md`)

### Phase TX — The tax page of the whole year (planned 2026-12-30; done and approved 2027-01-01)
Asked for by the user on 2026-12-30 ([TX_PLAN.md](TX_PLAN.md)), who will build it in spare time. Four rounds on the engines that exist; no amount of another page moves.
- [x] TX1 — The last safe day of each holding by its exchange and its holidays, the trade's day beside the settlement's
- [x] TX2 — The year so far, who takes its tax, what could still lower it, and what 31 December ends (ADR 0310, with TX1)
- [x] TX3 — Now, or wait: both sides of each day that changes the tax, and how far the price may move meanwhile (ADR 0311)
- [x] TX4 — The close: a learn page with an example worked by hand, a review that corrected what a loss carried on saves (the surtax in it) and the sentences it contradicted, the guide, one demo (ADR 0312, `docs/TX_REVIEW.md`)
- [x] TX5 — After the close, by the user's decision: an income of its own for each year, so a year that is over keeps its surtax (ADR 0313)

### Phase PH — ChartLab on the phone (planned 2027-01-01; done and approved 2027-01-01)
Asked for by the user on 2027-01-01 ([PH_PLAN.md](PH_PLAN.md)): an installed app on Android, from outside the home too, to look and not to change. Four rounds; no number moves.
- [x] PH1 — The door: a listener of its own, pairing, a closed list of what may be read, the private network's setup (ADR 0320)
- [x] PH2 — The phone's frame, Today and Portfolio, and the installation (ADR 0321)
- [x] PH3 — Chart, Alerts, Calendar and Markets for a finger (ADR 0322)
- [x] PH4 — What was before what is ahead, the last look when the computer is off, and the close: a security review ([PH_REVIEW.md](PH_REVIEW.md)), the guide, one demo (ADR 0323)

### Phase DP — The portfolio, day to day (planned 2027-01-02)
Asked for by the user on 2027-01-02 ([DP_PLAN.md](DP_PLAN.md)): the real portfolio is easier to reach, to type into and to take out. Six rounds, each with its own questions first.
- [x] DP1 — Today and Portfolio on every page, the headline in one line and its warnings once, nine tables to a file and to Excel, a shorter Today (ADR 0335)
- [ ] DP2 — A purchase tried out: weight, concentration, rules, risk, fee, conversion, cash left
- [ ] DP3 — Typing less, and a check against the bank's page
- [ ] DP4 — The year ahead in amounts, and two alerts on the portfolio
- [ ] DP5 — The ledger's history of changes, with putting one back
- [ ] DP6 — A chart's pane folded and enlarged, and the close
