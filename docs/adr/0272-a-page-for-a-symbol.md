# ADR 0272 — A page for a symbol

- Status: Accepted (2026-12-26)
- Round: WV7 (`docs/WV_PLAN.md`). Builds on the page for a day (ADR [0270](0270-a-page-for-a-day.md)), the wall (ADR
  [0267](0267-the-wall-of-charts.md)) and the theses (ADR [0242](0242-a-thesis-for-a-holding-and-rules-of-your-own.md)). One new endpoint, `GET /api/symbol-page`.
  No calculated number moves, no `app.db` migration, no new dependency.

## Context
What the app knows of one symbol is in seven places: the holding, its transactions and its thesis in the Portfolio, the decisions in the Journal, the
note on the chart, the alerts and watchers in the Alerts tab and the Watch board, the events in the Calendar and the headlines in the News tab. The
danger of a page that gathers them is a second version of each: a number computed again drifts from the one beside it. The user's answers before the
round are in `docs/WV_PLAN.md`.

## Decision
**The page computes nothing.** Every part reads the same answer as the screen it comes from and draws it by the same code: a holding's row and its total
are the Holdings table's own (`holdingRows`), the thesis has the Portfolio's own buttons (`ThesisActions`), the chart is the wall's, the next event is the quick
look's. A demo step compares the row with Portfolio › Holdings, and the line of a symbol sold in full with **What made the profit**, on the screen.

**A symbol is one symbol, however the ledger spells it.** A broker's file may say `SPX` or `aapl` where the chart has `^GSPC` and `AAPL`. The server
resolves every name in the ledger and the theses as the Holdings tab resolves a holding, and answers with the spellings (`names`). The page finds the
transactions, the thesis and the profit by them, and writes a new thesis under the ledger's own spelling.

**One endpoint for what no other answer holds:** the spellings, what fired on the symbol (filtered in the store, for a year of messages is more than the bell's list),
and the active watchers that cover it, those of a whole list or universe included. The rest is asked as the other screens ask it, so the answers are shared.

**The user's own comes first.** On the left what is held, the thesis and what was done; on the right the note, what watches it, the events and the headlines. The
paper accounts and the saved backtests are folded at the end, for they are not the user's money. A model account's row is marked and out of the total.

**The page always opens.** A symbol sold in full shows what it made (Decisions' line, over everything, in shekels) and its transactions; one never held says
**Not held** in a line. An empty part says so only once everything it rests on was read: a part that failed says that, and a sale dated ahead of its day, which the
holdings already count, is not told as one made.

**A replay is not told what came after.** The page of the symbol a bar replay runs on waits until the replay ends. The entries are off, and the page itself holds the
guard, so an address, Back or an arrow does not go around it. Other symbols open.

**A symbol is an address.** `#/symbol/BRK%2FB`, one history entry each, so Back goes to the symbol before. An address with none becomes the chart's
symbol's own. The arrows go over the open watchlist in its own order; at its ends, and for a symbol that is not in it, they stay and say why.

- *Not chosen:* the symbol's name in Holdings and on a day's page as an entry (the user's choice: it charts the symbol); editing a transaction on the page (Portfolio
  does); pausing or deleting a list's watcher from one symbol's page (it is every symbol's); one endpoint with everything, which would compute the ledger again.

## Consequences
- A paper account's fill on a daily bar is shown by its day, here, on a day's page and on Today: its time is that day's midnight in UTC, which was written as an
  hour nobody traded at, and in New York's time as the day before. `/api/today` and `/api/day` give each fill's interval for that.
- The endpoint holds what is personal, so it is not in Claude's catalogue (a test names it).
- The headlines are the News tab's list, the newest days that have any, and not every headline ever downloaded; the page says so.
- A place opened from a window (Change symbol, Ctrl+K) leaves the window's own history entry behind it, as everywhere in the app: Back returns to the symbol before,
  and the next Back stays there once.
