# ADR 0192 — Today

- Status: Accepted (2026-12-19)
- Round: UT5 (`docs/UT_PLAN.md`); the user's answers are in "Answers (2026-12-19, before UT5)". No number of a
  computation moved, and `app.db`'s schema is unchanged.

## Context
What changed in the user's own things since the last look was on eight pages: the alerts and watchers that fired,
the paper accounts' runs and fills, the journal's closed decisions, the calendar, the agent's proposals, the data's
failures, the watchlists' moves and the real portfolio. The notification centre (ADR 0189) keeps events, but it
does not show the accounts, the journal or the portfolio, and it has no "since the last look".

## Decisions
- **Where** (the user's answer): a page of the rail, **Open today**, first in its Pages group and pinned by default
  before Calendar; `Ctrl+K` › **Open today** and `#/today`. Not in the view switch. `VIEW_ORDER` gains `today`; the
  `Alt+Shift+digit` hotkeys keep the first nine views.
- **Start view** (the user's answer): Today is an option of Settings › General › Start-up view; the default is
  unchanged.
- **The blocks** (the user's answer: the seven planned and Portfolio): What fired, Paper accounts, Journal,
  Calendar (today and tomorrow), Proposals, Data problems, Movers (the 8 largest moves of every watchlist's
  symbols) and Portfolio (the ledger's transactions added since, and the 8 holdings that moved most). Each has a
  count, rows that open where the item lives (a side panel tab opens on the chart first) and the page with the rest.
- **The boundary** (the user's answer): it moves only on **Mark all as seen**, to the response's `now`. It is the
  settings document's `general.today_seen` (UTC s, null at first), so every window and a reload agree with no
  migration; until the first mark, Today looks a day back. The backend is stateless: the page sends `since`.
- **One read, nothing new computed:** `GET /api/today?since=` gathers what the other stores hold, from the caches
  (nothing downloads). The fired messages are the inbox's alert, watcher and follow-up kinds after the boundary,
  every one of them (`Inbox.since`, not the bell's 200 newest; UT9). The inbox is their record: its Clear all
  (which says so) and its days (Settings › Notifications) drop them from Today too.
  and a failed backup is a data problem. An account's fills and the run it compares its equity with are chosen by
  when the journal wrote them (`wall`), not by their bar, so a late run of an old bar is still news. The journal's
  outcomes are its outcome rows written after the boundary, a voided decision left out. Data problems are the
  backfill rows' errors exactly as Data quality shows them (a series no longer wanted is left out) and the
  corporate actions' failed checks. Quotes are keyed by the name asked (a ledger symbol as typed), and a holding's
  move is in its quote's currency. The page reads again every minute.
- **Not a Claude tool:** the response carries the ledger, which no tool reads until XY16's switch (ADR 0190); a test
  fails if the catalogue lists it.

## Consequences
- The journal writes outcomes when `GET /journal` asks, so a decision closed while the Trade plan was never opened
  shows in Journal only after it is.
- The movers come from every watchlist, because the list the chart's watchlist shows is the browser's only.
