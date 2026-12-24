# ADR 0256 — A ledger that can be put right

- Status: Accepted (2026-12-24)
- Round: UI2 (`docs/UI_PLAN.md`). Amends ADR [0190](0190-the-real-portfolio-ledger.md) (the ledger) and
  [0242](0242-a-thesis-for-a-holding-and-rules-of-your-own.md) (what is said of a trade). `app.db` version 19. No calculated number moves, no new
  dependency, no new Claude tool.

## Context
A transaction typed wrong could only be deleted and typed again: it left its import, lost the words written on it and came
back to Today as new. The same file imported twice doubled the portfolio with no warning. An import filled Today with a line
a transaction, and the long tabs of the Portfolio had no way from one section to the next but the wheel.

## Decision
**A change is in place.** `PUT /ledger/transactions/{id}` takes the whole transaction, as the form that adds one sends it. The
whole ledger is checked with the changed row in it, as every write is, and a change that another transaction rests on is
refused with that transaction's name. The row keeps its id, its import and the moment it was added.

**What a file gave is kept.** `ledger_edits(txn_id, imported)` holds a row of an import as its file gave it, from its first
change until it is as the file gave it again. The API sends it as `as_imported`, which is also what marks the row **Edited**.
Undo of a delete sends it back with the import, so a row deleted and restored is the row it was: it has its import's date,
and Today does not tell of it as new.

**The words go with the trade.** What is said of a trade (`ledger_answers`) has the trade for its key: the account, the day,
the symbol and the side. When the change makes it another trade, its words are copied to the new key and leave the old one,
unless another transaction of that trade stays there. A trade that is already at the new key keeps its own words. Words left
there by a deleted trade are nobody's, and give way. The form sends only the words typed in it.

**Undo gives back both trades' words.** The answer to a change carries what was said until then of the trade it was and of the
one it is (`said`), and Undo sends it back (`restore`). Nothing else can: an edit into another trade's day drops the words of
the first for the words of the second. Words sent for any other trade than those two are not written.

**A row the ledger has is known, not refused.** A row of a file is **Already in the ledger** when a saved transaction has the
same account, day, kind, currency, symbol and numbers (`book.same`; not the note, nor the value date). Each saved one stands
for one row, so of two equal trades in the file and one in the ledger, one is new. An edited row stands first for what its file
gave, and only then, for a row nothing else stands for, for what it is now. A known row is left out unless the user marks it:
two equal trades in a day are real.

**One line an import in Today,** which opens to its transactions. What was typed by hand keeps a line of its own.

**One row of sections** (`SectionJumps`, over the row Strategy had, now `AnchorRow`) at the top of the five long tabs: Holdings,
Decisions, Income & tax, Stress and Risk. It is read from the headings on the page, so a section that is not drawn has no
button. A click marks its section until the user scrolls, since what loads above moves the page under it.

**Ready-made screens fill the form.** Four, each in the screener's own rows, to change and to run: near the year's high,
unusual volume, a dip in an uptrend, quiet before a move. They say where to look; none was tested as a rule that pays, and
the guide says so.

- *Not chosen:* a history of every edit (one step back answers a slip; the file's row answers the rest); refusing a known row
  (then a real second trade could not be saved); a fuzzy match on the day or the amount (it would hide a real trade); a gap
  with volume and a 50/200 cross among the screens; the tax withheld from a dividend typed as two fields (declined by the
  user, not to be offered again).

## Consequences
- A table in a box that scrolls by itself must set `--table-head-top: 0`, or its header stands over its first row under the
  row of sections. `e2e/portfolio.spec.ts` checks the five tabs.
- A new column of `ledger_transactions` goes into `_values`, `_txn` and `book.same` (if two rows that differ in it are two
  transactions). `ledger_edits.imported` is a JSON list in the order of the columns: a new one goes last, with a migration
  of the kept rows.
- A row of a file whose numbers the bank changed since is new, and is imported beside the old one.
