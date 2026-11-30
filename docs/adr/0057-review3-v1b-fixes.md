# ADR 0057 — Review 3, V1b fixes: a timed deposit on the exchange's date, whole months for a horizon

- Status: Accepted (2026-11-30)

## Context
Review 3's V1b round (`docs/REVIEW3.md`) read the Planner core: `app/planner`, `app/macro`, the synthetic symbols
and their routes. No number on the usual path was wrong. It found:
- **V1b-1:** a timed deposit bought at a price from before it.
- **V1b-4:** a horizon off by the day of the month.
- **Low:** gaps on rarer paths, a silent drop of deposits, and two weak tests.

The user decided (2026-11-30):
- **XIRR (V1b-8):** keep a year of 365.25 days.
- **The Bank of Israel rate (V1b-7):** keep holding it for up to a month in a window of history.
- **A bracket table (V1b-5):** the sensitivity's tax move shifts every bracket.
- **A horizon (V1b-4):** N months after the first day.
- **After the close (the code review's V1b-R1):** a timed deposit after the exchange's close buys at the next open.

## Decision
- **A timed deposit is bought on the exchange's date of its moment (V1b-1).**
  - **Before:** the bar was chosen by the deposit's date in the request's time zone. 23:00 on Monday in Honolulu
    is 04:00 on Tuesday in New York, and it bought at Monday's close, a price from before the deposit.
  - **Now:** `timed_fills` returns `buy_days`, the exchange's date of each timed deposit, or the next date when the
    moment is after that day's close. `run_market` buys on the first bar on or after it.
  - **After the close (the user's choice):** the next open, never a price from before the deposit. The rule was
    "1 after the close" (the day's close). The old code reached the next open for a night in Jerusalem only through
    the dates' mismatch, so one moment had two prices by the zone it was typed in.
  - **Where it applies:** an asset with a cash session. Futures and forex have none, and keep the deposit's date.
  - **Who it affects:**
    - a time zone west of the exchange (a night in Honolulu);
    - a deposit after the close on the exchange's own date (23:30 in Jerusalem on a US asset).
    - A night in Jerusalem (00:00 to 07:00) on a US asset still buys at the next open, as before.
  - **A first deposit on the day before its own:** Tokyo's morning is New York's afternoon. `run_market` now cuts
    the data from the earliest purchase day, not the earliest deposit day, so that bar is kept.
- **The USD/ILS rate only for a dollar asset (V1b-2).** A mix of shekel assets no longer fails when neither rate
  source can be loaded.
- **One basis for a sale (V1b-3).** `home.basis()` gives the indexed cost and the purchase day to both `run_home`
  and `explain.forced_sale`. The forced sale ignored an apartment owned before the plan. Only scenarios call it,
  and they never set those fields, so nothing changed for the user.
- **A horizon of N months (V1b-4).** Without an apartment:
  - **The term:** the whole months from the first deposit to the end. The day of the month counts: the 20th to the
    10th a year later is 12 months, where it was 13.
  - **A horizon of N months:** ends N months after the first day. It moved the end by N minus the term, so a cell of
    the win map labelled 12 months could cover 11.7.
  - **The whole term:** ends on the plan's own end.
  - **What changes:** the win map's cells and the time average's exit points, when the end's day of the month
    differs from the first deposit's. With an apartment nothing changes: the horizon moves the sale, as before.
- **The tax move shifts a bracket table (V1b-5).** Each bracket's rate moves by the same constant, held to 0..100 %,
  like the plain rate.
- **The Market tab warns when deposits are left out (V1b-6).** "Deposits on or after the end date are left out", as
  the scenario says.
- **Kept and documented:**
  - **V1b-7:** a monthly index describes its whole month, and the Bank of Israel rate moves only at its decisions
    (about eight a year). A window of history may hold either for up to a month past its data.
  - **V1b-8:** XIRR's year is 365.25 days, as everywhere in the planner. Excel takes 365. On Microsoft's published
    example ours reads 37.366 % against 37.336 %, and it reproduces Excel's 0.373362535 on Excel's year (a hand
    vector).
- **Stronger tests (V1b-9, V1b-10).**
  - **The market golden model:** prices each purchase at its bar's mid or close itself. It took the prices from the
    engine's lots, so a wrong fill price passed it.
  - **The mortgage property:** draws any grace shorter than the term. It drew 0 or 1 month only.

- **Kept from the code review (nits):**
  - **The whole term:** a horizon equal to the term is the plan itself and ends on its end. Any other horizon ends N
    months after the first day, so that one cell may be up to a month longer than N. The time average needs its
    last exit to be the plan.
  - **A bracket of 0 %:** the tax move shifts it too, as the user chose: "every bracket".

## Consequences
- **Mutations:** each fixed finding has a test that fails before its fix.
  - **The mid fill:** moving the mid to 0.51 of the bar fails 9 cases.
  - **The grace:** cutting the grace to one month fails the mortgage property.
- **No numeric result on the usual path changes.** What changes:
  - a timed deposit in a time zone west of the exchange, or after the exchange's close;
  - the horizons of a scenario without an apartment, when the days of the month differ;
  - the tax sensitivity of an apartment with a custom bracket table.
