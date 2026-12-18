# ADR 0178 — Tel Aviv ETFs and bond funds as symbols, and their unpriced days

- Status: Accepted (2026-12-17)
- Round: AB4 (`docs/AB_PLAN.md`); the user's answers are in "Answers (2026-12-17, before AB4)". Builds on E0's
  Tel Aviv shares (agorot read in shekels) and ADR 0045 (the Data quality tab).

## Context
XY12 to XY15 value holdings from the bars, and a Tel Aviv fund was not a symbol. Yahoo serves the funds, in agorot,
from 2019-08 (Tel-Gov from 2023-02). Measured from this session before any code:
- Yahoo's daily answer has no NaN row and no priced day without volume: a day with no price is a missing row.
- Yahoo has no Sunday bar of any Tel Aviv symbol before 2026-01-05 (314 days since 2019-08, `TEVA.TA` too); otherwise
  its days are XTAE's sessions exactly. This is most of the "about 18% unpriced" AB_PLAN expected.
- A fund's open is often outside its high-low range (Yahoo gives TASE's base price), and `validate_bars` drops such
  a bar: 849 of 1,486 on `HRL-F4.TA`. The Tel Aviv shares and indices already in the universe have none.
- `sessions("tase")` has no holidays: XTAE did not build in `exchange-calendars` 4.13.3; it builds in 4.13.4, whose
  NYSE calendar is identical (same schedule hash). `sessions("tase")` also feeds the calendar indicator and the
  backtest's session hours.

## Decision
- **Ten funds** in `config/universe.toml`, group "Tel Aviv funds" (answer 1: `TCH-F91.TA` left out): `type = "etf"`,
  TASE, ILS, Jerusalem, TASE's hours. The unit is the existing `in_agorot` (a `.TA` that is not an index): no second
  conversion. The two bond funds trade near 4 shekels in hundredths of an agora, so they show 4 decimals
  (`decimals = 4`, the symbol's tick); the ETFs trade in whole agorot and keep 2.
- **A watchlist "Tel Aviv funds"** seeded once at start, as Sectors is (answer 2): deleted, it does not come back;
  the group is left out of the unsaved Default as the sector groups are. `seed_sectors` and `seed_funds` share one
  `_seed_once`.
- **No change to `validate_bars`** (answer 3): a bar with its open outside the range is dropped, as before.
- **The count:** `trading_calendar.open_days(info)` is the NYSE's sessions or XTAE's (`exchange-calendars` 4.13.4,
  answer 4), None for a calendar with no known holidays; `unpriced_days(open, bar_days)` counts the open days from
  the first bar's day (or the calendar's first) to the last bar's, and those with no bar. `BarService.series_status`
  gives both for the daily series only, `GET /api/data-quality` as `open_days` and `unpriced_days` (null
  elsewhere). The Data quality tab's Daily line says "N of M open days have no bar (no price, none carried over)"
  (answer 5: one number, no mark on the chart). XTAE serves this count only: `sessions("tase")` is unchanged, so no
  existing number moves.
- **`check_universe.py`** checks the bars as ChartLab keeps them (after `validate_bars`), notes the bars dropped and
  the unpriced days, and goes on after a symbol that fails.
- **Fixtures** (answer 7): Yahoo's raw answer per fund, 2025-12-01 to 2026-10-09 (the switch, holidays, the known
  day), recorded from this session in `backend/tests/fixtures/tase_funds`. The unit is checked against Bizportal's
  published close of KSM ETF TA-125 (security 1146356) on 2026-10-07, 38,440 agorot (answer 8). The E2E universe has
  a synthetic `HRL-F4.TA` near 4 shekels, on the same 0.0001 grid, with one Tel Aviv day in five unpriced, from its
  own generator after the others (their CSVs unchanged).
- Out: finding a Tel Aviv security by Yahoo's search and adding it to the universe (answer 6).

## Consequences
- A gap stays a gap through the provider, the cache, 1W and 1M, an indicator and a backtest (`tests/api/
  test_tase_funds.py` on the recorded bars).
- The count of a Tel Aviv share reads about a fifth of its days before 2026 as unpriced: Yahoo's Sundays. The guide
  says so; the card gives one number (answer 5).
- A bond fund keeps fewer than half its days (the dropped opens): `HRL-F4.TA` 637 bars since 2019-08. A later round
  may revisit answer 3 if the holdings need them.
- `exchange-calendars` is pinned at `>=4.13.4`.
- The benchmark param offers every universe symbol, so the funds join its options; the earlier rounds' registry
  snapshots read it without them (`tests/snapshots.without_xy5`), and LP9's watchlist snapshot without the seeded
  list. The E2E universe's twelfth symbol joins the agent's universe run (`test_agent`) and the golden tests' data.

## Since (AB5, 2026-12-18)
- The final list, checked from the session against Yahoo on 2026-12-18 (answer 2 before AB5): all ten funds pass;
  `scripts/check_universe.py` asks from 1970-01-02, since a coin's 1970-01-01 is yfinance's "no start".
- A bond fund's open outside its range stays dropped; it is decided again before XY12, by whether the real
  portfolio holds a bond fund (answer 1 before AB5). "Find a Tel Aviv security" is a round of Phase XY, XY11b
  (answer 3). ADR 0176 (AB3) is the other `app.db`-side ADR of the phase.
