# ADR 0267 — The wall: every symbol of a list as a small chart

- Status: Accepted (2026-12-25)
- Round: WV4 (`docs/WV_PLAN.md`). Builds on the period returns of Sectors (ADR
  [0067](0067-sector-returns-and-relative-strength.md)) and on WV3's picks (ADR [0263](0263-everything-from-the-palette-and-several-symbols-at-once.md)). One new route, `GET /api/wall`. No
  calculated number moves, no `app.db` migration, no new dependency.

## Context
The chart shows one symbol, or four in the grid. To look over a watchlist of fifty, the user opened them one by one, or read a 20-close
sparkline in a table. The user's answers before the round are in `docs/WV_PLAN.md`: a page of its own that any list opens, three sizes,
daily bars, each card filling itself with a button for one scale.

## Decision
**One request for a screen of cards.** `GET /api/wall?symbols=&range=&points=` answers each symbol's history over the range in the order
asked, from the cache only: a symbol with no bars yet is `pending` and asked of the backfill queue, and one with none coming says so, so a bad
symbol never fails the others. A card asks for its chart when it is on the screen or within 300 px of it; the cards that come up together share one
request (`askTogether`, 10 ms). A list of 200 costs a screen's worth: 0.11 s of the server for 30 cards, against 0.7 s for all of them.

**The numbers of the whole list are apart from the drawings.** A sort by the change over the range and one common scale need every symbol, also those
never scrolled to. They ask the same route with `points=false`, only while one of them is on. Reading them from the cards seen so far would move
the order and the scale under the user while scrolling.

**The change is the period return Sectors shows:** from the last close at or before the calendar day that many months back, with dividends reinvested.
A younger symbol has no change and gives the day it starts on: +40% since April is not a year's return beside others that are. The drawing is
scaled so its last price is the quote's own; the card's change is worked from the price it shows, live where it streams, so its two numbers
always agree. The order uses the polled prices, so a trade never moves a card from under the pointer.

**A long line keeps its extremes.** 5Y is 1,260 closes on a card 300 px wide: every k-th close is sent, and always the first, the last, the
lowest and the highest. 1M and 3M are candles, all of them.

**The cards are SVG, not chart engines.** Two hundred `ChartEngine`s are two hundred canvases with their own axes and listeners, for a picture that is only
looked at. `WallDrawing` is at most four paths a card, taken out of the page when the card leaves the screen; the card itself stays, with its
numbers. Whoever wants the axis clicks, and has the chart.

**The average cost never stretches a card.** It is a line inside the card's prices, or an arrow at the edge it is beyond. It is joined in the page from the
ledger the Portfolio reads (every real account, by units), in the currency of the bars or not at all, and Hide amounts takes it off with its
words. `GET /api/wall` knows nothing of the ledger.

**A list is named, not copied.** The wall keeps where its list comes from (a watchlist, the holdings, the screener's result, a market's movers), so it follows
the list; only rows picked by hand, and a table of holdings with a Model portfolio's among them (in no list of their own), are kept as symbols. The screener's result moved from its page to its store for that. The choices are kept
in the browser, as the look of a page and not a setting.

- *Not chosen:* a mode of the grid of charts (four engines, each with its own symbol and bars); a tab of the side panel (three cards wide at best); a
  request per card (30 at once, over the browser's six connections); one request for the whole list (0.7 s before the first card, and most of it never seen);
  a virtual list (the cards are of one height and light; what is dear is the drawing, and that is left out); minute bars (thirty downloads of what Yahoo
  keeps for 60 days); the marks of earnings, alerts and notes on a card (the user's answer).

## Consequences
- A list that wants a wall adds a `WallButton` with its source.
- `usePolledOverview` gives the markets' overview with no live price, for what must not be put in order anew at each trade.
- **Known limits:** a list is cut at its first 200 symbols, and the page says so. The average cost is not adjusted for dividends and the chart is, so on a
  long range they are not of one kind; the guide says it. A pair can be at or below zero, by its price or by its adjusted one: it is
  drawn as it is, with no change, it does not stretch the common scale, and on that scale its card says why it is empty.
