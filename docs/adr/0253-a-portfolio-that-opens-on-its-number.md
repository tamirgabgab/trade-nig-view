# ADR 0253 — A portfolio that opens on its number

- Status: Accepted (2026-12-24)
- Round: QW4 (`docs/QW_PLAN.md`). Amends ADR [0190](0190-the-real-portfolio-ledger.md) (the page) and
  [0191](0191-the-portfolio-value-and-returns.md) (whose daily value it reads). One new route; no existing number
  moves, no `app.db` migration (the columns and the sort are in the settings document), no new dependency.

## Context
The Portfolio page opened on a table of costs. Its value was two tabs away, the day's change existed nowhere but in
Today, for each holding alone and in its own currency, and nothing added up. The user's answers before the round: the
day's change is the last session's, with that day's trades from their own price and the dollar inside it; both gains
stand side by side, since the start and on what is held; a weight is of the whole portfolio, cash and funds in it; the
headline follows the account chosen.

## Decision
**One function for the day.** `app/ledger/day.py` reads the daily value of `performance.values`, and nothing else computes
a day's change of the portfolio: the headline and Holdings use it now, the map and Today's line in QW5.
- A holding is measured over **its own** last session: from the close before its last one to its last one. New York and
  Tel Aviv do not close together, and a common day would show 0 for one of them.
- Money put in or taken out in the session is subtracted, as in the time-weighted return, so units bought today count from
  their own price and a dividend is not a loss. `performance.split` parts the change into the prices' and the dollar's.
- What is left of an account is its cash, which moves with the dollar's rate, or a fund's value, on the day of its
  basket's newest close: two markets in a basket need not have traded the day before. A typed balance corrects the value:
  its gap from the estimate is not the day's doing.
- A holding with a typed price, or whose close is older than the newest by more than `STALE_DAYS`, had no session. It adds
  nothing and is named in the tooltip.
- The percent is of what was there before and what came in, `V(t0) + max(F, 0)`, a day of the time-weighted return.

**One route for the face.** `GET /api/ledger/overview` answers with the headline of every real account together and of each
account, and with each holding's price, day, value, weight and gain. All come from one reading of the ledger and the
bars, so the rows and the headline cannot disagree. Since the start is Performance's own `period`. With dollars held and
no Bank of Israel rate it refuses with a reason: a dollar at one shekel would be a wrong number that looks right. A Model
portfolio is in no total, so its dollars leave out itself alone.

**The headline above the tabs, the account below them.** The account's list and its buttons moved into the tabs that
follow it (Holdings, Performance, Decisions). The other tabs were always of every real account, and the list beside them
said otherwise. The headline names what it is of.

**Reading, refused and empty are three things.** Each tab has a skeleton while it reads, its error, and its empty
sentence. What waits is decided by `isFetched` and not by `isPending`: a failed query goes back to pending when something
that reads it mounts, so a gate on `isPending` unmounts and mounts its children for ever, a request each time.

**The table.** Eight columns at first; costs, lots and the tax if sold are in the Columns menu, and the tax is asked for
only while it shows. The watchlist's menu and sorting header became shared components (`ColumnsMenu`, `SortHead`,
`columns.ts`). The total leaves a Model portfolio out when every account shows.

**A date is written by the setting everywhere on the page.** The backend's sentences keep ISO dates and `datesIn` rewrites
them on screen, so the API and the exports do not change.

- *Not chosen:* a calendar day's change (0 on a weekend and before the open); one row for a symbol held in two accounts
  (its lots and its tax are each account's); the employer's shares in the headline (they are in no account; Net worth
  adds them); a start tab for the Portfolio in Settings (nobody asked).

## Consequences
- `#/portfolio/<tab>`: `PAGE_TABS` has the Portfolio's tabs, and a tab's name in the address has no "&".
- Every tab loads with a layout shift under 0.1 (0.23 to 0.25 before), which `e2e/quick-wins.spec.ts` measures.
- `/ledger/overview` is personal as the ledger is: no Claude tool reads it.
- The reason beside a chart's scale names its subject (`EquityChart`'s `subject`).
