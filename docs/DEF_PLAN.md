# Phase DEF — One Settings place for the whole app (plan)

- Status: **planned** (2026-12-04). Asked for by the user on 2026-12-04: "a Settings tab of general settings for the
  whole interface, for example the digits after the point (0, 1, 2 up to 4), the rounding method (up, down or to the
  nearest), the interface's general settings, its look, and mathematical and other settings. Research deeply every
  general parameter that can be set, gathered in one place opened by the gear and named Settings; call it Phase DEF
  and split it into rounds: the display, stocks, agents, models, memory and more."
- Sources:
  - Two read-only inventories of the code (2026-12-04): every persisted preference and hardcoded display choice in
    `frontend/src`, and every `Settings` field and global constant in `backend/app`. The findings below name their
    code.
  - What comparable platforms put under one gear:
    - TradingView chart settings: Symbol (precision, time zone), Status line, Scales and lines, Canvas, Trading,
      Alerts, Events.
    - Interactive Brokers TWS Global Configuration: General, Display, Lock and Exit, Messages, Orders, API.
  - The rounding modes of IEEE 754 and of `Intl.NumberFormat` (ES2023 `roundingMode`). Java and ICU document the
    same modes as `RoundingMode`.
- Rules for every round:
  - **Display settings never change a number the app computes.** They change only how it is written.
  - **A calculation default changes only new runs.** Each run records the value it used. Changing a default that moves
    a result needs the user's decision and an ADR (HANDOFF's standing rule: "numeric change only by the user's
    decision and with an ADR").
  - **Never:**
    - Indicator ids, params, defaults or golden models.
    - Secrets: keys are shown as "set or not set", never their value.
  - **Every control** has its line in `docs/guide/settings.md` and in `controls.json`.
  - **Every round runs** the guide's screenshots, the E2E of Settings, and the cleanup pipeline (CLAUDE.md §9).

## What exists today (keep it, move it)

### The gear
`TopToolbar.tsx:167` opens `SettingsDialog.tsx`, labelled "Open chart settings". The dialog has four tabs:
- **Chart:**
  - Time zone, 10 values.
  - Up and down colours.
  - Last price line, Volume, Quiet volume.
- **Appearance:**
  - Theme ×6, Accent ×4.
  - Text size 100/110/125 %.
  - Chart background ×8, with an image, Dim and Blur.
  - Watermark, Market pulse, Watchlist heatmap.
- **Data:** the backups and "Back up now".
- **About.**

The values live in localStorage: `chartlab.settings`, `chartlab.theme` and `chartlab.backdropImage`. They apply at
once, with no Save.

### Other preferences, scattered
There are 15 localStorage stores: chart, workspace, layout, indicators, picks, drawing tools, structure,
volatility, news, folds, panel widths, profile, watchlist, planner, home. Layouts, drawings and watchlists are in
`app.db`. There is no backend settings document, and no export of preferences.

### Numbers
There is no single formatter:
- `formatNumber.ts`, `formatStats.ts`, `plannerFormat.ts`, `research/format.ts`, `ticketText.ts` and
  `volatilityFormat.ts`, and about 20 local `pct`/`fixed` helpers.
- `toFixed` appears on 195 lines in 90 files: ×1 122 times, ×2 49, ×0 30, ×3 22, ×4 2.
- Locales are mostly `'en-US'`.
- `signedPercent` has 1 decimal in Research and 2 in Agents.
- Rounding:
  - The display uses the default (`toFixed` and Intl: half away from zero), with a few `Math.floor`.
  - The backend uses `round`/`np.round` (half to even on binary floats).
  - Nothing rounds a price to its tick.

### Dates and time
- DD/MM/YYYY (ADR 0079).
- The clock is 24 h, with no choice.
- The week starts on Sunday, hardcoded.
- The day and month names are English.
- The axis uses `'en-US'`.

### Look
- Six themes, an accent and text size.
- No density setting.
- No app-level reduced motion: it follows the OS only.

### Hardcoded knobs a user may want
- **Polling** (health 10 s, quotes 60 s, alerts 5 s, news 5 min, markets 60 s, jobs 400 ms…).
- **Toasts:** 5 s.
- **Start-up:** AAPL 1D candles.
- **Money:**
  - Capital 100,000, in 5 places that must agree: engine, backtest API, accounts, agent board, frontend forms.
  - Cost 0.05 % and crypto 0.25 %.
- **Planner:** worlds 1000/500, seed 1.
- **Agents:**
  - Recommendations 5, target volatility 10 %.
  - Kill switch 10/15/20/25 %.
- **Claude:** Opus, effort medium, `MAX_TOKENS` 16,000, and no spending budget.
- **Annualisation:** several conventions (measured bars per year, 252, 365, 365.25). The risk-free rate is 0, in a
  docstring only.
- **Backups:** daily, with 7/4/12 tiers.
- **Cache:** the bars cache 15 min, the minute bars 60 s.
- **Limits:**
  - Memory 2 GB a request.
  - History 250,000 bars.
- **Providers:** the order Yahoo, then Tiingo.

### The backend `Settings`
`app/config.py`, read once (`lru_cache`), from `.env`:
- **Secrets** (4 keys): never shown.
- **Start-up and security** (hosts, CORS, folders, threads): read-only at most.
- **Preferences:** provider order, `refresh_ttl_s`, `macro_ttl_s`, `backup_dir`, `log_level`. Today they apply only
  after a restart.

## Design

### Placement
The gear opens a full-height **Settings** dialog. It has:
- A section list on the left.
- A search box over every setting.
- The section's settings on the right.
- In every section: "Reset section". In the footer: "Reset all", "Export…" and "Import…" (a JSON file).

The gear's label becomes "Settings" (as UX5 plans). Settings that belong to one chart (its symbol, indicators,
drawings) stay on the chart. Settings is for what holds everywhere.

### One store
A `settings` document in `app.db`, through the existing `DocumentStore`, with a version and migration steps:
- `GET /api/settings` and `PUT /api/settings`, with a revision for optimistic locking.
- The frontend mirrors it in one zustand store.

Why `app.db` and not localStorage:
- It is in the daily backup.
- It survives a cleared browser.
- The backend can read the calculation defaults.

The old keys `chartlab.settings` and `chartlab.theme` are read once and moved in. The background image stays local,
because it is large.

### Validation
One pydantic model `AppSettings` (sections as sub-models, each field with its default, minimum and maximum). It is
the single source:
- The backend validates `PUT`.
- `gen-api` gives the frontend its types.
- The Settings page draws its controls from the schema's metadata, the way the indicator panel draws from
  `IndicatorSpec`.

### When a value takes effect
- **Display:** at once.
- **Polling and cache:** at once. The backend reads the document, not `lru_cache`.
- **Start-up values** (provider order, folders): marked "applies after restart".
- **Calculation defaults:** the next new run. The run records them.

### Precedence
A field on a form, then the setting, then the code's default. For example, a backtest's Capital field still wins:
the setting only fills it when it opens.

### Numbers
**The module exists (UX4, ADR 0105, 2026-12-05):** `format(value, kind, opts)` in
`frontend/src/components/formatNumber.ts`, with the digits of every kind in one table (`DIGITS`) and the backend's
twin `app.display.fmt` for the text it writes. Every displayed number already goes through it (ESLint and
`e2e/digits.spec.ts` keep it so). **DEF1 extends this module; it does not build a second formatter:** it turns
`DIGITS` and the rounding mode into the Settings values below and adds the live preview. The user's standing rule
(2026-12-05): at most 2 decimals on screen, display only (stored, sent, computed values, exports and golden tests
keep full precision); exactly 2 for every decimal kind; the exceptions are a price by its tick, a crypto quantity
(up to 4 significant digits), and statistics and the ₪/$ rate (3). Each `kind` has a precision:

| Kind | Default digits | Range |
|---|---|---|
| price | the symbol's tick (`SymbolInfo.decimals`), or a fixed number | 0–8 |
| percent | 2 | 0–2 |
| money | ₪ and $ 2 (agorot and cents, the user's rule of 2026-12-05) | 0–2 |
| ratio (Sharpe and the like) | 2 | 0–2 |
| volume and counts | compact K/M; counts whole | — |
| basis points | 2 | 0–2 |
| statistics (p, Brier, R², QLIKE) and the ₪/$ rate | 3 (an exception) | 0–4 |

Rounding uses `Intl.NumberFormat`'s `roundingMode`, which every current browser supports, so the app needs no rounding
code of its own. It offers 5 modes:
- To the nearest, half away from zero: `halfExpand`. This is today's look and the default.
- To the nearest, half to even (banker's): `halfEven`.
- Up: `ceil`.
- Down: `floor`.
- Toward zero (truncate): `trunc`.

The page shows a live preview: 2.345, −2.345, 1,234,567.891 and 0.125 %.

## Sections and their settings (the research)
Each entry is:
- what it sets;
- the default, which is today's value, so nothing moves on the first day;
- in brackets, the round that brings it.

1. **General** [DEF0, DEF3]:
   - The view at start-up: Chart, Markets, Research, Planner or Agents.
   - The symbol and interval at start-up.
   - Restore the last session, or always open the defaults.
   - Confirm before deleting: always on for destructive actions; a choice only for reversible ones.
   - Toast duration: 3 to 15 s, and "until closed".
   - Sounds: off, or one sound on an alert or a fill, with its volume.
   - Browser notifications: alerts, fills, finished long runs.
2. **Numbers** [DEF1]:
   - The digits for each kind (the table above).
   - The rounding mode.
   - The thousands separator: `,`, a space, or none. The decimal mark is "." (the app is English).
   - The negative style: −1.23, (1.23), or red only.
   - "+" on positive changes.
   - Large numbers: in full, or compact (1.2M) above a threshold.
   - Zero shown as "0" or "—".
   - Prices: by the symbol's tick, or a fixed number of digits for all.
3. **Dates and time** [DEF2]:
   - The date format: DD/MM/YYYY (today), YYYY-MM-DD, MM/DD/YYYY.
   - A 24 h or 12 h clock.
   - The week starting Sunday or Monday.
   - The display time zone (moved from Chart).
   - Seconds in times: yes or no.
   - Relative times ("3 min ago") or absolute.
4. **Currency** [DEF2]:
   - The sign: ₪ / ILS / NIS, and $ / USD.
   - Its place: before or after the number.
   - The home currency for totals, ₪ (as the accounts are today) or $.
   - Show the other currency in brackets.
5. **Appearance** [DEF3]:
   - Moved from today: theme, accent, text size.
   - New:
     - Density: compact (today) or comfortable, as row height and padding tokens.
     - Motion: follow the system, always reduced, or full.
     - The P&L colours: green up and red down (today), the reverse, or a colour-blind-safe pair (blue and orange).
       These are applied to the candles, the tables and the KPIs together.
     - Focus ring: thin or bold.
6. **Chart** [DEF4]. These are the defaults a new chart opens with; a chart already open keeps its own:
   - Moved from today: up and down colours, last price line, volume, quiet volume, background, watermark, market pulse.
   - New:
     - Chart type and price scale (linear, log, %).
     - The grid: on, off, horizontal only.
     - Crosshair: magnet or free.
     - The right margin in bars.
     - The bars shown at opening.
     - Legend values: OHLC, change, or both.
     - Session breaks.
     - The countdown to the bar's close.
     - Extended hours by default.
     - Adjusted prices by default.
7. **Market data** [DEF5]:
   - **Providers:** their order, with Alpaca, which needs keys, and whether each key is set (never its value).
   - **Refresh:** live quotes 3 to 60 s, minute bars, the bars cache (`refresh_ttl_s`), Bank of Israel
     (`macro_ttl_s`), news.
   - **Backfill:** depth by interval (1h and 5m from 2016 today), and which symbols get 1m and order flow.
   - **Offline:** use the fixtures only.
8. **Storage and memory** [DEF5]:
   - **Use:** the size of `app.db`, `bars.db` and the cache, with "Clear the bars cache" (bars only, never strategies or
     accounts).
   - **Backups:**
     - The time of day.
     - How many daily, weekly and monthly backups to keep.
     - A second folder (`backup_dir`, OneDrive).
     - How often `bars.db` is backed up.
   - **Limits:** the memory a run may take (today 2 GB) and the bars a strategy run reads (today 250,000).
   - **The browser's store:** what is kept locally and its size, with "Forget local layout state".
9. **Calculations** [DEF6]. These are defaults for new runs; each run records them:
   - **The year:**
     - The days of a year for annualising: measured from the bars (today's backtest), 252 trading days, 365 or 365.25.
     - The risk-free rate in Sharpe and Sortino: 0 % (today), a fixed %, or the Bank of Israel rate or the US
       T-bill, from the macro data.
   - **Risk:**
     - The VaR confidence levels shown (today 90/95/99 %).
     - The sample (n−1) or population σ in metrics only. Indicators keep population σ by their spec and golden
       models.
   - **Resampling:** the Monte Carlo draws and seed (today 1000 and 0), and the holdout split (today 70/30).
   - **The leaderboard:** the minimum trades a row needs (today 30).
   - **Precision of results:** the money kept to the agora (today) or to the shekel. This is storage, not display: a
     decision, not a default.
10. **Backtests and strategies** [DEF6]:
    - **Money:**
      - The default capital, one value in place of today's 5.
      - Its currency.
    - **Costs:**
      - Cost per trade (0.05 %), crypto cost (0.25 %).
      - Per unit and per fill.
      - Slippage in bps.
      - The spread: off, measured or fixed.
      - Auction fills.
    - **Sizing:** the default position sizing.
    - **Profile:** the trader profile at start-up.
11. **Agents** [DEF7]:
    - **Accounts:** the paper account's starting capital (100,000 ₪), and the kill-switch drawdown and daily loss for each
      profile (today 10/15/20/25 % and 2/3 %).
    - **Recommendations:** how many (5), the target volatility (10 %), and the meta-label filter shown or hidden.
    - **Timing:** the hours the background task runs, and how often accounts are checked (30 s).
12. **Claude and the models** [DEF7]:
    - **Defaults:**
      - The model (Opus, Sonnet, Haiku) for each task: Why, reviews, ideas, leaderboard proposals, research
        explanations, translation. Today Opus for every task.
      - The effort for each task (today medium).
      - The maximum output tokens (16,000).
    - **Spending:**
      - **A monthly budget:** above it, Claude buttons ask first. This is new; today there is only an estimate.
      - **Usage:** this month's estimated cost.
    - **The key:** `ANTHROPIC_API_KEY` set or not.
    - **The internal models** (logistic regression, meta-label): minimum events (50), events per variable.
13. **Planner** [DEF8]:
    - **Simulation:**
      - The worlds: 1000 for Compare and Withdraw, 500 for retirement.
      - The seed (1).
    - **Inflation:** the source, assumed AR(1) at 2.5 % or the CBS index.
    - **The defaults of a new plan:**
      - The tax rate (25 %).
      - The ceilings and fees of the study and provident funds.
      - Retirement age (67).
      - Provident fund as a lump sum or annuity.
    - **Long runs:** run in the background from N worlds up (today always for the two phases).
14. **Alerts and news** [DEF8]:
    - Alerts: how often they are checked (15 s, indicators 60 s), the cooldown (60 s), the log size.
    - News: the marks under the bars on by default, the headlines per card (5), how often they refresh.
15. **Keys and privacy** [DEF9]:
    - Each key (Alpaca, Anthropic, Tiingo): set or not set, and the command that sets it.
    - What leaves the machine: Claude prompts (symbols and numbers, never keys); Yahoo, Alpaca and BoI requests.
    - The log level.
16. **About** [kept]:
    - The attribution and the licences.
    - The versions: app, Python, Lightweight Charts.
    - The data folder's path.
    - "Copy diagnostics".

**Not offered**, on purpose:
- Language. The app is English: CLAUDE.md §1.
- Order routing or anything live. CLAUDE.md §10.
- Each indicator's defaults. They live in the indicator panel, and their ids and defaults are fixed by the tests.
- Hosts, CORS and folders as editable fields. They are security settings and start-up values.

## Rounds

| Round | Content | Sections | Size | Model |
|---|---|---|---|---|
| DEF0 | **The frame.** Built on today's dialog:<ul><li>`AppSettings` (pydantic, versioned) in `app.db`, with `GET`/`PUT /api/settings`.</li><li>One frontend store, with the old localStorage keys moved in.</li><li>The new dialog: sections, search, reset section and all, export and import JSON.</li><li>The four current tabs moved in as General, Appearance, Chart and Storage, with About.</li><li>The guide chapter `settings.md`.</li><li>An ADR.</li></ul> | 1 (part), 5 (moved), 6 (moved), 16 | L | Opus 5.5, high |
| DEF1 | **Numbers.** Extends UX4's formatter module (ADR 0105; the `toFixed` calls and local helpers already moved to it):<ul><li>`DIGITS` and the rounding mode as Settings values (within the 2-decimal rule).</li><li>The other number settings of section 2.</li><li>The live preview.</li><li>The property test extended to every rounding mode.</li></ul> | 2 | M | Opus 5.5, high |
| DEF2 | **Dates, time and currency:**<ul><li>The date format, the 12/24 h clock, the first day of the week (DatePicker, calendars).</li><li>Seconds and relative times.</li><li>The currency sign and its place, and the home currency.</li></ul> | 3, 4 | M | Sonnet 5.5, high |
| DEF3 | **The interface:**<ul><li>The start-up view and symbol.</li><li>Restore the session.</li><li>Toast duration.</li><li>Sounds.</li><li>Notifications by kind.</li><li>Reversible confirmations.</li><li>Density tokens.</li><li>App-level reduced motion.</li><li>The P&L colour pairs.</li><li>The focus ring.</li></ul> | 1, 5 | M | Sonnet 5.5, high |
| DEF4 | **Chart defaults:** type, scale, grid, crosshair, margins, the bars at opening, legend values, session breaks, countdown, ETH and adjusted. A new chart only. | 6 | M | Sonnet 5.5, high |
| DEF5 | **Data, storage and memory:**<ul><li>Provider order.</li><li>The refresh times, the backend reading them at once in place of `lru_cache`.</li><li>Backfill depth.</li><li>Offline.</li><li>The sizes and "Clear the bars cache".</li><li>The backup time, tiers and second folder.</li><li>The memory and bars limits.</li></ul> | 7, 8 | L | Opus 5.5, high |
| DEF6 | **Calculations and backtest defaults.** Each run records them, and an ADR for each default that can move a number:<ul><li>Annualisation.</li><li>The risk-free rate.</li><li>VaR levels.</li><li>σ in metrics.</li><li>Monte Carlo draws and seed.</li><li>Holdout.</li><li>Minimum trades.</li><li>One default capital and costs, slippage, spread, auction fills, sizing.</li></ul> | 9, 10 | L | Opus 5.5, high |
| DEF7 | **Agents and Claude:**<ul><li>The account capital and the kill switch for each profile.</li><li>Recommendations and target volatility.</li><li>The task hours.</li><li>The model and effort for each Claude task.</li><li>Max tokens.</li><li>A monthly budget with a usage meter.</li><li>The internal models' minimums.</li></ul> | 11, 12 | M–L | Opus 5.5, high |
| DEF8 | **Planner, alerts and news:**<ul><li>The worlds and seed.</li><li>The inflation source.</li><li>A new plan's defaults.</li><li>The background threshold.</li><li>The alert and news timings and counts.</li></ul> | 13, 14 | M | Sonnet 5.5, high |
| DEF9 | **Keys, privacy and the close:**<ul><li>The key status.</li><li>What leaves the machine.</li><li>The log level.</li><li>The diagnostics.</li><li>The guide read whole.</li><li>Every screenshot retaken.</li><li>The combined demo.</li></ul> | 15, 16 | M | Sonnet 5.5, medium |

### Order
- DEF0 comes first, because every round adds to its frame.
- DEF1 extends the formatter UX4 built (2026-12-05, ADR 0105): one module, its table made a setting.
- DEF6 and DEF7 need DEF0's backend document.
- DEF2 to DEF5 and DEF8 may run in any order.

## Questions for the user before the rounds
1. Where the settings live: in `app.db` (backed up, survives the browser; recommended), or in the browser as today?
2. The rounding: of the display only (recommended), or also of the numbers the backend keeps (results to the agora
   today)?
3. The default rounding mode: half away from zero (today's look, Excel's; recommended), or half to even (banker's)?
4. A calculation default changed in Settings: new runs only, each recording it (recommended), or every result
   recomputed?
5. The digits: one choice for each kind everywhere (recommended), or a separate choice for each screen too?
6. The order against Phase UX: DEF0 now, and DEF1 together with UX4, or Phase UX first?
7. A monthly budget for Claude: wanted, and does it block or only warn?
8. Sounds: wanted at all?

### Answers (2026-12-04)
1. Settings live in `app.db`.
3. The default rounding mode is half away from zero (`halfExpand`).
4. A changed calculation default applies to new runs only, and each run records it.
6. The order: DEF0 now. DEF1 does not wait for UX4 and is not tied to it (changed by the user later on 2026-12-04: UX4 is implemented elsewhere).

2. Rounding is of the display only. The backend keeps what it keeps today (money to the agora).
5. The digits: one choice for each kind, everywhere. No per-screen override.
7. A monthly Claude budget: yes. Above it, every Claude button warns and asks before going on, with a meter of
   this month's estimated cost.
8. Sounds: yes, off by default: an alert, a fill, a long run's end, with a volume.

Order against Phase ES (user's decision, 2026-12-04, changed the same day): all of Phase ES first (ES0 to ES6), then
all of Phase DEF (DEF0 to DEF9). DEF1's move to the one formatter therefore covers the Equity tab's screens too.
