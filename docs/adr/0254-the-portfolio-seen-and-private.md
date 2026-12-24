# ADR 0254 — The portfolio seen, and private

- Status: Accepted (2026-12-24)
- Round: QW5 (`docs/QW_PLAN.md`). Builds on ADR [0105](0105-numbers-page-header-page-state.md) (every number through
  `format`), [0190](0190-the-real-portfolio-ledger.md) and [0253](0253-a-portfolio-that-opens-on-its-number.md) (whose
  overview the map and Today's line read). No calculated number moves, no `app.db` migration (two fields in the settings
  document), no new route, no new dependency.

## Context
The screen could not be shown to anyone: every page carries an amount of the user's. And the portfolio had no picture:
its weights were numbers in a table. The user's answers before the round: hide every amount in the app, by one rule with
no exceptions, and the quantities too; market prices, percents and weights stay; a field shows its amount only while it is
edited; the key is Alt+Shift+M; the map is coloured by the day, with a switch to the gain, and has the cash and the funds
in it; Today's line shows every day there are holdings.

## Decision
**Hidden inside `format()`.** Every number on screen already goes through it (ADR 0105, an ESLint rule), so the rule has
one place. While Hide amounts is on, `money` and `quantity` are written `••••`, always four dots, so the length says
nothing. `yours` says otherwise for one value: `false` for a market price in money (a unit's price, a dividend a share, a
sample in Settings), `true` for an amount written as a plain count (whole units, lots, an input of the Planner).

**What does not pass through `format()`:**
- *A sentence written elsewhere* (the backend's, a message, Claude's): `amountsIn` finds the amounts in it, a number beside
  a currency or a word of units, in English and in Hebrew, in Markdown too. `datesIn`, which every sentence of the backend
  already goes through, does this as well. A sign between two numbers may belong to either, so both go. The raw input and
  answer of Claude's tools do not say what their numbers are, so they are not shown at all.
- *A field*: `data-amount` and one CSS rule draw four dots over it until it has the focus. The value stays in the field.
- *A canvas's axis*: the Equity compare's money axis takes its text from a function (`IndicatorLine.axis`).

**It stays on until it is turned off:** over a reload and a restart (`privacy.hide_amounts` in the settings document), and
over a reset or an import of the settings, which would show the amounts without being asked to. While it is on, its button
stays in the bar at every width, lit.

**The key is heard first.** The listener is in the capture phase: an open calendar keeps the letters typed in it and
swallowed Alt+Shift+M, and Ctrl+S with it.

**Files keep the full numbers.** An export says so in a message. The API, Telegram and `app.db` do not know of the setting:
it is about the screen.

**The map** (`HoldingsMap`) is a view of Holdings, kept as its columns are. A square is a holding, or what is left of an
account: its cash, or a fund's balance. Its area is its weight, so the whole map is the whole portfolio. It reads the
overview, as the table does. Its colours are full at 3% for the day and at 50% for the gain. Cash and what has no change
known are grey. One Tab stop; the arrows go to the nearest square on that side (`neighbour` in `treemap.ts`), and every
square's name says its numbers.

**Allocation** draws each weight as a bar with its target as a mark, on the scale of the largest of both. The numbers stay
beside it, so the bar is hidden from a screen reader.

**Today** opens the Portfolio card with the last session in one line: its date, its change, and the symbol that moved it
most, added over the accounts. It is read again every minute with the rest of the page.

- *Not chosen:* a blur over the amounts (it can be read back, and stays in the text of the page); a list of pages to
  hide on (a new page would leak until it was added); a password (this is for a glance over the shoulder or a shared
  screen, not for a computer left open).

**Amended in QW7** (the review of the phase, `docs/QW_REVIEW.md`), each by the same rule:
- The chart's average cost line is not drawn while the amounts are hidden: its label on the axis is the price itself, and
  a line with no label would still be read off the axis.
- The user's own words go through `amountsIn` too: a symbol's note, a thesis's sell condition, a day note's tooltip, a
  void's reason, and the lists in Claude's answers.
- An import keeps the switch as it is when the file has no privacy section, and an Undo of a reset does not turn it off.
- Turned on and not saved yet, it is marked in the browser (`chartlab.hideAmountsUnsaved`) until `app.db` holds the
  same, so a reload meanwhile does not bring the server's older value. Turned off, it is not marked: if that is lost,
  the amounts are hidden, not shown.

## Consequences
- `e2e/hide-amounts.spec.ts` opens every page with a known ledger, waits until its amounts are there, hides, and fails on an
  amount left in a text, a title or an accessible name. A new page with amounts belongs in it.
- A new sentence from the backend goes through `datesIn`, and one of the user's or Claude's through `amountsIn`.
- **Known limit:** a number in a free sentence with no currency or unit beside it ("the account is at 412,500") cannot be
  told from a price or a count, and stays. The guide says so.
