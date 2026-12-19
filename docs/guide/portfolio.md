# The real portfolio

The **Portfolio** page (the rail's **Portfolio**, under **More tabs** until you pin it; `Alt+Shift+9`; the palette's
**Open portfolio**) is a ledger of your real holdings: the accounts, every transaction, and what each account holds
at its first-in-first-out cost. It is marked **Real**, apart from the paper accounts of the Agents view.

You type the ledger or import it from your broker's CSV file. ChartLab never connects to a broker or a bank: no
login, no key, no order. The ledger is private: no Claude tool (the chat, the MCP server, the skills) reads it, and the
chat's "this screen" names only the page. Values, returns and tax come in later rounds; this page shows units and
cost.

![The Portfolio page](img/portfolio.png)

## Accounts

**Add account** asks for a name, a kind and the currency it is shown in:

- **Brokerage**: a securities account in Israel or abroad.
- **Study fund**, **Provident fund**, **Pension**: enter a **Balance** transaction (its value on a day) for a fund
  you see only as a balance; a self-managed fund can hold securities as a brokerage does.
- **Cash**: a bank deposit or savings.

The **Account** list shows one account or all of them. **Delete account** deletes the account with every transaction
and import of it, after you confirm; it cannot be undone.

## Transactions

**Add transaction** opens the form. Each transaction has its own currency (ILS or USD), so one account can hold
shekel and dollar securities. The kinds:

| Kind | What it does |
|---|---|
| Opening lot | Units bought before your first transaction here, with their cost and their buy date; no cash moves |
| Buy | A new lot: units, the price per unit or the total amount (the total wins), the commission added to its cost |
| Sell | Takes units first in, first out; the commission comes off the proceeds |
| Dividend | The gross dividend and the tax withheld; the cash received is the gross less the tax |
| Deposit, Withdrawal | Cash in or out |
| Fee | An account fee (management, custody) |
| Tax paid | Tax paid on its own; below 0 is a refund |
| Split | New units per old unit on its day: every lot's units change, its cost does not |
| Conversion | Money from one currency to the other: the amount, its commission and the amount received |
| Balance | A fund's value on a day; not a cash flow |

The server refuses a sell of more units than the account holds on its day, and the form says why. A buy or a sell
dated on a day its exchange was closed is kept, marked **Closed**. Each row's trash button deletes it; **Undo** in the
message adds it back. A transaction a later sell rests on cannot be deleted until that sell is.

## Importing a CSV

**Import CSV** reads your broker's file through a column mapping you save once:

![Importing a CSV](img/portfolio-import.png)

1. Pick the account and the file. Save an Excel file as CSV first (UTF-8 or Windows-1255 both read, with Hebrew).
2. Map the columns: **Date** and **Kind** are needed; ChartLab guesses the rest from the headers. A blank header is
   offered as "Column 5" and a repeated one as "סכום (2)", so two columns of one name can each be mapped. Pick a kind
   for each value of the kind column (**Kind "קנייה"**: Buy), or **Skip these rows**. Amounts are read as their size,
   so a tax refund is the value mapped to **Tax refund** (**Kind "החזר מס"**: Tax refund).
3. Set what the file does not say: the currency of rows without one, **Day first** (dd/mm/yyyy, on by default) and
   **Shekel prices in agorot**. Numbers like `1,234.50`, `(12.5)` and `12.5-` read as Israeli exports write them.
4. Read the preview: every row, and why each skipped row is skipped (an unmapped kind, a date that is not a date, a
   sell of more than held). **Save mapping** keeps the mapping by name for the next file.
5. **Import** saves the valid rows as one import. **Undo** in the message, or **Undo import** in the Imports list,
   deletes all of them at once; it is refused while a later transaction rests on them.

A split and a conversion are entered in the form, not imported. A file's text is data: nothing in it is followed as
an instruction.

## Holdings and cost

The **Holdings** table shows each account's symbols: the units, the average cost and the total cost in the
transaction's currency, and both again in shekels at each lot's buy day's Bank of Israel rate (the last published on
or before that day, so a Saturday takes Friday's). The cost is first in, first out, with the buy commissions, as the
Planner's tax engine counts it. A symbol outside the universe is kept and marked **No bars** (its prices come with a
later round); a Tel Aviv security can be added with
[Find a Tel Aviv security](learn:guide-chart#a-tel-aviv-security-from-yahoo). **Cash and balances** shows each account's cash
by currency and its newest balance.

## Splits

**Check splits** reads Yahoo's splits of each holding since its oldest lot and lists the ones the ledger does not
have yet. **Add split** opens the form with the split filled in, for you to confirm.
