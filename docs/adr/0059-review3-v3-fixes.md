# ADR 0059 — Review 3, V3 fixes: seconds bars on the clock, a breaker that closes, malformed responses

- Status: Accepted (2026-11-30)

## Context
Review 3's V3 round (`docs/REVIEW3.md`) read the data layer: `app/data` and `app/models`. That covers:
- the providers (Yahoo, Alpaca, Tiingo, the fixtures);
- the cache and how it plans missing ranges;
- resampling, sessions, DST, half days and holidays;
- the rate limiter, the backoff and the circuit breaker;
- the Alpaca safety rule (ADR 0040);
- the bars to the second (A2a, ADR 0052) and the quotes and spread (A2b, ADR 0055).

**Checked and clean:**
- The NYSE calendar: half days, the DST open and holidays.
- Bars that cross UTC midnight, and the inclusive `start`/`end`/`until`.
- The extended-hours grid.
- The token bucket.
- Alpaca hosts and keys.

**It found:**
- 5s–30s bars anchored to the first cached second, not to the clock (it affects A2b's spread pane);
- an Alpaca circuit breaker that never closes while a 1s chart is open;
- trades lost in the last millisecond of each slice;
- malformed provider responses answered as a 500;
- a safety scan that misses code that runs;
- three nits.

The user decided (2026-11-30), three of the four recommendations:
- **The seconds grid (V3-1):** on the clock.
- **The rest (V3-2, V3-3, V3-4 and the nits):** fix them all.
- **The safety scan (V3-5):** extend it to everything that runs.
- **The collector and the extended hours (V3-6):** keep as is and document. This was the one recommendation not taken.

## Decision
- **Bars to the second sit on the clock (V3-1).**
  - **Before:** 5s, 10s, 15s and 30s bars were blocks counted from the session's first cached 1s bar: the usual first-bar offset, as for minutes (`intraday_block_keys`).
    - A 1s cache that starts at 10:47:13 gave 5s bars at :13, :18, … and 30s bars at :13 and :43.
    - Scrolling back moved every bar of the session once an older half hour loaded.
    - The spread pane (ADR 0055) looks a bar's spread up on the clock grid, ⌊t/Δ⌋·Δ. So a 5s bar from :13 showed the spread of :10–:15, two of its five seconds.
  - **Now:** seconds intervals take the fixed grid of the 09:30 open, which is on the clock for every Δ that divides 60.
    - Each bar's time is its block's start, ⌊t/Δ⌋·Δ, even when the block's first trade comes later. A thin symbol's bars no longer read :17 or :43.
    - Bars of a whole cached session are the same as before when its first cached second was on the grid. Otherwise they move to the clock.
    - The newest half hour a 1s series loads first starts on the 30 s grid. Otherwise the first 5s–30s bar would hold only the seconds after the cache's first one, and would stay short after older bars loaded (the code review's V3-R1).
  - **Unchanged:** minute bars keep the usual-open grid (ADR 0045), and their time stays the first base bar's.
- **A skipped call is no failure (V3-2).**
  - **Before:** `_ensure_seconds` raised its "paused" error inside the `try` whose `except` records a failure. A 1s chart refreshes every minute, so every two paused calls opened the breaker for another 600 s. A simulation was still paused after 39 minutes.
  - **Why it mattered:** the breaker is one per provider, so every Alpaca 1m, 5m and 1h refresh was served stale too.
  - **Now:** only a call that reached the provider and failed counts, as in `_fetch`.
- **A slice of trades ends at its last nanosecond (V3-3).** `_slice_partials` asked `end=…:59.999Z`, while the next slice starts at the next whole second. Trades in the last 0.001 s of each 5-minute slice were in neither slice, and the slice was marked covered. It now uses `_last_ns`, like the quotes.
  - **Kept:** `record-alpaca.ps1`'s windows end at `.999`. The recordings exist, and `quote_rules` reads their bounds as written.
- **A malformed response is the provider's failure (V3-4).**
  - **Before:** a body that did not parse escaped as a `ValueError`, `TypeError` or `KeyError` and answered 500. Examples: Tiingo's HTML maintenance page, a null price, a missing field. The stale cache, the next provider and the breaker all only see a `ProviderError`, so none of them acted.
  - **Now:**
    - `providers.base.parses(source)` wraps the four parsers (`frame_from_prices`, `frame_from_bars`, `Quotes.from_rows`, `Trades.from_rows`) and turns those exceptions into a `ProviderError`.
    - Tiingo also checks that its body is JSON, as Alpaca's `_get` does.
- **The safety scan reaches everything that runs (V3-5).** `test_alpaca_safety` now also scans:
  - `strategies/`, Python the backend imports;
  - `frontend/e2e`, the e2e backend server `serve-backend.mjs` and the fixture generator;
  - the frontend's `package.json`, its Vite, Playwright and ESLint configs, and `.js`/`.mjs` files.

  Nothing in them breaks the rule.
- **Nits:**
  - **V3-7:** the data-quality tab calls a 1s series stale after the 60 s it refreshes in, not the 900 s of daily bars.
  - **V3-8:** `session_start` rejects minutes of 60 or more (`17:75` was 18:15).
  - **V3-9:** an extended-hours series drops the bars before its coverage's first UTC day. In winter 00:00 UTC is 19:00 New York, so the first download opened with a lone hour of the day before's after-hours, then a missing session. Loading an older chunk moves the coverage back, and that hour returns with its session.
- **Not changed (V3-6):** the daily collector stores the regular 1m, 5m and 1h series only, so the extended hours of a day nobody opened are not kept. With Yahoo they are gone after 30 days (60 for 5m). With Alpaca keys they can be downloaded later.

## Consequences
- **Mutations:** each fixed finding has a test that fails before its fix.
  - **V3-1:** a cache from 10:47:13 gave 5s bars at :13 and :18.
  - **V3-2:** the breaker was still open after 10 minutes of refreshes.
  - **V3-3:** the slice's end.
  - **V3-4:** a Tiingo HTML page, a null field, and a trade without a price.
  - **V3-5:** the scanned files.
  - **V3-7:** 1s not stale after 120 s.
  - **V3-8:** `17:75` and `00:60`.
  - **V3-9:** the winter fragment.
- **The A2b demo:** the spread under a 5s–30s bar is now its own window's.
