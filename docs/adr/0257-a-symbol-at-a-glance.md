# ADR 0257 — A symbol at a glance, the market on every page, the interval typed

- Status: Accepted (2026-12-24)
- Round: QW6 (`docs/QW_PLAN.md`). Builds on ADR [0245](0245-one-name-one-menu-the-keys-and-a-window.md) (the marks a list puts on
  its symbols, for the symbol menu). No calculated number moves, no `app.db` migration (two fields in the settings
  document), no new route, no new dependency.

## Context
To know what a symbol in a list is doing, one had to chart it, and so lose the list. The pages have no chart, and nothing
on them said what the market does. And the chart's interval was a button for each, with no key. The user's answers before
the round: the card works in every list of symbols, after a rest of 0.4 s anywhere on the row, or by Alt+Q; the strip
holds up to four symbols of the user's choice, SPX, BTC and USDILS at first; both can be turned off.

## Decision
**One card, mounted once** (`QuickLook`). It listens on the window and finds the symbol by the marks the symbol menu
already has (`data-symbol-menu`, and the watchlist's `data-symbol`), so a new list has the card with no code of its own. A
row that marks two symbols (a pair) has a card only on the marks themselves.

- *A rest, not a pass:* every move of the mouse starts the 0.4 s again. Nothing is asked of the server before the card
  opens. A card that was closed by Esc or a press stays closed until the mouse leaves the row.
- *Read, never clicked:* the card has no button and the pointer passes through it, so it is never in the way of the row
  it covers a neighbour of. The browser's own tooltips of the row are put away while it is open.
- *Where it stands:* beside a table's row where there is room, else under or over it, always inside the window and never
  over its own row. A map's tile with no room on any side has it over it, at the window's edge.
- *What it says:* the name, the price and the day's change, the closes of the last three months, the next earnings,
  dividend or split in the three months ahead, and the user's note. "No known event" and not "no event": a source that
  failed looks the same from here.

**The strip takes what is free** (`MarketStrip`). It stands in the pages' top bar where the chart's tools are not, and
its container's width decides how many of its symbols show, whole or not at all: it never pushes a button of the bar. Its
₪/$ is the market's `ILS=X`, not the Bank of Israel's rate that the ledger and the taxes use. A symbol the app does not
know is not shown.

**The interval is typed in a field of its own** (`IntervalDialog`), opened by a comma, since the digits open the symbol
search. The key is read by its place too, so it works in a Hebrew layout. A number alone is minutes (`60` is 1h, `240` is
4h), a letter alone is one of it, and only `1m` and `1M` differ by the case. What does not exist, or is not there for this
symbol, is said beside the field and changes nothing.

- *Not chosen:* a card with buttons (it would have to catch the pointer, and cover the rows under it); a card on touch
  (there is no rest to wait for; the symbol menu is there); a strip that scrolls (what matters would be off the screen half
  the time).

## Consequences
- A new list of symbols marks them with `data-symbol-menu`, and has the menu and the card.
- A component mounted at the app's root is an item of its grid unless it is out of the flow: an empty one adds a row and
  a 1 px gap, which moved the chart (found by the snapshot's test).
- **Known limits:** for each symbol the card asks for its bars and its events once in five minutes, not once a session. A
  symbol that was never charted downloads its bars then, and the calendar goes on reading it once a day until the
  backend stops: a rest on many rows of a long list is a call to Yahoo or Alpaca for each.
