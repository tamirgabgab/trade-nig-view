# Phase LP — the combined review (LP11)

- Date: 2026-12-13. Range: `db3cbbaa..0108e529`, the 96 commits of LP1 to LP10 (the QB and NT commits in the
  same range left out). ADR 0164.
- How: one `code-review` at `high` over the range, then three focused passes on what a round's own review cannot
  see: LP8 against LP2, LP5, LP6 and LP9; LP5 against LP7 with the calendar and the journal; duplication across the
  rounds, conventions that drifted, and the guide against the screen. Every finding below was reproduced before it
  was fixed, and every fix has a test that failed before it.
- The user's answers before LP11 (`LP_PLAN.md`): a finding that changes a number is fixed here with an ADR (answer
  1), all of them, reported at the end (1a); one that would move a value pinned by a `test_*_unchanged` snapshot or
  a golden model goes to LP12 instead (1b). **None did:** every snapshot (`test_lp6` to `test_lp10_unchanged`,
  `test_alerts_before_lp5`) and every golden test stayed green unchanged.

## Fixed

| # | Finding | Rounds | A number moves? | Commit |
|---|---|---|---|---|
| LP-1 | A pair kept Monday-to-Friday whatever its first leg: a crypto pair "closed" at 16:00 UTC (so an alert or a backtest read an unfinished day as closed), and an NYSE pair missed the half days' early close. `SymbolInfo.calendar` (new, optional, left out of the JSON for every other symbol) holds the first leg's calendar, set when the pair is saved; pairs saved before take it once at start. Sessions and calendars read `never_closes` (a coin, or a pair led by one), and so do the chart's market status, countdown and session breaks; `always_open` stays a coin's, since a pair's data and live price are its legs' (the round's own review caught the first fix, which tied the two and lost a coin-led pair's live minutes) | LP7 × LP5, the backtester, the chart | Yes, pairs only: the session end on a half day, the closed bar of a crypto pair | `9ec6f90a`, `571b5a12`, `07c66c98`, `018a4138`, `3e3f6e14` |
| LP-2 | A journal decision on a spread turned back to Open when the spread later fell to zero or below (its bars were read as positive only); an R needs no positive price | LP7 × LP3/LP4 (DT13) | Yes, pairs only: such a decision is closed again, in DT13's scores and LP4's lessons | `5018ad0d` |
| LP-3 | A rearm alert on a line at or below zero (a spread's) turned its band over and rang on every crossing; the band now uses $\lvert level\rvert$. A level of exactly 0 has no band (it re-arms once back across zero): documented in the guide and the learn page | LP5 × LP7 | Yes, spreads only: fewer rings; every line above zero exactly as before | `5de10812`, `533015c3` |
| LP-4 | A % move alert on a spread at or below zero was saved and never checked, with nothing said. Refused at creation when yesterday's close is at or below zero (not for an older bar below zero: the first fix read the last 10 bars as positive only), and noted ("Not checked: …") if it gets there later, without taking its first price, so a move made meanwhile stays silent that day | LP7 × DT7 | No | `bc7870a0`, `fa7647a3` |
| LP-5 | A longer interval's marker (`ma_cross`, `var_bands`) was drawn again on the chart's first loaded bar when that bar was mid-session | LP8 | No (a marker) | `ae17a54a` |
| LP-6 | Save as template carried the interval a layout saved for an indicator that can no longer take one, so the save was a 422 with no way to clear it | LP6 × LP8 | No | `fe98e68b` |
| LP-7 | The next event's chip counted days by the display's clock (Jerusalem), not the exchange's day the event is dated in: between midnight and 07:00 in Israel, "tomorrow" read "today" | LP2 | Yes: the chip's days, at those hours | `cb84f326` |
| LP-8 | An empty dollar rate (nothing read yet) gave an IndexError, a 500 on a shekel/dollar pair's chart and quote | LP7 | No | `7b7e7cd3` |
| LP-9 | One split row of Alpaca's without both rates positive lost every dividend and split of the symbol, retried each hour | LP1 | No | `2a844918` |
| LP-10 | A drawing alert's bars were kept for every first anchor the drawing ever had: a backend running for days grew | LP5 | No | `7564c8da` |
| LP-11 | The screener's "too young" counts were raw (`1260`), its stale dates ISO; now through `fmt` and DD/MM/YYYY | LP9 | Text only | `4e98800e`, `1216624e` |
| LP-12 | A parameter's limit in a refusal used `:g` (`got 10.1235`, `1.23457e+06`), and now reaches templates and screens; the limit and the value are now written exactly, grouped (`<= 5,000, got 5,001`; `<= 10, got 10.000001`). A refusal is no screen number: rounded to 2 decimals, a value just past a limit read as the limit itself | LP6, LP9 | Text only | `ef2ae7ae`, `02863d30` |
| LP-13 | Renaming a screen to a taken name said "It was changed meanwhile"; it now says the name is taken, without a request, and from the server's 409 when another window took it meanwhile | LP9 | No | `0f9b07f3`, `639d1377` |
| LP-14 | Export left the saved screens out silently when they could not be read (the templates had a word) | LP9 | No | `09e41283` |
| LP-15 | The guide's pattern for every "Download CSV" button matched any future one, so an undocumented file could not fail `guide-coverage`; it names today's twelve files | LP10 | No | `0ed966be` |
| LP-16 | The screener reads dividend-adjusted prices and nothing said so; the guide and the learn page now do | LP9 | No (documented) | `0ed966be` |

**The round's own review.** `code-review` at `high` on LP11's commits (`0108e529..83165f12`) found nine: the
`always_open` overload (LP-1), the pairs saved before LP11 filled only when typed again (LP-1), the coin-led pair
on the chart (LP-1), the exact limits (LP-12), the Move refusal and its arming (LP-4), the rename from another
window (LP-13), the level of 0 (LP-3), and `lp_real_run` leaving a timed-out screen running (`67ef2de6`). All fixed
with a test that failed first, except the level of 0 (documented) and the script (no test: the user's machine).

## Kept, with the reason

| # | Finding | Why it stays |
|---|---|---|
| LP-K1 | A screen import is refused whole when one screen fails today's checks, where a template comes back with its problems | ADR 0161 decided it: "a save and an import are checked alike (422)" |
| LP-K2 | Save screen replaces a screen of the same name with an Undo toast; Save as template asks first | ADR 0161 ("a name that exists is replaced, with Undo") and ADR 0156 (answer 8); the guide documents both |
| LP-K3 | The screener's column label shows an indicator's first number and the ones off their default ("MACD 12"); the legend shows them all ("MACD 12 26 9") | `indicator_label`'s stated rule (short headers); the key beside it in the CSV is exact |
| LP-K4 | Different problem codes for the same situation (an unknown indicator: 404 in a screen, 422 in a template; a taken name: `revision_conflict` against `tag_name_taken`) | Renaming a code is an API change, and `openapi.json` takes additions only; recorded for a later round |
| LP-K5 | A price alert's level must be above 0, so a spread's zero line takes a drawing alert, not a price alert | Relaxing `PriceRule.level` changes the API's schema (not an addition); a horizontal line's alert covers it |
| LP-K6 | The calendar page marks today in the display's zone | ADR 0150 ("today marked, in the display zone"); the chip (LP-7) counts from the exchange's day |
| LP-K7 | A journal decision on a symbol gone from the universe: the lessons read New York, the CSV leaves `exchange_tz` empty | The CSV writes no zone it does not know; the lessons need one to place an hour |
| LP-K8 | Three components in a file of another (`EventButton`, `AddTag`, `EditTags`) | The same pattern stands in 18 older files; not a bug |
| LP-K9 | The screener's indicator list leaves out `pivots` by id, not by its `display_shift` | The indicators' list carries no `display_shift` (it is the compute's); one indicator has it |
| LP-K10 | An intraday longer bar ends at its nominal end (New York's 13:30 4h block reaches the next session) | ADR 0160's known limit: changing `align_context` would move existing backtests |

## Outside Phase LP (reported, not fixed here)

- NT1 (Telegram): a send that fails with `httpx.ProxyError` before the request leaves is marked unconfirmed and not
  retried; the "back after a gap" message counts firings from the gap's start, not the restart. For Phase NT.
- The CI of `0108e529` was red on NT1's two tests: `test_telegram_safety` did not let the E2E specs name the host
  they check on screen, and `test_telegram`'s setup test wrote its `.env` in Windows' text mode. Both fixed in LP11
  (`9d1f685b`, `e344fecd`), with the safety test still refusing any other host or Bot API method in `frontend/e2e`.
