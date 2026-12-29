# ADR 0296 — Today as a home page

- Status: Accepted (2026-12-30)
- Round: DH6 of Phase DH ([DH_PLAN.md](../DH_PLAN.md)). Builds on ADR 0192 (Today), 0150 (the calendar), 0244 (the goals), 0253 (the portfolio's headline), 0254 (Hide amounts) and 0292
  (the daily values kept). No change of `app.db`, no new dependency.

## Context
Today said what changed since the last look, and nothing of what there is: with a quiet night it was almost empty, and the portfolio's value, the near dates and the goals were three
other pages.

The user chose (2026-12-30): the app still opens on the chart; the portfolio's chart opens on the value in shekels, with the growth beside the index a click away; the events are of
what is held and of the market, not of every watchlist; and what is comes before what is new.

## Decisions
- **Three cards of what is**, always shown: Portfolio (the headline's own value and last session, and Performance's own days in a small chart over 1M, 1Y or All), Coming up, and Goals (the
  Goals tab's odds by history). None computes a number of its own. The growth is 100 on the first day shown; over All it is the tab's.
- **Coming up is part of `/api/today`** (`upcoming`): the market's events and the real accounts' symbols for 14 days, by the same reader as the calendar (`read_calendar`). A Model
  portfolio holds nothing. A symbol not read today is asked of the calendar's background refresh, as Income & tax does; nothing downloads in the request.
- **What is not known is said**: symbols still being read, holdings that no source reads, and kinds whose published dates do not cover the 14 days.
- **An event is on the page once**: the Calendar card keeps the watchlists' events that Coming up does not have.
- **Customize** hides and orders the ten cards, kept in the settings document (`general.today`), so in every window and in the backup. A card that a document does not name yet goes last. A
  tick and arrows, with no drag: the keys do all of it.
- **A hidden card silences nothing.** Alerts go where they went, and data problems keep one line above the cards.
- **The goals are read after the page** and every 10 minutes: their 2,000 worlds are drawn at each read.

## Not done
- Dragging, sizes, several layouts, and cards of the net worth, the allocation or the income.
- The start-up page is not changed: Settings › General has Today as a choice.

## The review
Five findings, each mended with a test that fails without it:
- A transaction typed ahead took the chart to days that have not come, and the month was counted back from there.
- A page left open kept yesterday's goals.
- A held US ticker that is not in the app's list was left out of Coming up, in silence.
- The events past the eighth were on no page when their symbol is in no watchlist: they open in the card.
- At the top or the bottom of the list the arrow was disabled under the focus, and Esc no longer closed the dialog. The rail's list in Settings had the same.

Performance's growth chart is an index, so Hide amounts now leaves it as it is.
