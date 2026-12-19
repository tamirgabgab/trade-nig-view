# ADR 0190 — The real portfolio's ledger

- Status: Accepted (2026-12-19)
- Round: XY12 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-19, before XY12)". No number of a
  computation moved: the Planner, the paper accounts and the journal are as they were. `app.db` goes to schema
  version 6 (AB3, ADR 0176). Amends CLAUDE.md §10.

## Context
Track D of Phase XY values the user's real holdings (XY13 to XY16). It needs a ledger first: the accounts, every
transaction, and the lots each account holds at their cost. The holdings live with an Israeli bank or broker, and
the plan's rule is that ChartLab never reaches one.

## What was checked first
- **The Planner's first in, first out.** No function returns each lot's cost. `capital_gains.first_in(units, sold)`
  gives the units each lot gives up, oldest first, and `tax_years` keeps the share `1 - t/u` of a lot's cost
  (its `pieces` and `remove`). `first_in` clips a sale larger than the lots without a word.
- **The dollar rate of a day.** The Bank of Israel's series (`official_usd_ils`), the last rate published on or
  before the day (`FxSeries.on`): a Saturday takes Friday's. Before the series' first day there is none.
- **Splits.** `BarService.yahoo_actions` returns Yahoo's splits (`Event("split", ex_date, new/old)`) without Alpaca,
  through Yahoo's breaker and backoff. Offline (no Yahoo provider) it raises `DataUnavailableError`.
- **The schema.** Version 5 on `main` (UT4's `inbox`); this round is version 6.
- **Brokers' files.** No official description of an Israeli bank's or broker's export was found (a web search found
  only a forum thread about Leumi's Excel button). Known from experience, not verified: Hebrew headers, Excel's
  Windows-1255 or UTF-8 with a BOM, numbers with thousands commas, dates day first, and a currency per row. The user
  will check a real file in the demo. `openpyxl` is not installed, so an Excel file is saved as CSV first.

## Decisions
- **The model** (`app/ledger/book.py`, pure). An account has a name, a kind (brokerage, study fund, provident fund,
  pension, cash) and a display currency. A transaction has its own currency (ILS or USD). The kinds:
  - opening lot (units, cost and buy date, no cash), buy, sell;
  - dividend (gross, and the tax withheld on the same row);
  - deposit, withdrawal, fee (the account's own), tax paid (below 0 a refund);
  - split (new units per old unit), conversion (`fx`: an amount, its commission, and the amount received in the
    other currency);
  - balance (a fund's value on a day, not a cash flow).

  A trade's gross total is stored. The form takes a price or a total (the total wins), and the commission is a field
  of the trade's row, added to a buy's cost and taken off a sell's proceeds (as the Planner, form 1325).
- **Order and lots.** Transactions play by day, then by kind (opening lot, split, cash in, buys, sells, the rest),
  then by id: a split moves a day's opening price, so it comes before that day's trades. A sell is checked against
  the units held before `first_in` takes them, and refused (`OversoldError`) when it is larger by more than a relative
  1e-9; each lot keeps the share of its cost the Planner keeps. A split multiplies every lot's units and keeps its
  cost. A symbol is held in one currency per account.
- **Shekels.** A lot's shekel cost is its cost times its buy day's Bank of Israel rate, kept in proportion as the lot
  shrinks; unknown (and said) when that day has no rate. A value date may be kept on a row; it does not enter the
  computation (the user's answer 10).
- **Checked before written.** Every write goes through the store's lock with a check that plays the ledger as the
  write would leave it (`LedgerStore.add`, `delete`, `undo_import`). A sell of more than held is a 422. A delete or an
  undo that would leave a later sell without its units is a 409 naming that transaction. A buy or a sell on a day its
  exchange was closed is kept with a warning: the XTAE calendar for a Tel Aviv symbol, the NYSE's for another symbol
  outside the universe.
- **The CSV import** (`app/ledger/csv_import.py`). No parser per broker: a mapping the user saves by name.
  - The mapping: a header per field; a value of the kind column per kind; day first or month first; the currency of
    rows without one; and whether shekel prices are in agorot.
  - The reader handles UTF-8 (with or without a BOM), UTF-16 with its BOM and Windows-1255. The delimiter is found by
    `csv.Sniffer`. The header row is the first with the most cells without a digit (headers are words; a data row's
    dates and numbers are not; a report's title is one cell); a blank header is named "Column n" and a repeated one
    "name (2)", so each column can be mapped. Numbers read with thousands commas, a decimal comma, `(x)` and `x-`, the
    minus sign and a currency sign or code beside them.
  - Amounts are read as their size (a bank writes a tax paid as negative and a broker as positive), so a tax refund is
    a value of the kind column the mapping sends to `tax_refund`: a tax of the amount below 0. A split and a
    conversion are entered in the form, not imported.
  - A file's row that leaves a saved transaction impossible (a sell before a saved sell that needs the units) is the
    row skipped, with the saved transaction named, and the rest of the file still imports.
  - The preview plays the rows on the ledger: an oversell row becomes a skipped row with its reason, and the rest are
    played again. The import saves the valid rows as one import (`import_id`), and its undo deletes them and its
    record in one transaction, so the tables are exactly as before. The file comes as base64 in JSON (no multipart
    upload), at most 2 MB and 5,000 rows. Its text is data.
- **Outside the universe.** A symbol outside the universe is allowed and marked "no bars" (the user's prices come
  with XY13). Splits are proposed (`GET /api/ledger/splits`) from Yahoo's list after each holding's oldest lot and
  confirmed as a split transaction.
- **Storage.** Schema version 6: `ledger_accounts`, `ledger_transactions` (an index on account and day),
  `ledger_imports` and `ledger_mappings`, with the fixture `app-v6.db` written through the API by
  `scripts/make_appdb_fixture.py`.
- **The API** (`/api/ledger`): accounts, transactions, holdings, the import's preview, commit and undo, mappings and
  splits. The models are named `Ledger*` so the other screens' OpenAPI names stay as they were.
- **The page.** Portfolio is a rail page (under More tabs until pinned; Alt+Shift+9; the palette's Open portfolio),
  marked **Real**. It shows the holdings (units, average cost and cost in the transaction's currency and in shekels),
  the cash by currency with each fund's newest balance, the transactions (each deleted with an Undo that adds it
  back), the imports (Undo import), Check splits, and the dialogs to add an account, add a transaction and import a
  CSV. It is not a start view. Every number goes through `format()`.
- **Safety and privacy** (CLAUDE.md §10's amendment).
  - `test_broker_safety.py` fails on a broker's or an Israeli bank's host, or on a broker library's import or
    dependency, anywhere in the code, the scripts, the skills or the dependency files, and tests its own matcher on
    bad samples. Alpaca's data hosts stay as ADR 0040 allows.
  - The same test fails on a credential field in the ledger's API, and when a Claude tool names a ledger endpoint
    or the chat's code imports a ledger module. The chat's screen context on this page is the view's name alone.

## Consequences
- XY13 builds values and returns on these lots and cash; XY15 taxes the sells with `capital_gains.taxable` on the same
  pieces.
- A bond fund's open outside its range stays dropped: the portfolio holds no bond fund (the user's answer 9), so
  ADR 0178's open item is closed.
- A broker's real file is still to be checked by the user; a format the reader misses is a change to the reader, not a
  parser per broker.
