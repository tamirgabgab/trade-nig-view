# ADR 0061 — Review 3, V5 fixes: indicator lines that stay, 1D/5D on the exchange's date, the Planner and the Strategy tab on demand

- Status: Accepted (2026-11-30)

## Context
Review 3's V5a, V5b and V5c rounds (`docs/REVIEW3.md`) read the frontend, in one session (the user's decision):
- **V5a, the core:** `src/chart` (`ChartEngine`, the time zones, the layers, the range buttons), `src/drawings`,
  `src/store`, `src/api` (the client, the bars, their paging and refresh, the indicator computes, the spread), and
  `ChartArea`, `ChartView`, `useDrawings`, `useChartIndicators`.
- **V5b, the Phase 4 screens:** the Strategy tab, the results panel, Research and Ideas, Evaluate, the watchlist
  runs, practice and the leaderboard.
- **V5c:** `src/planner`, the learn drawer and the labs, the settings and the appearance.

They found 13 bugs (V5a-1 to V5a-8, V5b-1 to V5b-4, V5c-1), most of them races between a request and a later
choice. Two V0 findings waited for this round: one 1.5 MB chunk (V0-3) and exports used only in their own file (V0-5).

The user decided (2026-11-30), every recommendation taken:
- **V5a-1:** keep each indicator instance's last values while its next ones load.
- **V5a-4:** the 1D and 5D buttons count sessions on the exchange's date.
- **V0-3:** load the Planner page and the Strategy tab on demand.
- **V0-5:** drop those exports.
- **The rest:** fix them all, each with a test that fails before the fix.

## Decision
- **Indicator lines stay while their next values load (V5a-1, V5a-2).**
  - **Before:** a line vanished until its new values arrived each time its request changed. That is every minute on
    a minute or second chart (the refresh moves `end`), on each older page, on a length edit and through a symbol
    switch. `keepPreviousData` keeps nothing in `useQueries`: a new key is a new observer.
  - **Now:** each instance has a key of its own (`['indicator', uid, body]`), and its placeholder is the newest
    values cached for that instance on the same data set (symbol, interval, adjustment, transform, hours). Another
    symbol or another instance never borrows them. `api/newestData.ts` finds them.
  - **Also gone:** the E2E log's `[QueriesObserver]: Duplicate Queries found`: indicators without a request yet
    shared the key `['indicator', null]`.
  - **The same in the Combine rules lab (V5c-1):** its "Edge alone" column no longer reads "—" while the next runs
    load. Its runs share the other labs' cache (`['lab', request]`).
- **1D and 5D count the exchange's sessions (V5a-4).**
  - **Before:** they counted UTC dates. In winter with the extended hours a New York session ends at 01:00 UTC, so
    after 19:00 New York 1D showed only the last after-hours hour. Futures and forex (sessions from 17:00 or 18:00
    New York) lost their first hours, and a Sunday evening counted as a session in 5D.
  - **Now:** a bar's session is its date in the exchange's time zone, moved forward by the session's start for a
    session over midnight (`sessionStart`, as the backend's resampler). The range starts at the session's first bar.
    Until the symbol list is in (its time zone), the buttons wait.
- **Chart overlays belong to the bars on screen (V5a-5).** While another symbol loads, the old one's bars stay; the
  strategy signals wait for the new symbol's or interval's bars (a transform toggle keeps them), the forecast for
  the new bars, and the gap zones are kept only for the same symbol, interval and adjustment.
- **Data kept across a race.**
  - **Drawings (V5a-3):** an edit made while a save runs, then a symbol switch within the debounce, is saved for the
    symbol it was made on (it was lost).
  - **A minute refresh (V5a-6):** a refresh that lands while an older page loads runs again once the page is in (the
    older page was added to the pages from before the refresh).
  - **Research (V5b-2):** Claude's explanation goes only to the research it explained, in the tab and in the saved
    researches.
  - **A later choice wins (V5b-3):** a saved strategy, a leaderboard model or a saved research that arrives after a
    later choice is dropped.
- **Buttons that work twice.**
  - **A failed run runs again (V5b-1):** a backtest, sweep, walk-forward or luck check that failed ran nothing when
    asked again (the same key with `staleTime: Infinity`). `retryFailed` resets a failed query of the key first.
  - **End practice and Delete wait (V5b-4):** each is disabled while its request runs.
- **The axis shows seconds (V5a-8)** when any two bars are under a minute apart, not only the first two.
- **The Planner page and the Strategy tab load on demand (V0-3).** As the learn drawer: `lazy()`, with a short
  "Loading…" in their place the first time. The main chunk drops from 1,538 kB to 1,305 kB (471 to 403 kB gzipped).
  If a chunk cannot be loaded (the dev server stopped), `LazyBoundary` shows "Could not load this panel: reload the
  page." in its place, the learn drawer's included; before, the whole app went blank.
- **Exports (V0-5):** 29 values used only in their own file (`parse*` helpers, constants, `useQuotes`) lose their
  `export`. Types that describe a module's exported functions stay.
- **Unchanged:** the spread lookup (V5a-7) takes a bar's own time; the floor to the interval was the identity since
  ADR 0059.

## Consequences
- An indicator's line stays through a refresh, an older page or a length edit; on another symbol it is blank until
  its values arrive, as before.
- 1D and 5D can start a session earlier than before (an evening one for futures, forex and the extended hours).
- The first opening of the Planner and the Strategy tab waits for their chunk (milliseconds locally).
- No API, model or number changed; `schema.ts` is untouched.
