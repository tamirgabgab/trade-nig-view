# ADR 0164 — Phase LP's review and close (LP11)

- Status: Accepted
- Date: 2026-12-13
- Round: LP11, the close of Phase LP ([LP_PLAN.md](../LP_PLAN.md), [LP_REVIEW.md](../LP_REVIEW.md))

## Context

LP11 read Phase LP's ten rounds (LP1 to LP10) together: one `code-review` at `high` over `db3cbbaa..0108e529` (the
QB and NT commits in the range left out), then three focused passes on the seams one round's review cannot see
(LP2 × LP8, LP6 × LP8, LP5 × LP7, LP9 × LP8), duplication across rounds and conventions that drifted. Before LP11
the user answered (LP_PLAN, "Answers (2026-12-13, before LP11)"): a finding that changes a number is fixed here with
an ADR (1), all of them, reported at the end (1a); one that would move a value pinned by a `test_*_unchanged`
snapshot or a golden model goes to LP12 (1b); a learn page for the higher interval, the lessons' worked example in
the decision journal's page, pages for pairs, the screener and the events calendar (2-4); one demo path in the
order of the screens (5); an entry section in Getting started (6); a script the user runs on real data (7).

## Decision

- **Every finding that changes a number was fixed, none moved a pinned one** (so nothing went to LP12): every
  snapshot (`test_lp6` to `test_lp10_unchanged`, `test_alerts_before_lp5`) and every golden test stayed green
  unchanged. The numbers that do move are pairs' only: the session end of an NYSE pair on a half day, the closed
  bar of a coin-led pair, a journal decision on a spread that later fell to zero (closed again), and fewer rearm
  rings on a line at or below zero; and the next event chip's days between midnight and 07:00 in Israel.
- **A pair's calendar.** `SymbolInfo.calendar` (`always`, `nyse`, `tase`, `weekdays`; optional, left out of the JSON
  when null, so `openapi.json` only adds) holds a pair's first leg's calendar, set on `PairDefinition` when the pair
  is saved; `calendar_for` reads it first. Pairs saved before LP11 take it once at start-up
  (`fill_pair_calendars`); one whose first leg left the universe keeps Monday to Friday.
- **`never_closes` beside `always_open`.** `always_open` stays `type == "crypto"`: it decides the live feed, the
  seconds and the data, and a pair's data and live price are its legs'. `never_closes` (a coin, or a pair whose
  calendar is `always`) decides sessions and calendars: the trading day, the session flags and close times of the
  backtester, the alerts' closed bar. The frontend's `neverCloses` does the same for the market status, the
  countdown and the session breaks. The round's own review caught the first fix, which tied the two together.
- **A move alert's refusal** reads yesterday's close only: refused when it is at or below zero, a spread's older bar
  below zero no reason; noted ("Not checked") if it gets there later, without taking the first price.
- **A refusal's numbers are exact.** A parameter's limit and value in a refusal are written as given, grouped
  (`<= 5,000, got 5,001`; `<= 10, got 10.000001`): a refusal is no screen number, and rounded to 2 decimals a value
  just past a limit read as the limit itself.
- **The learn pages of Phase LP** (`events-calendar`, `higher-interval`, `screener`, `synthetic-symbols`;
  `test_learn_pages.LP_PAGES`) share one template: What it answers, Formula, Defaults, Worked example, How to read
  it, Limits, Where it comes from. Every number in a worked example is computed again by
  `test_lp_learn_examples.py`; the decision journal's page gains the lessons' worked example.
- **Real data:** `scripts/lp_real_run.py` runs the watchlists' calendar for 90 days and two screens on the trading
  universe through the API and saves `data/lp-real-run.txt`.

## Consequences

- Phase LP is closed; LP_REVIEW keeps the register (LP-1 to LP-16 fixed, LP-K1 to LP-K10 kept with the reason).
- A new LP learn page fails `test_learn_pages` unless it is listed in `LP_PAGES` and follows the template.
- A new place that asks whether a symbol's market closes reads `never_closes` (sessions) or `always_open` (data),
  never `type == "crypto"`.
- NT1's two findings (a send failing at the proxy is not retried; the gap message counts from the gap's start) are
  left to Phase NT.
