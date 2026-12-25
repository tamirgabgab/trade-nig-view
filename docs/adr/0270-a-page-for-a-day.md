# ADR 0270 — A page for a day

- Status: Accepted (2026-12-25)
- Round: WV6 (`docs/WV_PLAN.md`). Builds on the portfolio's days (ADR [0268](0268-the-portfolios-days-and-the-way-to-its-value.md)), Today
  (ADR [0192](0192-today.md)) and the notification centre (ADR [0189](0189-the-notification-centre.md)). Two new endpoints, `GET /api/day` and
  `GET /api/ledger/day`; settings version 7. No calculated number moves, no `app.db` migration, no new dependency.

## Context
Today shows what changed since the last look, and a day that is gone can be put together only from five places: a square of the portfolio, the
chart, the notification centre, the Journal and the News tab. The danger of a page that puts them together is telling a day with what
was known only later. The user's answers before the round are in `docs/WV_PLAN.md`.

## Decision
**The day's amount is its square's.** `/ledger/day` reads the same value, flows and return as Performance, cut at the end of the day, for the account
and the currency the Portfolio shows. The two pages share one choice (`portfolioScopeStore`, kept for the session), so a change on one is a change on the
other, and Back returns to the year that was open.

**What moved it adds up to it, by one engine.** The causes are Decisions' own `contributions` over one day, so a holding's line has its dividends
and commissions in it. In shekels the dollar's move is taken out of every line and stands alone: a holding that did not move does not look as if
it did. A cause's share is its amount over the same base as the day's return, so the shares add up to the return as the amounts add up to the amount; a
test holds both on random ledgers. A holding's own move is shown only when it has a bar of that very day.

**A decision stands as it was recorded.** How it ended, and a note or a void written on a later day, are not beside it: they are in **Known later**,
folded at the end with their dates and a count. A decision that ended on the day is told on the day; an end the Journal has not joined yet is
joined as the Journal joins it, and not stored: the page writes nothing.

**A day belongs to the exchange.** An alert goes to the session of its symbol, and a headline after the close to the next one, as the News tab counts.
The arrows go to the nearest day with a session, a transaction, a decision or a note. A day ahead is refused.

**What is missing is said.** Before the oldest message that is stored, **What fired** says **Not kept** and not that nothing fired. The message, not the
setting, decides: the setting may have changed since. The movers are of today's watchlists, for the lists of that day are not kept, and the page
says so and how many of them have a bar. A symbol with no bar is left out, never shown with the bar before it. The movers show percents only: a split
after the day rescales its closes, and not their ratio. The headlines name the symbols whose news was never downloaded.

**Messages are kept for a year.** Thirty days would leave most of the days empty. The default is 365, the most the setting allows, and a saved 30 becomes
365 once (settings version 7); any other number the user chose stays. A year is more than the bell's list of 200, so the server filters the list by kind,
and the bell says when older messages are kept.

**The day is in the address.** `#/day/2026-11-19` uses the tab part of the address and one history entry a day, so Back goes to the day looked at before. An
impossible date opens today.

- *Not chosen:* a date typed in Ctrl+K and the menu of a candle (the user's choice); the watchlists as they were (never kept); prices beside the
  movers; one endpoint for both parts, which would read the ledger again for a change of currency and mix what is personal with what is not.

## Consequences
- Both endpoints hold what is personal (the ledger, the decisions, the notes), so neither is in Claude's catalogue.
- Messages already deleted do not come back: the days before the oldest one stay **Not kept**.
- The day in progress is read again every minute, and its page says **so far**.
