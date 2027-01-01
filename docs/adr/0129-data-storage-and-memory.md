# ADR 0129 — Settings › Market data and Storage, one dollar rate, the home currency (DEF5)

- Status: Accepted (2026-12-06). Round DEF5 of `docs/DEF_PLAN.md`; the user's answers are in "Answers
  (2026-12-06, before DEF5)". Builds on ADR 0040 (Alpaca's market data only), ADR 0091 (backups), ADR 0105 (numbers
  on screen), ADR 0119 (the settings document), ADR 0121 (dates and currency) and ADR 0123 (Ask before). Numbered
  0129 because DT8, run in parallel, took 0128. Amended by ADR 0330: an account keeps its first bars, not a count.

## Context
The provider chain, the cache times, the Bank of Israel's refresh, the backfill's depth, Offline, the backups and the
two limits of a run (memory 2 GB, 250,000 bars) came from `.env` or the code, read once at start (`lru_cache`). The
dollar rate had three sources: the Market plan, Compare and Withdraw used Yahoo's (the Bank of Israel's before
Yahoo's first day), the Equity tab and the paper accounts the Bank of Israel's. The totals were in shekels only.

## Decision
- **The document gains `market_data` and `storage`** (and `currency.home`, `currency.brackets`, `€`/`£` signs), every
  field with today's value as its default, `None` where the value is `.env`'s (`DATA_PROVIDERS`, `REFRESH_TTL_S`,
  `MACRO_TTL_S`, `BACKUP_DIR`). Nothing moved or changed shape, so **`SCHEMA_VERSION` stays 3** with no migration;
  `tests/api/test_data_settings.py` loads a version-3 document from before DEF5 whole and reads today's values.
- **`LiveSettings`** (`app/settings_live.py`) is how the backend reads them: the document again only when its
  revision changed, so a value saved applies to the next request, in the backend and in the separate processes
  (backfill, collect, the backup CLI). The provider order and Offline build the chain and the streams, so they apply
  after a restart (the screen says so while they differ from what the app started with); `OFFLINE=1` in the
  environment always wins, the setting can only add Offline. Everything else applies at once.
- **Keys** stay in `.env`. `GET /api/settings/status` says of each provider only `set`, `not set` or `none` and the
  command that sets it; no key is a field of the document, a log line, an export or a test value. A provider without
  a key is listed off and cannot be ticked. No Alpaca host other than the two market-data hosts (ADR 0040).
- **One dollar rate** (`app.planner.data.usd_ils(..., source)`): `boi` (default) is the Bank of Israel's
  representative rate with Yahoo only on the days after its last one (or all along when it cannot be read); `yahoo`
  is the Market plan's behaviour before DEF5. Every run returns its `fx_source` and the screen shows it.
  - **A plan keeps its numbers.** The source is part of a plan's state. A request without `fx_source` (a plan saved
    or opened before DEF5) gets its screen's old source: Yahoo for the Market plan, Compare and Withdraw, the
    official rate for Equity. A form never edited follows Settings (`'settings'`), and takes Settings' source on its
    first edit (`fxNow`), so a later change in Settings does not move it. "Reset the plan" makes an old plan follow.
    A new plan's numbers move only by the source's difference (ADR rule: new runs only).
  - **Paper accounts and Evaluation keep the Bank of Israel's official rate** (an account's X0 is fixed when it is
    opened), whatever Settings' source; Sectors keeps Yahoo's market rate (close-to-close returns).
- **The history limit.** `storage.history_bars` (50,000–1,000,000, 250,000) is sent as `history_limit` by a new run
  from the screen (Strategy, Research, Ideas, Setup history, sweep, walk-forward, luck) only when it differs from
  250,000 (and then also in the query key, so a new limit runs again), and each result records the number it used; saved models, leaderboard rows and accounts keep 250,000. The
  chart's strategy signals keep the default (sending it there would have tied the routes to the settings store).
  Memory (`memory_gb`, 0.5–16, 2) applies at once. Both are validated by the API (422).
- **Clear the bars cache** (`POST /api/bars-cache/clear`, `/undo`) moves what can be downloaded again (the bars and
  their coverage, except Yahoo's intraday bars older than Yahoo serves) to a side table in `bars.db`, in one
  transaction (`BEGIN IMMEDIATE`: the renames included); the toast's
  Undo puts them back; the next start drops the side table. Strategies, accounts, settings, order flow, spreads,
  auctions, news, halts and the Bank of Israel's series are untouched (a test). It asks first under Ask before.
- **Backups:** the hour (or when a day old, today), daily, weekly and monthly kept, `bars.db`'s period and count, and
  a second folder checked on save (absolute, existing, writable, outside the data folder: a 422 otherwise, shown
  beside the field; a refused folder never holds up the rest of a save).
- **The home currency** (₪ by default, or $) and **the other currency in brackets** (off) apply to the totals' KPI
  cards only (the Market plan, Equity, the paper accounts), at the run's or account's last rate: display only. The
  caller converts; the formatters look no rate up. Shortcut, stated: every card converts at the last day's rate
  (the Market plan's lead card says which), not at each value's own day. `€`/`EUR`, `£`/`GBP` and `GBp` prices (`1,234.50p`) are in both
  formatters with the shared vectors.
- **This browser:** the `chartlab.*` keys and their sizes, and "Forget local layout state" (panel widths, folds and
  the last Equity worlds result; with Undo and Ask before). Narrower than DEF_PLAN's row 16: drafts stay, since they
  are the user's unsaved work.
- **Layering:** a question asked from inside a dialog renders after it (`PendingAsk` last in `App`), and the toast
  sits above a modal (z-index 210), so its Undo can be pressed while Settings is open. `settingsSync.changedPaths`
  compares only the fields the screen holds, so a field only the server has is kept.

## Consequences
- With every default, the app behaves as before DEF5, except a new plan of the Market plan, Compare or Withdraw,
  which now starts on the Bank of Israel's rate.
- One constant per value: the backend's model (`HISTORY_BARS`, `BACKFILL_FIRST_YEAR`, every range and choice) is the
  source; the screen's copies are checked against the OpenAPI document (`store/dataSettings.test.ts`), and the
  rate's old names are gone (`test_no_copy_of_the_rates_names_is_left`).
- The cache times and the macro refresh are read per request; the bars a live chart already holds do not reload.
