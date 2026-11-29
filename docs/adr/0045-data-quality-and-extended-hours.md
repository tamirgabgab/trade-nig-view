# ADR 0045 — The data-quality tab and extended trading hours (A4a)

- Status: Accepted (2026-11-28)

## Context
Phase A's A4 (`docs/ALPACA_PLAN.md`) holds four things. Two need nothing new from Alpaca (the user asked, 2026-11-28,
for the rounds that need no further check on their machine): a data-quality page and the extended hours as a chart
setting. They became A4a; corporate actions and Phase 4's inputs (which need a real response and A2b's spread)
stay for A4b. The user chose: the page as a sidebar tab, also opened from the history-depth line under the legend;
it shows the source and depth of each series and, on request, the A1 scoreboard against Yahoo (not the gaps); the
extended hours from 1m to 30m; the switch as an ETH button in the bottom bar, next to ADJ, with the hours outside the
session shaded.

## Decision
- **Data quality** (`GET /api/data-quality?symbol=`): each cached series of the symbol (`1D`, `1h`, `5m`, `1m`, `1s`,
  and the extended `5m+ext`, `1m+ext`) with its source, bars, first and last bar, the dates asked, the last refresh,
  whether it is stale, the provider's window (Yahoo's minutes) or that older bars load on scrolling back (Alpaca).
  It reads the cache only (`BarCache.stats`: count, first, last without reading the bars).
  `GET /api/data-quality/scoreboard?symbol=&interval=1m|5m|1h` runs `app.data.scoreboard.compare` on the Alpaca series
  against Yahoo's bars of the same base, downloading Yahoo's only then; a series that is not Alpaca's is a 422.
- **The tab** (`DataQualityPanel`, sidebar tab "Data quality"): one row per series and a "Compare with Yahoo" button
  for the Alpaca series; the depth line under the legend is a button that opens it.
- **Extended hours** (`/bars?extended=true`, and `extended` in the indicators' request so their values sit on the
  same bars): US stocks and ETFs (`/api/symbols` → `has_extended_hours`), intervals `1m`, `2m`, `5m`, `10m`, `15m`,
  `30m` (`EXTENDED_INTERVALS`; 90m and 1h blocks counted from 04:00 would not meet the 09:30 open). Any other request
  is a 422.
  - **A separate cached series** (`series_key`: `1m+ext`, `5m+ext`): the regular series of A1 are untouched, and the
    first switch to ETH downloads the extended bars once. Providers that serve them implement `fetch_extended`
    (`ExtendedSource`): Alpaca keeps the bars of a NYSE session's New York day from 04:00 to 20:00 that ended by the
    cut (no regular-hours cut); Yahoo asks `prepost=True`. The same rules hold as for A1: one source per series,
    Alpaca replaces another provider's series, older chunks on scrolling back.
  - **The provisional tail** covers the extended day too: 5.5 hours before the open to 4 hours after the close
    (17:00 on a half day), from Yahoo's extended bars.
  - **Shading:** `/bars` returns `regular_hours`, the `[open, close]` of each session in the page (early closes
    included); `ChartEngine` shades the bars outside them with a second background primitive, apart from the
    indicators' backgrounds. The resampling keeps its session-anchored grid: from 04:00 the 2m … 30m blocks meet 09:30.
  - **The ETH button** (bottom bar): pressed only where it applies; the setting is remembered and comes back when the
    chart returns to a US stock on 1m to 30m. Compare lines stay on the regular bars.
- **Seconds hidden until A2a closes:** `has_seconds` is false while `app.data.seconds.RULES` is empty (every trade
  would be unseen), so no empty 1s chart is offered. (Lifted when the rules were learned: ADR 0052.)

## Consequences
- The extended hours cost one extra download per symbol and base the first time, and their own cache rows.
- A4b (corporate actions, Phase 4's Day data and spread) and the closing of A2a still need the user's recordings.
