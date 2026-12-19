# Phase DEF — One Settings place for the whole app (plan)

- Status: **done** (DEF0 to DEF11 on 2026-12-10; DEF12 and DEF13 added and done on 2026-12-18, ADR 0188). Asked for by the user on 2026-12-04: "a Settings tab of general settings for the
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
The gear in `TopToolbar.tsx`, labelled **"Settings"** (tooltip "Open the settings of the app"; UX5), opens
`SettingsDialog.tsx`. Its four tabs use the shared `Tabs` (ADR 0112):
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

The theme swatches show a small candle preview, and the backup times are written in the display time zone.
The values live in localStorage: `chartlab.settings`, `chartlab.theme` and `chartlab.backdropImage`. They apply at
once, with no Save.

### Other preferences, scattered
*(Recounted 2026-12-06.)* There are 21 persisted zustand stores and 2 raw keys:
- The 15 of the first count: chart, workspace, layout, indicators, picks, drawing tools, structure, volatility,
  news, folds, panel widths, profile, watchlist, planner, home.
- Added since: `chartlab.ui` (the side panel's tab and dock), `chartlab.strategy` (the Strategy tab's draft, capital
  and costs, last run, results tab and folds; ADR 0110), `chartlab.equity` (the Planner's Equity tab; ADR 0107).
- `chartlab.chart` gained `lineSource` and `equityCompare` (also saved in layouts), `chartlab.panelWidths` gained
  the grid's `columns` and `rows`.
- Raw keys: `chartlab.accountNotes.seen` and `chartlab.equity-worlds` (the last Worlds result).
- Not persisted on purpose: the job and Sweep stores. The view, page tab and profile live in the address
  (`#/<view>/<tab>/<profile>`, ADR 0112). Layouts, drawings and watchlists are in
`app.db`. There is no backend settings document, and no export of preferences.

### Numbers
*(Done in DEF1, ADR 0120. Stale since UX4, ADR 0105: kept as the record of what UX4 replaced.)* Today `formatNumber.ts` is the one
formatter, the other modules delegate to it, `toFixed` is left on 22 lines of chart geometry, three `'en-US'` remain
(the formatter, `ChartEngine`, `timeZone`), and every rounding is `halfExpand`. Before UX4 there was no single
formatter:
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
- **Start-up:** AAPL 1D candles, now only when the address names no place (ADR 0112).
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

### Added since the first draft (review of 2026-12-06)
Two read-only inventories of `9cc677f..HEAD` (Phase UX, Phase ES, ADRs 0102 to 0118). Each item went to its section
below; the ones that count most:
- **The Planner's Equity tab** (Phase ES): dozens of defaults (ESPP, RSU, Worlds, the chart's Equity compare,
  Sweep), now section 17 and round DEF9.
- **Values copied in several places** that must agree: the 25 % tax rate (7 places, among them
  `planner/equity_rules.py`, `models/layouts.py`, `planner/market.py`, `planner/home.py`, `planner/vehicles.py`,
  `planner/withdraw.py`, `api/planner.py`), the 47 % marginal rate (2), the ESPP defaults 15 / 6 / 10,000 (3: the
  frontend store, `api/equity_compare.py`, `planner/equity_compare.py`), the worlds 1000 and seed 1 (3), the block
  of 12 months (3, with two different maximums, 120 and 60). **The user's rule (2026-12-06):** the round that turns
  a value into a setting first makes it one constant, with a test that no copy is left.
- **The dollar rate has two sources:** the Equity tab takes the Bank of Israel's and falls back to Yahoo
  (`api/equity_plan.py`); the Market plan takes Yahoo's and the Bank of Israel's only before Yahoo's first day
  (`planner/data.py`). Settled by one setting (section 7).
- **The backend's formatter** `app/display.py` is the twin of `formatNumber.ts`: the rounding mode and the digits
  reach both. They already differ on `quantity` (4 significant digits in the backend, 2 decimals in the frontend
  except crypto), and the backend has no `volume`: DEF1 aligns them.
- **Dead code** to remove in DEF0: `uiStore.openSettingsOn` has no caller since UX13.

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

The gear's label is already "Settings" (UX5). Settings that belong to one chart (its symbol, indicators,
drawings) stay on the chart. Settings is for what holds everywhere.

### My defaults (the user's intent, 2026-12-06)
The point of the phase, in the user's words: Settings holds **defaults and properties the user sets once**, so that
whatever they open (an indicator, a new chart, a form, a drawing tool) opens the way they want, and they can still change
it there. So every default has two places, one value:
- **Where it is used:** "Save as my default" and "Reset to app default" on the indicator's settings panel, on each
  form (Backtest, Trade plan, Risk, the Planner's tabs, Equity) and on each drawing tool's style. Saving takes the
  form's current values; resetting forgets them.
- **In Settings:** the same values, listed by section, to read, edit or delete, with "Reset section" and "Reset all".
- **The app's defaults never change:** an indicator's registry default, the golden models and the code's defaults
  stay as they are. "My defaults" is a layer above them, stored only as the differences (as an indicator on the chart
  already stores only its `params` and `styles` overrides), and validated against the same limits (`IndicatorSpec`
  min and max, the pydantic models). A value the registry no longer has (a removed param, a new version) is dropped
  with a one-line note, never guessed.
- **DEF0 builds the mechanism once** (the `my_defaults` part of `AppSettings`, the two buttons as one shared
  component, the Settings list); each round adds the buttons to the forms of its sections.

### One store
A `settings` document in `app.db`, through the existing `DocumentStore`, with a version and migration steps:
- `GET /api/settings` and `PUT /api/settings`, with a revision for optimistic locking.
- The frontend mirrors it in one zustand store.

Why `app.db` and not localStorage:
- It is in the daily backup.
- It survives a cleared browser.
- The backend can read the calculation defaults.

The old keys `chartlab.settings` and `chartlab.theme` are read once and moved in. The other stores' preferences move
in with the round that owns their section; working state (drafts, folds, panel widths, the last results) stays
local. A migration test reads every old key and checks that no preference is lost. The background image stays local,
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
The address, then a field on a form (or a value on the chart), then my default, then the code's default. For example, a backtest's Capital
field still wins: the setting only fills it when it opens. A restored draft (the Strategy tab, ADR 0110) counts as
the field: the setting fills a new draft only.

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

1. **General** [DEF0, DEF3] *(done in DEF3, ADR 0123)*:
   - The view at start-up: Chart, Markets, Sectors, Planner or Agents. An address (`#/…`) or a link always wins.
   - The tab each page opens on (today the first: Sectors → Returns, Planner → Market, Agents → Recommendations),
     and whether Agents opens on the newest saved model's profile (today yes).
   - The symbol and interval at start-up.
   - Restore the last session, or always open the defaults.
   - Confirm before deleting: always on for destructive actions; a choice only for reversible ones.
   - Toast duration: 3 to 15 s, and "until closed" (today 5 s). A toast with an action (Undo, Show, Discard) stays
     at least 8 s, because the Planner's Reset and Load use an Undo toast in place of a confirm (ADR 0108).
   - Sounds: off, or one sound on an alert or a fill, with its volume.
   - Browser notifications: alerts, fills, finished long runs.
2. **Numbers** [DEF1]:
   - The digits for each kind (the table above), in both formatters: `formatNumber.ts` and `app/display.py`.
   - The rounding mode.
   - The thousands separator: `,`, a space, or none. The decimal mark is "." (the app is English).
   - The negative style: −1.23, (1.23), or red only.
   - "+" on positive changes.
   - Large numbers: in full, or compact (1.2M) above a threshold.
   - Zero shown as "0" or "—".
   - Prices: by the symbol's tick, or a fixed number of digits for all.
3. **Dates and time** [DEF2] *(done in DEF2, ADR 0121)*:
   - The date format: DD/MM/YYYY (today), YYYY-MM-DD, MM/DD/YYYY.
   - A 24 h or 12 h clock.
   - The week starting Sunday or Monday.
   - The display time zone (moved from Chart).
   - Seconds in times: yes or no.
   - Relative times ("3 min ago") or absolute.
4. **Currency** [DEF2] *(done in DEF2, ADR 0121; the home currency and the other currency in brackets done in DEF5, ADR 0129)*:
   - The sign: ₪ / ILS / NIS, and $ / USD.
   - Its place: before or after the number.
   - The home currency for totals, ₪ (as the accounts are today) or $.
   - Show the other currency in brackets.
5. **Appearance** [DEF3] *(done in DEF3, ADR 0123)*:
   - Moved from today: theme, accent, text size.
   - New:
     - Density: compact (today) or comfortable, as row height and padding tokens.
     - Motion: follow the system, always reduced, or full.
     - The P&L colours: green up and red down (today), the reverse, or a colour-blind-safe pair (blue and orange).
       These are applied to the candles, the tables and the KPIs together.
     - Focus ring: thin or bold.
     - The correlation pair (today blue and orange, apart from the P&L pair), the tone of gain and loss text in
       tables and KPIs, and the watchlist heatmap's strength (today 10–40 %).
     - Density scales the seven type roles (ADR 0112) with the row height; Text size keeps scaling them all.
     - Fonts (added by the user, 2026-12-06): **installed fonts only** (no bundled font, no new dependency; the
       app stays offline). The text font (System, today: the `--font-sans` stack; Segoe UI, Calibri, Arial,
       Verdana, Tahoma), the numbers' font (the text font with `tabular-nums`, or a monospace one: today's
       `--font-mono`, Consolas, Cascadia Mono), each with a fallback to today's stack when the font is missing.
     - Text size: more steps (90 %, 100 % today, 110 %, 125 %, 140 %), and the chart's own text (axis, legend on
       the canvas, today a fixed 12 px) following it or set apart (10 to 16 px), with the chart's font from the
       text font (`layout.fontFamily`/`fontSize` in `ChartEngine`).
6. **Chart** [DEF4] *(done in DEF4, ADR 0125; the look is global, the user's answer 1)*. These are the defaults a new chart opens with; a chart already open keeps its own:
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
     - The line source of a Line or Area chart: open, high, low or close (today close; ADR 0117).
     - **The default chart** (the user's answer, 2026-12-06): "Save as default chart" keeps the current chart's
       indicators (with their params and styles), type, scale and interval; every new chart, and every new cell of
       the grid, opens with them. A saved layout still opens as it was saved. "Reset to app default" goes back to an
       empty chart.
     - The grid of several charts: the default split (today half and half) and the small chart's threshold, under
       which a chart shows a one-line legend and no watermark (today 600 × 420 px).
7. **Market data** [DEF5] *(done in DEF5, ADR 0129; the 1m and order-flow marks stay in the Backfill dialog)*:
   - **Providers:** their order, with Alpaca, which needs keys, and whether each key is set (never its value).
   - **Refresh:** live quotes 3 to 60 s, minute bars, the bars cache (`refresh_ttl_s`), Bank of Israel
     (`macro_ttl_s`), news.
   - **Backfill:** depth by interval (1h and 5m from 2016 today), and which symbols get 1m and order flow.
   - **Offline:** use the fixtures only.
   - **The dollar rate:** one source for the whole app, the Bank of Israel's representative rate with Yahoo as the
     fallback (the user's answer, 2026-12-06). This moves the Market plan's numbers: an ADR, and new runs only.
8. **Storage and memory** [DEF5] *(done in DEF5, ADR 0129; Forget local layout state forgets panel widths, folds and the last Equity worlds result, not drafts)*:
   - **Use:** the size of `app.db`, `bars.db` and the cache, with "Clear the bars cache" (bars only, never strategies or
     accounts).
   - **Backups:**
     - The time of day.
     - How many daily, weekly and monthly backups to keep.
     - A second folder (`backup_dir`, OneDrive).
     - How often `bars.db` is backed up.
   - **Limits:** the memory a run may take (today 2 GB) and the bars a strategy run reads (today 250,000).
   - **The browser's store:** what is kept locally and its size, with "Forget local layout state".
9. **Calculations** [DEF6] *(done in DEF6, ADR 0131; a fixed risk-free rate only, no macro series; precision of results not offered, the user's answers 3 and 7)*. These are defaults for new runs; each run records them:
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
10. **Backtests and strategies** [DEF6] *(done in DEF6, ADR 0131; the capital in the symbol's currency; the leaderboard, saved models and accounts keep the code's values, answer 13)*:
    - **Money:**
      - The default capital, one value in place of today's 5.
      - Its currency.
    - **Costs:**
      - Cost per trade (0.05 %), crypto cost (0.25 %).
      - Per unit and per fill.
      - Slippage in bps.
      - The spread: off, quoted or paid (the code's names: `off`, `quoted`, `paid`).
      - Auction fills.
    - **Sizing:** the default position sizing.
    - **Profile:** the trader profile at start-up.
11. **Agents** [DEF7] *(done in DEF7, ADR 0134; a new account and a new board only, answers 2 and 3; the board's capital its own field, answer 19)*:
    - **Accounts:** the paper account's starting capital (100,000 ₪), and the kill-switch drawdown and daily loss for each
      profile (today 10/15/20/25 % and 2/3 %).
    - **Recommendations:** how many (5), the target volatility (10 %), and the meta-label filter shown or hidden.
    - **Timing:** the hours the background task runs, and how often accounts are checked (30 s).
12. **Claude and the models** [DEF7] *(done in DEF7, ADR 0134; above the budget a full block, answer 5; the meter in Settings and under every Claude button, answer 8)*:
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
13. **Planner** [DEF8] *(done in DEF8, ADR 0138)*:
    - **Simulation:**
      - The worlds: 1000 for Compare and Withdraw, 500 for retirement.
      - The seed (1).
      - The block of a block bootstrap (12 months), with one maximum (today 120 in one form and 60 in another).
    - **Inflation:** the source, assumed AR(1) at 2.5 % or the CBS index; and the income tax engine's assumed CPI for
      the years after the last known one (today 2 % a year, `planner/income_tax.py`).
    - **The defaults of a new plan:**
      - The tax rate (25 %).
      - The ceilings and fees of the study and provident funds.
      - Retirement age (67).
      - Provident fund as a lump sum or annuity.
    - **Long runs:** run in the background from N worlds up (today always for the two phases, Equity's Worlds and
      Sweep).
14. **Alerts and news** [DEF8] *(done in DEF8, ADR 0138)*:
    - Alerts: how often they are checked (15 s, indicators 60 s), the cooldown (60 s), the log size.
    - News: the marks under the bars on by default, the headlines per card (5), how often they refresh.
15. **Keys and privacy** [DEF11] *(done in DEF11, ADR 0141)*:
    - Each key (Alpaca, Anthropic, Tiingo): set or not set, and the command that sets it.
    - What leaves the machine: Claude prompts (symbols and numbers, never keys); Yahoo, Alpaca and BoI requests.
    - The log level.
16. **About** [kept] *(done in DEF11, ADR 0141)*:
    - The attribution and the licences.
    - The versions: app, Python, Lightweight Charts.
    - The data folder's path.
    - "Copy diagnostics".

17. **Employer equity** [DEF9] *(done in DEF9, ADR 0137; the bands stay fixed and the savings are the plan's own, answers 7 and 13)* (Phase ES, ADRs 0107 to 0118). Defaults of a new Equity plan; a plan already filled
    keeps its own, and each run records them:
    - **The base:** salary growth (0 %), credit points (2.25), National Insurance on the work part (on), the
      comparison index (SPY).
    - **ESPP:** contribution (15 %), discount (15 %), offering (6 months), the $25,000 limit applied (on), the leftover
      (carry), the track (102), the 24 months counted from (purchase), the sale (capital), the hold (3 years).
    - **RSU:** the grant (10,000, as a value), grants (5), vesting (4 years), cliff (12 months), a tranche every
      (3 months), the sale (capital), the hold (3 years).
    - **Worlds:** mode (simulate), method (block bootstrap), runs (1000), seed (1), block (12 months), years (10),
      the estimate's mean and σ (7 % and 30 %), savings (0), shown in real shekels (on), the concentration line
      (10 %), the bands (10/25/50/75/90).
    - **Equity compare on the chart:** discount and lookback (15 %, 6 months), the capital and marginal rates (25 %,
      47 %), the start (purchase), the amount (10,000), the unit (%), net of tax (on).
    - **Sweep:** the range (60 months back), the step (5 trading days), the holding (24 months), the metric (ESPP
      against a regular buy).
    - The sub-tab the Equity tab opens on (ESPP) and "add the Equity sales" in the Market plan (off).
    - **Not settings (data):** the tax years' brackets, credit point, surtax and National Insurance, the 24-month
      and 30-day rules, the $25,000 limit's amount: they are law, kept in `income_tax.py` and `equity_rules.py`.
      The Sweep's 20,000-case limit is a limit, not a preference.
18. **Day trading** [the Phase DT rounds] (`docs/DT_PLAN.md`; the user's decision, 2026-12-06). Phase DT is built
    after DEF0, so **each DT round adds its own settings to this section** of the same `AppSettings` document, with
    their guide lines, rather than as fields of their own; DEF lists them here so the frame has room for them.
    Values marked "asked" wait for DT's open questions:
    - **The setup's history** [DT1]: the recent window beside all the history (60 days), costs in R (gross and net),
      the verdict's thresholds against break-even (asked, question 7), overlapping firings counted once (asked).
    - **The session clock** [DT2]: the flat-by time (the close, an early close, or the user's time), the window of
      the same time of day (± k bars), random replays and their seed (off; asked, question 8).
    - **Exits** [DT3]: the default stop (the opening range's mid or low, a %, K × ATR, a price), the target as a
      multiple of R, the MAE and MFE percentiles for a stop and a target, a bar that touches both levels (asked,
      question 13).
    - **Sizing** [DT4]: max loss a trade, the position cap, the largest order, the cash buffer, the minimum
      reward:risk, a quote's maximum age (15 min), the Kelly fraction (half; asked, question 19), the evidence
      ladder's caps for thin, moderate and strong (asked), sides (long only or both; asked, question 5), the units
      of limits ($, % of the account, or both; asked, question 6). Built (ADR 0126): `day_trading.sizing`, the
      stricter of % and $ for each limit, long and short, the correlation window and the smallest slice of a list.
    - **The pre-trade check** [DT5]: the day's risk limit, trades a day, the entry window (09:45–15:30 New York),
      correlated positions counted together (on), the PDT guard (off; asked, question 14). Built (ADR 0126):
      `day_trading.check`, with no PDT guard (FINRA retired the rule; a Learn note says so).
    - **Setups and the scan** [DT6]: the opening range's length, the volume multiple, the universe or a watchlist.
      Built (ADR 0127): `day_trading.scan`, with the side, the ranking (relative or dollar volume), its days and the
      liquidity minimum.
    - **Alerts** [DT7]: re-arm when the price comes back, the % move a day, the opening bell. Built (ADR 0127):
      `day_trading.alerts`, with the flat-by alert's lead.
    - **News** [DT8]: the MOVING mark (3 %), "new since you last looked", the earnings dates' source (asked,
      question 10). Built (ADR 0128): `day_trading.news`, with MOVING's %, the tags shown and the days back; the
      earnings date is entered by hand in the News tab.
    - **Probabilities** [DT11]: the conformal coverages (80 % and 90 %), the calibration method (isotonic, or Platt
      with few points). Built (ADR 0130): `day_trading.probabilities`, with the Platt threshold (500 points) and the
      least events (50) and residuals (100) under which no number is shown.
    - **What would change it** [DT12]: built (ADR 0132): `day_trading.why`, the close searched ±4 σ√h (to a tick),
      the wicks times k up to 4 (to 0.01) and 40 grid points a side before the bisection.
    - **The journal** [DT13]: built (ADR 0133): `day_trading.journal`, the user's own decisions with DT11's
      probability beside each; the bins (10), the least decisions a bin (5) and for a Brier (20).
    - **The desk** [DT14]: built (ADR 0135): `day_trading.desk`, the two conditions before a decision is recorded
      from the desk (a History Run on the drawing; no "entered" on a BLOCK; both on) and the steps shown. No
      hand-off to any account (answer 1 before DT14). Never a broker (CLAUDE.md §10).
    - **New sources** [DT9, DT10]: SEC EDGAR and the House Clerk on or off (asked, question 9); SEC's User-Agent
      name and email live in `.env`, shown only as set or not set (section 15).

19. **My indicators and drawings** [DEF10] (the user's answer, 2026-12-06) *(done in DEF10, ADR 0139)*:
    - **Each indicator:** its params and its outputs' styles (colour, width, line style, visibility) as my default,
      from "Save as my default" on its settings panel; an indicator added afterwards opens with them. Settings lists
      every indicator with my defaults, each with the values that differ from the app's, Edit, and Delete.
    - **The indicator dialog:** the favourites (today `chartlab.picks`) move in, so they survive a cleared browser.
    - **Each drawing tool:** its colour, width, line style, fill and text size as my default (today every tool opens
      with its fixed style); the magnet and "stay in drawing" move in from `chartlab.drawingTools`.
    - Strategies keep their own `SPEC` defaults (ADR 0036): a strategy's params on a form follow the forms' rule
      above (DEF6).

**Not offered**, on purpose:
- Language. The app is English: CLAUDE.md §1.
- Order routing or anything live. CLAUDE.md §10.
- Changing an indicator's registry defaults. Its ids and defaults are fixed by the tests and the golden models; my
  defaults (section 19) are a layer above them and never change a computed value for the same params.
- Hosts, CORS and folders as editable fields. They are security settings and start-up values.
- The layout's widths: the top bar's fold points (1439, 1159, 1119, 959 px), the side panel's dock (1024 px) and its
  280 px cap below 1100 px, the learn drawer over the chart below 1100 px (ADR 0115). They fit the screen, not a
  taste; documented here only (the user's answer, 2026-12-06).

## Rounds

| Round | Content | Sections | Size | Model |
|---|---|---|---|---|
| DEF0 | **The frame.** Built on today's dialog:<ul><li>`AppSettings` (pydantic, versioned) in `app.db`, with `GET`/`PUT /api/settings`.</li><li>One frontend store, with the old localStorage keys moved in.</li><li>The new dialog: sections, search, reset section and all, export and import JSON.</li><li>The four current tabs moved in as General, Appearance, Chart and Storage, with About.</li><li>"My defaults": the `my_defaults` part of the document, the shared Save as my default / Reset to app default control, and the Settings list.</li><li>The guide chapter `settings.md`.</li><li>An ADR.</li></ul> | 1 (part), 5 (moved), 6 (moved), 16 | L | Opus 5.5, high |
| DEF1 | **Numbers.** Extends UX4's formatter module (ADR 0105; the `toFixed` calls and local helpers already moved to it):<ul><li>`DIGITS` and the rounding mode as Settings values (within the 2-decimal rule).</li><li>The other number settings of section 2.</li><li>The live preview.</li><li>The property test extended to every rounding mode.</li></ul> | 2 | M | Opus 5.5, high |
| DEF2 | **Dates, time and currency:**<ul><li>The date format, the 12/24 h clock, the first day of the week (DatePicker, calendars).</li><li>Seconds and relative times.</li><li>The currency sign and its place, and the home currency.</li></ul> | 3, 4 | M | Sonnet 5.5, high |
| DEF3 | **The interface:**<ul><li>The start-up view and symbol.</li><li>Restore the session.</li><li>Toast duration.</li><li>Sounds.</li><li>Notifications by kind.</li><li>Reversible confirmations.</li><li>Density tokens.</li><li>App-level reduced motion.</li><li>The P&L colour pairs.</li><li>The focus ring.</li><li>Installed fonts for the text, the numbers and the chart, and more text sizes (the chart's too).</li></ul> | 1, 5 | M | Sonnet 5.5, high |
| DEF4 | **Chart defaults:** type, scale, grid, crosshair, margins, the bars at opening, legend values, session breaks, countdown, ETH and adjusted, for a new chart only; and the default chart (Save as default chart: its indicators, type, scale and interval). | 6 | M | Sonnet 5.5, high |
| DEF5 | **Data, storage and memory** (and, from DEF2's answers: the home currency, the other currency in brackets, `€`/`EUR` and `£`/`GBP`, a symbol's amounts in its own currency)**:**<ul><li>Provider order.</li><li>The refresh times, the backend reading them at once in place of `lru_cache`.</li><li>Backfill depth.</li><li>Offline.</li><li>The sizes and "Clear the bars cache".</li><li>The backup time, tiers and second folder.</li><li>The memory and bars limits.</li></ul> | 7, 8 | L | Opus 5.5, high |
| DEF6 | **Calculations and backtest defaults.** Each run records them, and an ADR for each default that can move a number:<ul><li>Annualisation.</li><li>The risk-free rate.</li><li>VaR levels.</li><li>σ in metrics.</li><li>Monte Carlo draws and seed.</li><li>Holdout.</li><li>Minimum trades.</li><li>One default capital and costs, slippage, spread, auction fills, sizing.</li></ul> | 9, 10 | L | Opus 5.5, high |
| DEF7 | **Agents and Claude:**<ul><li>The account capital and the kill switch for each profile.</li><li>Recommendations and target volatility.</li><li>The task hours.</li><li>The model and effort for each Claude task.</li><li>Max tokens.</li><li>A monthly budget with a usage meter.</li><li>The internal models' minimums.</li></ul> | 11, 12 | M–L | Opus 5.5, high |
| DEF8 | **Planner, alerts and news:**<ul><li>The worlds and seed.</li><li>The inflation source.</li><li>A new plan's defaults.</li><li>The background threshold.</li><li>The alert and news timings and counts.</li></ul> | 13, 14 | M | Sonnet 5.5, high |
| DEF9 | **Employer equity:** section 17's defaults of a new Equity plan, one constant for each value now copied (the tax rates, the ESPP defaults, the worlds and seed, the block), and the Market plan's dollar rate from section 7 if DEF5 has not moved it yet. An ADR for every default that moves a number. | 17 | M | Opus 5.5, high |
| DEF10 | **My indicators and drawings:** section 19. Save as my default and Reset on the indicator panel and on each drawing tool's style, the Settings list with edit and delete, the favourites and the drawing options moved in, an indicator added with my defaults (a property test: my defaults never change a value computed for the same params). | 19 | M | Opus 5.5, high |
| DEF11 | **Keys, privacy and the close:**<ul><li>The key status.</li><li>What leaves the machine.</li><li>The log level.</li><li>The diagnostics.</li><li>The guide read whole.</li><li>Every screenshot retaken.</li><li>The combined demo.</li></ul> | 15, 16 | M | Sonnet 5.5, medium |
| DEF12 | **Knobs added after DEF (added 2026-12-18):** the chat's limits (tool calls and proposals an answer, research runs a day, conversations kept), the recent symbols, the volume profile's rows, value area and width (a default and each drawing's own), one interval for the background checks, the .ics event length and its horizon by the button. Display and behaviour only: no number moves. | 12, 6, 7 | M | Opus 5.5, high |
| DEF13 | **Calculation defaults added after DEF (added 2026-12-18):** seasonality (fewest days a cell, turn-of-month days, Holm's level, echoed by the response), relations (a break's fewest rows, a factor regression's fewest days and its |t|), the research agent's space (conditions a candidate, the pairs' share) and the board's calibration bins; each in the run's key. | Quant | M | Opus 5.5, high |

### Order
- DEF0 comes first, because every round adds to its frame.
- DEF1 extends the formatter UX4 built (2026-12-05, ADR 0105): one module, its table made a setting.
- DEF6 and DEF7 need DEF0's backend document.
- DEF2 to DEF5, DEF8, DEF9 and DEF10 may run in any order. DEF4 brings the default chart, which uses DEF10's
  indicator defaults if DEF10 is in (otherwise the chart's own values).
- Each round adds "Save as my default" to the forms of its sections (DEF6: Backtest and Trade plan; DEF8: the
  Planner; DEF9: Equity; and so on).
- DEF11 closes the phase: it runs last, after DEF9 and DEF10.
- **Renumbered on 2026-12-10 (the user's decision)** so the numbers follow the order: the close was DEF9 and is
  now DEF11, Employer equity was DEF10 and is now DEF9, My indicators and drawings was DEF11 and is now DEF10. Every
  plan, ADR and HANDOFF line was changed to the new numbers; `docs/history/handoff-log.md` has no mention of them.
- Phase DT may start once DEF0 is in (the user's decision, 2026-12-06): each DT round puts its settings in
  section 18. Rounds that change the same code (for example DEF6 and DT4 on sizing and costs) do not run at the same
  time.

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
all of Phase DEF (DEF0 to DEF11). DEF1's move to the one formatter therefore covers the Equity tab's screens too.

### Answers (2026-12-06, the review after Phase UX and Phase ES)
| # | Question | Answer |
|---|---|---|
| 1 | The Equity tab's defaults | A new section 17 and a round of its own, DEF9. The tax tables stay data |
| 2 | Values copied in several places | Each round makes the values it turns into settings one constant first, with a test |
| 3 | The dollar rate's two sources | One setting in DEF5, the Bank of Israel by default (moves the Market plan: ADR, new runs only) |
| 4 | The layout's widths | Not settings; documented under "Not offered" |
| 5 | Phase DT's settings | Listed now as section 18; each DT round adds its own to the DEF frame when it is built |
| 6 | What Settings is for | Defaults the user sets once, "my defaults", above the app's own, which never change |
| 7 | Indicators | Save as my default on the panel, and a list in Settings to edit and delete (section 19, DEF10) |
| 8 | A new chart | A default chart: its indicators, type, scale and interval (section 6, DEF4) |
| 9 | Forms and drawing tools | Save as my default on each form and tool, and the same values in Settings |

### Answers (2026-12-06, before DEF0)
| # | Question | Answer |
|---|---|---|
| 1 | What shows before the server answers | A local copy at once (no theme flash); the server's document wins when it arrives; without a backend the app runs on the copy |
| 2 | The old keys `chartlab.settings` and `chartlab.theme` | Read once and moved in; kept in the browser as a fallback until DEF11 deletes them |
| 3 | Where Settings opens | A full-height dialog on the gear, over any view; the address does not change |
| 4 | A first real "Save as my default" | The Risk card (Position and side), so the mechanism and the Settings list are tested end to end |
| 5 | What Export and Import carry | The settings and my defaults only; layouts, drawings and watchlists stay with the `app.db` backup |
| 6 | Two windows saving | A quiet merge by field: a save re-reads the document and applies only the fields it changed; the same field, the last save wins |
| 7 | What Reset all resets | The settings only, with an Undo toast; my defaults keep their own delete in the list |
| 8 | What moves in DEF0 | Only what the dialog holds today (`chartlab.settings`, `chartlab.theme`); the other preferences move with their section's round; the background image stays local (its size) |

### Answers (2026-12-06, before DEF1)
| # | Question | Answer |
|---|---|---|
| 1 | Where the number settings sit | A new section **Numbers** in the dialog, with its Reset section and preview |
| 2 | The digits a kind may take | 0–2 for percent, money, ratio, number and bps (the 2-digit rule stays a cap); statistics and the ₪/$ rate 0–4 (default 3); a price by its tick |
| 3 | The rounding modes offered | All five: half away from zero (`halfExpand`, the default), half to even, up (`ceil`), down (`floor`), toward zero (`trunc`) |
| 4 | The thousands separator | A comma (default), a narrow no-break space, or none; the decimal mark is always "." |
| 5 | A negative number | −1.23 (default), (1.23), or red only; red only drops the sign only where the value is coloured (a gain or loss with colour on) and shows −1.23 everywhere else |
| 6 | "+" on a positive change | A setting, on by default (today); it touches only the values that are signed today |
| 7 | Large numbers | In full (default) or compact from a threshold: 10K, 100K, 1M or 1B; for money, number, quantity and count. Volume stays compact always; prices, percents and statistics always in full |
| 8 | Zero | "0.00" with the kind's digits (default) or "0"; not "—", which already means a missing value |
| 9 | Prices | A setting: by the symbol's tick (default), or a fixed 0–8 digits for every price, the chart's axis, crosshair and legend included |
| 10 | The backend's text (`app/display.py`) | Follows the same settings: it reads the document (cached by revision, refreshed on `PUT`); text already stored stays as written; red only falls back to −1.23 there |
| 11 | `quantity` and `volume` in the two formatters | As the frontend: `quantity` 2 decimals and `crypto=True` 4 significant digits (the agent's journal passes it, so its text does not move); the backend gains a compact `volume` matching `Intl`'s; one shared vectors file checks both |
| 12 | The live preview | A table: a row per kind, the columns 2.345, −2.345, 1,234,567.891 and 0 |
| 13 | When a change shows | At once: the app re-renders from its root and the chart re-applies its axis, crosshair and legend |
| 14 | Green and red (asked during the questions) | A setting "Color gains and losses", on by default (today): a gain or loss (a change, a return, a P&L, where it is coloured today) takes the up/down colour; off, they keep the text colour. It never colours a number that is not a gain or a loss |
| 15 | Crypto quantity and volume digits | Fixed (4 significant digits; up to 2 decimals compact); rounding and the separator still apply |

### Answers (2026-12-06, before DEF2)
| # | Question | Answer |
|---|---|---|
| 1 | Where | Two sections: **Dates & time** and **Currency**, each with its preview and Reset section |
| 2 | Date formats | `DD/MM/YYYY` (default, today's), `YYYY-MM-DD`, `MM/DD/YYYY` and `20 Nov 2026` (the month's English name) |
| 3 | A typed date | Read by the chosen format, and ISO (`YYYY-MM-DD`) always; the mask follows the format |
| 4 | The 12 h clock | Everywhere, the chart included (its time axis and crosshair, inside `ChartEngine`); 24 h by default |
| 5 | The week's first day | Sunday (default, today's) or Monday, in `DatePicker`, `DayCalendar` and every month view |
| 6 | Seconds | On the bottom bar's clock and events' times (alerts, news, saves) when on; a 1s to 30s bar always shows them; default as today |
| 7 | Relative times | Events only (alerts, news, agent reviews, "saved"), the full time in a tooltip, refreshed each minute; tables of trades and bars keep the full date |
| 8 | The time zone | Moves from Chart to Dates & time (the document's version moves the saved value) |
| 9 | The signs | Shekel: `₪`, `ILS` or `NIS`; dollar: `$` or `USD`; a code is written with a space (`ILS 1,234.00`) |
| 10 | The sign's place | Before (default, today's) or after with a space (`1,234.00 ₪`, `−1,234.00 ₪`) |
| 11 | The home currency and the other currency in brackets | Postponed to DEF5, with the dollar rate's one source |
| 12 | The backend's text | Follows the currency settings as in DEF1 (`app.display`, the shared vectors); its dates already pass through `datesIn` |
| 13 | More currencies | Euro (`€`/`EUR`) and pound sterling (`£`/`GBP`), and a symbol's amounts in its own currency: postponed to DEF5 (LSE prices are in pence, `GBp`) |
| 14 | A month alone | Follows the date format: `MM/YYYY`, `YYYY-MM` or `Nov 2026` |
| 15 | The chart's time axis | The crosshair follows the date format and the clock; the axis keeps its short labels (year, month name, day), only its hours follow 12/24 h |
| 16 | The relative range | Up to 7 days ("just now", "3 min ago", "5 h ago", "2 days ago"), then the full date; absolute by default, and Reviews keeps its "N days ago" as today |

### Answers (2026-12-06, before DEF3)
| # | Question | Answer |
|---|---|---|
| 1 | The view at start-up | Chart, Markets, Sectors, Planner, Agents, or **Last view** (the one open at closing); Chart by default (today). An address or a link always wins |
| 2 | The tab each page opens on | One for Sectors, Planner and Agents: one of its tabs or **Last tab**; the first tab by default (today). "Agents opens on the newest model's profile": a switch, on (today) |
| 3 | Restore the last session | On by default (today: symbol, interval, grid, indicators, drawings, side panel). Off: one chart on the start-up symbol and interval; indicators and drawings are not deleted (the default chart is DEF4). Replay is never restored. A symbol that no longer exists falls back to the start-up symbol with a one-line toast |
| 4 | The start-up symbol and interval | A symbol field with the app's search (known symbols only) and an interval select; AAPL and 1D by default (today) |
| 5 | Confirming reversible actions | Three levels: Never (straight to Undo), **Bulk only** (default, today: Remove all drawings / indicators), Always (a single removal, Reset section/all, the Planner's Reset and Load ask first; Undo stays). Permanent deletes always ask; the Backfill dialogs are consent to a download, not part of it |
| 6 | Toast duration | 3, 5, 8, 10 or 15 s, or Until closed (with a × button); 5 s by default (today). A toast with Undo or Show never shorter than 5 s |
| 7 | Sounds (on, off by default, decided 2026-12-04) | Web Audio, no files; a different sound for each event (two rising tones an alert, two falling tones a long run's end, one short tone new recommendations); a Volume (0-100 %) and Test sound |
| 8 | The events with a sound | Alert fired, Long run finished, New recommendations; each its own switch, all off by default. Paper account events have none |
| 9 | Browser notifications | A switch per kind: Alerts (on), Paper accounts (on), New recommendations (on), Long runs finished (off, new); only while the tab is hidden, as today. Allow asks for the permission; when it was denied, a line says how to allow it in the site's settings, and the switches stay saved |
| 10 | Density | Compact (today) or Comfortable: controls 32 px in place of 28, rows of tables, the watchlist and menus 4 px taller, through new tokens. Text stays Text size's. The same at 375 px (the page scrolls, never sideways) |
| 11 | Motion | Follow the system (default, today), Reduced (no animation, no animated backgrounds), Full (an explicit choice: animates even when the OS asks for less) |
| 12 | The P&L colour pairs | Green up / red down (today), Reverse (red up, green down), Blue/orange; together on the candles, tables, KPIs, the watchlist and its heatmap, Markets, the legend and the Market pulse. Errors and Danger stay red. Candle colours set in Chart › Candle colors win on the chart. With Blue/orange, correlation moves to Purple/teal by itself |
| 13 | The focus ring | Thin (today: 2 px, 1 px away) or Bold (3 px, 2 px away), both in the accent text colour, 3:1 on every surface of every theme |
| 14 | The text font | System (today), Segoe UI, Calibri, Arial, Verdana, Tahoma; each put in front of today's stack, so a missing font falls back to it. The chart's font follows the text font |
| 15 | The numbers' font | Same as the text (today), Monospace (today's `--font-mono`), Consolas, Cascadia Mono; wherever numbers are set `tabular-nums` (tables, KPIs, the watchlist, the legend, the Data window, number fields). The chart's axis keeps the chart's font |
| 16 | Text size and the chart's text | 90, 100 (today), 110, 125, 140 %. Chart text: Follow text size (default, today: 12 px × the size) or a fixed 10-16 px |
| 17 | Section 5's extras | All three in: the correlation pair, the gain/loss text tone, the watchlist heatmap's strength |
| 18 | The correlation pair | Blue/orange (default, today) or Purple/teal |
| 19 | The gain/loss text tone | Normal (today) or Bold (weight 600, the same colour: the contrast does not drop) |
| 20 | Heatmap strength (from 17) | Subtle, Normal (today, 10-40 %) or Strong (20-60 %), its contrast checked |

### Answers (2026-12-06, before DEF4)
| # | Question | Answer |
|---|---|---|
| 1 | The look's settings (candle colours, last price line, volume, quiet volume, background, watermark, market pulse, and the new grid, crosshair, legend values, session breaks, countdown) | Global and at once, as today: a change applies to every chart open; only what belongs to a chart (type, scale, interval, ETH, ADJ, indicators) is a new chart's default |
| 2 | What "Save as default chart" keeps | The indicators (their params, styles and visibility), the chart type, the line source, the scale (linear, log, %) and the interval. No compare, no ETH/ADJ (they have their own defaults), no drawings (they belong to a symbol) |
| 3 | How many default charts | One, with its interval |
| 4 | Chart type and price scale in Settings › Chart | The default chart's own fields: one source. Settings › Chart shows the default chart (interval, type, scale, indicators); Save as default chart overwrites them all |
| 5 | Restore the last session off | Opens the default chart on the start-up symbol; the start-up interval wins over the default chart's; the last session's indicators are replaced |
| 6 | The default chart against DEF10's my defaults | The default chart wins: it keeps each indicator's full values, as a saved layout does; my defaults apply to an indicator added from Indicators. The order: what the chart holds, then my default, then the registry |
| 7 | An indicator the registry changed | Dropped quietly: an indicator removed from the registry is left out; a param that no longer exists or is out of its min/max is dropped and the registry's default is used. Nothing is guessed, no toast |
| 8 | The values | Grid: Both (today), Horizontal, Vertical, Off. Crosshair: Free (today), Magnet to close, Magnet to OHLC. Legend values: O H L C and change (today), OHLC only, change only. Bars at opening: 50-1000, 150 (today). Right margin: 0-50 bars, 5 (today); a forecast still widens it when it needs to |
| 9 | Countdown | A second line under the last price's label on the price axis (mm:ss, hh:mm:ss from an hour), from 1m to 1D, only while the last bar is still open: none in a closed market, always on for crypto (24/7). Off by default |
| 10 | Session breaks | A thin dashed line in the grid's colour before each day's first bar, on minute and hour intervals (up to 4h); the day by the exchange's time zone, 00:00 UTC for crypto; with ETH at the day's first bar (pre-market). A primitive; off by default |
| 11 | The grid split and the small chart | Both in Settings. The default split of columns and rows (25-75 %, 50 % today) applies on a double-click of a grid line and to a line never dragged; a dragged line stays. Small chart: width 400-1000 px (600), height 300-800 px (420), or Off (never small) |
| 12 | ETH and ADJ by default | A new chart only: it opens with ETH off and ADJ on (today) or as set; a chart open keeps its own toggles |
| 13 | A new chart of the grid | The symbol from the active chart; the interval, type, source, scale and indicators from the default chart (without one: today's behaviour). With Sync interval on, the active chart's interval wins |
| 14 | Where the buttons are | Save as default chart and Reset to app default in the chart's right-click menu, in the Layout menu and in Settings › Chart (with the default chart's summary); both with Undo |
| 15 | Reset section (Chart) and Reset all | Reset the default chart too, with Undo; Ask before (DEF3) applies |

### Answers (2026-12-06, before DEF5)
| # | Question | Answer |
|---|---|---|
| 1 | Split | One round, DEF5, one ADR |
| 2 | At once or after restart | The provider order and Offline apply after restart (they build the provider chain and the streams); everything else at once. A value never saved follows `.env` as today (`DATA_PROVIDERS`, `REFRESH_TTL_S`, `MACRO_TTL_S`, `BACKUP_DIR`); `OFFLINE=1` in the environment always wins, the setting can only add Offline. The backend reads the document by revision, the separate processes (backfill, collect, the backup CLI) too |
| 3 | Market data's ranges (default = today) | Quotes poll 3/5/10/15/30/60 s (60); minute bars cache 10-300 s (60); bars cache 1-60 min (15); Bank of Israel 1-24 h (6); news 1-60 min (5, the backend's poller and the screen together); backfill of 1h, 5m and 1m from a year 2016..this year (2016). The 1m and order-flow marks stay in the Backfill dialog, Settings links to it |
| 4 | A provider without a key | Listed in its place, off, "Key not set" with the command that sets it; it can be ordered and is used once its key is set. Only set / not set, from a read-only endpoint, never a field of the document |
| 5 | The dollar rate's screens | One function for the Market plan, Compare, Withdraw, Equity, Worlds, the paper accounts and Evaluation. Sectors keeps Yahoo's market rate (close to close returns; a line in the ADR) |
| 6 | Yahoo as the fallback | The Bank of Israel for every day it published; Yahoo fills only the days after its last one (today, before it is published) and the whole series when it cannot be read; every run says so. The source is a choice in Market data: Bank of Israel (default) or Yahoo (the Market plan's old behaviour) |
| 7 | A plan already saved | It remembers its source: the source is part of the plan's state; a saved or open plan without it keeps its screen's old source (the Market plan, Compare and Withdraw: Yahoo), so its numbers do not move; a new plan (after Reset) takes Settings' source. A small field on the form shows it and can change it |
| 8 | The rate in Settings | Yes: a read-only line under the source, the last rate, its date and its source (3 digits, as every rate), and whether Yahoo filled it |
| 9 | Clear the bars cache: what | What can be downloaded again: the bars and their coverage, except intraday bars from Yahoo outside the window Yahoo still serves. The order flow, spreads, auctions, news, halts and the Bank of Israel series stay. The screen says how many bars go and how many stay |
| 10 | Clear the bars cache: the guard | Undo: the rows move to a side table in the same file (fast, no copy of the file); the toast's Undo puts them back; when it ends, or at the next start, the side table is dropped and the space freed. Ask before (DEF3) applies |
| 11 | Backups | Backup time: Any time (today: due when a day old) or a whole hour 00-23; kept: daily 1-30 (7), weekly 0-12 (4), monthly 0-36 (12); `bars.db` daily, weekly (today), monthly or never, kept 1-5 (2). The second folder editable: an absolute path of a folder that exists, is writable and is not inside the data folder, checked by the API; empty: `BACKUP_DIR` from `.env` |
| 12 | Limits | Both settings. Memory 0.5-16 GB (2), at once. Bars a run reads 50,000-1,000,000 (250,000), for a new run from the screen (Strategy, Research, Ideas, Setup history) and recorded in its result; saved models, leaderboard rows and accounts keep 250,000. An ADR for the move in numbers |
| 13 | The home currency | ₪ by default; $ shows the totals kept in shekels today (the accounts' KPIs, the Market plan's and Equity's results) in dollars at each value's day's rate, from the one source. Display only: nothing computed or stored changes; a symbol's price and amounts stay in its own currency; input forms keep theirs |
| 14 | The other currency in brackets | Off by default; on: `₪12,345.00 ($3,326.15)`, muted, on the totals' KPI cards only (no tables), at the value's day's rate, a tooltip with the rate and its date. The caller passes the converted amount; the formatters look no rate up |
| 15 | €, £ and GBp | In both formatters and Settings › Currency (`€`/`EUR`, `£`/`GBP`), with the shared vectors. A price in GBp is written as the exchange quotes it, `1,234.50p`; an amount of money of the symbol (a position's value) in pounds, `£12.35`. The symbol card shows a price and its amounts in the symbol's currency. No new symbols in the universe, the Planner unchanged |
| 16 | The browser's store | In: the `chartlab.*` keys and each one's size, and "Forget local layout state", which deletes only local working state (panel widths, folds, drafts, last results), never the settings or `app.db`; with Undo and Ask before |

### Answers (2026-12-07, before DEF6)
The inventory of the code (2026-12-07) found: the backtest measures the bars a year from the bars (the agents use 252,
the Planner 365.25); the risk-free rate is 0 with no constant; metrics use the sample σ (n−1); the VaR levels are
copied three times; Monte Carlo is 1,000 draws from seed 0 in two places; the holdout is two constants (70 % in Ideas,
0.3 in the leaderboard); nothing in the backtest, the agent or research rounds money (only the Planner, to the agora);
capital 100,000 is in 12 places; the crypto cost (0.25 %) is only in the Strategy form; the spread is `off` in the
backend and `quoted` in the Strategy form; the start-up profile is `position` in three places.

| # | Question | Answer |
|---|---|---|
| 1 | Split | One round, DEF6, one ADR |
| 2 | Annualisation | Measured from the bars (default, today), 252 trading days (intraday: the bars a day × 252; a coin, which trades every day: 365), 365 or 365.25. Metrics only (volatility, Sharpe, Sortino); the engine (borrow, volatility sizing) and the CAGR do not move |
| 3 | The risk-free rate | 0 % (default, today) or a fixed % a year (0–20 %), the same for every bar; no macro, so Offline is the same. No Bank of Israel or T-bill series |
| 4 | σ in metrics | Sample n−1 (default, today) or population n, in the metrics of a run only; indicators keep population σ |
| 5 | VaR levels | Up to 3 of 80, 90, 95, 97.5, 99, 99.5 %; 90/95/99 by default; one constant in place of the three copies; the Risk card's my default checked against the levels chosen |
| 6 | Monte Carlo and holdout | Draws 200, 500, 1,000 (default), 2,000, 5,000, 10,000; seed 0 (default) to 2³¹−1, shown in the result; holdout 10–50 % (30 %), one constant for the leaderboard and Ideas |
| 7 | Precision of results | Not offered: the runs keep full floats and the screen rounds through `format()`; a line in the ADR |
| 8 | Capital | One value (100,000) in the symbol's currency, as today, in place of the copies; paper accounts (₪) stay for DEF7 |
| 9 | Costs | All five with the API's ranges: cost 0–5 % (0.05), crypto cost 0–5 % (0.25), per unit 0–1,000 (0), per fill 0–1,000,000 (0), slippage 0–1,000 bps (0); the crypto cost stays in the forms only |
| 10 | Spread and auction fills | As today on every screen: the setting fills the user's forms (Strategy, Practice, New agent), `quoted` by default; the backend keeps `off` for a request without it; auction fills a setting, off. No number moves; the ADR says why the two differ |
| 11 | Sizing | Two sources: Backtests holds a new strategy's sizing row (kind and value, equity 100 % by default); a saved strategy and a `SPEC` keep theirs; `day_trading.sizing` stays DT4's, with a line pointing to it |
| 12 | Profile at start-up | Day, Swing, Position (default, today), Long-term or Last; Strategy and the shared profile (leaderboard, agents); one constant; an address always wins |
| 13 | Leaderboard, saved models, paper accounts, the agent's evaluation | The code's fixed values (as the 250,000 of DEF5), so rows stay comparable and an account never moves. Except: the minimum trades and the holdout of a new leaderboard run (recorded in the run and the saved model), and the capital that fills the forms |
| 14 | Save as my default | Backtest: capital, cost, per unit, per fill, slippage, spread, auction fills; its Save writes Settings › Backtests itself (one source). Trade plan: Account (10,000) and Risk % (1), a `my_defaults` entry |
| 15 | A run saved before DEF6 | Read with today's values (the code's defaults, which are what it was computed with); no line, since they equal the defaults |
| 16 | Minimum trades | 10–200, 30 by default, recorded in the run |

### Answers (2026-12-07, before DEF7)
The inventory of the code (2026-12-07) found: no shekel constant (the paper accounts' ₪100,000 is a literal in four
places, two in the backend and two in the forms); the profiles' limits in one table (`agent/accounts.py` `LIMITS`)
that the forms read through `GET /accounts/limits`; the recommendations' count `TOP = 5`, which also sizes each
ticket (a fifth of the capital) and the board's risk parity (τ/(5σ)), with "five" and "a fifth" written in the
backend's, the screen's and Claude's text; the target volatility 10 % in five places (the definition, the hash's
`_drop`, the Portfolio request, the forms, and the board's own `TARGET_VOLATILITY_PCT`); the service's 30 s step
copied in the screen's polling; the background task's hours only in the two PowerShell scripts; Opus and medium in
`ClaudeChoice` and copied in five pickers; `MAX_TOKENS` 16,000; the meta-label's minimums (50 events, EPV
10/12/8) in `analysis/meta_models.py`, with a stored filter found by the model only, not by its rule; and no record
of what Claude cost beyond each answer's own usage.

The Claude API facts were checked against Anthropic's documentation (the `claude-api` skill, its model table of
2026-11-03) and the installed SDK (`anthropic` 2.14.0): Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50
a million input/output tokens (cache reads $0.20/$0.10/$0.01, 5-minute cache writes 1.25 × input), as `MODELS`
holds; all three take the five efforts `low`, `medium`, `high`, `xhigh`, `max`; and the SDK refuses a request
without streaming whose `max_tokens` may take over 10 minutes, above 128,000 × 600 / 3,600 = 21,333 tokens.

| # | Question | Answer |
|---|---|---|
| 1 | Split | One round, DEF7, one ADR |
| 2 | Capital and limits against an existing account | A new account only: Settings fills Start account, Portfolio and New agent. An existing account keeps the capital and limits of its definition, its hash and its P&L; the hash's `_drop` literals (10 %, `equal`, none) stay as they are, so a definition from before DEF7 keeps its hash |
| 3 | The recommendations' count | N moves the sizing too: each ticket gets 1/N of the capital and the risk parity is τ/(N·σ), the texts say N; a new board only (a stored board does not move); the agents' evaluation (AG5) stays on 5 |
| 4 | What Claude cost | An estimate from each answer: the tokens the API returns × the list price, a row per call in `app.db`, the calls cut off, refused or failing the checks twice included (they are billed); a model the app does not price counts as "at least" |
| 5 | Above the budget | A full block: no call to Claude until the next month or a higher budget (changes answer 7 of 2026-12-04, which warned and asked) |
| 6 | A month | The calendar month, from the 1st at 00:00 in Settings › Dates & time's time zone |
| 7 | The budget's default | None (today): nothing is blocked and the meter only counts; $1–1,000 when set |
| 8 | The meter | Both: Settings › Claude (by task and by model) and a short line under every Claude button |
| 9 | Model and effort | A model and an effort for each of the six tasks (Translate, Ideas, Research's explanation, the Leaderboard's proposals, Reviews, Why): the setting fills the picker when it opens and the picker wins; Why, with no picker, uses its setting |
| 10 | Efforts | All five; a table of the efforts each model takes; a model that does not take one goes down to the nearest it takes, and the effort sent is recorded and shown |
| 11 | Max tokens | 4,000–21,000 (16,000), one value for every task, no streaming |
| 12 | The background task's hours | Settings is the source: the start (an hour) and the length (hours) in Settings › Agents; `install-agents.ps1` reads them from `app.db` (an explicit parameter wins); after a change the command is run again, and Settings shows it |
| 13 | The internal models' minimums | `MIN_EVENTS` (50) and the three EPV (10, 12, 8) of the meta-label filter; a stored filter is found by its model and its rule, so another value computes a new one beside the old; at the defaults the rule is byte for byte today's. The Odds' minimums stay DT11's |
| 14 | Target volatility | Two fields: the forms' (Portfolio, New agent; part of the new account's definition) and the board's risk parity (a new board) |
| 15 | Limits | All five of each profile (exposure, per symbol, positions, daily loss, kill switch), each with the API's range and Off; the forms and `GET /accounts/limits` read them |
| 16 | The meta-label line | A Show switch, on: off hides the line on the tickets and the Filter card, and the backend does not compute it |
| 17 | The 30 s step | 10, 15, 30, 60 or 120 s (30): the backend's next step takes it, the screen polls at the same pace |
| 18 | Save as my default | On Start account, Portfolio and New agent; it writes Settings › Agents itself (one source). Not on the Claude pickers |
| 19 | A board without an account | Its own field, "Board capital ($)", 100,000, in Settings › Agents; a board of an account is sized on the account's dollars, as today |

### Answers (2026-12-10, before DEF8)
The inventory of the code (2026-12-10) found: the worlds 1000 in `api/simulate.py` (up to 10,000) and
`api/withdraw_study.py` (up to 5,000), 500 in `api/withdraw_retire.py` (up to 5,000), and the same 1000 / seed 1 /
block 12 in `api/equity_worlds.py` (its block up to 60, the others' 120); Compare's seed is a literal 1 with no field
(`planner/simulation.ts`); two fixed seeds of "draw at random" (`SEED = 1` for the Market plan's inflation path and
fill, `VALUE_SEED = 2` for the apartment's value); the AR(1) inflation's 2.5 % in `planner/data.py`,
`api/planner.py` and the form; the income tax engine's `ASSUMED_INFLATION` (2 %) used only by Equity and the tax
table, and the two literal `0.02` of `planner/income_tax.py` are the capital surtax rate (law), not inflation; the
25 % in several taxes (gains, dividend, the funds' and Withdraw's gains tax, betterment, Equity's `CAPITAL_RATE`);
the funds' ceilings one 2026 value moved by the CPI with the frozen years of the law; Compare's Simulate and both
phases of Retire always a background job, Withdraw's Simulate and Study never; the alert service's 15 s / 60 s /
60 s / 200 rows and the screen's 5 s; the news marks a localStorage toggle; and no card of 5 headlines (the News
tab shows 3 earnings headlines and reads 30 bars with headlines; `NEWS_TOP` is the Markets movers').

| # | Question | Answer |
|---|---|---|
| 1 | Split | One round, DEF8, one ADR (0136: DT14 took 0135 on the same day; DT15 then took 0136, so DEF8 is ADR 0138) |
| 2 | Against DEF9 (Equity) | One shared constant now for the worlds, seed and block (with the AST test); the Settings fields are the Planner's (Compare, Withdraw, Retire); Equity gets its own setting in DEF9 and does not move now |
| 3 | The block's maximum | 120 everywhere, Equity's too (one `BLOCK_MAX`); a wider range moves no number |
| 4 | The worlds | Two fields: Worlds (1000) for Compare and Withdraw, and Worlds, both phases (500) for Retire |
| 5 | The worlds' range | Each screen keeps its range (Compare 10–10,000, Withdraw and Retire 10–5,000); a Settings field never holds a value a screen it fills would refuse, so the shared Worlds field is 10–5,000 |
| 6 | The seed | One Seed (1, 0 to 2³¹−1) for Compare, Withdraw and Retire; Compare's form gains a Seed field, and its result shows the seed it ran with |
| 7 | The "draw at random" seeds | Stay fixed constants (`SEED`, `VALUE_SEED`): they draw one path of a plan, not the worlds; not counted by the AST test; a line in the ADR |
| 8 | Inflation | The source (Assumed, default, or Historical: the CBS index) and, for Assumed, the mean % (2.5), sd % (0) and persistence (0), with the API's ranges; a saved plan keeps its own |
| 9 | The income tax engine's 2 % | Left to DEF9 (it moves only Equity and the tax table), a value apart from the model's 2.5 %; the capital surtax's `0.02` is law and stays |
| 10 | The 25 % | Two fields: Capital gains tax % (the Market plan's gains, the funds' and Withdraw's gains tax) and Dividend tax %; betterment and Equity stay out (one constant in code where copied) |
| 11 | The ceilings | One value per fund (its ceiling in 2026 shekels, management % and deposit fee %), as the form has; the CPI indexation and the frozen years stay in code (law) |
| 12 | Retirement | Retirement age (60–75, 67), Provident fund taken as (Lump sum, default, or Annuity) and Early study fund tax % (47); the birth date stays the plan's field |
| 13 | The background threshold | "Run in the background from N worlds", 0 by default (always, today); Compare's Simulate and Retire's two phases below it run without a job (the same result, a spinner, no progress or Cancel); screen only, no new route; Withdraw's Simulate and Study unchanged |
| 14 | A form saved before DEF8 | A value equal to the app's default before DEF8 counts as not typed and follows Settings; any other value stays typed. At the defaults no number moves; a plan saved in My plans opens with its own values |
| 15 | Alerts and news | Extend `AlertSettings` and `NewsSettings` in place (`day_trading.alerts`, `day_trading.news`); nothing moves, `SCHEMA_VERSION` stays 3 |
| 16 | The alert timings | Four fields: Price check (15 s), Indicator check (60 s), Cooldown (60 s), Screen refresh (5 s), each from fixed choices; the service reads them at each step |
| 17 | System limits | History size (`LOG_SIZE`, 50–1,000, 200; lowered, the old rows are cut at the next firing) and Delete dated alerts after (`EXPIRED_DAYS`, 1–90, 7) are settings; `GAP_S`, `MAX_ALERTS` and `LATE_S` stay system limits (a line in the ADR) |
| 18 | The news marks | One source: "Show news marks" (off) in the document; the legend's toggle and Settings are the same field, global and at once (as DEF4's look); `chartlab.news` read once and moved in |
| 19 | "The headlines per card" | Two fields in `NewsSettings`: Earnings headlines shown (1–10, 3) and Bars with headlines listed (5–200, 30); `NEWS_TOP` (the movers) stays |
| 20 | Save as my default | On all four: Compare's Simulate (worlds, seed, block), Withdraw's Simulate (worlds, seed, block), Retire's both phases (worlds, age, provident, 47 %) and the Market plan (inflation, taxes, funds); each writes Settings › Planner itself, only its own group's fields |

### Answers (2026-12-10, before DEF9)
The inventory of the code (2026-12-10, on `741cc833`) found: the ESPP defaults (15 / 15 / 6, the limit, carry, 102,
purchase) in three places (`api/equity_plan.py`, `planner/equity_lots.py` as fractions, `store/equityStore.ts`), the
RSU's (10,000 as a value, 5, 4, 12, 3) in the same three, and the sale and hold of both in two; the base's growth 0,
insurance on and SPY in two, the credit points 2.25 a literal in the store beside `DEFAULT_POINTS`; Equity's Worlds
on DEF8's `WORLDS`, `WORLDS_SEED` and `BLOCK_MONTHS` (no Settings), its years, mode and method in two places, the
estimate's 7 % and 30 % in the store only; the chart's Equity compare defaults in `models/layouts.py` and
`api/equityCompare.ts` (0.25 and 0.47 as literals there, `CAPITAL_RATE` and `TOP_RATE` elsewhere), its discount 15
and lookback 6 also the `espp_price` indicator's registry defaults; the Sweep's 60 months back
(`api/equity_sweep.py`), step 5 trading days, holding 24 and metric in `layouts.py` and `equitySweep.ts`; the
concentration line 10 %, Real/Nominal and the opening sub-tab as component literals, not persisted; the income tax
engine's `ASSUMED_INFLATION` 2 % used by Equity's plan and the tax table (and "2%" in the screen's text); the
salary's maximum 10,000,000 on the screen against 10¹⁰ in the API; and the dollar rate already one function
(`usd_ils`, DEF5), but a Market run that adds the Equity sales takes the deposits' source from the Equity tab and
the assets' from the Market form.

| # | Question | Answer |
|---|---|---|
| 1 | A new plan (Equity has one stored plan, `chartlab.equity`, no list) | As DEF8's answer 14: a value equal to the app's default before DEF9 counts as not typed and follows Settings › Equity; any other value stays typed. A **Reset inputs** button on the Equity tab puts every field back on Settings' values, with Undo |
| 2 | The chart's Equity compare panel | Takes Settings › Equity only when it first opens on a chart (`equityCompare` empty); a chart that opened it and a saved layout keep their own values, as DEF4's new chart |
| 3 | Equity's worlds, seed and block | Their own fields in Settings › Equity (DEF8's answer 2), with the Equity API's ranges: runs 10–10,000 (1,000), seed 0–2³¹−1 (1; the API keeps no maximum, so a stored larger seed is not refused), block 1–120 (12) |
| 4 | The 25 % and 47 % | Only the chart panel's Capital rate (25 %) and Marginal rate (47 %) are settings; the plan engine's and the Worlds' `CAPITAL_RATE` is law and stays one constant; the copies in `layouts.py` and `equityCompare.ts` read the constant |
| 5 | The income tax engine's 2 % | A setting, Assumed CPI after the known years (0–10 %, 2): a new run of an Equity plan and the tax table take it and return it; the Worlds keep each world's own CPI; the screen's text shows the value used |
| 6 | Discount and lookback | Two pairs of fields: the Planner's ESPP (offering 1–27) and the chart panel's (lookback 1–60); 15 and 6 one constant in code; the `espp_price` indicator's registry defaults do not change |
| 7 | Values that are not form fields | Three display settings, at once: the concentration line (1–50 %, or Off; 10 %), Real or Nominal first (Real), and the sub-tab Equity opens on (ESPP, RSU, Together, Worlds or Last; ESPP). The bands 10/25/50/75/90 stay fixed (the API's field names) |
| 8 | "Add the Equity tab's sales as deposits" | A setting in Settings › Equity (off) that fills a new Market plan (after Reset inputs); a saved plan keeps its own; Settings › Planner's fields do not change |
| 9 | Save as my default | One pair a screen: the Planner's Equity tab (the base, ESPP, RSU, Worlds and the start; not the stocks, the salary or the savings) and the chart's Equity compare panel (Compare and Sweep); each writes Settings › Equity itself, only its own fields |
| 10 | The plans' start (1 January five years ago) | Two settings shared by ESPP and RSU: Start, years back (0–25, 5) and Start month (January); relative to this year, as today |
| 11 | The dollar rate inside a Market run | One source a run, a new plan only: a Market plan with its own `fx_source` sends it with the Equity deposits too; a saved plan without one keeps today's two sources, so its numbers do not move; a line in the ADR |
| 12 | The Sweep | The four of section 17 as settings, with the panel's rule (answer 2): the range (60 months back, 12–240), the step (5 trading days), the holding (24 months, 1–120) and the metric; the axes' default ranges (holding, marginal, vesting) stay constants, one copy checked against `openapi.json` |
| 13 | Worlds' fields | All of section 17's but the savings (the user's own sum, as the salary: a field of the plan, 0 in a new one): mode, method, runs, seed, block, years, estimate, mean (7 %) and σ (30 %) |
| 14 | The salary's maximum | One constant, 1,000,000 ₪ a month, in the API and checked on the screen against `openapi.json`; a stored salary above it is kept at the maximum, not thrown away; a line in the ADR |
| 15 | Long runs | Equity's Worlds and the Sweep always run in the background, as today; no threshold of their own, Settings › Planner's does not change |

### Answers (2026-12-10, before DEF10)
DEF10 is ADR 0139 (the next free one on `f764dbb7`; DT16, in parallel, had taken none). The inventory of the code
(2026-12-10) found: an indicator's style on the chart is its colour and width per output (`OutputStyle`,
`LayoutStyle`); the line style is the registry's only (`OutputSpec.style.line_style`), and visibility is the whole
indicator's; the settings panel already has "Reset to defaults" (the registry's); every new drawing takes one fixed
`DEFAULT_STYLE` (1 px for the measuring tools); the fill exists on the rectangle only and the text size on the text
only; `chartlab.indicatorPicks` holds `favourites` and `recent`, and `chartlab.drawingTools` holds `magnet`,
`stayInDrawing`, `lastTool` and `iconName`; `addIndicator` is called by Indicators, the palette, the Structure menu
and Equity compare (the last two with params of their own).

| # | Question | Answer |
|---|---|---|
| 1 | An indicator's style | Colour, width, line style and visibility for each output: the panel gains Line style and Visible per output, saved in a layout, the default chart and my default as optional fields (a layout without them reads as today), drawn by `ChartEngine` |
| 2 | Where in Settings | A new section **Indicators & drawings**: each indicator's and each tool's my defaults, the favourites, Magnet and Stay in drawing mode; My defaults stays the forms' |
| 3 | The panel's buttons | Three: Reset to defaults puts the open indicator on my default (the registry's without one); Save as my default; Reset to app default forgets my default and puts the open indicator on the registry's, with Undo |
| 4 | Which adds take my default | Every add (Indicators, the palette, the Structure menu, Equity compare); the params a screen sends win over mine. The default chart and a saved layout keep their own values |
| 5 | A drawing tool's fields | The five, one default a tool: colour, width, line style, fill (Rectangle) and text size (Text). Fib levels, the icon, the unit and the statistics' basis stay the app's; the Trade plan's props stay My defaults › Trade plan |
| 6 | Where a drawing's buttons are | On the drawing's settings panel, under Style; the floating toolbar does not change |
| 7 | What moves into `app.db` | Everything of both keys: the favourites and the recently added (`chartlab.indicatorPicks`), the magnet, Stay in drawing mode, the last tool of each group and the icon (`chartlab.drawingTools`); each read once |
| 8 | Edit in the list | Fields in place, drawn from `IndicatorSpec` as on the panel and with its limits; Delete with Undo and Ask before |
| 9 | Reset section | The tools' options only (magnet, Stay in drawing mode, the last tools, the icon), with Undo; the favourites, the recently added and the my defaults stay (each default has its own Delete). Reset all the same |
| 10 | Line style | Offered on the outputs drawn as a line only; a histogram, an area or dots get Visible only. Its default is the registry's |

Decided in the plan, not asked: my defaults are copied into an indicator or a drawing when it is added, never read
as a fallback when drawing, so a saved layout and the default chart never move; nothing the backend computes reads
`my_defaults`; one generic entry per indicator id (only what differs from the registry), checked on `PUT` against
`IndicatorSpec` (an unknown param or a value out of its min and max is a 422, for the entries that changed only),
and an entry the registry no longer takes is dropped quietly on read (DEF4's answer 7); `SCHEMA_VERSION` stays 3.

### Answers (2026-12-10, before DEF11)
DEF11 is ADR 0140 (the next free one on `1e5fd584`). DT16 was not done when DEF11 started; the user decided to start
anyway. The inventory of the code (2026-12-10) found: four keys in `app.config.Settings` (`TIINGO_API_KEY`,
`ALPACA_API_KEY_ID`, `ALPACA_API_SECRET_KEY`, `ANTHROPIC_API_KEY`), all `SecretStr`; `LOG_LEVEL` read once at start
(`logging.basicConfig`); Settings › Market data (DEF5) already shows each provider's key as set or not with its
command (`GET /api/settings/data`); the hosts the backend calls are Yahoo (through yfinance), `data.alpaca.markets`,
`stream.data.alpaca.markets`, `api.tiingo.com`, `edge.boi.gov.il` and Anthropic's API (the SDK), and a prompt is
checked against the keys before it is sent (`assistant.claude.guard`).

| # | Question | Answer |
|---|---|---|
| 1 | The keys in two sections | Both: Market data keeps its short hint by each provider; Keys & privacy lists every key (Anthropic too) with its command; both read one list in the backend |
| 2 | The log level | A list (DEBUG, INFO, WARNING, ERROR) in the settings document, applied at once with no restart; `LOG_LEVEL` in `.env` is only the default until one is chosen |
| 3 | Copy diagnostics | The versions (app, Python, Lightweight Charts), the operating system, the data folder, which keys are set (yes or no only), the document's revision and schema version, and the settings that differ from the defaults with their values |
| 4 | What leaves the machine | A table by destination from the backend: the host, what is sent, when, and which key; a test fails on a host in the code that the table does not name |
| 5 | The old keys (`chartlab.settings`, `chartlab.theme`, `chartlab.myDefaults`) | Kept for good as the local copy of the document (no theme flash, the app runs with no backend); `app.db` is the source of truth. ADR 0119's open end is closed in ADR 0140, with no code change |

### Answers (2026-12-18, before DEF12 and DEF13)
The user asked (2026-12-18) for more settings after the phases since DEF (QB, LP, NT, XY, AB, SA), both rounds in one
session. A survey of the code since DEF closed (`a3ef0117`) found much already in Settings › Quant and Notifications
(the residual, covariance and break windows, EWMA's λ, the board's price interval, the watcher cap); the list below is
what was still a constant in the code.

| # | Question | Answer |
|---|---|---|
| 1 | DEF12's groups | The chat (tool calls an answer 8, 1–20; proposals an answer 5, 1–10; research runs a day from the chat 10, 0–50; conversations kept 200, 20–1,000), chart and tools (recent symbols 10, 0–20, 0 hides the list; volume profile rows 24, 8–100, value area 70%, 50–95%, width 25%, 10–50%), refresh and calendar (background checks every 15 min, 5–60; a timed .ics event 30 min, 5–240). Storage (saved runs, board events) stays as it is |
| 2 | DEF13's groups | Seasonality (fewest days a cell 30, 10–200; turn-of-month days 3, 1–5; Holm's level 0.05, 0.001–0.2), relations (a break's fewest rows 126, 63–504; a factor regression's fewest days 60, 30–504; the significant |t| 2.0, 1–4, the frontend reading it too), the research agent and the board (conditions a candidate 3, 1–4; the pairs' share 60%, 0–100%; the board's calibration bins 10, 5–20). ETF lab's borrow rate stays 1% |
| 3 | The volume profile's rows and value area | A default in Settings for the visible range, the sessions and a new drawing; a Fixed range drawing keeps its own fields on its panel, and a change in Settings never moves an existing drawing |
| 4 | The .ics horizon | A choice by the button (3 months, 6 months, a year, two years), kept as a setting so the next export starts from it |
| 5 | Lowering the conversations kept | As today with 200: the oldest above the cap are deleted when the next conversation starts; a line under the field says how many would go |
| 6 | Seasonality's level | Its own field (`seasonality_alpha`), not the family tests' `family_alpha` |
| 7 | The background checks | One field in Market data for the three threads (Relations, Ranking, the agents); a change applies at the next check, no restart |
| 8 | One round or two | Two rounds (DEF12, then DEF13), separate commits and ROADMAP rows, one ADR, one cleanup pass and one demo |

Decided in the plan, not asked: the watchlist columns' refresh stays (their fields are on the last closed daily bar
and the server keeps them 5 minutes, so a faster refresh shows nothing new); the notes' lengths, the expression
limits, ETF lab's grid (the trials behind the multiple-testing numbers), the backups kept before a schema upgrade and
the protocol timings (heartbeats, TTLs, chunks) stay constants. A value copied in several places becomes one constant
first. A DEF13 field that moves a Relations or Ranking result enters its run's key, so the run records it and a
summary under other settings is computed again, as Quant's fields are today.
