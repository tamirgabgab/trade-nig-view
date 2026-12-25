# ADR 0263 — Ctrl+K reaches everything and works sums out, and one action on several symbols

- Status: Accepted (2026-12-25)
- Round: WV3 (`docs/WV_PLAN.md`). Builds on the command palette (UX5) and on the symbol menu of every list (FL1, ADR
  [0245](0245-one-name-one-menu-the-keys-and-a-window.md)). One new route, `POST /api/alerts/batch`. No calculated number moves, no `app.db`
  migration, no new dependency.

## Context
The palette found commands, symbols, indicators and learn pages, but not a tab, a setting or anything the user had saved. A sum such as "100
shares of AAPL in shekels" needed another window. Every list opened one symbol at a time: to compare three or to set an alert on five was the
same work three or five times. The user's answers before the round are in `docs/WV_PLAN.md`.

## Decision
**One list of finds, in a fixed order.** `usePaletteFinds` adds tabs, the Portfolio's sections, every setting (from the index Settings' own search
uses) and what the user saved to the commands. `LATER_GROUPS` stand after everything the palette had, each ranked by itself and cut at ten, so
a broad word such as "risk" does not push the symbols and the actions down. Running a find uses the way there that exists: the address of a tab, Settings'
own jump, the layout's opening, the row a list scrolls to. The decision journal and the theses are not searched, and the dialog says nothing of
them.

**The calculator is a grammar, not code.** `calculator.ts` reads the text by a small written grammar into a tree and works the tree out. Nothing is
evaluated as a program, a text is 200 characters at most, and one the grammar does not cover is simply not a calculation, so the palette's search goes on as
before. A symbol is its last price in its own currency; an index and a rate are plain numbers. Dollars and shekels do not mix without a currency
asked for: the line says what to add. The result names the prices, the rate and their dates, as a number without its source is what Phase WV is
against. The rate is the source of Settings › Market data, read with the status that dialog already shows.

**A pick is a row, and an action is on symbols.** `useRowPicks` holds the ids of the rows picked in one list; the four lists give it their rows as they
are shown. A row that is filtered out or sorted away is not in the action, a symbol held in two accounts is in it once, and another list starts with
nothing. The hook sees the click first (capture), so Ctrl+click on the symbol's button picks the row and does not chart it, while a row's other
buttons keep their click. It is state of the list and not of the app: nothing is stored.

**The bar stands under the rows.** `PickBar` appears after the table and sticks to the bottom of what scrolls, so no row moves between the first
click and the second. The checkbox is laid over the start of the first cell for the same reason. In the watchlist, whose rows are one Tab stop, the
boxes are no Tab stops and `Ctrl+Space` picks the row.

**The alerts are created together or not at all.** `POST /api/alerts/batch` checks each one as `POST /api/alerts` does and then writes them; one that is
refused names its symbol and nothing is saved. Five requests could have stopped after the third. They are ordinary alerts, with the defaults of
Settings: a level from each one's price now (fixed at creation, and shown before it), a move from yesterday's close, or an indicator condition. Undo
deletes them.

**Compare replaces.** The chart's symbol stays and the picked ones take the place of the earlier lines, up to the three Compare has. The chart's own undo does not
hold compared symbols, so the message carries an Undo of its own.

- *Not chosen:* `Function` or an expression library for the sums (a text run as code, or a dependency for one line); the expression language of the
  alerts (it reads bars, not money); a selection kept in the app's store (it would outlive its list); a checkbox column (it takes width from a
  320 px panel all the time); a bar over the table (the rows would move under the pointer); a price alert on each side of the price in one go (two
  alerts a symbol eat into the hundred); a symbol taken out inside the alerts' dialog (let it go in the list).

## Consequences
- A new list gets the same picking from `useRowPicks`, `PickBox` and `PickBar`. WV4's wall of charts takes its symbols from there.
- A new tab, Portfolio section or setting is found with no code of its own.
- **Known limits:** picks are lost when the list is left. The levels of "% from the price now" come from the last price the app holds, which outside
  market hours is the last close; the dialog shows it. The calculator knows dollars and shekels only: a price in pounds is a plain error that says so.
