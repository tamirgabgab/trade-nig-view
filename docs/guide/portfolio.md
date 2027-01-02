# The real portfolio

The **Portfolio** page (after the views on every page; on the chart, the rail's **Open portfolio**; `Alt+Shift+9`; the
palette's **Open portfolio**) is a ledger of your real holdings: the accounts, every transaction, and what each account holds
at its first-in-first-out cost. It is marked **Real**, apart from the paper accounts of the Agents view.

You type the ledger or import it from your broker's CSV file. ChartLab never connects to a broker or a bank: no
login, no key, no order. The ledger is private: Claude reads it only after you turn on **Let Claude read my real
portfolio** ([Settings › Keys & privacy](learn:guide-settings#keys-privacy), off at first), the skills never, and the
chat's "this screen" names only the page. The **Holdings** tab shows units and cost; the **Performance** tab the
value by day and the returns; **Allocation** the weights against your targets and a rebalancing plan; **Risk** the
rules you set, the US assets, the idle cash and the value at risk; **Stress** what a crisis would do to your holdings;
**Income & tax** the dividends and the capital-gains tax by year; **Net worth** the portfolio with an apartment and its
mortgage; **Goals** the odds that it reaches an amount by a day.

![The Portfolio page](img/portfolio.png)

## The headline

Four numbers stand above every tab, and with them the days of the closes they use. On **Holdings** and **Performance** they
are large, in shekels and percent. On the other tabs they are one line, the value in shekels and the rest in percent, so
the tab starts higher; point at one for its shekels:

- **Value**: the holdings and the cash today, in shekels at the newest Bank of Israel rate. Your
  [employer's shares](#shares-from-your-employer) are not in it; [Net worth](#net-worth) adds them.
- **Day's change**: what the last session made, with its day (on a weekend, Friday's or Thursday's). Each holding is
  measured from its close before that session. What you bought or sold in it counts from its own price, and a dividend
  on the day it came in. The dollar's move is inside the number: point at it for the part the prices made, the part the
  dollar made, and the holdings with no session to count (a price you typed, no close, or a fund with no basket). A new
  balance you type is not the day's change.
- **Gain since the start**: the profit since your first transaction, sold holdings and dividends in it, with the
  time-weighted return ([Value and returns](#value-and-returns)'s **Since start**).
- **Gain on what is held**: today's value less the cost of what you hold now, of its cost.

The headline follows the account picked in **Account**, on the **Holdings**, **Performance** and **Decisions** tabs. The
other tabs are always of every real account together, so there the list is not shown and the headline says **All
accounts** (**Every real account** when you also have a Model portfolio, which is never in it).

**What is said of the numbers** (a holding with no price, a close or a dollar rate that is old, a fund counted by its
basket) stands once under the headline, in orange, for every tab. A tab adds only what is its own. On Holdings,
Performance and Decisions with one account picked, it is that account's.

Each tab has its own address (`#/portfolio/income-tax`): Back returns to the tab before, and a tab can be bookmarked or
opened in a second window.

The long tabs (**Holdings**, **Decisions**, **Risk**, **Stress**, **Income & tax**) have a row of their sections under the
tabs. It stays at the top while you scroll, marks the section in view, and a click goes to a section. A section with
nothing to show is not in the row.

To show the page to someone without its amounts, press [**Hide
amounts**](learn:guide-chart#the-right-end-of-the-toolbar) (`Alt+Shift+M`): the percents and the weights stay.

## The tables in a file, or in Excel

Nine tables have two buttons at the right of their heading: **Holdings**, **Employer's shares**, **Cash and balances** and
**Transactions** (Holdings), the table of **Allocation**, **Each sale** (Decisions), and **Dividends received**, **Dividends
expected** and **Tax by year** (Income & tax).

- **Download CSV** saves the table [as a file Excel opens](learn:guide-chart#csv-files).
- **Copy for Excel** puts it on the clipboard: click a cell of an open sheet and press `Ctrl+V`.

Both have the rows on screen in their order (a filter of Transactions, a sort of Holdings), a column for each value with
the API's English name, and every number at full precision. They are of your own money, so mind where they go: while
**Hide amounts** is on they still have the full numbers, and the message after a copy says so. The phone has neither.

## Where a number comes from

Click a number with `Alt` held, and a small window opens beside it with what the number was computed from. While `Alt` is held,
the pointer turns into a question mark over a number that has an explanation.

![Where the portfolio's value comes from](img/explain.png)

- **The line under the number** says how its parts make it: "Units × Close × Dollar rate", "Value − Cost", "The sum of 12 rows".
- **A part in blue** has parts of its own: click it to go a step down, and **Back** to return. The last step is a source: your
  transaction, a provider's close, the Bank of Israel's rate, a balance or a price you typed, a setting.
- **The arrow beside a source** opens it: a transaction's day (a transaction dated ahead has none yet: its holding), a price's chart, the
  setting an assumption of the tax comes from.
- **In orange**, what is wrong with a source: a close or a rate that is old, a price you typed, a holding counted at its cost
  because it has no price. A line at the end says what is not in the number.
- **A long sum** shows its five largest rows and one line for all the others, so the rows always add up; **Show all** opens it.
- **Copy** copies the step at full precision, a row a part, to paste into Excel. The screen shows two decimals as everywhere, and
  the calculation is at full precision. While your amounts are hidden, they are hidden here too and **Copy** is off.

`Esc` or a click outside closes the window.

**Explain mode**, for the keys and for a touch screen: press `Alt+W` (or pick it in `Ctrl+K`), and each of these numbers is a button:
tap it, or go to it with `Tab` and press `Enter`. `Esc` or **Turn off** ends it.

The numbers that have an explanation:

- the headline's four numbers and their percents, on every tab;
- each number of a row of **Holdings** (but the count of lots) and of its totals, here and on a [symbol's
  page](learn:guide-chart#the-page-of-a-symbol);
- **Net worth**'s portfolio, its tax, its fees and **If all were sold today**;
- the portfolio's line on **Today**;
- what a day made and its percent, at the top of [the page of a day](learn:guide-chart#a-day);
- a symbol's price, its change and its percent: in the watchlist, on the card under it and on the symbol's page. During a bar
  replay, not those of its symbol: they are today's.

The explanation is made by the code that computes the number, and is not shown if it makes another one. A percent the tax law makes of
an income is said in words: the steps are its inputs. Claude does not read any of it.

## Accounts

**Add account** asks for a name, a kind and the currency it is shown in:

- **Brokerage**: a securities account in Israel or abroad.
- **Study fund**, **Provident fund**, **Investment provident fund**, **Pension**: enter a **Balance** transaction (its
  value on a day) for a fund you see only as a balance, and give it a basket to move it between balances; a
  self-managed fund can hold securities as a brokerage does.
- **Cash**: a bank deposit or savings.
- **Model portfolio**: a theoretical portfolio with no real money: a starting balance and a basket. It is never in
  the real total.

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
| Interest | Interest on cash: the gross and the tax withheld. It has no symbol, and a bond's coupon is not told apart from it |
| Deposit, Withdrawal | Cash in or out |
| Fee | An account fee (management, custody) |
| Tax paid | Tax paid on its own; below 0 is a refund |
| Split | New units per old unit on its day: every lot's units change, its cost does not |
| Conversion | Money from one currency to the other: the amount, its commission and the amount received |
| Balance | A fund's value on a day; not a cash flow |

The server refuses a sell of more units than the account holds on its day, and the form says why. A buy or a sell
dated on a day its exchange was closed is kept, marked **Closed**. Each row's trash button deletes it; **Undo** in the
message adds it back. A transaction a later sell rests on cannot be deleted until that sell is.

**The pencil** at a row's end opens the same form with the transaction in it: change any field, its account and kind too,
and **Save changes**. **Undo** in the message puts it back as it was. The words you wrote beside a trade move with it. A
change that leaves another transaction impossible, such as fewer units bought than were sold later, is refused, and the
form names that transaction. A row that came from a CSV stays part of its import and is marked **Edited**: **Undo import**
deletes it with the others.

**Symbol** and **Kind**, above the list, show only the transactions of one symbol, one kind, or both; **Show all** takes
them off. A long list has a row for each year with how many transactions it holds: the newest is open, a click opens or
closes another, and while the list is filtered every year with a match is open.

A buy or a sell in a real account can also have your words beside it, and is saved without them just the same:

- **Write why you buy** the symbol: its [thesis](#theses), when it has none yet.
- **Your rules it breaks**, as you type: each of [your own rules](#my-rules) this trade breaks, with a line for **Why**.
- **Is this the reason?** for a sell of a symbol whose thesis says what would make you sell it: **Yes**, **No** or **Skip**.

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
   sell of more than held). A long file shows its first 200 rows; **Show all 512 rows** under them shows the rest.
   **Save mapping** keeps the mapping by name for the next file.
   Until the preview of a changed mapping is here, **Import** waits for it.
   A row the ledger has already, from an earlier file or typed by hand, is marked **Already in the ledger** and is not
   imported: the same account, day, kind, symbol, currency and numbers. Two like it in the file and one in the ledger
   leave one to import. If it is another one just like it, mark its box (**Import line 2 too**). A row you edited after
   its import is still known by what the file said.
5. **Import** saves the valid rows as one import. **Undo** in the message, or **Undo import** in the Imports list,
   deletes all of them at once; it is refused while a later transaction rests on them.

A split and a conversion are entered in the form, not imported. A file's text is data: nothing in it is followed as
an instruction.

## Holdings and cost

The **Holdings** table has a row for each symbol of each account: the units, the last close (**Price**), the **Day**'s
change, the value, its **Weight** in the whole portfolio (cash and funds in it), and the gain in shekels and in percent.
**Total** adds the rows up, without a Model portfolio's when every account shows. **Account** is a column when you have
more than one.

- A click on a header sorts by it, a second click turns it over and a third returns to the ledger's order. **Day** sorts
  by its shekels.
- `Ctrl`+click rows, or tick their boxes, for [one action on several symbols](learn:guide-chart#several-symbols):
  compare them, add them to a watchlist or create alerts.
- **Wall** shows the holdings as small charts with your average cost on each, on [the wall](learn:guide-chart#the-wall). With a
  Model portfolio's in the table, its symbols are there too, as they were when you clicked.
- The button at the table's corner, **Holdings columns**, picks the columns. The costs, the lots and the tax if sold are
  off at first. **Reset columns** puts the first ones back. The columns and the sort are kept.
- **Average cost** and **Cost** are in the transaction's currency, and again in shekels at each lot's buy day's Bank of
  Israel rate (the last published on or before that day, so a Saturday takes Friday's). The cost is first in, first out,
  with the buy commissions, as the Planner's tax engine counts it.

**Table** and **Map** change the view, and the one you pick is kept. The **Map** draws every holding as a square as large
as its value, so its share of the area is its weight; the cash and the funds are squares too.

![The holdings as a map, coloured by the day's change](img/portfolio-map.png)

- **Day's change** and **Gain** pick the colour, in your colours for gains and losses: the last session (the strongest
  colour at 3%) or the gain on what is held (at 50%). A grey square has no change to show: cash, a fund with no basket, a
  holding with no close.
- A click opens the holding's chart, as in the table. From the keyboard the map is one `Tab` stop: the arrows go to the
  square beside, and `Enter` opens it. Every number of it is in the table.
- What is too small to draw, or below zero (an account in debt), is named under the map.

A click on a symbol charts it, and a right-click opens [its
menu](learn:guide-chart#the-symbol-menu). A symbol outside the universe is kept and marked **No bars**; its **Prices** button
gives it [your own prices](#your-own-prices). A Tel Aviv security can be added with
[Find a Tel Aviv security](learn:guide-chart#a-tel-aviv-security-from-yahoo). **Cash and balances** shows each account's cash
by currency and its newest balance.

**Tax if sold (₪)** is what selling that holding alone today, at the last close, would add to this year's tax; below 0
it is what its loss would save. It has no total: one holding's loss is set against another's gain, so selling everything
is not the rows added up ([Net worth](#net-worth) has it).

A dash means the number is not known: a holding with no close yet has no day's change, a lot with no shekel cost has no
gain, and a Model portfolio has nothing real to sell.

### Ledger health

**Ledger health**, one line at the top of the **Holdings** tab, says how many things make the other numbers wrong. A click
on it opens the list, each with the button that fixes it:

- **Type a price**: a holding with no price at all, which counts at its cost, or a price of your own typed more than 90
  days ago (Settings › Portfolio).
- **Open data quality**: a symbol whose last close is more than 7 days old.
- **Add split**: a split Yahoo has and the account does not, within a week of its day and with no trade between the two.
  The daily check reads them ([Risk](#risk)); **Check splits** reads them now.
- **Show the shares**: a split Yahoo has since you saved your [employer's shares](#shares-from-your-employer), whose units may
  not count it.
- **Add deposit**: an account's cash below 0, so a deposit or a conversion was not typed.
- **Add balance**: a fund whose last balance is more than 90 days old.

### Shares from your employer

RSU grants and ESPP purchases are held with a trustee and appear in no broker's file, so they have a table of their own
under the holdings and are in no account; once saved they are shown with no account too.

![The employer's shares](img/portfolio-employer.png)

- **Add a grant or a purchase**: an **RSU grant** (its day, units and how it vests) or an **ESPP purchase** (its day,
  units and the price you paid for a unit). The symbol must be one ChartLab knows. Type units and prices as they count
  today, after any split. **Units sold so far** come off the oldest ones.
- A split after you saved one is warned of until you say it is counted: press **Edit**, correct the units, the price and
  what was sold if they changed, and tick **They count every split up to today**.
- **Fill from the Equity tab** proposes the grants and the purchases your plan in the
  [Planner](learn:guide-planner#equity) would have given by today. Tick the ones that are right and press **Add**. They are
  computed from that form, so check them against the trustee's statement, and **Edit** what differs.
- A row shows what vested and is **Held**, its value, what is **Not vested**, the **Next vest**, and the day the **24
  months end**: from then on the rise above the price at the grant is a capital gain, by section 102.
- Under the table: the tax if you sold all of it today and what would be left. The part that counts as work income is
  taxed on top of this year's income in [Settings › Tax](learn:guide-settings#tax); with none typed, at the top rate. A loss
  the rest of the portfolio would leave is set against the shares' capital gain, as in one sale of everything. The
  track, the months and **Cost linked to** (the dollar or the CPI) are Settings › Equity's. It is an estimate, not tax advice.
- What has not vested is lost if you leave, so it is in no total.

The shares are also in [the exposure](#exposure-to-your-employer), in [Net worth](#net-worth), and in [Stress](#stress) and a
[goal](#goals) when you ask for them. Claude does not read them or the goals, also with **Let Claude read my real
portfolio** on.

### Theses

Why you bought each symbol, in your words. Written before the price moves, it is what you can hold yourself to later.

![The theses](img/portfolio-theses.png)

- The table has every symbol held in a real account, with **None written** beside those without one, and the theses of
  symbols you do not hold. **Write** adds one; **Write a thesis of another symbol** is for one you have not bought yet.
- A thesis has **Why I buy it**, **What would make me sell** (optional) and the day to **Look at it again on**: a year on
  unless you pick another (Settings › Portfolio).
- **Edit** writes a new version. The earlier ones stay, each with its day, under the dialog's **earlier versions**.
  **After the buy** marks a thesis first written after the first buy.
- On its day, [Today](learn:guide-chart#today) asks whether it still holds. **Still holds** keeps the text and asks again
  after the same time; an edit does too. The trash button deletes a thesis with its earlier versions.

What would make you sell is shown when you [simulate a sale](#simulating-a-sale) or type one. Claude does not read the theses,
the rules or the reasons, also with **Let Claude read my real portfolio** on.

## Simulating a sale

**Simulate sale** in a holding's row, or **Simulate a sale of** the symbol in the chart's right-click menu while a real
account holds it, shows what a sale would leave. Nothing is sold and nothing is saved.

![The sale simulator](img/portfolio-sale.png)

- **Units** starts at the whole holding. **Money I need** takes the shekels wanted after the fee and the tax, and finds
  the fewest units that leave them (whole units; a coin and a fractional holding in ten-thousandths).
- **Price** is the last close, with its day, unless you type one. **Account** appears when more than one holds it.
- **What stays**, today beside January: the proceeds, the fee (the account's [Fees & tax](#fees-and-tax)), the tax the
  sale adds and what is left. The tax is the year's with the sale less the year's without it, so your earlier sales, the
  loss carried in and the rules of [Settings › Tax](learn:guide-settings#tax) are all in it. It opens into its parts when
  it has more than one: the gains, dividend tax a used loss no longer returns, and the surtax.
- **A loss that saves tax** reads **saves** and is not in what stays: it lowers another sale's tax or comes back with
  the year's return, not with this sale's money.
- **January** is the same sale at the same price, dollar rate and index in the next tax year, with this year's unused
  loss carried and no dividends assumed.
- **Lots sold** lists each lot, first in, first out, with its taxable shekels.
- **What you wrote** of the symbol ([its thesis](#theses)) and [your rules](#my-rules) that selling it today breaks are at
  the top.
- **Loss at risk** appears when the symbol was bought near the sale, with the tax if that loss is refused
  ([The year-end list](#the-year-end-list)).
- **The same money from each holding** (with **Money I need**): the units, the fee and the tax each holding would take
  for the same amount, in the ledger's order. It is a list to read, not a recommendation.

A lot with no shekel cost (dollars bought before the Bank of Israel's first rate) has no known tax: the sale then shows
its proceeds and fee alone, and **Money I need** asks for units instead.

It is an estimate, not tax advice; **Not computed** lists what it leaves out.

## Splits

**Check splits** reads Yahoo's splits of each symbol since its first trade and lists the ones the ledger does not
have yet. **Add split** opens the form with the split filled in, for you to confirm. A split after you sold everything
is listed too: it changes no units, but Yahoo's closes before it are in its terms, so without it the days you held the
security are worth a fraction of what they were (or a multiple, after a reverse split). A split since you saved your
[employer's shares](#shares-from-your-employer) is listed in words: their units are yours to correct there.

## Value and returns

The **Performance** tab shows the account picked in **Account**, or every real account together (a Model portfolio
is never in it), in **ILS** or **USD** (**Currency**; each day at that day's Bank of Israel rate). The formulas, with
a worked example: [The real portfolio's returns](learn:portfolio-returns).

![The Performance tab](img/portfolio-performance.png)

- **Chart**: **Value** is the value each day against the money **Put in** (the deposits less the withdrawals);
  **Growth** is 100 grown by the time-weighted return against the **Benchmark** (S&P 500 Total Return at first; type
  any symbol and press Enter). A price index such as TA125 has no dividends in it, and the tab says so.
- The value: each holding's units times its close (dividends come in as cash), plus the cash. A holding with no bar
  yet counts at its cost until its first bar; a close more than a week old is carried. Both are listed above the
  chart; two carried prices or more are one line, which a click opens (so on every tab of the Portfolio). A split missing from the ledger makes the days before it wrong: **Check splits** on the Holdings tab.
- **Deepest falls**: how far the portfolio is now from its peak, and its five deepest falls, the deepest first: the
  day of the peak, the lowest day, the day it was back at the peak (or "not yet"), the depth, and the days down, back
  and in all. They are falls of **Growth**, so money you took out is not a fall. The column of the **Benchmark** is what
  it did from the same peak's day to the same lowest day: whether you fell with the market or alone.
- **Day by day**: a year of squares, a column a week, each coloured by that day's time-weighted return, so a deposit
  or a withdrawal colours nothing. Green is up and red is down, full at 2%. Hover a square for its day, its percent and
  its amount; click it, or type a date in **Open a day**, for [the page of that day](learn:guide-chart#a-day) and what
  moved it. Under the squares stands each month's return, and below them the days up and down and the best and the
  worst day. **Year** (at the top, when there is more than one) goes to an earlier year. A framed square is a day you
  typed a fund's balance: it can hold the gain of months, so it is never the best or the worst. Weekends show only when
  one of them moved. The **Day's change** at the top of the page counts each holding from its own last session, so it can differ
  from the last square.

![The days of a year, one of them with a fund's balance](img/portfolio-days.png)

- **Returns by period**: since the start, the year to date and the last year. **Time-weighted** leaves the deposits
  out (what the investments made); **Money-weighted** is the yearly rate of your own flows (what your money made, its
  timing in). A period of more than a year is shown a year too. **Profit** is in the view's currency; in shekels it is
  split into **From the prices** and **From the dollar** (the dollar's move on what you held in dollars), which add up
  to it.
- **Balances**: each balance against the value just before it. In a fund it is **The new value** (the basket's
  estimate is replaced, and the gap is that day's return); in an account with securities it is **A check** that the
  ledger is complete.

## Decisions

The **Decisions** tab asks whether what you chose did better than leaving your money alone, for the account picked in
**Account** or for every real account. It looks back and is an estimate: it does not say what to buy or sell, and Claude
does not read it. The formulas, with a worked example: [The real portfolio's returns](learn:portfolio-returns).

![The Decisions tab](img/portfolio-decisions.png)

- **Currency** and **Period** are as in Performance; **Or from** starts on a day of your own instead.
- **Compare with** is the index: SPY at first; type any symbol and press Enter.
- **Tax its dividends**: the index's dividends go back into it after the dividend tax of Settings › Planner, for the money
  of your taxed accounts. Off, all of them go back in.
- **With the funds**: also the accounts valued by their balances. It is there when you have one and all the accounts are
  shown.

### The same money elsewhere

Every deposit and withdrawal of yours, on its day, made somewhere else instead. No commission is paid there, so the
comparison is a little hard on you.

- **The index**: what you have, what you would have, and the gap. **For each ₪1 there** is what you hold for each shekel
  you would have held. **A year** is how much more, or less, your money made a year than there, for more than a year.
- **Left untouched**: your securities and cash as they were the day before the period, with nothing bought or sold since.
  Dividends, splits and account fees still come (the same shekels as yours); a later deposit buys the same mix, but for
  what only pays that day's fee. With nothing held before the period (since the start, always) it is not computed: the
  table by year has it.
- **All sold today, after tax**: for all the accounts since the start. Each side is less the estimated tax of every year up
  to today's sale. The tax your bank already took is added back on your side, so it is not counted twice.

The chart is the gap by day: above 0 you are ahead.

### Skill or luck

How much of the gap says something about your choices. The first row is the index in the period; the second is the
portfolio left untouched, on the months of all the years together.

- **A year** is the gap of the time-weighted returns, so the timing of your deposits is not in it. Its sign can differ from
  the shekels above.
- **95% range**: while 0 is inside it, the gap **Cannot be told from luck**.
- **Years to tell**: at this gap and this **Tracking error**, how long until the gap is twice its own error. It is usually
  long: a gap of 3% a year with an error of 10% needs 44 years.
- Under 12 full months there is no yearly number, only **Not enough yet**.

### After each sale

Was it right to sell? Every sale of the ledger, whatever the period above, 1, 3, 6 and 12 months on: what its money made
after it, less what the symbol you sold made in the same months. Above 0, selling paid.

![After each sale](img/portfolio-after-sales.png)

- **What you bought** is what the same account bought up to 30 days after the sale, in order, until the sale's money is
  used. The rest counts as cash, money you took out too. **The index** is the one in **Compare with**.
- **Each sale** lists where its money went, its commission, its **Estimated tax** (what it added to its year when it was
  made; below 0 it took tax off; none for a Model portfolio) and the gaps. Point at a gap for the two returns behind it.
  The returns are before tax and commissions, from close to close, with the dividends in.
- **The sales together** has an average from 10 sales. Sales close in time share the same market, so the **95% range**
  counts them as less than separate: **Apart** says how many have months of their own. While 0 is inside the range, the
  average **Cannot be told from luck**.
- A sale whose money went mostly back into the same symbol is marked **bought back** and left out of the averages. A sale of
  the index itself has no gap from it.

**Are gains sold more readily than losses?** On each day of a sale, how many of the account's gains were sold and how many of
its losses, against each holding's average cost. Beside it is what a blind pick of as many holdings would have sold. The
second row leaves December out, when losses are sold for the tax.

**For the reason you wrote** appears beside the sales of a symbol whose [thesis](#theses) said, by the sale's day, what would
make you sell it: answer **Yes** or **No**, or change what you answered in the form. The line above the list counts them.

### My rules

Rules you give yourself, over all your real accounts whatever is picked in **Account**. All are off at first: switch on the ones
that are yours. A trade that breaks one is marked and asked about, and is never stopped.

![My rules](img/portfolio-rules.png)

| Rule | It is broken when |
|---|---|
| Largest share of a security after buying it | at the close of the buy's day it is more than this of the whole portfolio |
| Most buys in a month | the buy comes after this many in its calendar month |
| Fewest days held before a sale | the newest units sold (first in, first out) were held fewer days |
| Days to wait before buying back what was sold | the symbol was sold this many days before, or fewer, in any account |
| A thesis written by the day of a buy | there was none on that day |
| Largest commission, of the trade | the commission is more than this of the trade; a row with none paid none |
| Largest rise in the month before a buy | the symbol rose more than this up to the close before |
| Largest fall of SPY in the month before a sale | SPY fell more than this up to the close before |

- A **trade** is all you bought, or sold, of a symbol in an account on a day.
- **Trades since it was set** are judged by the limit of their own day, so changing a limit does not rewrite the past.
  **Trades before it** are judged by today's limit and counted apart: you did not have the rule yet. **Not known** is a
  trade with no price near a day the rule needs.
- **What breaking a rule cost** follows each trade 1, 3, 6 and 12 months on against the index in **Compare with**. For a buy it
  is what the symbol made less the index, for a sale the index less the symbol. **Broken less kept** below 0: breaking the
  rule cost you. It needs 10 trades that kept the rule and 10 that broke it; until then it says **Not enough yet**, which
  for the trades since a rule can take years. The commission rule has the money paid above its limit instead.
- **Since each rule** and **Before it** pick the trades. Before it is hindsight: a rule chosen after seeing the trades looks
  better than it is.
- **Trades that broke a rule** lists each with a line for **Why**, saved when you leave it. A file's trades are marked here
  too.

### Where the value comes from

The same value as a way, a step a cause, for the **Currency** and the **Period** picked above. A blue bar is where the
money stands; a green or a red one is what a cause added or took. A step that moved nothing is left out.

![From the money put in to the value](img/portfolio-way.png)

- **Put in**: the deposits less the withdrawals. A later period begins with the **value before** its first day.
- **Prices** and **The dollar** (in dollars, one step). A fund's gain is in them after its own fees.
- **Dividends** and **Interest**, before tax; **Fees**: every commission, what conversions lost against the Bank of
  Israel's rate and the accounts' fees; **Tax paid**: withheld from dividends and interest, and the tax rows you typed. The
  table below takes a holding's tax and commission off its own line, so its columns differ and its total does not.
- **Value**, and past it the **tax if all were sold today**, the commissions of that sale and what is **left after** it: worked out
  as on [Net worth](#net-worth) (which also counts a transaction typed ahead), an estimate and not tax advice. They need every real account together (the tax of one account
  depends on the losses of the others), so an account alone ends at its value.

### What made the profit

The profit of the Performance tab, line by line: each holding (sold ones too) with its price, the dollar, its dividends
after tax and its commissions; each fund; **Cash, conversions and interest** (the dollar's move on dollars in cash, what
conversions cost and the interest received); and the accounts' fees and taxes. The lines add up to the profit.

**Year by year** has your return, the index's, and how far ahead of each you were. Every year starts again from what you
held on its first day, so the years do not add up to the period.

## A basket for a fund

A fund's report comes a few times a year. **Set basket** (with a fund or a Model portfolio picked in **Account**)
describes what the fund holds, so its value moves every day between two balances:

- **Security** and its **Weight** in percent, up to 20 (**Add security**, the trash button removes one), and **Cash
  (%)**; together they add up to 100%. The weights are kept every day (rebalanced daily), with the dividends
  reinvested.
- **Management fee a year (%)** (a study fund starts at the average 0.55%, a provident fund at 0.64%) and **Fee of
  each deposit (%)**.
- **Foreign currency hedged (%)**: the share of a foreign security's currency move the fund hedges (0%: all of the
  dollar's move is in the shekel return).

A deposit between balances adds to the value on its day, less its fee. Each new balance replaces the estimate.
**Remove basket** goes back to a value that steps from balance to balance.

## Your own prices

A holding marked **No bars** has a **Prices** button. **Add price** keeps a **Date** and its **Price**; each price is
carried to the next, and the trash button removes one. With no price the holding counts at its cost, and the
Performance tab says so.

**From a CSV file…** takes many at once, a fund's history from its manager's site say:

- Pick the file (an Excel file has to be saved as CSV first). **Date column** and **Price column** are guessed from the headers (Hebrew too; a file with no headers
  works), and can be changed. Untick **Day first (dd/mm/yyyy)** for a file that writes the month first.
- For a shekel holding say what **The file's prices are in**: **Shekels** or **Agorot**. There is no default, as a wrong
  one is a hundred times off; a line warns when the prices are far from those already known.
- The table shows each row: **New**, **Changes** (beside the price **Now**), **The same**, or **Skipped** and why. The
  skipped and the changed come first.
- **Save** writes them all at once, and **Undo** puts back what was there. **Back** saves nothing.

## Fees and tax

**Fees & tax** (with an account picked in **Account**) sets what a planned trade of the account pays and whether its
gains are taxed:

- **Smallest fee** (in the account's currency) and **Fee (% of the trade)**: a trade pays the larger of the two.
- **Capital-gains tax**: **By its kind** at first (a study fund, a provident fund, an investment provident fund and a
  pension are exempt; a brokerage and cash are not), or **Exempt** or **Taxable** (a self-managed IRA kept as a
  brokerage, say). An exempt account sells first in a plan and is out of the tax by year.
- **Israel's tax at a sale**: **By its currency** at first (a shekel account's tax is withheld, a dollar account's is
  not), or **Withheld by the bank or broker** or **Not withheld**. The sales of an account with no tax withheld are in
  [the tax papers](#papers-for-the-tax-return).
- **A US broker holds it**: the account's dollar cash is shown beside the [US assets](#us-assets-and-idle-cash).

## Allocation

The **Allocation** tab shows every real account today in shekels, valued as on the Performance tab (a Model portfolio
is never in it), **By** **Holding**, **Asset type**, **Sector**, **Currency** or **Account**: each group's value,
**Weight**, **Target**, **Drift** (the weight less the target) and **Off by** (in shekels). The bar beside the weight
draws it, with a mark at the target: a bar short of its mark is under its target.

![The Allocation tab](img/portfolio-allocation.png)

- A fund with a basket counts by its basket (each security and its cash share); a fund without one is a line of its
  own.
- Cash is a group of its own; by **Currency** it is in its currency. A foreign security in a fund's basket counts in
  its currency by the share the fund does not hedge.
- The asset type and the sector come from the universe; a symbol with none is **Unclassified**.

### Allocation over time

Under the table, the same **By** on every day since your first transaction: **Percent** shows each group's share of the day,
**Shekels** its value. The last day is the table's.

![The allocation over time](img/portfolio-allocation-days.png)

- The eight largest groups have a colour each, by their weight over all the days and today. The others are one area,
  named by how many they are.
- The table under it has each group on the last day of the year before, today, and the change: in percent, in points of
  the whole. A price that rises moves a weight as a buy does.
- A security's type and sector, and a fund's basket, are today's on every day: ChartLab keeps no earlier ones. Your
  targets are not drawn for the same reason.
- Drag across the chart to zoom, as in [every chart of the pages](learn:guide-chart#charts-on-the-pages).

### Exposure to your employer

With [shares from your employer](#shares-from-your-employer), a table under the allocation shows how much of everything
depends on it: the employer's own shares, its sector, its currency, the largest holding and the five largest together.
**The portfolio** is without the employer's shares, **With what vested** adds those that are yours, and **With everything**
adds those that have not vested too. The values are before tax. What a fund holds of the employer inside it is not looked
into.

## Targets

**Edit targets** keeps a set of target weights for the dimension shown: a percent for each group held (it starts at
today's weights) and any you add (**Add a symbol** by Holding, **Add a group** otherwise). **Save targets** is
enabled when they add up to 100%. Each dimension keeps its own set, and the last one saved is the active one (the tab
opens on it). A held group left at 0% is to be sold, or not bought. **Delete targets** removes the set (with Undo).

## The rebalancing plan

Under the table, **Make plan** lists the trades that bring the portfolio near the targets of the dimension shown. It
is a list to read: nothing is sent anywhere.

- **New money only** buys with the money typed in **New money (₪)**, which goes **Into** the account picked, and with
  the cash above the cash target; it never sells, so it pays no tax. **With sales** also sells what is above its
  target.
- A sale comes first from an exempt account, then from the account where its first-in-first-out lots give a loss or
  the least tax. Each sale shows its **Taxable** shekels and its **Tax**: what it adds to this year's tax after your
  sales so far, the loss carried in and the plan's sales above it, by the rules of
  [Settings › Tax](learn:guide-settings#tax). Below 0 it is a saving, which the plan does not spend.
- Units are whole, and each trade pays its account's fee. Money never moves between accounts: a fund never trades,
  and by **Account** only new money changes the weights. A dollar buy paid with shekels shows its conversion at the
  Bank of Israel's rate.
- In an account with **Not withheld** in [Fees & tax](#fees-and-tax) no tax is taken at a sale. Its amount stays in cash
  for the year's tax and buys nothing, and a warning says how much.
- A trade below the smallest trade, or whose fee is too large a share of it, is listed under **Trades left out** (both
  in Settings › Portfolio). A target that nothing tradable can fill is said under the table.
- A plan with no trade says why. When every group is within the distance of Settings › Portfolio (**A group farther from
  its target than**), it says so; otherwise it names the group farthest from its target and what stands in the way: no
  money to spend, nothing to buy, less than a whole unit, or trades left out. By **Currency** the plan buys with new
  money and with sales only: it does not convert the cash an account already has.
- The cost line adds the fees and the tax. The last table shows each group's weight now, after the plan and its target.

## Risk

The **Risk** tab measures today's holdings in shekels, a day, a week and a month ahead ([The real portfolio's risk and
tax](learn:portfolio-risk-tax) has the formulas and a worked example).

![The Risk tab](img/portfolio-risk.png)

- **Rules**: the largest holding, currency and sector, the largest share of the value at risk, the five largest
  holdings together, the group farthest from its [target](#targets), and the US assets, each with its number beside its
  threshold and **Above** or **Within**. **Message** says whether the rule writes to you: **Off**, **On**, or **Sent** with
  the day.
- **Messages**: once a day, half an hour after New York's close, a rule that was crossed writes one message to the
  [notification centre](learn:guide-chart#the-notification-centre) and to [Today](learn:guide-chart#today), and none
  again until its number was back below the threshold by the band (1 percentage point). The largest holding, the US
  assets and the [ledger's health](#ledger-health) are on at first. The check runs in the backend, also with the window
  closed; if the computer was off, at the next start. **Check now** runs it at once (before the day's closes are here,
  the daily check still comes after them), and **Change rules** opens [Settings ›
  Portfolio](learn:guide-settings#portfolio).
- **Value at risk**: the Normal and the filtered historical VaR and ES at Settings › Portfolio's level, as a share of
  what is measured and in shekels. **A day** reads daily returns on Settings › Quant's covariance window and estimator (the
  Sectors view's Portfolio tab computes them the same way, but for **Hybrid**: it needs highs and lows, which a day in
  shekels has none of, and is Ledoit-Wolf here). **A week** and **A month** read real weeks (two years of them)
  and real months (up to eight years), since Tel Aviv closes before New York opens and a day hides how the two fall
  together. A dollar holding carries the dollar's move; dollar cash moves with the dollar; shekel cash is riskless.
- **On the past** says how each number did when it was forecast before (below). A number that failed says so in a sentence
  under the table: how many times it was broken, how many were expected, and whether it has been too low or too high. The
  number itself is not changed, and no message is sent.
- **Each holding's part**: its weight and its part of the day's VaR (the parts add up to the VaR).
- **Left out of the day's VaR**: a holding with no bars, with prices you typed only, or whose prices stopped; a fund with
  no basket; or a history too short for the window, each with its value and why. A price typed once a week says nothing of
  a day's move, and would make the portfolio look calmer than it is. A week and a month lean on [a young holding's
  stand-in](#what-stands-for-a-young-holding), and name what is still not in them.

### Does the VaR hold

Every past day, week and month is forecast again from what was known at its first close, and the forecast is compared with
what came next. A week and a month start where the last one ended, so none is counted twice.

![The VaR on the past](img/portfolio-var.png)

- **Today's holdings on the past**: today's weights at every past close. **Since 2000** goes back as far as at least half of
  the portfolio has prices, with the stand-ins; **Last 1,000 days** reads only each holding's own prices in the last 1,000
  trading days of SPY.
- **The portfolio as it was**: what you really held at each close since your first transaction. The trades within a period
  are not in it, and a fund enters by today's basket.
- **Broken** is how many times the loss passed the VaR, beside how many times it should have.
- **How many (p)**, **Together (p)** and **How deep (p)**: below 0.05 the number of breaks is wrong, the breaks come one
  after another, or the losses beyond the VaR were deeper than the ES. **Together (p)** is low also when the breaks are
  spread more evenly than luck would have them, which is no fault; the verdict says **breaks come together** only when they do.
- **Verdict**: **Holds**, **Too low** (broken too often: the risk was larger than it said), **Too high**, or **Too few to
  tell** when fewer than five breaks were to be expected. A month needs more than eight years to be tested.

A VaR that is right still fails one test in twenty by luck, so one failure among many says little.

### US assets and idle cash

**US assets** adds up, in dollars, the shares and funds of US issuers in the accounts that hold securities, against
$60,000: above it the estate of a person who is not a US citizen or resident files a US estate tax return. **US, not
confirmed** is the app's guess of the issuer's country, and **Confirm countries** opens the securities in **Income &
tax**. The dollar cash of an account marked **A US broker holds it** ([Fees & tax](#fees-and-tax)) is written beside the
sum and not added, since the sources disagree. It counts only what is in the ledger, and it is not tax advice.

**Idle cash** is the cash waiting in those accounts: its share of the portfolio, and what a year of the shekels would earn
at the Bank of Israel's rate, before tax.

## Stress

The **Stress** tab says what a crisis would do to the holdings of today, in shekels ([The real portfolio's risk and
tax](learn:portfolio-risk-tax) has the formulas). It is an estimate: nothing is sold, and Claude does not read it.

![The Stress tab](img/portfolio-stress.png)

- **Past episodes**: today's portfolio held untouched through each crisis, by the real daily moves of each holding and of
  the dollar. **At its end** and **Deepest fall** are of the value measured; **Measured** is its share of the portfolio, and
  **On stand-ins** the part of it that had no prices yet, so another security stood for it.
- **Your period from** and **To** add a row for days of your own.
- **Each holding** opens an episode's holdings, the largest loss first, with what stood for each.
- An episode with prices for less than half of your securities is not computed, and says so.
- **With your employer's shares** adds [those that vested](#shares-from-your-employer) to every table of the tab, before the
  tax of selling them. It is there only when you have some.

### A month's shock

**SPY moves** is in dollars and **Dollar moves** in shekels: type one or both, in percent, for a month. Each holding moves as
it did on average in such months of the last 20 years.

- **The one left empty follows the other**: on, the dollar moves as it tended to when SPY moved like that (or SPY, when only
  the dollar is typed). Off, it stays where it is.
- **SPY's worst fifth of months** is the same estimate from SPY's bad months alone. It is there when SPY falls.

### Losing an amount

The shock turned over: type a loss, and see what would make it. **What would lose this much?** starts at 20% of the
portfolio over a year.

![Losing an amount](img/portfolio-reverse.png)

- **Lose** is in percent or in shekels (**%** and **₪**); the other one is written beside it. **A month**, **Three months** or
  **A year** is how long it takes.
- **The likeliest** is, of all the ways your holdings could lose this, the one closest to how they moved together: its SPY,
  its dollar, and each holding's part in the table below.
- **SPY alone** and **The dollar alone** are how far one of them would have to move for it while the other stays where it is: the smallest such move.
  **No move from −99% to +100% does it** when even the largest is not enough, and **No move is needed** when your holdings
  would lose it at their own past average already.
- **How likely** is said twice: by the formula, and by how many of the periods since 2000 would have cost today's holdings as
  much, in how many separate times, and the worst of them. When the two are far apart the screen says so: crashes are
  commoner than the formula's Normal law has them.

In the likeliest, the holdings also fall for reasons of their own, so its SPY and dollar typed into the shock lose less.

### With an apartment

**With an apartment** shows the net worth after each episode and after the shock. Choose the **Apartment** as in [Net
worth](#net-worth); it stays at today's value unless you type **Apartment's change**.

### Hedging the dollar

How much your portfolio, and each holding that carries the dollar, moves a year in shekels: **Not hedged**, **All hedged**,
and at the hedge that makes it least. **Dollar's part of the variance** below 0 means the dollar tended to rise as the
holding fell, so it softened the falls. What a hedge costs is not counted.

### What stands for a young holding

A holding with no prices in 2008 cannot be measured by its own. Before its first day another security stands for it: the
index a fund tracks, a US share's sector fund, or an index at the holding's beta to it. The table names whose prices are used
until when.

**Change** opens the choice: a **Security**, and **How it is used**:

- **As it is, with its currency**: its own moves, with the dollar's in them when it trades in dollars.
- **With its currency hedged**: the same with no dollar's move.
- **At the holding’s beta to it**: scaled by how the holding moved with it. It needs two years of prices of both.

For a fund in shekels the choice also says whether the fund carries the dollar. **Use the suggestion** takes your choice
back.

## Income and tax by year

The **Income & tax** tab (the tax's arithmetic: [The real portfolio's risk and tax](learn:portfolio-risk-tax)):

![The Income & tax tab](img/portfolio-income.png)

- **The tax year**: this year on one page, [below](#the-tax-year).
- **Income over time**: a chart of what came in, [below](#income-over-time).
- **Dividends received**: gross, the tax withheld and the net, in shekels at each day's rate, by year (and **By
  month**). Interest on cash, when the ledger has any, is in a column of its own (**Interest, net**), and the tax
  withheld from it beside it.
- **Dividends expected**: only what the calendar knows, each announced dividend that was not paid yet, times
  today's units, or, once its ex date has passed, the units you held before it, account by account, until you type
  the dividend there: what you type counts as the announced one paid nearest to its day. The calendar's
  dividends are Alpaca's, so a Tel Aviv holding has none and is listed as not covered. A payment typed ahead of today
  is in the tax by year and not in what was received, and a line says so.
- **Capital-gains tax by year**, marked **Estimated**: each year's gains and losses from the sales of the taxable
  accounts (by the law, a shekel holding's cost indexed by the CPI, the last one published before each day, and a
  dollar holding's by the dollar; or nominal),
  the loss carried in, what was set against the year's dividends and the dividend tax it gives back, the taxable
  amount, the estimated tax, the **Surtax** (in a year with an income in Settings › Tax), the loss
  carried on, and the tax rows the ledger records. Once an advance is marked as paid, **Advances paid** and **Left to
  pay** stand beside: the year's tax less the tax rows and the advances (so tax your bank withheld counts once it is a
  tax row). A tax row counts in the year of its own day: one you paid in April for last year lowers this year's **Left to
  pay**, not last year's. Enter an advance in one place only: as a tax row, or with **Mark as reported**. **Still owed
  on dividends and interest** is Israel's tax on what an account with no Israeli tax withheld received: a dividend from
  abroad at the dividend rate less the tax withheld there, and interest on cash at its own rate ([Settings ›
  Tax](learn:guide-settings#tax)). A loss is not set against the interest. **At risk** is a loss bought back ([The
  year-end list](#the-year-end-list)). By the law, a loss from abroad is spent first on the year's gains and dividends
  from abroad, then a loss is set against its gains and its dividends taxed in Israel, and the rest is carried forward only.
  All the tax withheld abroad on the year's dividends is credited against Israel's tax on what the losses left of them.
  What is above it does not come back: **Foreign tax left** says how much, and until which year it can be credited against
  Israel's tax on dividends from abroad (five years, linked to the CPI). ChartLab only shows it: no later year here uses
  it, and tax withheld above the dividend rate is not in it. All the tax typed on a dollar dividend from abroad counts as
  foreign: if the figure your bank shows holds Israel's part too, less is left than the column says, and part of the dividend
  tax comes back. What an Israeli fund paid out takes no loss; your bank may count it
  otherwise. The line **Loss rules** names the rules used, and **Change tax rules** opens [Settings ›
  Tax](learn:guide-settings#tax). Not computed: the surtax of a year with no income typed up to it, an earlier year's foreign tax
  credited in a later one, a substantial shareholder's rate, the annual return a carried loss needs, and your bank's own set-off. A
  summary to read, not a report to the Tax Authority.
- **Securities and their issuers:** every security the ledger ever traded or was paid by (one sold whole stands behind
  an earlier year's tax), its **Kind** (a share, or a fund or ETF) and its **Issuer's country**. The issuer's country
  decides what is from abroad, not the exchange or the currency: an Israeli company that trades in New York is
  Israeli. ChartLab suggests both, and marks the row **Not checked** until you change it or press **Confirm all**; a
  suggestion counts in the tax as it is. It knows an Israeli company in New York only when its Tel Aviv ticker is in
  the app's list, so check the ones you hold. The common foreign funds (`VOO`, `CSPX.L`) are suggested as foreign also
  when you typed them in shekels; the ones of London (`.L`) are Irish, so their country is **Another country**.

  ![The securities and their issuers](img/portfolio-securities.png)

- **Loss carried from before the ledger (₪)** and the year it **Enters**: **Save carried loss** adds it to that year;
  **Remove** takes it out.

### The tax year

At the top of the tab: one tax year together, this one at first. **Year** opens an earlier one. It is an estimate to read: it
recommends no sale and writes nothing. A year worked out by hand is in [One tax year: sell now, or in January](learn:one-tax-year).

![The tax year](img/portfolio-tax-year.png)

- **What was realized:** the year's gains, losses, dividends and interest, the loss carried into it, and its tax, with what the
  dividends and the interest still owe or get back, and the surtax when it is counted. A sale with no shekel cost or rate is left
  out, and the page says how many. Every amount opens [where it comes
  from](#where-a-number-comes-from). **See every step by year** goes to the table of all the years.
- **Who takes it:**
  - An account with tax withheld: about what its bank should have withheld, as if it closes its own year alone. Hold it
    against the bank's own figure. **In your ledger** is the tax rows you typed.
  - The accounts with no tax withheld, together: their tax, with the loss carried into the year and the surtax of every account. Where
    you have no such account, the line is the surtax alone. **In your ledger** is their tax rows and the advances you marked as
    paid, and **Left for you** is what remains. A tax row counts by its day: one of this year that paid last year's tax makes it
    too low. **See the tax papers** goes to their reports.
  - **Only in a yearly return:** one account's losses against another's gains and dividends, and the loss of earlier years
    against gains. No bank does that. It is mostly below 0. It can be above it: when a loss that returned tax on dividends in its
    own account is set against another account's gain instead, or when a loss from abroad is spent first on another account's
    dividends from abroad.
- **What could still lower it:** what the holdings of [the year-end list](#the-year-end-list) would take off together if they were
  sold today. Doing nothing costs at most all of it: a loss not sold stays yours, and can be sold in a later year with gains or dividends. The
  part that is tax of this year's dividends only this year can return. A loss at risk, a last day that is over and a holding
  with no price are said here as there. **See the year-end list** goes to it.
- **Until 31 December:**
  - **The losses not used.** They go on to later gains if you file a yearly return for the year, and end on 31 December if you
    do not (section 92(b) of the Ordinance). The amount is the same: ChartLab counts them as carried on, by your rules.
  - **A gain that would add no tax,** while a loss waits. It can be less than the losses not used: a gain first takes back a
    loss that returned tax on dividends. One from abroad can have more room than one in Israel.
  - **How much income is left until the surtax,** once an income is typed in [Settings › Tax](learn:guide-settings#tax).
- **Now, or wait:** a sale today beside one on a later day, [below](#now-or-wait).
- **The last day to sell:** for New York, Tel Aviv, London and crypto, by each exchange's own holidays, with the day such a sale
  settles and what you hold there. Elsewhere in Europe it goes by weekdays alone. For an Israeli mutual fund, or a security in
  shekels whose exchange ChartLab does not know, ask your bank. At first it is the last day whose sale also settles inside the
  year, beside the last day of trading. **Set your bank’s answer** opens Settings › Tax, and then one day is shown.
- **Sold in one year and settled in the next:** such sales are listed by name, unless your bank counts by the trade. A mutual
  fund's sales of December are listed too, with no day: it settles by its own terms. ChartLab counts them all in the year of the
  trade whatever the answer is.

An earlier year is a summary: nothing can lower it, and it has no last day. Under **What was realized** the page says which year's income
its surtax is counted with. A year with none of its own takes the last one typed before it, and **Type your income of** that year opens
Settings › Tax. With no income typed up to it, its tax is without the surtax, and the page says so. A year before 2022 has no surtax:
its income cannot be typed.

### Now, or wait

In **The tax year**: what a sale of a whole holding leaves today, beside the same sale on the next day that changes its tax. Both are at
today's price and dollar. It recommends neither. The same sums step by step, on invented numbers: [One tax
year](learn:one-tax-year#worked-example).

- **The days:** 1 January, which is the next tax year; 1 July, for an account with no tax withheld, whose advance is then due half a year
  later; and the first day on which a loss is no longer near a buy. Only a holding that one of them changes by the **Smallest
  saving listed** or more is in the table, and only within the longest wait of [Settings › Tax](learn:guide-settings#tax).
- **Waiting is worth:** what stays after the fee and the tax on that day, less what stays today. Below 0, waiting costs it.
  Two amounts are of a loss: with no later gain to use it, and with just enough of them next year, the surtax in it once you typed an
  income. They are two cases, and not the least and the most: dividends of next year, which a loss sold then is set against
  too, are in neither. The interest of an advance that is paid later is said apart. The day a loss is no longer near a buy is held
  against a sale today with that loss refused.
- **Price that leaves the same:** at this price on that day you are left with as much as by selling today. Above it waiting left more, below it less.
  **Today's:** waiting changes nothing. **Any price:** you are left with more even if the price falls to nothing. **None does:** the fee
  takes all of a sale. Hide amounts hides it, as what the holding cost can be worked out of it.
- **Moved that far in the past:** from each of the holding's daily closes in ChartLab, how often its price had moved that far, or farther, as many
  days on. The periods overlap, and it is the past, not a chance. A dash: too short a past, prices you typed or in another currency, or a price that is today's.
- **Both sides** opens the holding's sums, side by side: proceeds, fee, tax, the loss its year does not use, the half-year's advance and the last day to
  sell before the change. Type fewer **Units** there to ask about a part; the oldest lots go first.
- **Yearly rate for an advance put off** (shown when an account has no tax withheld): empty, it is the Bank of Israel's last rate. **Yearly inflation until a later sale**
  raises the cost of a holding in shekels by then; at 0 the index stays today's.

![Both sides of a holding](img/portfolio-now-or-wait.png)

What the money would earn meanwhile is not counted, and doing nothing at all pays no fee and no tax.

### Income over time

The chart of the tab has a bar for each **Month** or **Year**: what you received from dividends and from interest on
cash together, and on top of it the tax that was withheld. A month with nothing has no bar.

![Income over time](img/portfolio-income-months.png)

- **Average month of the last 12**: dividends come once a quarter for the most part, so one month says little. The line is
  the mean of 12 whole months, from the twelfth on, and stops before the month that is not over.
- **Announced, before tax**: only dividends the calendar knows of, on the day they are paid (or on the ex date, when that day is
  not known), until it is paid or is in the ledger. Nothing is guessed, and a Tel Aviv dividend is there only once you typed it.
  One you typed ahead counts from its own day.

## What it costs

Also in **Income & tax**: what all your real accounts cost each year, in shekels, and its share of what you held on an
average day. A part of a year is not carried to a whole one.

![What it costs](img/portfolio-costs.png)

- **Commissions** of every trade, and the **Account fees** you entered.
- **Conversions**: their commissions, and what they lost against the Bank of Israel's rate of the day. Below 0: a better
  rate than it.
- **Fees inside the funds**: a fund takes its yearly fee out of its own price, so no row of the ledger shows it. It is
  computed from each day's value and the fee of today, for the earlier years too, and is in your returns already.
- **Management fees** of the accounts valued by their balances, from [their baskets](#a-basket-for-a-fund).
- **Apart**, and not in the total: the tax on dividends and interest (what was withheld, and what is still owed on them), and
  the year's estimated tax on sales. They come with a profit.

A fund whose fee is not known, and an account whose basket has no management fee, are named above the note: they are not in
the total, and are not counted as free.

**Funds' yearly fees** has each fund you ever held. The app suggests a fee for the common ones, with the page it is from
(open it and check), and marks it **Not checked** until you type one or press **Confirm all fees**. An emptied field goes back
to the suggestion. A fee that could not be saved stays as you typed it, marked **Not saved**. A Tel Aviv fund's fee is
its management fee and its trustee's, without a variable fee.

![The funds' yearly fees](img/portfolio-fund-fees.png)

## The year-end list

**Losses that would lower this year's tax**, in the **Income & tax** tab: the holdings at a loss, and what selling them by
31 December would take off this year's tax. It is a list to read: it does not say to sell, names no replacement, and
sells and saves nothing.

![The year-end list](img/portfolio-year-end.png)

- **A line** is a whole holding of one account at the last close: its loss by the law, the fee, and **Tax it saves
  alone**, which is what [the simulator](#simulating-a-sale) says of the same sale. **Simulate sale** opens it, for a part
  of the holding or another price. A holding is listed when it saves at least the **Smallest saving listed** of
  [Settings › Tax](learn:guide-settings#tax) and more than its fee.
- **Together:** the checked lines sold together, all of them at first. It is less than their sum when the year has less
  to save than their losses: the line says how much of the loss is used this year and how much is carried on. A check
  box only asks the question again.
- **Loss at risk:** units of the symbol were bought within 7 days before the sale, in any of your accounts, and the
  assessing officer may refuse the loss. The line says how much of it, and the saving without it. A purchase in the days
  after the sale counts too, which no list can know today. Whether such a loss counts, and how many days, is **A loss
  bought back** in Settings › Tax; the years' table then has an **At risk** (or **Not counted**) column. The value if
  sold, the rebalancing plan and **The same money from each holding** name such symbols in a warning.
- **Down, but no tax saved:** the holdings below their cost that are not in the list, each with its reason. A dollar
  share that fell only because the dollar did is not a loss by the law; and a year with no gain and no dividend to set a
  loss against has nothing to save.
- **Which units are sold:** the oldest first (regulation 5 of 2002). When only the newer units hold a loss, a note says
  what they alone would save, and that you would have to prove to the assessing officer that they are the ones sold. The
  note says too how much of their loss was bought again: the units you keep may be the ones that replace them.
- **The last days:** ChartLab counts a sale in the year of its trade. A sale after the date shown may settle only in January. The
  date is New York's, by its holidays; a symbol with an earlier one is named with it, such as `CSPX.L`, whose sales take two
  business days to settle until October 2027. No official text was found on which of the two days decides, so ask your bank and set
  its answer in [Settings › Tax](learn:guide-settings#tax): the date and its warning follow it. [The tax year](#the-tax-year) has
  every exchange's day.
- **Check with your bank before this year's last sales** (in December only): the fee, the tax and the day the bank
  reports a sale on 31 December (**Set its answer** opens Settings › Tax), which only its own screen or its answer settles. A tick is kept for the year and
  changes no number; the line on **Today** says how many are left.

## Papers for the tax return

**Papers for accounts with no Israeli tax withheld**, in the **Income & tax** tab, is for an account whose broker does not
withhold Israel's tax, as brokers abroad do not. Whoever must file a yearly return reports each half-year's sales, with an
advance on their gain: January to June by 31 July, July to December by 31 January. It is an estimate to copy from, not
the official form: ChartLab files, sends and pays nothing, and never asks for your name or file number.

![The tax papers](img/portfolio-tax-papers.png)

- **Whose sales and income:** the taxed accounts with **Not withheld** in [Fees & tax](#fees-and-tax). Until you set it, the
  account's currency decides, and a line names the accounts taken so: check them.
- **Tax year:** the year whose report is next, or an earlier one with such sales or income from abroad.
- **A half-year** has the five amounts of its report: the proceeds, the gains, the losses, the net after the losses used
  and the **Advance** (the gains tax on the net, without the surtax). The losses it uses are by **Losses the half-year
  advance counts** in [Settings › Tax](learn:guide-settings#tax). When the 31st is a Friday or a Saturday, the day to
  report by is the Thursday before.
- **Mark as reported**, with the **Advance paid** if you type it, ends Today's reminder. The paid amount is set against the
  year's tax in the table above, so you see what is left. **Unmark as reported** takes it back.
- **Form 1325:** each lot sold, by the form's columns: the cost with its commission (A), one plus the rise of the index
  or the dollar (B, never below 1), the adjusted cost (C = A × B), the proceeds after the commission (D), and the gain
  (D less C) or the loss (A less D). The issuers in Israel and abroad are on separate forms, and so are the two
  half-years. The form is always by the law, also when the years above are nominal.
- **Form 1324:** the year's income from abroad by the form's lines: dividends (462, 431), interest on cash at each rate
  (460, 451, 457 and 453, with 412, 428, 417 and 415), and sales (439, 422), each with the income and the tax paid abroad in
  shekels. The dividends and the sales are by country, by [the issuers' countries](#income-and-tax-by-year); the interest's
  country is yours to fill, since the ledger does not know where the broker pays it from. A loss of the sales is on no line,
  and a dividend of an Israeli issuer is not on this form. The lines are those of the form for 2025: check them against the
  form of your year. No credit is computed here; the years above estimate it.
- **What to check** is under the tables: a lot with no shekel cost or rate; one bought before 2006, which has rules of its
  own that are not computed; and a loss made smaller by a fall of the dollar or the index (circular 10/2025). **At risk**
  marks a loss bought back; the file and the paper do not have the mark.
- **Download CSV: Form 1325** saves the sales' rows, and **Download CSV: Form 1324** the income from abroad, at full precision.
  **Print tax papers** prints the half-years and the forms on A4, or saves them as a PDF.
- **Not here:** interest and linkage on a late payment, and the interest of bonds (a coupon is not a kind of the ledger).

## Net worth

The **Net worth** tab: every real account's value in shekels by day (a Model portfolio is never in it), an apartment
less its mortgage, and what else you own and owe.

![The Net worth tab](img/portfolio-net-worth.png)

- **Apartment:** **None**, **The Planner's Apartment tab** as it stands, or a **Scenario:** you saved in the Planner (at
  first the newest saved one). Its value and the mortgage's balance are the Planner's simulation of that apartment
  ([Apartment](learn:guide-planner#apartment)): nothing before its purchase, and held at its last month after its
  sale day.
- **Net worth today:** the portfolio, the apartment, the mortgage's balance, the [other assets and the
  loans](#other-assets-and-loans), and their sum.
- **If all were sold today:** the net worth less the portfolio's tax and fees and, with an apartment, its betterment
  tax, selling costs and early-repayment fee (from the Planner's scenario: the percentage typed there; **Mortgage tab** under
  the table opens the one that computes [the law's](learn:guide-planner#the-bank-s-fee)). The portfolio's tax is of selling
  everything together, on top of the year's sales; when losses would save tax, a note says how much and it is not
  added. A fund and a holding with no price stay at their whole value, and are listed. So do the other assets: no tax or
  cost of selling them is counted.
- **Employer's shares, vested** are in the net worth of today, and their tax in **If all were sold today**. Those **not
  vested yet** have a line of their own and are not counted. The chart is without them: the days you sold some are not
  recorded.
- **What it is made of:** each part by day, one on the other: what you own above 0, what you owe below it, and the net
  worth as a line. It begins with the first day of your accounts. The table under it has each part on the last day of
  the year before, today, and the change. A higher net worth is not a return: an asset you added or a debt you repaid
  moves it too. [Performance](#value-and-returns) has the returns.

  ![What the net worth is made of](img/portfolio-net-worth-parts.png)

### Other assets and loans

**Add an asset** keeps something you own outside the accounts: a **Name**, a **Kind** (real estate, a vehicle, money you
lent, gold and valuables, or other), a **Currency**, and what it was worth on a day. **Add a day** adds a newer value;
the older ones stay, for the chart. The table says when each was last typed.

- **Change a year between values (%)** moves the value between two you type: −12 for a car that loses 12% a year. At 0,
  the value stays until the next one.
- An asset in dollars follows the Bank of Israel's rate. With no rate to read it is not counted, and a line says so.
- It is counted from the first day you typed. Type **0** on the day you sold it. If the money went into an account here,
  add it there as a deposit; if you bought it with money of an account, add the withdrawal.
- With the Planner's apartment chosen, do not add the same apartment here: both are counted, and a line says so.

**Add a loan** computes what is left to pay, month by month: its **Amount (₪)**, the day it was **Taken on**, its
**Months**, its **Rate** and its **Repayment** (as in the Planner's [Apartment](learn:guide-planner#apartment)).

- **Rate:** **Fixed**; **Prime**, by how much it is above prime (−0.5 is below it); or **Variable**, set again every few
  years by the Bank of Israel's rate. **The balance follows the CPI** is a linked loan. After the last published rate or
  index, the last one is kept.
- **Balances from the bank:** the balance on a day takes the place of the computed one, and the payments go on from it
  over the months left. Type one after repaying part of it early, or once a year to stay close to the bank. Type **0** on
  the day you repaid it all.
- **Repay early, or invest?** beside a loan opens the Planner's [Mortgage](learn:guide-planner#mortgage) tab with it.
- A loan of several tracks is a loan for each. If you know only what is left, type today as the day it was taken, that
  amount, and the months left.
- **Mortgage balance from the bank…** does the same for the mortgage of the Planner's apartment. It belongs to
  that mortgage alone, by the choice in **Apartment**, its first day and its amount: with another one the balance is not
  used, and a line says so. In a mortgage of several tracks a typed balance is shared between them as they were, so after
  repaying one of them early it is rough: type the balance again now and then. [Stress](#stress) uses it too.

The interest since the last payment is not in the balance. Claude does not read the assets or the loans.

## Goals

The **Goals** tab takes an amount you want by a day and says how likely what you hold is to get there. It is an estimate,
not advice.

![The Goals tab](img/portfolio-goals.png)

**Add a goal** has a **Name**, the day (**By**), the **Amount after tax**, the **Deposit a month**, and **What serves it**: the
accounts, and your employer's vested shares if you tick them. **In today's shekels** (on at first) raises the amount and
the deposit with prices. The deposit starts as the last 12 months' average into the accounts you tick, and is split
between them by what each holds. An account in two goals is counted whole in each, with a warning.

- The odds come from 2,000 possible futures. Each one strings together whole years of the past of what you hold today,
  with the dollar and the prices of the same months. A holding with a short past uses its
  [stand-in](#what-stands-for-a-young-holding).
- **By history** takes the past as it was. **Cautious** keeps its swings but lowers the average growth to 3% a year above
  prices, or leaves it when it was already lower.
- **Odds** is the share of futures that reach the amount. **One in ten ends below** and **above** say how wide the range is,
  and the **Deposit** column the monthly deposit that gives 80% odds.
- **Show the way to** a goal opens a chart of what would be left, after tax, if everything were sold on each day from today to
  the goal's: the middle and the range from one in ten below to one in ten above, against the goal's own line. **By history**
  and **Cautious** switch the growth. Its last day is the table's row.
- **Change goal settings** opens the 80% and the 3% ([Settings › Portfolio](learn:guide-settings#portfolio)).
- A line under the table says how many months of past there are, and how many separate spans as long as the way to the
  goal they hold. With two or three, the odds are rough.
- On the goal's day everything is sold and taxed by [Settings › Tax](learn:guide-settings#tax); a study fund, a provident
  fund and a pension are exempt. On the way, going back to today's mix every month is not taxed, dividends are counted
  before their tax, shekel cash earns nothing, and a loss carried from earlier years is not used.
- The employer's shares are not taken to go on rising as they did: they get the average growth of SPY, with their own
  swings.
- The formulas, with a worked example: [Goals and the employer's shares](learn:portfolio-goals).
- A goal that cannot be computed says why, and the others are still shown.

## The monthly report

![The monthly report's window: the month, the parts to print, and the apartment in the net worth](img/monthly-report.png)

**Monthly report**, at the top of the page, prints a month of the portfolio on up to three A4 pages, or saves it as a
PDF: choose **Save as PDF** in the browser's own print window.

- **Month:** from the first transaction's to this one. It opens on the last full month; the month that goes on is
  marked **until today**.
- **What is in it:** tick the parts. The ticks are kept for the next time.
  - **Summary:** the value before the month and at its end, what was put in, what it made and returned beside the
    S&P 500 with its dividends, and what made it: prices, the dollar's move, dividends, interest, fees and tax.
  - **Chart of the value:** each day's, against the value before the month with what was put in since.
  - **Net worth:** each part before the month and at its end. **Apartment** chooses which one is in it, as in the
    [Net worth](#net-worth) tab, and the paper names it. The employer's vested shares are not in it (the days you sold
    some are not recorded), and the paper says so. In the portfolio's first month what the other parts were before it is
    not known, and shows as a dash.
  - **Goals:** each goal and its odds as they stand on the day you print, not at the month's end.
  - **Holdings:** each one's value and weight at the month's end and what it made in it, by price, dollar, dividends
    and commissions; the ones sold in the month too.
  - **Transactions:** the month's, by date.
- The numbers are those of [Performance](#value-and-returns) and [Decisions](#decisions), in the currency chosen there.
  With an account chosen in the Holdings, Performance or Decisions tab, the report is of that account alone, with no net
  worth and no goals.
- **Print** waits while the numbers are read again after a change of the ledger.
- What was not known (a holding with no price, a rate that is missing) is written at the end. A report too long for
  three pages leaves out the smallest holdings and the latest transactions, and says how many.
- While amounts are hidden ([Hide amounts](learn:guide-chart#the-right-end-of-the-toolbar)) they are dots on paper too.
- The file holds your amounts: ChartLab does not send it anywhere, and Claude does not read it.

## The ledger elsewhere

- **The chart:** your trades of the symbol as marks on the bars and a dotted **cost** line per account that holds
  it (its first-in-first-out cost of the units held today, in the symbol's currency), named by the account. On at
  first; Settings › Chart › **My real trades and average cost** turns them off, and a box per account under it
  hides that account's ([The chart area](learn:guide-chart#the-chart-area)). Hidden amounts hide the cost line too.
- **The watchlist:** a read-only **Holdings: <account>** list per account, kept in step with the ledger
  ([The watchlist](learn:guide-chart#the-watchlist)).
- **The Planner:** **Start from my portfolio** fills a Market or a Withdraw plan from the accounts you pick
  ([Start from my portfolio](learn:guide-planner#start-from-my-portfolio)).
- **Claude:** with **Let Claude read my real portfolio** on, the chat and the MCP server can read the accounts,
  holdings, transactions (without their notes), value and returns, allocation, risk, income and tax, and compute
  the rebalancing plan, a simulated sale and the year-end list. They change nothing: no tool writes to the ledger, and
  the chat proposes no change to it.

