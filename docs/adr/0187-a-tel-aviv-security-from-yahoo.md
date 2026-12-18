# ADR 0187 — Find a Tel Aviv security by Yahoo's search and add it to the universe

- Status: Accepted (2026-12-18)
- Round: XY11b (`docs/XY_PLAN.md`). The user's answers are in "Answers (2026-12-18, before XY11b)". Builds on
  ADR 0178 (AB4's Tel Aviv funds, `in_agorot`, the unpriced days), ADR 0176 (AB3's schema versions) and the
  synthetic symbols (LP7, a symbol defined at run time and resolved after the curated universe).

## Context
XY12 to XY15 value holdings from the bars. A Tel Aviv security the user holds may not be in the universe, which
was a fixed file (`config/universe.toml`; AB4 added ten funds to it by hand).

## What was checked first
Checked from the session against Yahoo's search (`query2.finance.yahoo.com/v1/finance/search`, the call
`yfinance.Search` 1.8.0 makes):
- **What the search finds.** An English name or ticker finds Tel Aviv securities (`Elbit`, `Harel Sal`,
  `Tel Bond`, `KSM-F74`). A TASE security number (`1146356`, KSM ETF TA-125) finds nothing, and neither does
  Hebrew.
- **What the results hold.** They mix other exchanges (`ESLT` on Nasdaq, Frankfurt's `EB2.F`) and Tel Aviv
  indices (`765.TA`, `INDEX`).
- **The unit.** `Ticker.get_history_metadata()` gives it: `ILA` (agorot) for a share or an ETF, `ILS` for an
  index.
- **The decimals.** `priceHint` is 2 for every one of them, the bond fund `HRL-F4.TA` included, though the
  universe shows that fund with 4. The closes tell the two apart: the shares and `KSM-F74.TA` close in whole
  agorot, while the bond funds `HRL-F4.TA` and `MTF-F115.TA` close in fractions of an agora.

## Decision
- **The search** (`GET /api/symbols/tase`): one request to Yahoo, on an explicit Search only, through the
  provider's token bucket. Only a result on TLV, of type EQUITY or ETF, whose symbol ends in `.TA`, is kept.
  The name drops the fund manager's prefix (`Harel Index Funds Ltd. - Harel Sal Tel-Bond 60` becomes `Harel Sal
  Tel-Bond 60`). A result already in the universe is marked `known` and opened, not added. Yahoo's answer is
  data: a quote that does not parse is skipped.
- **The preview** (`GET /api/symbols/tase/{symbol}`): what adding the symbol would give. It reads the symbol's
  metadata and its daily bars from Yahoo, without caching them, and checks the bars with `validate_bars`, as
  `check_universe.py` does. It returns:
  - the symbol's `SymbolInfo` with its decimals;
  - the first and last bar, and the number of bars kept;
  - the bars dropped (an open outside its range: still dropped, answer 8);
  - Tel Aviv's open days and those with no bar (`unpriced_days`, AB4's count).

  A 422 refuses anything else, including a `.TA` quoted in ILS. An empty answer from yfinance (it swallows a
  failed request) is Yahoo failing, a 503. `in_agorot` divides every `.TA` that is not an
  index by 100, so such a share would read a hundred times too small.
- **The decimals:** 2 when every close of the last 250 is whole agorot, else 4.
- **Adding** (`POST /api/symbols/added`, `{symbol}`): the server runs the preview again. The stored symbol is
  the one it checked, never the client's copy. A symbol already in the universe is a 409.
  - The `SymbolInfo` is built on a fixed template: group "Added", exchange TASE, ILS, Asia/Jerusalem, and TASE's
    hours (`09:59-17:14`, Friday `10:00-14:00`).
  - It is stored whole in `app.db`: schema version 4, document table `added_symbols`, fixture `app-v4.db`, at
    most 100 symbols. A start reads it with no network call.
- **How the universe sees it.** `Universe.with_extra(synthetic, added)` resolves and searches the added symbols
  after the curated ones and before the synthetic ones.
  - `Universe.symbols` stays the curated list. Every whole-universe run reads it (the universe screener,
    Relations, Ranking, the benchmark's options from the file, the Default watchlist), so no existing result
    moves (answer 5).
  - `Universe.downloaded()` is the curated list plus the added symbols. The backfill reads it at each step, so a
    symbol added after the start is downloaded too.
  - A stored symbol that the universe file came to hold is served from the file, once.
- **Removing** (`DELETE /api/symbols/added/{symbol}`) is a 409 naming the uses while a watchlist, an alert, its
  drawings, a paper agent, a pair or a shuffled copy holds the symbol (answer 7). The check runs under the
  store's lock. The interface also refuses while the symbol is open or compared on the chart. The bars stay in
  `bars.db`, and the backfill skips a removed symbol it was asked for.
- **The scripts** (the intraday collector, `scripts/backfill`) build their universe with the added symbols too
  (`script_universe`), so a watchlist's added symbol is collected and backfilled outside the app.
- **`OFFLINE=1`:** the search and the metadata read recorded answers (`<fixtures>/tase/search.json` and
  `details.json`), and the bars come from the fixtures. A query that was not recorded finds nothing. With Yahoo
  out of the providers, the search is a 503.
- **The interface.** The symbol search's footer has **Find a Tel Aviv security…**. It opens a dialog with the
  search box, **Search Yahoo**, the results and a card for the picked one. The card shows its facts, a watchlist
  to join (the shown one, or None) and **Add**, which opens the symbol on the chart. Undo in the toast takes the
  symbol out of the list and the universe. On an added symbol the footer offers **Remove**, with an Undo that
  adds it again.

## Consequences
- XY12's ledger can hold a Tel Aviv security outside the curated file, valued from its own bars.
- A bond fund keeps dropping the bars whose open lies outside the range. The card counts them, and the change is
  still decided before XY12.
- Recordings for the tests: `backend/tests/fixtures/tase` (Yahoo's answers and `ESLT.TA`'s raw bars, recorded
  2026-12-18) and AB4's fund bars. The E2E data has `e2e/data/tase` and a synthetic `ESLT.TA` from its own
  generator, after the others (their CSVs unchanged).
- The removal check does not look at layouts, saved runs or symbol notes. A layout on a removed symbol behaves
  as one on a deleted synthetic symbol does.
