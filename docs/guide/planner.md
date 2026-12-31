# Planner

A calculator for money over years: a market account with its deposits, fees and taxes; the most a list of stocks could
have left on such deposits, known only afterwards; an apartment with its
mortgage, rent and taxes; a mortgage repaid early against investing the same money, or refinanced; the two compared on the same money; withdrawals from an account; your employer's
stock plans (ESPP and RSU) against your salary's tax; and a withdrawal plan against its actual balances. Every number is a
model with the parameters you enter. The tax tables are a model too, not tax advice, and nothing here is investment
advice.

![The Planner's Compare tab after a comparison](img/planner-compare.png)

## The Planner's tabs

- **Planner:** the button in the top bar's **Views** group, or "Go to planner" in the command palette.
- **Planner sides:** the tabs **Market**, **Hindsight**, **Apartment**, **Mortgage**, **Compare**, **Withdraw**, **Equity**
  and **Track**.
- **Option A** and **Option B** (under **Option being edited**): each option has its own Market, Apartment and
  Withdraw forms. **Option B is the same as option A** makes B a copy of A; untick it to give B its own forms.
  Ticking it again when the forms differ asks first (**Replace option B with option A** or **Keep both options**).
- **Add an option** compares up to four options, A to D: the new one is the same as option A (**Option C is the
  same as option A**, **Option D is the same as option A**) until its box is unticked, and then appears under
  **Option being edited** as **Option C** or **Option D**. **Remove option C** or **Remove option D** takes the last
  one away (option A comes on screen if it was shown); its forms come back as a copy of A when it is added again.
- **Run** (or **Run with these inputs** in "What this tab answers") runs the Market, Apartment, Mortgage or Withdraw tab;
  Compare's are **Compare** (**Compare these options** before its first run), **Run history** and **Simulate**.
  **Reset inputs** (Market, Apartment and Mortgage) restores the tab's defaults for the option on screen, with a toast ("Inputs
  reset") whose **Undo** puts them back.
- **Ctrl+Enter** (⌘+Enter on a Mac) in any field of a form runs it, as the form's blue button does.
- **Results of other inputs:** once an input differs from what the results ran with (a field, or a setting the plan
  reads, such as [Settings › Tax](learn:guide-settings#tax)), a line over them says "The inputs changed since this run."
  and the numbers are dimmed, still readable. **Run again** runs the same button again; putting the value back
  removes the mark. On Withdraw, after a switch to the other option, the line says whose results these are ("These
  are option A’s results.") and its button is **Run option B**.
- **Differences between runs** (Market and Apartment): under each headline number, its difference from the run before
  this one, a yearly return's in points; the same inputs run twice do not count. **Keep as baseline** keeps the run on
  screen, and from then on the differences are from it, with the day it was kept; **Clear baseline** goes back to the
  previous run. One baseline a tab and an option, kept in this browser (its headline numbers, its dollar rate and the day). The
  previous run is forgotten when the option is switched or the page is loaded again.
- **A row a year:** a table of more than twelve months (Market's deposits, Apartment's path and mortgage schedule)
  shows a row for each calendar year, which opens to its months. Its CSV holds every month.
- Each tab's sections are cards; the short notes on them link here and to the learn pages for the rest.
- A number field holds its unit inside it (₪, %, $), so the label on screen leaves it out: **Price ₪** below reads
  "Price" with ₪ in the field. A value the field refuses says why under it.
- The forms and your saved tax tables are kept in this browser; saved scenarios are kept by the app.
- **Inflation** is one setting shared by every tab and both options:
  - **Index:** **Assumed (mean, spread, persistence)** or **Actual CPI (from 1994)**.
  - **Inflation mean % a year**, **Inflation standard deviation %** and **Inflation persistence** (on screen
    **Mean % a year**, **Standard deviation %** and **Persistence (0 to 0.99)**): a yearly
    AR(1) model, $\pi_y = \mu + \varphi(\pi_{y-1} - \mu) + \sigma\sqrt{1-\varphi^2}\,\varepsilon$, floored at
    −50 %.
  - **Draw a path:** draws one path (seed 1); without it the path is the mean.
  - **Use a rate path:** replaces all of the above and every Bank of Israel rate, see [A rate path](#a-rate-path).
- After a run, the results open with one sentence that answers the tab's question (the end value in real shekels,
  with the nominal value in brackets), then the tab's main chart, then the cards and tables (on Market and Apartment
  the headline numbers come first, then the chart). The
  notes about this run (data, rates, values held flat, inputs that had no effect) stand under the sentence. The
  model's fixed simplifications (taxed every year, no dividend tax, one path, …) are folded under **Assumptions
  (N)**: open the first time a tab shows them, folded from then on (remembered in Settings).
- After a run, **Download CSV: …** beside a table downloads it.
- When an input stops a run (in Market, Apartment, Compare or Withdraw), the message names it, and **Go to the field**
  switches to the input's tab and option, scrolls to it and focuses it; it reads **Go to the field (option B)** when
  the input is option B's. When that input is on screen, the message stands under it and the results side says only
  "One input stops the run: …". A date button such as **Start on 22/02/2021** applies the first date the data allows.
- **Save as my default** and **Reset to app default** (on the Market tab, under Compare's **Simulation**, and under
  Withdraw's **The account** and **The withdrawals**) write the form's worlds, seed, taxes and fees to
  [Settings › Planner](learn:guide-settings#planner), or put the app's values back there and on the form; a new
  plan opens with what Settings holds, a saved plan keeps its own. Compare's **Seed** is the simulation's (the same
  seed gives the same worlds), and the result's title names it.
- **Hindsight**, **Compare**, **Withdraw** and the Equity tab's **Worlds** runs go on when you leave the Planner: the top bar shows
  their share done, and a toast with **Show** says when one is done ([The right end of the toolbar](learn:guide-chart#the-right-end-of-the-toolbar)).
  Loading a saved scenario stops them.

## A rate path

Under **Inflation**, **Use a rate path** replaces the index chosen there, and every Bank of Israel rate of the plan,
with one path: in every tab and for both options.

![The rate path in the Inflation section: today's values, then 3.25 % and 5 % inflation from month 24](img/planner-rate-scenario-form.png)

- **Path:** **Steps: a rate and an inflation from a month on**, or **A period of history, moved to the plan's
  start**.
- **Steps:** each row holds from its month until the next row's: **Step 2 from month** (the first row is month 0,
  the plan's first day), **Step 2 rate %** (the Bank of Israel rate) and **Step 2 inflation %** (a year, spread
  evenly over its months). Ticking the box fills the first row with today's Bank of Israel rate and inflation over
  12 months, from the [Israel](learn:guide-markets#israel) card, unless you typed it already. **Add a step** adds a
  row 36 months after the last; **Remove step 2** removes one. "Two points more for three years, then back" is three
  rows.
- **Period from** (a month, MM/YYYY, from 02/1994): the CPI of that period month by month, and the Bank of Israel rate as it
  was on each of its months' first day. The rate keeps its levels, so the period's real rate is kept, at the price of
  a jump from today's rate in the first month. The period must reach the plan's end, or the run stops with a message
  such as "The period from 2020-01 covers 77 months, the plan 120"; a mortgage's schedule past the sale holds its
  last values, with a warning.
- **What reads it:** the prime and variable tracks, the CPI-linked tracks, indexed deposits and withdrawals, the
  real-gain tax, a rent that follows the CPI, and every real value. It starts on the plan's first day, again on each
  window's in **Run history**, and is one path in every simulated world (the CPI and the rate are then not
  resampled). What came before the plan stays on history: Withdraw indexes the cost of an apartment bought before
  its first day by the actual CPI.
- **Your quotes follow it.** The fixed and variable rates you type are today's quotes: with a rate path, a track
  that is not CPI-linked gets its rate plus the path's rate on its purchase day less today's. A first step at today's
  rate moves nothing. Prime tracks follow the rate by themselves; linked tracks keep their real rate; Withdraw's
  mortgage exists already and does not move. In **Run history** and **Simulate** this follows Compare's **Move the
  tracks' rates with the Bank of Israel rate of each start** box.
- The Apartment tab's **Bank of Israel rate** then reads **From the rate path**, and its assumed rate and shock are
  off.
- **Compare** runs the plan with and without the rate path, under its results (see [Compare](#compare)).

The rate path is kept with the forms and with a saved scenario; one saved before it existed loads with the box off.

## Market

An account that buys a mix of assets with your deposits, pays its fees and is sold on one day, taxed then or
every year.

- **Assets:** **Ticker 1** (any Yahoo ticker; a `.TA` ticker is a Tel Aviv share in shekels), **Weight 1** (its
  share of each deposit), **Currency 1** (USD or ILS), **Dividend yield 1** (a yearly yield added to a price index
  that pays none, taxed as a dividend), **Withheld abroad 1** (the **Withheld** column, in %: the tax a foreign country
  keeps from its dividends, credited against Israel's up to it, so a dividend loses the larger of the two rates),
  **Remove asset 1** and **Add asset**.
- **Convert dollar assets by the USD/ILS rate:** on by default; off reads a dollar price as shekels. The rate is
  Yahoo's, or the Bank of Israel's official rate where Yahoo has none (the run warns).
- **Deposits (₪):**
  - one-off: **Deposit date 1**, **Deposit amount 1**, **Deposit time 1** (Israel time; empty lets the buy-price
    model choose), **Remove deposit 1**, **Add deposit**;
  - recurring: **Recurring start 1**, **Recurring amount 1**, **Months between deposits 1** (1 to 12),
    **Number of deposits 1**, **Index to the CPI 1** (raises the amount once a year by the CPI),
    **Remove recurring deposit 1**, **Add recurring deposit**;
  - **Add the Equity tab's sales as deposits** (off in a new plan, or on with **A new Market plan adds the Equity
    sales** of Settings › Equity): the Equity tab's plans as they are set (both taxed together when both
    stocks are) add each lot's net on its sale day, the lots still held sold on the last trading day before the end,
    and the ESPP's refunds, as deposits; **Deposits from the Equity tab** lists them under the results, and the
    warnings say how section 102 taxed them. Withdraw, and its **Run the deposit
    years in every realization**, start from the plan with them; Withdraw's worlds keep their amounts from history.

    ![Deposits from the Equity tab: the lots' net on their days, a refund, and the lots sold before the end](img/planner-market-equity.png)
  - **Sell everything on:** the end day. Deposits on or after it are dropped, with a warning.
- **Deposit rule:** **Each deposit is bought** **As typed** (the default), by **Value averaging** or by **Buy the
  dip**. Value averaging draws a path, the typed deposits grown at **Path return % a year** (**Above the CPI
  (real)** by default, 5%), and each recurring deposit buys the gap between the path and the account on its day,
  from 0 up to **At most, times the typed amount** (3; 0 is no ceiling); one-off deposits are bought as typed.
  **Sell above the path (with the tax by year)** also sells the share above it, taxed in its year; off and disabled
  while the tax is paid once. Buy the dip keeps each saving in cash until the mix's total return in shekels is
  **Fall from the peak %** (10) below its peak since its data begin, on the last close before the saving day; then
  **Share of the cash that buys %** (100) of the cash goes in. The cash earns the Bank of Israel's rate less **Cash
  earns the BoI rate less % a year** (0.5), taxed each year at **Tax on the cash's interest %** (15); what is left
  on the sale day counts in the totals (the net value and gain, the net returns, the savings as deposited; the value
  at the end, the costs and the gross return stay the invested account's), and value averaging's sales count in the
  net gain. A **Deposit rule** table sets the rule beside plain deposits (value
  averaging's money in equal deposits on its dates; buy the dip's every deposit as typed): deposited, sold above
  the path, net value and yearly return, with the cash, its interest and tax, and the days that bought.
  **Glide to other weights by the sale day** takes each ticker's **weight on the sale day**: every deposit buys
  its day's weights, moving in a straight line (or **In yearly steps**, the target on the sale day for a plan under
  a year) from the mix's weights to these, and the
  yearly rebalance goes to its year's. Withdraw's plan and a retirement's first phase follow the same rule; Compare
  buys as typed. The formulas: [Deposit rules](learn:deposit-rules).
- **Fees:** **Deposit fee %** (from each deposit), **Buy commission %**, **Sell commission %** (on the final sale and
  on the sales that pay fees), **Management fee % a year** (charged monthly as $1 - (1 - \mu)^{1/12}$ of the value)
  and **Account fee ₪ a month**. Fees are paid at each month's end by selling the same share of every lot.
- **Taxes:** **Capital gains %** and **Dividends %** (25 and 25 by default: an individual's rates, the Israel Tax
  Authority's 2025 guide). **Taxed on**: the nominal gain, the real gain (the cost indexed by the CPI), the gain in
  the asset's currency (the cost indexed by USD/ILS), or **By the law** (a shekel asset's cost indexed by the CPI and
  a dollar asset's by USD/ILS, lot by lot, an index rise above the gain only cancelling it and a fall of the index
  not a loss). Dividends are taxed when paid and reinvested.
  - **Tax timing:** **Once, when everything is sold** (the default: the gains of all lots netted and taxed at the
    end) or **Every year, as the law does**: each year's sales (the fees', a rebalance's, the tax's own) are taxed
    on its last month end, a loss is set against the same year's gains, then its dividends, then carried on
    (the order and what counts are [Settings › Tax](learn:guide-settings#tax)'s; an asset's kind and country are the
    ones you confirmed in the real portfolio's [Income & tax](learn:guide-portfolio#income-and-tax-by-year), which the
    result names, else the app's suggestion), and a
    **Tax by year** table shows each year, with its own CSV. The deposits table then has no tax column.
  - **Rebalance to the weights every year (with the tax by year):** sells what grew above its weight and buys what
    fell below it on each year's last month end. Off and disabled while the tax is paid once.
  - **Count a loss as a tax shield:** the simple version, tax = rate × gain even when the gain is negative, so a loss
    left at the end counts as money. Not the law (a loss saves tax only against later gains); the run says so. In a
    plan taxed every year it adds nothing when Settings › Tax carries no loss on.
  - The rules, their sources and what is left out (the surtax among them): [Tax by year](learn:tax-years). A plan
    taxed every year reaches Compare as it is, and Withdraw takes it after its last year's tax, with the loss it
    carries.
- **Savings vehicles:** **Compare with a study fund and a provident fund** puts the same deposits, on the same mix and
  at the same prices, in an employee's study fund and an investment provident fund too. Each has a **Ceiling ₪ a
  year (2026)** (18,854 and 81,711 by default, moved on every 1 January by the plan's inflation; the study fund's is frozen in 2025-2027 as the law says), a **Management fee % a
  year** (the published averages, 0.55 and 0.64), a **Deposit fee %** and a **Tax on the gain %**. A study fund's
  money above the ceiling is a separate part taxed on its real gain (or its nominal one, a strict tick in
  [Settings › Tax](learn:guide-settings#tax)); a provident fund's waits in the market account. The
  **Savings vehicles** table puts the account and the funds side by side: deposited, above the ceiling, value, tax,
  fees, net value, yearly return and the difference from the account, a provident fund both as a lump sum (taxed on
  its real gain) and as an annuity (no tax on the fund), and a study fund younger than 6 years with the day it
  unlocks. With its own CSV. The rules and their sources: [Savings vehicles](learn:savings-vehicles).
- **Buy price inside the day:** **Model** (the close, the open, the middle of the range, a straight or a broken
  line through the bar, a random point on it, or **Estimated**, the expected price of a random walk through the bar,
  from a precomputed table), **Table detail** (Estimated only) and **Draw the time at random**. A deposit with a
  time uses the finest intraday bar on disk at that time.
- **Check data history:** how far back each ticker's data goes.
- The results: the end value, nominal and real (in shekels of the first deposit's day), the yearly return (XIRR,
  365.25-day years), the fees and taxes paid, and the deposits table. Data more than 7 days stale is refused.
- **The account along the plan:** the account's value at each month's end, what was deposited until then, and the value
  in shekels of the first deposit's day. The lines are before the costs and the tax of the sale, so they end above the
  net values over them. Under **Buy the dip** the money still waiting in cash is not drawn: the lines are of what was
  bought. The pointer reads the values of a day, a sideways drag zooms, and **Download PNG** saves the chart.
- **Reaching a goal** (after a run): **Goal: net value, real** is what you want in hand after the tax and the costs, in
  shekels of the first deposit's day, and **Find what reaches it** looks for four things, each with the rest of the plan
  as typed: the **Recurring deposits**, the **One-off deposit** (with none typed, one on the first day), the **Constant
  yearly return** of every asset, and the **First day reached**, the first day a sale would have given it (looked for on
  every month date, then day by day). Several one-off or recurring deposits are multiplied together, so the card
  gives the multiple. A card says when nothing is needed, when nothing is enough, and every value when there is more
  than one. It may take a second or two, and follows each run after that. More in [Reaching a goal](learn:reaching-a-goal).

  ![Reaching a goal: the deposits, the constant return and the first day](img/planner-market-goal.png)
- More in [XIRR](learn:xirr) and [Cost basis](learn:cost-basis).

## Hindsight

The most a list of stocks could have left on your deposits, had every decision been the best one: net of every
commission, fee and tax, and what was bought and sold on the way. It knows the future, so it is a **ceiling for the
past**: not a forecast, not a plan and not advice.

- **Use the Market plan's inputs** copies the Market tab's stocks, deposits, dates, costs and tax; the toast names what it
  could not copy (the Equity tab's sales, a deposit rule), and its **Undo** puts yours back. A commission that is 0 there keeps the one here.
- **Money:**
  - **Deposits in:** shekels or dollars; a dollar deposit is worth its own day's rate, and the results are in shekels.
  - **Deposit date 1**, **Deposit amount 1**, **Remove deposit 1**, **Add deposit:** one sum at the start is enough.
  - **Add a repeated deposit:** **Repeated from 1**, **Repeated amount 1**, **Repeated every 1** with **Interval 1** (days,
    weeks, months or years), and **Times 1** (0 goes on until the plan ends). **The amount 1** says how it changes: the
    same each time; **Rises** by **Raise % 1**, by **Raise sum 1** or both, once a year or after every deposit
    (**Raised 1**), **And with the CPI, yearly**; or **One amount after another**, typed in **Amounts 1** ("1000, 1500,
    800": the line under it says how they were read), whose last one repeats unless **The deposits end with the list**. Several rows make periods: 1,000 a month for
    three years, then 5,000 every half year. **Remove repeated deposit 1** drops a row.
  - **Paste exact dates:** a date and an amount on each line of **Dates and amounts**, as copied from a spreadsheet's two
    columns, then **Add these deposits**. More than 30 deposits are shown as one line with **Clear these deposits**.
  - **The plan ends on:** left empty, the last day with prices.
  - **All the deposits:** with more than one, a bar for each on its day, how many there are and their total, before
    anything is run. They are drawn until today at the latest, as a run ends on the last day with prices.
- **Stocks and ETFs:** **Tickers to add** takes one or many, with a comma or a space between them; Enter or **Add stocks** adds
  them. **Add a whole list** adds every stock of the S&P 500 or of the Nasdaq-100 in one choice, a watchlist, an account's holdings
  (their names only) or a group of the symbol list.
  **Pick from an index or ETFs** opens lists to tick names in: today's S&P 500 and Nasdaq-100, and whole ETFs of New York and
  Tel Aviv. **From** picks the list, **Kind** a sector or a group, **Find a name or a ticker** a name; **Add all shown** adds what is
  left on screen, when it fits; **Close the lists** closes them. An index's list is today's, so picking from it is already knowing who did well.
  Up to 600, so both indexes fit (weights are for at most 60); **Remove** with its name drops one, **Clear the stocks** all of them. A stock joins on its first day with
  prices, and one that stops trading is sold by its last; the run says so. With more than 60 stocks the first run of a day reads the prices of all of them, a few minutes, and a stock with
  no prices, or with a week or more missing, is left out: the run names it. If the price source stops in the middle, what was read is kept:
  run again to go on.
- **How often one may decide:** **Decide** on a calendar, or on the best days.
  - On a calendar **Buy** and **Switch** each have a rhythm of their own: with every deposit, every month,
    3 months, half year, year or two years, **Every so many months…** (**Buy: months between**, **Switch: months between**),
    or once: **Switch** on **Never: hold to the end** only buys. **On the first trading day of** is the month a yearly decision
    falls in, or **Counted from the first deposit**. The first deposit's day always counts. This is the strongest input: the
    more often one may decide, the less the answer means.
  - **A deposit between two decisions** waits in cash for the next one, or buys at once, on its own day, what the last one
    chose for it: a standing order. With one a stock is sold on a buying day only.
  - On the best days the days are searched too, among the first trading days of the months, with **Months apart, at least**
    between two of them, counted by the month. Beside it the results show the same plan with a trade every so many months
    from the first deposit.
- Four sections open on demand, each saying beside its title what it holds:
  - **Limits:** how the money is split, and what else the choice is held to ([below](#the-limits)).
  - **Cash:** **Money that waits earns** nothing (as it opens), a yearly rate (**Cash % a year, before tax**) or the Bank of
    Israel's rate as it was (**Less, % a year** takes a spread off it). It is **Held in** a money-market fund, taxed as a
    security, or a bank deposit, taxed 15% on its interest; **The management fee is taken from cash too** unless unticked.
  - **Costs:** **Buy commission %** (0.08) and **Sell commission %** (0.06), **Deposit fee %**, **Management fee % a year**,
    **Account fee ₪ a month**, **Least commission a trade, in the stock's currency**, **Currency conversion %** (paid only
    when shekels really become dollars or back, not between two dollar stocks) and **Whole shares only**.
  - **Tax, dollar and CPI:** **Capital gains %** and **Dividends %** ([Settings › Planner](learn:guide-settings#planner)'s
    until typed here), **Taxed on** (as in Market), **Inflation** (the actual CPI, or **Inflation % a year**) and **With
    the dollar's effect on dollar stocks**. **Count the surtax, 3% and 2% more on capital** is off until ticked: 3% on what a year's
    income has above 721,560 ₪, with **Other income a year ₪ (2026)** in it, and 2% more on income from capital that passes it by
    itself. It is 2026's rule in every year, its sums moved by the CPI.
- **Run** works in the background, with its share done and **Cancel**. **Reset inputs** brings the defaults back. The last
  form is kept in this browser.

![The Hindsight tab: the form, the answer and the way from the deposits](img/planner-hindsight.png)

The answer, from the top:

- One sentence, this run's warnings and **Assumptions**; the final sum, the net profit, the yearly return, and how far
  above an equal split and the S&P 500 it is.
- **How sure it is.** "Exact: no other plan under these limits leaves more" when the search proved it; otherwise the most
  any plan could leave, and the answer is between the two. The best fixed weights are the best mix **found**, with no proof;
  your own weights are not searched at all. With a limit on, the line also says what the same plan leaves without it, and
  fixed weights are listed under it. An account fee, a least commission and the surtax are counted in the numbers but not in the search, so another
  route may do a little better; with whole shares there is no such limit to show.
- **My money over time:** the best route's line, painted by what was held ([below](#my-money-over-time)).
- **From the deposits to the final sum:** what the prices, the dollar and the dividends added, and what each fee and tax took.
- **The final numbers** of the best route beside an **equal split** (every deposit split between the stocks and held) and the
  **S&P 500** (every deposit in SPY, held), on the same deposits, costs and tax. Both buy on each deposit's own day, so
  they can pass a route whose deposits wait long for a decision. With a limit on, **No limit** is the best route of the same
  plan without the limits and the holding times (for the best days: the one that trades every so many months). **Yearly return, net** is the one fixed
  yearly return that leaves the same sum on the same deposits; hover a row for what it means.
- **What each stock made**, with what the cash and the account's own fees did; the rows add up to the net profit.
- **What was done, by date:** a row for every deposit, purchase, sale and move to cash, with its units, price, rate, costs,
  tax, net profit, the cash after it and what everything would leave if sold that day. **Show** and **Of** filter it by kind and
  by stock; **Decisions that changed nothing** adds the decision days that kept what was held. While money sits in cash, the last
  column says what the best stock did meanwhile, before costs and tax. A long table has a row a year, which opens. A row's
  date marks its day on the graph.
- **Net profit between deposits:** a bar and a row for each stretch between one deposit and the next: what was held, the
  money at the start, what was put in, the money just before the next deposit, and the net profit in shekels and out of
  that money, before and after inflation. They add up to the whole net profit. **By** cuts the plan by calendar year,
  quarter or month instead; with one deposit it opens by year.
- Under them, five comparisons of the same plan ([below](#one-thing-changed-at-a-time)), the same plan over other
  periods ([below](#other-periods)), and what was there for somebody who did not know the future
  ([below](#could-it-have-been-known)), each on its own button.
- How the route is found, with the equations and an example to solve by hand: [Hindsight](learn:hindsight).

### One thing changed at a time

Each comparison searches the plan again with something changed, so it runs when its button is pressed, with its share
done and **Cancel**. It is of the run on screen: a new run clears it. Each has its **Download CSV**.

![The ladder: from an equal split to everything known in advance](img/planner-hindsight-ladder.png)

- **Show the ladder:** what knowing the future was worth, one thing at a time: the one best stock for all the money, the
  best stock for each deposit, and switching on your calendar. Every rung buys on each deposit's own day and has no limits,
  so a higher one never leaves less. The one exception is the first step: one stock may leave less than an equal split of
  stocks that joined on the way, and the page says so when it happens. Your plan and the S&P 500 stand beside the ladder and are not rungs of it.
- **Compare the rhythms:** decisions every 2 years, year, half year, quarter and month, from every month there is: the best
  month, the middle one and the worst, and what the best leaves when nothing is ever sold. **The months of** draws one
  rhythm's months. A plan that buys with every deposit goes on doing so. How far the best month is from the worst is luck, not a rule for the next years. A plan whose search is
  long (the best fixed weights, a range kept on every switch day, a few stocks out of many) or that picks the best
  days runs once for each rhythm. This is the longest of them: up to a minute or so.
- **Show what each input costs:** the best route searched again without each cost, tax and limit the plan has, and without the
  dollar's moves. **The route** says whether something else would have been bought or sold. The differences do not add up,
  as each input is left out alone. Without its moves the dollar stays at the first day's rate, which may leave more or less.
- **Compare the ways to deposit:** everything the plan puts in, at once on the first day or split evenly every year, half
  year, quarter or month until the end, beside the way you typed. Early money is longer in the market, so read the yearly
  return beside the profit. A plan that switches with every deposit goes on switching on the days you typed.

- **Find the best days to deposit:** the same sums on better days. **Each on its best day until the next** puts a deposit off
  until the day the next one comes at most (the last until the end), and **All of it on the one best day** puts everything
  in at once. The money buys on the day it comes; before that it is outside the plan and earns nothing. When your plan waits
  for its decisions, your own dates bought on the day stand between, so that the waiting is not taken for the day's worth. The days
  are chosen one deposit at a time and as if there were no limits: good ones, with no proof that no others leave more.

### Other periods

The same plan, with its stocks, limits, costs and tax, started on other days: was the answer the plan's, or only the
period's? The deposits move with the start, keep their distances and sums, and are cut at the end; repeated ones with no number of
times go on until it.

![The map: a start in each row and a length in each column](img/planner-hindsight-map.png)

- **Draw the map:** a start a year in each row (yours is marked) and a length in each column. A cell says how many times an
  equal split the best route left, and its yearly return after costs, tax and the CPI. **Paint by** colours it by the one or
  the other. A star: some of the stocks did not trade yet on that day, so there was less to choose from. A dash: no prices for it, or hover it for why it could not run.
- **A click on a cell** opens its period under the map: its numbers beside an equal split and the S&P 500, the best days to
  deposit in it, and what was bought and sold. **Use these dates** puts them into the form, with an **Undo**; **Run** then
  shows all of it.
- **Run every start:** your plan's own length from every month there are prices for, or every few months when there are more
  than 120. The graph and the table show the worst, the middle and the best start, and where yours stands among them.
- **Separate periods:** two starts a month apart are nearly the same days, so a hundred starts of five years in fifteen
  years of history are about three periods. The page says the number: with few of them the spread says little.
- Neither says anything about the choice of the stocks: they were picked today, knowing how they did.
- A plan whose search is long, or with more than 60 stocks, has fewer starts and lengths, so that it ends in minutes.

### With a study fund

**Compare with a study fund** puts the same deposits first into a study fund (keren hishtalmut), up to its yearly ceiling, and the rest into the
account. Nothing is taxed inside the fund, so a switch there costs only its commissions.

![The deposits in a study fund first, beside the account alone](img/planner-hindsight-fund.png)

- **Ceiling ₪ a year (2026)** and **The fund's management fee % a year** start from [Settings › Planner](learn:guide-settings#planner). The ceiling moves on
  every 1 January by the CPI, and is frozen in 2025-2027 as the law says; a year's deposits fill it first come, first in.
- **The table** has all of it in the account, the two together, and each of the two. The fund and the account are searched each by itself,
  under your own calendar and limits. The graph shows both ways, and **What was bought and sold in the fund** its route.
- **Six years:** the fund's money is exempt six years after its first deposit. When the plan ends before that day the page says so, and
  its sums are as if it were exempt.
- **What is not counted:** picking stocks takes a self-managed fund (IRA), whose rules may hold the stock of one company to 10%, ETFs aside. No official
  text of that was found, so it is said and not counted, and the fund's route may be one its rules forbid. An employee's deposits come
  through the salary, 2.5% of it from the employee and 7.5% from the employer.

### Could it have been known

The most is what was there for somebody who knew everything. **Run the ways that know nothing** shows how much of it was
there without that, on the same deposits, costs, tax and calendar, with no limits.

![The ways that know nothing under the most, and where they stand among random routes](img/planner-hindsight-known.png)

- **The last winner** buys, on each decision, the stock that made the most in the months before it, and **the last loser** the one
  that made the least. **Look back, months** is how many months, until the day **before** the decision: neither sees the
  price it buys at. **Equal split** and the **S&P 500** are the ones of the final numbers.
- **Money may wait in cash:** when no stock rose, both rules hold cash, and the random routes may pick it too. Unticked,
  every decision buys a stock.
- **Of the most** is a way's final sum out of the best route's, when that buys on each deposit's own day as they do. The
  S&P 500 is not one of your stocks, so it may pass it.
- **Random routes:** a stock (or cash) picked at random on each decision, 10,000 times, or all the routes there are when they
  are fewer. The graph shows what they left, on a scale where each step multiplies, and where each way stands.
  **Left more than** is the share of them that left less: near 50%, a rule did no better than chance.
- **What the two rules bought:** each decision, the stock, and the change it was picked by.
- **Does a winner go on winning:** all the history of your stocks, cut into periods as long as the look-back. Of each two
  neighbours: how often the winner of the first was first in the second, and how many of the others it beat, beside what
  chance alone would give. A small chance (under 5%) is a hint; with few periods nothing here is a proof.
- The stocks were picked today, knowing how they did, so all of this looks better than it would have.

### The limits

With no limit all the money goes to one stock at a time, as that is where the most is: a sum with no meaning but its
size. The **Limits** hold the choice to something closer to a portfolio.

![The Limits: a range for each stock, and a limit that does not go with it](img/planner-hindsight-limits.png)

- **How the money is split:**
  - **All of it in the best stock**, as it opens.
  - **Each stock within a range:** **Each stock at least %** and **Each stock at most %**; the search picks the shares inside
    it. **A range of its own for a stock** opens a row a stock (the name with **at least %** and **at most %**), and
    **Same range for every stock** drops them. **The range is** of each purchase, so what grows is not sold for it, or of
    the whole account, which is brought back inside it on every switch day by selling and buying.
  - **My own weights:** the name of each stock with **weight %**, or **Split evenly**. What they leave of 100% stays in cash.
  - **The best fixed weights:** the ones that would have left the most, each inside the range, in whole percents: found by moving parts of them while that leaves
    more, so another mix may be a little better.
- **The weights are kept** with new money only, which goes to what is under its weight, and nothing is sold (as it opens);
  on every switch day, by selling and buying; on a switch day when some weight is **Off by more than, % of the account**; or
  at each purchase only, and then every stock drifts. A stock that does not trade yet leaves its weight to the others.
- **Limit the switches:** **Switches at most, each of the whole account.** Selling everything to buy another stock is one
  switch, to cash too. With 0 the account stays in one stock to the end.
- **Different stocks at most:** in the whole plan; 0 is no limit.
- **Always invested: no waiting in cash:** the money is in stocks from the first day one may buy, in a bad year too. What
  no stock may take under its most waits for the next buying day.
- **Hold at least (months)** and **Hold at most (months):** each purchase of a stock; 0 is no limit.
- **A limit that does not go with another is disabled**, and the line under it says why and what to change. A switch moves
  the whole account, for example, so the switches cannot be counted while the money is split.
- Lots are sold in the order they were bought. When a later purchase was to be sold first, the account leaves a little less
  than the search said, and the answer is shown as a range.

### My money over time

![The graph of the money: the areas in the colours of what was held, cash hatched, and the S&P 500 beside it](img/planner-hindsight-graph.png)

- **The line** is what would be left if all of it were sold that day, after the commission and the tax. So a switch does not
  make it jump: its tax was already off. The other choices are the same in shekels of the first deposit's day (**Net, real**),
  and what was held before a sale's costs and tax. The dotted line is what was put in.
- **The colours** are of the names: each has one, here and in the tables, and keeps it for the next plan. Click a name under
  the graph to change its colour (**Colour of** and the name); **Reset colours** drops your own. Cash is grey and
  hatched. Past twelve names the ones held least share a grey.
- **Scale:** on **Linear** the holdings of a day stand one on the other and add up to the line. On **Log** the same slope is
  the same yearly growth, but parts do not add up by eye, so the area has the colour of the largest holding and the strip
  under it shows every share. **Auto** picks log when the money is under a quarter of its top for half of the days.
- **Equal split** and **S&P 500** add their lines, net, on the same deposits; with a limit on, **No limit** (for the best days:
  **Every 12 months**, or what you typed) adds the plan without it.
- A triangle is a deposit and a dot is a purchase or a sale: a click on one opens its rows in **What was done, by date**. Where
  they would touch, zoom in to see them.
- The pointer reads a day: the money, the profit so far, what was put in, what was held and what was done. Drag across the
  graph to zoom, **Reset zoom** to see all of it, and **Download PNG** for a picture. A plan of more than five years is
  drawn from the lowest and the highest day of every few, and from every day something was done on.

## Apartment

An apartment bought with equity and a mortgage, held and sold.

- **Apartment:** **Price ₪**, **Equity ₪** (the loan is the price less the equity), **Bought on** and **Sold on** (the
  sale is on the last whole month from the purchase, on or before "Sold on"). When **Bought on**, **Sold on**,
  **Equity ₪** or the tracks stop a run (a sale less than a month after the purchase, more years than allowed, an
  equity above the price, a loan with no track, dates past the published data), the message names the input, with **Go
  to the field**.
- **Value path:** **Assumed growth** (**Growth % a year**, **Growth standard deviation %** and **Draw a value
  path**, seed 2) or **Dwelling price index (CBS)** with its **Region of the index** (all of Israel or one of six
  districts). Past the index's last publication the value is held flat, with a warning. **Own volatility % a
  year** is the apartment's own noise around the index (one apartment moves more than the average, by that much a
  year), used only by simulations.
- **Mortgage**, up to three tracks:
  - **Track 1 type:** fixed or variable rate, unlinked or CPI-linked, or prime. Choosing a type fills a starting
    rate.
  - **Track 1 share** (of the loan), **Track 1 years**.
  - The rate: **Track 1 rate %** (fixed), **Track 1 spread on prime %** (prime is the Bank of Israel rate plus 1.5
    plus this spread) or **Track 1 first rate %** (variable: it moves with the Bank of Israel rate at each reset,
    **Track 1 rate resets every (years)**, by the Bank of Israel rate's change since the last reset). Rates do not
    go below 0. With a [rate path](#a-rate-path) on, the path sets the rates.
  - **Track 1 repayment:** Spitzer (equal payments), equal principal, grace then Spitzer, or a balloon.
    **Track 1 grace months** and **Track 1: the interest accrues until the principal is paid** (full grace).
  - A CPI-linked balance grows with the index of the payment's month (no "known index" lag).
  - **Remove track 1**, **Add track**.
  - **Repay early, or invest?** opens the [Mortgage](#mortgage) tab with this loan in it.
- **Bank of Israel rate:** **Assumed** (**Assumed rate %**, with a **Rate shock %** from **Shock after (months)**
  on: it moves the assumed rate once, to test the payments) or **Actual (Bank of Israel)**, the rate published on or
  before each month.
- **Rent:** **Rent** (**I live in it** counts the rent you save as income, **Rented out** counts what you receive,
  or **Not counted**), **Rent ₪ a month**, **Rent grows** (with the CPI, with the value, or a fixed **Rent growth %
  a year**), **Vacancy %** and **Tax on the rent %** (rented out only; 10 % by default, no source).
- **Costs:** **Lawyer % of the price**, **Broker at the purchase %**, **Renovation ₪** (purchase costs), **Maintenance
  % of the value a year**, **Insurance ₪ a year** (CPI-indexed), **Selling costs %** and **Early-repayment fee % of
  the balance** (at the sale: one percentage you type; **Mortgage tab** computes [the law's](#the-bank-s-fee)).
- **Purchase tax:** **Purchase tax table** (the built-in tables, your saved ones, or **No tax**). Each bracket has
  its **Purchase tax bracket 1 up to** and **Purchase tax bracket 1 rate %**; each slice of the price is taxed at its
  own rate. **Add Purchase tax bracket**, **Remove Purchase tax bracket 1**; **Purchase tax: name to save under** and
  **Save purchase tax table** keep your table in this browser; **Delete it** (once a saved table is picked) asks
  first, then deletes it.
- **Betterment tax (at the sale):** **Betterment tax table**, **Betterment tax rate %** (of the real gain: the net
  sale price less the CPI-indexed cost), **Single home: exempt up to the ceiling** with its **Exemption ceiling ₪**
  (only the share of the value above the ceiling is taxed), and **Linear split: the gain's share before 2014 is
  exempt**. **Add Betterment tax bracket** replaces the rate, the exemption and the linear split by brackets on the
  real gain. A table is saved like the purchase tax's.
- The results: the net worth at the sale, the yearly return, the mortgage tracks and schedule, the rate stress (the
  highest payment with the Bank of Israel rate 1, 2 or 3 points higher from the second month on), and the path
  until the sale.
- **The apartment along the plan:** its value, the mortgage's balance and the net worth if it were sold on that day (the
  value less the selling costs, the balance and the tax), from the purchase to the sale; read, zoomed and saved as
  Market's chart.
- **Loan to value** (with a mortgage): what is still owed as a share of the apartment's value on each month. It falls
  as the loan is repaid and as the value grows, and rises when the value drops or a linked balance grows.
- More in [Rent or buy](learn:rent-or-buy) and [Mortgage tracks](learn:mortgage-tracks).

### Where the tax numbers come from

- The purchase-tax brackets of a single home (valid from 16 January 2025, frozen until 15 January 2028), the
  additional-home provision (until 31 December 2026) and the betterment ceiling of ₪5,008,000 (2025 to 2027) are
  taken from the Israel Tax Authority's real-estate directive 1/2026.
- The 25 % betterment rate and the linear split are the law's general rules, modelled without their conditions
  (the holding period, who may use the linear split); no source is cited for them in the app.
- The validity dates are notes only: nothing checks your plan's dates against them.
- Not modelled: the ceiling of the rent exemption, and the surtax on high incomes but in Compare's
  [At constant rates](#compare).

## Mortgage

You have money and a mortgage: repay a part of it early, or invest the money? The tab puts three ways side by side:
**Invest**, **Repay and shorten** (the same payment, fewer of them) and **Repay and lower** (the same end, a smaller
payment). In all three the same money leaves the household every month: what a repayment saves is invested as it is
saved, until the day the repaid track would have ended.

**What to do with the loan** switches between that, **Repay or invest**, and **Refinance**:
[replacing the loan by a new one](#refinance). Both use the same loan and the same years ahead, and each keeps its answer.

![The Mortgage tab after a run](img/planner-mortgage.png)

- **The loan:** **Taken on**, and up to three tracks. **A track's amount is** what is left of it today, or what was
  borrowed (the app then computes what is left). Each track has its **Track 1 amount ₪** and **Track 1 months from its
  start** (a line says on which day it ends); the type, the rate, the repayment and the grace months are those of the
  [Apartment](#apartment) tab. An example is there on the first visit: ₪1,000,000 left for 20 years, a third each fixed,
  prime and CPI-linked. **Add track**, **Remove track 1**.
- **From another screen:** **Repay early, or invest?** under the Apartment tab's tracks, and beside each loan of
  [Net worth](learn:guide-portfolio#other-assets-and-loans), open this tab with that loan. **Undo** in the message puts
  back the one that was here.
- **The repayment:** **Repaid from** picks the track, **Amount repaid ₪** or **All of the track**, and **Repaid on** (empty:
  today; a later day counts the payments until then). **Ten days' notice given** saves a part of the fee. The rest is about
  [the bank's fee](#the-bank-s-fee).
- **The money:** **It comes from** new money that is not invested yet, or
  [a sale of one of your holdings](#money-from-a-holding).
- **The years ahead:** **The money invested earns % a year** (your number, after the account's fees; 6% at first), **Tax on
  the real gain %** (from [Settings › Tax](learn:guide-settings#tax) until you type one here), **Prices rise % a year**, and the
  **Bank of Israel rate from the repayment on**: as it is today, or typed (**Bank of Israel rate after the repayment %**).
  Prices rise 2% a year here at first, and not by the Planner's own inflation. Until a later repayment they always rise 2% a
  year: what you type counts from the repayment on.
- **The three ways:** the fee, the next payment of all the loan, how many payments the track has left, what is paid to
  the bank from now on, and what the account holds at the end after tax, also in the money of the repayment's day. **What
  investing leaves above it** is the account of **Invest** less the account of that way; below 0, repaying leaves more.
  **Download CSV** has the same table.

The tab computes and shows. Nothing is sold, written or sent, and it is an estimate, not financial advice. More on the
tracks in [Mortgage tracks](learn:mortgage-tracks).

### The return that decides

The yearly return at which investing and repaying leave the same. Above it investing leaves more, below it repaying does.

- It is after the account's fees and with the tax at the end on the gain above the rise of prices. Below it, the same above
  the rise of prices, and with no tax at all: that one is near the loan's own rate, less what the fee costs.
- **Investing against** picks which way of repaying the graph shows. The graph is the difference at the end for every
  return; it crosses 0 at the return that decides, and the other dot is your return.
- Repaying earns the loan's rate for certain. No investment's return is certain, so a return a little above the one that
  decides is not a reason by itself.
- **Draw worlds of the rate and the CPI** adds three rows: the return that decides in 1,000 worlds, drawn from the Bank of
  Israel's rate and the CPI since 1994. A fixed unlinked track hardly moves; a prime or a CPI-linked one does. Those years had
  rates above 10%, which pull the range up.

### Which track to repay first

The same money to each track by itself (all of a track that has less left): what is repaid, the bank's fee, and the return
investing needs against it, for the way picked in **Investing against**. The higher that return, the better the track is to
repay first, and the sentence above the table names it.

- The three last columns are the Bank of Israel's rate a point below the one assumed after the repayment, as assumed, and a
  point above. Prime moves with it, and a variable rate, linked or not, at its next change; a fixed one does not.
- An average rate you typed for the fee is the picked track's alone.

### Every start in history

What if the same repayment had been made at another time? The loan is moved to every month there is history for: as much is
left, for as long, with the Bank of Israel's rate, the CPI and the market of those months. **Run every start** runs in the
background, with its progress and a **Cancel**.

![The starts of ten-year loans, split by the Bank of Israel's rate](img/planner-mortgage-history.png)

- **The money goes into** the mix of the [Market](#market) tab with its fees (**Change the mix** opens it), or **Today's
  portfolio**: your securities by their part today, brought back to it every month since 2000, with the stand-ins of the
  [Stress](learn:guide-portfolio#stress) tab before a young one had prices. You chose them knowing how they did, so its
  starts look better than what anyone could have known.
- **First start**, **Last start** and **A start every** month, 3, 6 or 12 months. With both days empty, every start that can
  run does: from the Bank of Israel's data of 1994 (a loan taken four years before its repayment starts in 1998) or the
  mix's first prices, to the last loan that has ended.
- **The rates move with the Bank of Israel's:** a rate that is not linked was as far above the Bank of Israel's then as it is
  now, and so were the average rates of the fee; a linked rate stays as it is today to the end. It is an estimate: a long
  fixed rate moves less than that. Unticked, every loan starts at today's rates; prime, and a variable rate that is not
  linked when it changes, still follow the Bank of Israel's.
- **Loans of** picks the length: your own, and 5, 10, 15 and 20 years. All the loans of a histogram have one length, and only
  their start moves. **Every length** has them all in a table, and says why a length has no start.
- **Against** picks the way of repaying, and **Measured in** what is counted: shekels of the start's day (what investing
  leaves above repaying), or the points by which the money's yearly return passed the return it needed.
- The histogram has all the starts, then the thirds of them by the Bank of Israel's rate on their day. The handles start at 0
  and at the right end, so the first sentence is how often investing won.
- **The two measures can disagree, and by much.** The return needed is a constant one. In history the payments saved are
  invested later, at the prices of their own months: after a fall they buy cheap, and may leave more than money that passed
  its needed return. The screen counts those starts. The shekels are what was left.
- **Separate loans:** two starts a month apart are nearly the same years. Since 1998 there is hardly more than one separate
  loan of 20 years, so this is how history went, and little about the next years.
- **Download CSV** has every start of every length, both ways.

### The bank's fee

The most the Banking Order on early repayment allows, part by part, for the two ways of repaying. The bank's own statement
decides.

- **Operational:** ₪60. **Without ten days' notice:** 0.1% of what is repaid.
- **The CPI's average rise:** for a linked track repaid on the 1st to the 15th of a month.
- **Discounting:** when new mortgages are cheaper than yours, what the bank loses until the track ends, or until its rate
  next changes. When they are dearer it is below 0, and lowers the other parts. Prime has none.
- **Reduction for the time since the grant:** 20% of the discounting after three years, 30% after five.
- **A shorter loan's fee, by the bank's choice:** the order lets the bank discount a shorter loan in two ways. The dearer one
  is used until you pick another, and **By the bank's other way** shows the other.
- **Average rate now** and **Average rate at the grant:** what new mortgages cost on the day, and what they cost when yours was
  granted, by the time left. Each is the Bank of Israel's, from a copy in the app, or typed.

### Money from a holding

**A sale of one of my holdings** takes the money out of the [Portfolio](learn:guide-portfolio): pick the **Holding**, and
**Sold at the last close** or a **Price** of yours.

- The app finds the units that leave the repayment and its fee after the sale's commission and this year's tax, as the
  Portfolio's simulated sale does. **What is sold** shows them.
- **Invest** then means keeping those units: their tax is paid at the end, on their real gain since you bought them. Selling
  pays it now, so the more the holding has gained, the lower the return that decides.
- A dollar holding is counted as if the dollar rises with the CPI from the repayment on. A dollar that stays where it is
  makes the return that decides higher, up to about half a point; one that rises faster makes it lower.
- The sale's tax is this year's, by your ledger, with the surtax when your income is typed. The tax at the end is one rate,
  the field's.
- Claude does not read it.

### Refinance

Your bank, or another one, offers a new loan in place of yours. What is left of the lower rate after the fee of leaving the
old one?

![A mortgage refinanced, the fixed track at 4.2%](img/planner-mortgage-refinance.png)

- **The new loan:** **Repaid on**, **Ten days' notice given, or the same bank lends** (then the fee has no part for a missing
  notice), and **The fee is paid** in cash on the day or added to the new loan. **Other costs** is all the rest in one number:
  an appraiser, opening the file, registering the mortgage. It is ₪0 at first, and the screen reminds you.
- **Each track** is refinanced or stays (**Refinance Track 1**). **Track 1 is replaced by** the same kind or another one.
  **Track 1 new rate** is today's average of such loans until you type the bank's offer (for prime, its spread), and
  **Track 1 new length** is as long as is left, or typed. Another kind is compared by the Bank of Israel rate and the prices
  you assume in **The years ahead**, so its answer depends on them.
- **What is gained** is all the payments saved, in the value of the day: each is worth less the later it is, by the average
  rate of new mortgages for the time your track has left. For a fixed rate, that is the rate the law discounts the fee by. **What is paid from
  now on** is beside it in plain sums: a longer loan pays more and may still gain. **That is back after** is when the payments
  saved have covered what was paid on the day.
- **Track by track:** each has a gain of its own, so you can refinance one and leave another. **Pays below** is the new rate
  at which nothing is gained; **The rate that decides** draws it, for the track picked in **The new rate of**.
- **A fall of the rates alone gives almost nothing.** The fee takes what the bank loses by it, less a reduction of 20% three
  years after the grant and 30% after five. A loan that was above the average when it was taken keeps that part too.
  A variable rate's fee counts only until its next change, so what falls after it is gained as well, if no rate moves. The
  rest of a gain comes from an offer below the average, and **Where the gain comes from** shows both. Prime, and a rate that changes every year, pay ₪60 and no more.
- **Now, or later:** the next days on which the fee is lower: the reductions, and the day a rate changes. The rates are taken
  to stay. **The offers may rise by** is how much worse the offers may get until then before waiting leaves less.
- **The bank's fees** has the parts of [the bank's fee](#the-bank-s-fee) for each track. The law speaks of a loan and not of
  tracks; here each track is a loan of its own, so ₪60 is counted for each.
- **Download CSV** has a row for each track.

### Every month since 2013

How often did refinancing pay? **Run every month** takes the same track in every month the Bank of Israel publishes average
rates for (CPI-linked ones since 2011), and refinances it some years later, at the average rates of that day.

![Loans refinanced after four years, split by what the rates did](img/planner-mortgage-refinance-history.png)

- As much is left on the day as today. The loan's rate is the average of its day and the offer's the average of the day it is
  refinanced on, each as far above or below as yours are today. So a good offer today is a good offer in every month.
- **Refinanced after** picks the years, from 1 to 10. The histogram has all the starts, then those since which the average
  rate fell and those since which it rose or stayed. **By the years until it** has them all in a table.
- **Refinanced in history** picks the track. Prime, and a rate that changes every year, have nothing to sweep: their fee is ₪60.
- There are some thirteen years of these rates, so the starts hold only a few separate loans. It is how it went, and little
  about the next years.

## Compare

The apartment against the market on the same money: on each day, both options spend the larger of their two
outflows (an apartment's equity and purchase costs, then its monthly payment and owner costs less rent, or a
deposit), and an option that spends less invests the difference in its market mix (or in the other option's mix if
it has none). See [Same money](learn:same-money).

- **The two options:** **Option A: apartment**, **Option A: its own market deposits**, and the same for B. By
  default A holds the apartment and B nothing, so B invests what A spends. Both options come from the Market and
  Apartment tabs (option B's own forms once **Option B is the same as option A** is unticked). With **Add an
  option** the card is **The three options** or **The four options**, with C and D's boxes too (by default C holds
  an apartment and its own deposits, D its own deposits).
- **Three or four options:** all of them run on one budget: on each day every option spends the most that any of
  them spends, and each one tops up the difference into its own mix (or, without one, into the first other option's
  mix, A to D). So options A and B among three are not A and B alone: the top-up of each is to the most of all, not
  of the two. **Pair to study** (**Options A and B** by default, any two of them) chooses the two that the cards,
  the breakeven values, the lead, the regret, the sensitivity and the history's p(win) compare; another pair runs
  what is on screen again, and a pair already run comes back at once. Every option is ranked beside them: the
  **Every option** table (each one's end value, end value real, its score by the objective and its place, a tie
  sharing it) after **Compare**, and **Every option ranked** (P(best): the share of the starts or worlds where it
  scores highest, a tie of several sharing it; its median score; and **Beats X**: the share where the row's option
  scores above the column's, a tie counting half) after **Run history** or **Simulate**. The win map names the best
  option of each cell by its letter (= for a tie at the top), and the simulation's histogram has a panel per
  option. Saved scenarios keep the options, their count and the pair; one saved with two options loads as those two.
- **The card's summary:** a line for each option (its apartment: price, equity, tracks and dates; its own deposits;
  its mix). When option B has its own forms, **N inputs differ** opens a table of only the inputs that differ
  (**Input**, **Option A**, **Option B**); the inflation is left out, since a comparison runs on option A's. With no
  apartment and no deposit in either option, the run stops and **Go to the field** leads to this card.
- **Forced sale discount %:** the price cut in the liquidity table, a sale under pressure.
- **What counts as better:** the objective the results rank by (see
  [What counts as better](#what-counts-as-better)); the objectives of withdrawals are greyed here.
- **Compare:** runs the plan once. Each apartment sells on its own **Sold on**; the comparison ends on the later
  sale (or on option A's market end with no apartment), and an earlier sale's net waits in its option's mix until
  then. The results: each option's end value and yearly return, the net worth over time, the
  sensitivity of the gap to ±1 point of growth, mortgage rate and market return, ±10 % of rent and ±5 points of
  tax, a split of the apartment's result into appreciation, rent, leverage and costs, and who leads at each
  possible exit. **Breakeven values** lists every value of an input at which the two end equal: the appreciation, the
  market's return, the mortgage rates, the rent and, when exactly one of the two holds an apartment, the **Apartment
  price** (your equity as entered, the rest borrowed) and the **Equity** put into the price as entered (with a loan),
  each with the share of the price that is then borrowed. When it is not one value, the card says who is ahead on
  each stretch (**Equal at every value**: the two never differ).
- **History:** **First start**, **Last start** (empty: as far as the data goes), **A start every** (1, 3, 6 or 12
  months) and **Move the tracks' rates with the Bank of Israel rate of each start** (it needs **Actual (Bank of
  Israel)** rates in the Apartment tab: your rates are then today's quotes, and a fixed or variable track that is
  not CPI-linked moves by the Bank of Israel rate on the window's purchase day less today's). The apartment's value,
  the rates and the CPI follow history only where their tab reads them from history. **Run history** runs the same
  plan from every start: the share of starts each option won (a tie counts half), and the breakeven growth, market
  return, rate shift and rent. **Distribution over the starts** is a histogram of the starts for each option, by the
  **Measure** picked, with the two handles of the simulation's: a share of the starts, not a chance. Overlapping
  windows are not independent; the page counts how many are. Every window uses the same rent yield, since there is no
  rent history.
- **Simulation:** **Simulation method** (**Block bootstrap**: months of the past drawn in blocks of **Block length
  (months)**, every series of a month moving together, the market as the mix's own history; or **Monte Carlo**: the
  market as one modelled asset in shekels, not the mix, its mean and volatility estimated from the mix's history or
  entered, and an assumed apartment value tied to it by the correlation), **Worlds** (10 to 10,000), **Monthly net
  income ₪** (it rises with the CPI) and **Payment stress above % of income** (0 income skips the stress check).
  Each world is another history: what a tab reads from history (the apartment's value, the rates, the CPI) is cut
  from it in blocks in both methods, and what it assumes is drawn from its mean and spread, whatever its "draw a
  path" box says; the Bank of Israel rate jumps where blocks meet. **Simulate** runs the plan in every world;
  under the buttons a bar shows its share done and the time left, and **Cancel** stops it.
- More ways to draw the worlds (TY6), in the same **Simulation method** select: **Stationary bootstrap** (blocks of
  a random length, **Block length (months)** on average) and **Single months** (history month by month, so no slump
  lasts longer than chance makes it), both still the mix's own history; **K2's family** (each asset of the mix drawn
  from a **Family**, normal, Student-t with its **Degrees of freedom ν**, uniform, Laplace or skew-normal with its
  **Skew α**, and the layers **Memory φ (AR(1))**, **Jumps a year λ** with **Jump mean %** and **Jump spread %**,
  **GARCH α (shock)** and **GARCH β (persistence)**, each at its own mean and volatility measured on the history the
  assets share, tied by their correlation; with **Estimate the market from the mix's history** unticked, one market
  at the typed mean and volatility replaces the mix); **Two regimes** (one market that switches between a bull and
  a bear state: **Bull mean % a year**, **Bull volatility % a year**, **Bull stays % a month** and the same for the
  bear, typed, not measured). With history's methods, **Rescale history's months to a typed mean and volatility**
  moves every month by one map, so the drawn months keep their order of good and bad but reach **Rescaled mean % a
  year** and **Rescaled volatility % a year**.
- **A crisis first:** a crisis of the list (the US: 1973-74, 2000-02, the lost decade 2000-09, 2007-09, 2020, 2022;
  Israel: 2001-03, 2008, 1983-85 and the real fall of dwelling prices 1997-2008) or **A window of my own** (**Crisis
  starts** and **Crisis months**). Every world starts with what each series of the plan did then (the mix, the CPI,
  the shekel, the dwelling index, the Bank of Israel rate), and the world follows from its own first month, cut to
  the plan's length; an apartment of an assumed value grows at its median through it. A crisis the plan's data does
  not reach is greyed, with the series and its first month; one is refused with a rate and inflation scenario, and
  with an assumed return. **Simulate** then also runs the same worlds without it, and **With and without the
  crisis** shows both: each option's median and 5 % percentile of the real end value, and the chance the first
  wins. A crisis that cannot be played fails the run, with why.
- After Simulate: **Measure** (the end value or the yearly return, real or nominal, and **By the objective** when
  the objective is not the end value, then shown first) and the range **Lower bound a**
  to **Upper bound b**, as sliders and as fields: each option's share of worlds in the range, with a 95 % interval
  of the simulation's error only.
- **Where the end value comes from** (after **Compare**): a waterfall from each option's own money to its end value,
  every option on one axis: the top-ups, the purchase tax and costs, the interest, indexation, owner costs and rent,
  the appreciation, the sale's costs and the betterment tax, the account's fees, commissions and taxes, and its
  growth with dividends; the principal repaid is no step. **Steps** (**Detailed**, or **Grouped** into own money,
  top-ups, interest and indexation, rent, costs and fees, taxes and growth) and **Values** (**Real (today's
  shekels)**, with an Inflation step for what the money put in early lost to prices, or **Nominal**); the steps add
  up exactly to the end value. Hover a row for every option's amount. See
  [Where the end value comes from](learn:waterfall).

  ![Where the end value comes from, real and detailed](img/planner-compare-waterfall.png)
- **Breakeven map:** **Draw the breakeven map** runs the plan at every pair of constant rates, the apartments' yearly
  appreciation from −2 % to 10 % across and the market's yearly return from −2 % to 14 % up (221 runs, in the
  background: a bar shows its share done and **Cancel** stops it). Each cell is shaded by A minus B of the pair
  (grey for a tie, A's colour where A leads, B's where B leads, four steps each way; by the objective when it is not
  the end value, else by **Values**), with the line where the two end equal and the plan's own point (on the edge
  when it is off the map). Hover a cell for its rates and the difference. The map stays while the plan is the one
  it was drawn for. A market return on which the two are equal more than once shows each point as a dot. See
  [The breakeven map](learn:breakeven-map).
- **At constant rates** (after **Compare**, when exactly one of the pair is an apartment): the same plan with every rate
  constant, starting from its own yearly averages. Its sliders change this section only; the forms stay as they are.
  - The cards: the difference and each option's end value at these rates, every value of the chosen input at which the
    two end equal, and what the refinancing alone adds when it is on.
  - **Difference against** picks the input the chart runs along: the ring is the input now, a dot is a point where the
    two are equal. The line under it says who is ahead on each stretch.
  - **Case** sets several inputs at once: **The plan**, **No taxes or account fees**, **No inflation**, **No loan**,
    **The market earns the loan's rate**, **The apartment grows like the market**; a slider you move makes it
    **Moved by hand**. A case turns the refinancing and the surtax off.
  - **The parts**, under the chart: each in shekels of the last day; they add up to the difference. Under them, what the
    comparison's own day-by-day engine gives at the same rates, and what the pair gives on the plan's own paths.
  - **Rates:** **Market return** and **Of it, dividends**, **Apartment appreciation**, **Loan rate**, **Inflation**, and
    **Rent growth** when the plan's rent grows at a rate of its own.
  - **Apartment:** **Price**, **Equity**, **Holding time**, **Rent a month**, **Vacancy** when it is rented out,
    **Maintenance a year** and **Selling costs**.
  - **Taxes:** **Capital gains tax**, **Dividend tax**, **Purchase tax** and **Betterment tax**; **Gains tax on** (as planned,
    the nominal gain, the real gain or the law's); and **Surtax in the year of the sale**, with **Other income that year**.
  - **Account fees:** **Deposit fee**, **Management fee a year**, **Monthly fee**, **Buy commission** and **Sell commission**.
    A fee or a tax you move changes both options' accounts.
  - **Refinancing:** **Refinance the loan on the way** borrows the balance again for the months left: **Refinanced
    after**, **New loan rate** and **Cost, of the balance**.
  - **Reset to the plan** puts everything here back.
  - Constant rates are not a history: two plans with the same average can end far apart. See
    [Constant rates](learn:constant-rates).

  ![The apartment against the market at constant rates](img/planner-compare-constant.png)
- **Net worth by month** (after **Run history** or **Simulate**): each option's real net worth month by month
  across the windows or worlds, the pair as its median with the middle half and P10 to P90 bands, another option
  as its median, dashed; under it the chance that A is ahead of B on each month by the objective (a goal and a
  slope follow the net worth), and with three or four options each one's P(best) by month. Hover a month to read
  them. See [The net worth fan](learn:net-worth-fan).

  ![Net worth by month across the history windows, and the odds by month](img/planner-compare-fan.png)
- **A against B, one point each** (the options' names): every window or world as a point, A's score across and B's up, with the
  diagonal where they are equal. **Colour by** shades the points by **Market return**, **Inflation** or (in
  history) **Start year**, in four steps by their quartiles. A click on a point draws that window's or world's net
  worth in **Net worth along the plan** (its heading then names it), and **Back to the plan as typed** returns to
  the plan's own run; the cards stay those of the plan as typed. See
  [One point per world or start](learn:outcome-scatter).
- **With and without the rate path** (when the rate path is on): after **Compare**, **Run history** or
  **Simulate**, a table of each option's end value and the gap, nominal and real, for the plan with the rate path and
  without it (the index chosen under Inflation and each apartment's own rate), and two charts of the path beside
  history's: the Bank of Israel rate, and the CPI from 100 on the first day. History stops where its
  data does.

  ![With and without the rate path: the table and the path against history](img/planner-rate-scenario.png)
- **Saved scenarios:** **Scenario name** and **Save scenario** save the Market, Apartment, Compare and Withdraw tabs
  (it reads **Replace "…"** when the name is taken); once one exists, **Saved scenario** with **Load scenario** (it
  replaces what the tabs hold, with a toast whose **Undo** puts them back) and **Delete scenario**, which asks first
  (**Delete "…"** or **Keep it**). **Its option to load as B** (**Option A** at first) and **Load as option
  B** load that one option of the saved scenario as option B, keeping option A (with **Undo** too).
- More in [Overlapping windows](learn:overlapping-windows), [Simulated worlds](learn:simulated-worlds),
  [Risk metrics](learn:risk-metrics) and [What the answer depends on](learn:what-the-answer-depends-on).

## What counts as better

One objective for the whole Planner, chosen in Compare's or Withdraw's **What counts as better** card, saved with a
scenario and taken from Settings › Planner for a new one. Each result is scored on its net worth in shekels of the
first day, ending at its value after the exit costs and the tax (a sale at the end is not counted as a fall).

- **End value** (the default), **Net worth averaged over time**, **End value less a drawdown penalty** (with
  **Drawdown penalty λ**), **Growth over the last years** (with **Last years**) and **Reaching a goal** (with
  **Goal, real**; 0: the money put in, or in Withdraw what there was on the first day).
- In Withdraw only: **Total withdrawals**, **Present value of the withdrawals** (with **Discount rate %** and
  **Weight of what is left**), **Certainty-equivalent income** (with **Risk aversion γ**) and **Worst year's
  income**. Compare has no withdrawals: such an objective is scored there as the end value, and the run says so.
- The results name the objective: Compare's cards (each option's value and the difference) and its breakevens
  (they follow every objective but a goal, which keeps the end value), the history's and the simulation's
  P(A > B), median difference and dominance, the simulation's **Measure**, and in Withdraw a histogram of the
  objective over the starts or worlds (a goal: the share that met it), a card on a single run and a column in the
  side-by-side table. At the end value nothing changes. The tornado and the sustainable amount keep their own rules.
- More in [What counts as better](learn:what-counts-as-better).

## Start from my portfolio

**Start from my portfolio** (on the Market tab, and on the Withdraw tab for a capital you enter) opens a list of
your real accounts ([The real portfolio](learn:guide-portfolio)); at first the accounts of securities are ticked,
not the funds valued by their balances, whose tax differs. **Fill the plan**:

- **Market:** the holdings by today's value become the mix, and today's value one deposit on the plan's first day
  (the earliest of its deposits); the recurring deposits are dropped.
- **Withdraw:** today's value becomes the **Starting capital ₪**, and the lots' shekel cost (with the cash) over the
  value the **Cost share %**, so the tax on the withdrawals reads the real gain; the holdings become the mix too.

A holding with no bars stays in the value and out of the mix, and the toast names it; a fund's value counts as its
cost (the ledger has no lots for it). Everything stays editable, and the toast's **Undo** puts the form back.

## Withdraw

A monthly withdrawal from an account, net of tax and fees, until the account or the years run out.

- **The account:** **The account is** (**A capital I enter**, or **What the Market tab's plan accumulated**, its
  lots sold first-in first-out from the plan's end day: the oldest lot first within each asset, each lot taxed on
  its own, so its capital and cost are not typed and there are no bounds). For a capital: **Starting capital ₪**,
  **Cost share %** (the part of the capital that is cost, not gain; the rest is gain, taxed when sold), **Capital
  bought on** (optional: the average day it was bought, from which its cost is linked to the CPI or the dollar as the
  Market tab's **Taxed on** says; empty links it from the first day, and on the nominal gain it changes nothing) and **The
  account grows by** (the Market tab's mix over history from the start day, or an assumed **Yearly return %**, an
  effective yearly rate in shekels, the same every month; both with the Market tab's fees and taxes).
- **Include an apartment I own:** adds an apartment held from the first day: **Value today ₪**, **It grows by** (an
  assumed **Yearly growth %** or the dwelling index), **The apartment is** (lived in, or rented out with its **Rent ₪
  a month**, **Vacancy %** and **Rent tax %**), its **Maintenance % a year** and **Insurance ₪ a year**, a fixed-rate
  **Mortgage left ₪** (**Its rate %**, **Years left**, **Linked to the CPI**), **Its sale** (kept and sold only if
  forced, sold on a date after **Sold after, years**, or sold when the account runs out) with its **Selling costs %**
  and **Early repayment %** (one percentage; **Mortgage tab** computes [the law's fee](#the-bank-s-fee)), and the **Betterment
  tax** (a single home, or 25 % of the real gain with the linear
  split), from **Cost ₪ (optional)** and **Bought on** when you know them. Only cash counts: a lived-in apartment
  gives none, and a debt left after a sale bears no interest.
- **What counts as better:** the Planner's one objective, the same as in Compare; here the objectives of
  withdrawals can be chosen too (see [What counts as better](#what-counts-as-better)).
- **The withdrawals:** **Starts on**, **Years**, and **Withdrawal rule**: **A fixed amount** (**Amount ₪ a month,
  net**, in shekels of the first day; **Rises with the CPI** keeps its buying power by the Market tab's inflation)
  or **A percent of the account** (**Sold % a year**, one twelfth sold each month, so the income moves with the
  market) or **What is above a target balance** (**Target balance ₪**, 0 for the account's value on the first day:
  once a year, or each month with **Decide every month**, what is above it is taken in twelve instalments, between
  **Least ₪ a month** and **Most ₪ a month**, 0 for no most; **Rises with the CPI** keeps the target and the amounts
  in shekels of the first day. A negative least puts money in from outside when the account is below the target, up
  to **Injection cap ₪ a month**, bought as a new holding sold last; the plan fails in a month that asks for more
  than the cap, ends below **Floor ₪** or is not paid in full). Three rules move with the market (TY2): **Guardrails
  (Guyton-Klinger)** starts at **Initial rate % a year** of the first day's value and rises with the CPI; once a year
  an amount above the rate by more than **Rails ± %** is cut by **Cut or raise %** (not in **No cut in the last
  years**), one below it by more is raised, and **No CPI rise after a year that lost** holds it after a losing year.
  **Variable percentage (VPW)** shares the account out once a year over the years left as an annuity at **Real return
  % a year** that leaves **Bequest ₪** at the end. **A percent with a floor and a ceiling** sells **Sold % a year** but
  lets its real amount rise by at most **Ceiling: rises at most % a year** and fall by at most **Floor: falls at most %
  a year**. The first withdrawal is a month after the start. The withdrawals of a percent alone never empty the
  account; a fee larger than what is left can. An error about **Starts on** or **Years** leads to its field with
  **Go to the field**.
- **Needs and income** (TY3): **Born on** (the tab's one date of birth; both phases read it too), a **Pension ₪ a
  month, net** from **Pension from age**, rising with the CPI, and a **Personal inflation % a year** above the CPI that
  raises the rule's amount and the needs. **Add a need or money in** adds a row: its **Kind** (a need, or money in),
  **Amount**, **On** (the first month date on or after it), **Every**, years (0: once), **What**, and a button to
  remove it. A need is paid before the month's income and fails the month when it cannot be; money in is bought at
  the start of its month. A pension lowers what a fixed amount, guardrails or a target sell, and adds to the income
  of the share rules. The results add **Needs paid** and its column by year.
- Each month: dividends join the cost, the fee is paid, and a share of every holding is sold; the tax is on the
  gain of what is sold, less any loss carried, and nothing is refunded. **By the law** an index rise above a lot's gain
  only cancels it and a fall of the index adds none, lot by lot (a capital you enter is one lot at its average cost).
- **Run:** the plan, plus the same plan with a cost share of 0 % and of 100 %, the bounds of the tax. With a
  fixed amount the bounds differ in how long the money lasts, with a target in what is sold, and with a percent only in
  the income. **Return needed** is the lowest return, the same every year, with which the withdrawals last to the end
  (a rule of a share alone has none: it pays less instead).
- **Run history** and **Simulate**: every start (month) the mix's history allows, or simulated worlds, under **History
  and simulated worlds** (**The worlds' market**: cut from the mix's history in blocks of **Block, months**, so what
  moved together still does, in blocks of a random length or month by month, or a modelled market, **Estimate it
  from the mix** or its **Mean % a year** and **Volatility % a year**, K2's family on each asset or two regimes, with
  the fields and **Rescale history's months to a typed mean and volatility** as in Compare; an assumed return has no
  history, so only a modelled market or K2's family runs it, with that return as its mean (two regimes type their
  own means and are refused); **A crisis first** as in Compare, with
  the table **With and without the crisis** (the share that lasts, and the median and 5 % percentile left, real);
  both phases play no crisis first and say so in its place; **Worlds**, **Seed**, and **Sustainable: lasts in %**, the share of starts or worlds that must last, for
  the sustainable amount, the **Horizon** card (the longest term that share pays through) and, with **Find the
  capital needed** ticked (a capital entered only), the **Capital needed** card: the smallest starting capital that
  lasts in that share, under a fixed amount, a typed target or a dated need; any other rule scales with the capital
  and a note says so). Under a target balance the search gives **Targets that last** instead: the lowest target
  that lasts in that share, and the highest when the injection cap can bind (a low target sells too much, a high one
  asks for more than the cap), and **Injected, median** says how often and how much money came from outside.
- **Model risk**: the plan on every method ticked under **Model risk runs** (in History and simulated worlds:
  every start of history, cut from history, stationary blocks, single months, a modelled market, K2's family and two
  regimes; all ticked at first), with the same worlds and seed, in the background with its bar and **Cancel**. The
  table **Model risk: the same plan on every method** gives each method's P(success), the objective's P10, P50 and
  P90 (**Goal met** for a goal) and the median left, real; the plan's own method is marked, a method the plan cannot
  run says why, and the **Spread** row is the largest less the smallest. Above 10 points of P(success) the sentence
  says the answer depends on the assumption. K2's family on a normal family runs Student-t and says so; K2's family
  and the regimes run on their typed fields; with a rescale or a crisis first, the modelled methods run unrescaled and
  every start of history is left out of the spread, each row's **Note** saying so. With both
  phases there is no Model risk (a note says so). An edit clears the table.
- **Run the deposit years in every realization** (with **What the Market tab's plan accumulated**): Run history and
  Simulate repeat the Market tab's deposits on every start and world, then withdraw from the lots they built; each
  savings vehicle runs alone beside the account. Its fields: **Until age** (from **Born on**; it sets **Years**),
  **Capital on the first day ₪** with **Its cost share %** and **Capital bought on**, **Study fund before its lock, tax %**, **Retirement age**
  (67; from it a study fund unlocks 3 years after its first deposit, not 6), and **Provident fund taken as**: a **Lump
  sum** (the default: 25 % of the real gain at any age) or an **Annuity** (untaxed from 60). Under History and
  simulated worlds, **Worlds** has its own default (500), and **Shift each world's mean by its uncertainty** is off
  unless ticked: a mean measured on history is uncertain, and the box shifts each world's mean by a random draw of
  that uncertainty (the CPI and the shekel rate keep theirs). Run history draws the months past the data the same way.
  It holds no apartment: The apartment section is hidden while it is ticked.
- With both phases, the results mark the months drawn past the data: a note, a dashed line where they start,
  lighter curves, and a `source` column in the files. With savings vehicles, **Each vehicle alone, from the same
  deposits** compares them, and **Find each vehicle's sustainable amount** searches each one's amount (until an
  input changes). These runs take seconds: under the buttons a bar shows the share done and, once it can tell, about
  how many seconds are left; **Cancel** stops the run and keeps the results already on screen. Run stays
  the Market tab's plan alone, without the capital; a run over 10 s says how long it took. More in
  [Retirement in two phases](learn:retirement).

  ![Both phases on 100 worlds: what is drawn past the data, the simplifications, and each vehicle alone](img/planner-retirement.png)
- The results: **In shekels of the first day** (**In shekels of the switch day** with both phases) shows real
  values; **As a percent of the start** scales the study's results. When option B has its own forms, Run adds a
  side-by-side table of both options.
- The first-in first-out order inside each asset is the rule for identical securities (regulation 5 of the 2002
  regulations on traded securities), unless the seller proves which ones were sold.
- **Track this plan** (beside Simulate): names the plan and saves Simulate's request with its fan, then opens the
  [Track](#track) tab. It is greyed out, its tooltip saying why, for a plan from the Market tab, with an apartment,
  or with a target decided every month: one account of its own only.
- More in [Withdrawals](learn:withdrawals) and [Sustainable withdrawals](learn:sustainable-withdrawals).

## Equity

Your employer's stock and your salary, for the employee equity plans, and the ESPP and the RSU over history, each
alone or both taxed together. Kept in this browser.

A new plan's terms, start and Worlds come from [Settings › Equity](learn:guide-settings#equity) and follow it until
a field is typed. At the bottom of the form, **Reset inputs** puts every field back on those settings (the stocks
stay; **Undo** in the message puts yours back), **Save as my default** writes the tab's terms, start and Worlds
there (not the stocks, the salary or the savings; a value out of its range is not saved), and **Reset to app
default** puts the app's back.

What each part answers, in the order you would use them:

- **The year's tax:** what a shekel more of salary or of a sale's work income costs you this year (the marginal
  rate).
- **ESPP** and **RSU:** one plan over the stock's real history: what each lot bought or vested, what it left after
  tax, and which sale rule did best. Start here to see a plan's mechanics.
- **Together:** both plans' lots in one year's tax, when you have both.
- **Worlds:** the future as a spread, not one history: holding the stock against selling each lot and buying the
  index, and how much of your wealth sits in your employer's stock.
- **The Market tab:** **Add the Equity tab's sales as deposits** turns the lots' net proceeds into deposits of the
  Market plan, and from there into Withdraw.

The tax rules were read in official documents on 26 December 2026, and the results are an estimate, not tax advice.
Each part links its learn page: [Income tax](learn:income-tax), [ESPP](learn:espp), [RSU](learn:rsu), [Section 102](learn:section-102)
and [Simulated worlds](learn:simulated-worlds).

- **The employer's stock:** **ESPP stock** and **RSU stock**, any symbol the app has (they may be the same one),
  applied on Enter or when the field is left; **Clear ESPP stock** and **Clear RSU stock** unset them. The watchlist
  row's menu does the same: **Set as the ESPP stock**, **Set as the RSU stock**, or **Clear the … stock** on the
  one already set.
- The stock is marked **ESPP**, **RSU** or **ESPP·RSU** beside its ticker in the watchlist, in the symbol card and
  in the chart's legend.
- **Salary:** **Gross salary a month** (₪, taken as the taxable income: pension deposits and their credits are left
  out), **Growth a year** (%) and **Credit points** (2.25, a resident man's; a woman has 2.75).
- **The year's tax:** for the **Tax year** picked (this year's salary grown to it), the income tax, the surtax, National
  Insurance and health, the net, and **the marginal rate**: the tax on 1,000 ₪ more paid in one month, surtax and
  insurance included. The tables of 2022–2026 are the Tax Authority's and National Insurance's. From 2027 National Insurance's limits, and from 2028 the tax amounts, move by an assumed CPI a
  year (2 % unless **Assumed CPI** in Settings › Equity says otherwise; the tax amounts are frozen through 2027);
  the note names the CPI used. More in [Income tax](learn:income-tax).

  ![The Equity tab: the employer's stock, the salary and the year's tax](img/planner-equity.png)

### The plans

Under the year's tax, **Both plans** holds what the plans share. The **Plan** tabs, on the results side (the right
column), show one plan at a time: **ESPP**, **RSU**, **Together**, or **Worlds**; each plan's terms and results are
under its tab. The tab opens on **Equity opens on** of Settings › Equity (ESPP, or the last one shown).

- **Compared index:** the same shekels as each lot's, put in this symbol (SPY by default) on the lot's day and sold
  the same day as the lot, 25% on its gain in its currency at the sale day's rate. An ESPP lot's shekels are what it
  cost; an RSU lot's, its net if sold on the vest day.
- **National Insurance and health on the work income:** on by default, against the year's ceilings. The law charges it
  (section 345A), so a note says the tax is too low when it is off.
- **Cost linked to:** what the price paid and the 102 value move by until the sale: **The share's currency (the
  dollar)**, at first, or **The CPI**. The dollar is right when your company chose it in its plan; when it did not, the
  law links them to the CPI. The plan's trustee or the payroll office can tell you. The ESPP, RSU, Together and Worlds
  results, and the deposits sent to the Market plan, all follow it; the results say which one was used.
- How a sale splits into work income and capital, with examples: [Section 102](learn:section-102).

### The ESPP plan

The ESPP stock's plan over its history, from the first offering to the last bar: every offering's purchase, each lot
sold by a rule, and the tax a year over all the lots sold in it (one lot's work income raises another's bracket). It
runs by itself once the ESPP stock and the salary are set, a moment after the typing stops.

- **The terms:** **First offering year** and **First offering month** (the 1st; 1 January five years ago by default),
  **Contribution of the salary** (%, of each month's gross salary, that year's grown by **Growth a year**),
  **Discount** (%) and **Offering months** (offerings run back to back). The purchase price is the discount off the
  lower of the offering's first and last closes (each the last bar on or before the date); the shekels are turned
  into the stock's currency at the purchase day's Bank of Israel rate. An offering still open on the last bar has
  not bought yet: its months are left out, and the bars before the rate's first day (January 2015 in the test
  data) too.
- **$25,000 a year limit:** a US plan's (section 423): the shares bought in a calendar year are worth at most
  $25,000 at the offering's first price; the excess is refunded. Not applied to a shekel stock.
- **Short of a whole share:** **Carried to the next offering** (the last offering's carry is refunded), **Bought as a
  fraction of a share**, or **Refunded**.
- **Tax track:** **Section 102, capital track** (sold after the 24 months, the discount, up to the gain, is work
  income and the rest of the gain capital; sold before, all of the gain is work income) or **No trustee, section 102(c)** (the
  discount is salary in the purchase year, at that day's rate; the gain from the purchase close is capital).
  **24 months from** the purchase, or the offering's start; the Tax Authority's form 926 counts from the purchase, and a
  note says so when the other is picked.
- **Sell each lot:** **At the end of the 24 months** (the next trading day; with no trustee the purchase day),
  **On the purchase day**, **After a number of years** (**Years held**), or **Kept (valued today)**. A lot whose
  sale day has not come is valued on the last bar, as if sold then, and marked **Unsold**.
- **The results:** the summary (contributed, refunded, the net of every lot after its tax with the refunds, the gain,
  the tax, the tax of the gross gain, the unsold lots after tax, and the same money in the index); **Sale rules
  compared**, the four rules side by side; the value of the plan and of the index at each month's end, as if
  everything were sold then; **Lots**, a row per purchase (prices in the stock's currency, the sale day's rate, money in ₪); and
  **Years**, the money in and out and the tax of each year. **Download CSV: ESPP lots** and **Download CSV: ESPP
  years** save the two tables.
- Everything is in the stock's currency and turned into shekels at the sale day's rate.
  Dividends are not modelled: the prices are split-adjusted only.
- The formulas and a worked example: [ESPP](learn:espp).

  ![The ESPP plan: the summary, the sale rules and the value](img/planner-equity-espp.png)

### The RSU plan

The RSU stock's grants over its history: every grant's vests, each lot sold by a rule, and the tax a year over all
the lots sold in it. It runs once the RSU stock and the salary are set.

- **The grants:** **First grant year** and **First grant month** (the 1st; 1 January five years ago by default), and
  **Grants, a year apart**: the same grant every year (5 by default), made while its day is on or before the last
  bar. **Grant** is **A value in the stock's currency** (10,000 by default, turned into shares at the grant's value)
  or **Shares** (**Grant in**). A grant's value is the mean of the 30 trading days' closes before its day; a grant
  with fewer earlier days is left out.
- **The vesting:** **Vesting years** (4), **Cliff months** (12) and **Vests** **Every month**, **Every quarter** (the
  default) or **Every year**: the grant vests in equal tranches (fractions of a share kept), the ones before the cliff
  together on it, each on the first trading day on or after its date. What vests after the last bar is shown as
  **Unvested shares**, apart from the totals.
- **The tax (section 102, capital track):** an RSU is not paid for. A lot's 24 months run from its grant. Sold
  before them, all of it is work income; after them, the grant's value is work income and the rest of the price a
  capital gain.
- **Sell each lot:** **At the end of the 24 months** (a lot vesting after them is sold on the vest day), **On the
  vest day**, **After a number of years** (**Years held**, from the vest), or **Kept (valued today)**.
- **The results:** as the ESPP's, without the contributions and the refunds: the summary, **Sale rules compared**,
  the value, **Lots** (a row per vest, with its grant) and **Years**. **Download CSV: RSU lots** and **Download CSV:
  RSU years** save the tables.
- The formulas and a worked example: [RSU](learn:rsu).

  ![The RSU plan: its grants, the vesting and the results](img/planner-equity-rsu.png)

### Both plans together

The ESPP's and the RSU's lots in one table and one tax: a year's work income from both plans shares its brackets, so
selling both in one year costs more than each alone. It runs once both stocks and the salary are set; each plan's
terms are on its own tab.

- **Tax, each plan alone:** the two plans' tax with each one's lots taxed apart, beside **Tax**, together.
- **Sale rules compared** sells both plans' lots by each rule; **(chosen)** marks the rule both plans chose, none when
  they differ. **Lots** has a **Plan** column (ESPP or RSU) and each lot's prices in its own stock's currency: the two
  stocks may differ, each on its own trading days. **Download CSV: Together lots** and **Download CSV: Together
  years** save the tables.

### Worlds

Both plans over many histories, hold against diversify, and how much of the wealth sits in the employer's stock. **Hold** keeps every lot; **Diversify** sells each lot by its plan's rule and puts its net into the compared
index. Both are read at each anniversary of the plans' start as what selling everything that day would leave after
tax, plus the plan's cash and the other savings. The result is a spread, not one number.

- **Worlds from:** **Simulated worlds** (history until the last bar, then drawn months of the stocks, the index, the
  dollar and the CPI together; each world's CPI moves the later years' tax tables) or **Every start of history**
  (the plans moved by whole months, each start in its own years).
- **Years from the plans' start** (10 by default). **Other savings ₪ today** grow with the index; **From the Market
  plan** fills in what the Market tab's plan would leave today, after its tax.
- Simulated worlds: **Drawn months** (**Block bootstrap**, months of the shared history in blocks of **Block length
  (months)**, or **A model**, correlated lognormals estimated from it), **Worlds** (1,000) and **Seed** (the same seed
  gives the same worlds; more worlds leave the first ones as they were). The stock's mean growth is the index's, so a
  stock that won does not keep winning by construction; with **A model**, untick **The stock: the index's mean, its
  own volatility** to type **Stock mean % a year** and **Stock volatility % a year**.
- **Run the worlds** runs in the background, with its progress and **Cancel**. The last result is kept in the
  browser; once a field changes it says so until you run again.
- The results: the share of worlds where diversify ended above hold, each way's median end with its P10 and P90,
  the wealth's and the concentration's bands over the years (P10 to P90 and P25 to P75; a dashed line at 10% of the
  wealth, or the **Concentration line %** of Settings › Equity, or none), the end values' histogram and table, and
  with **A model** its yearly means, volatilities and correlations. **Values** switches between real (today's
  shekels, by each world's CPI) and nominal, real first unless Settings › Equity says otherwise.

  ![The Worlds view: hold against diversify over simulated worlds](img/planner-equity-worlds.png)

## Track

A withdrawal plan saved with **Track this plan** on the Withdraw tab, against the balances you put down month by
month. Nothing is tracked at first: "What this tab answers" says how to start, and **Go to Withdraw** opens it.

- **Tracked plan:** **Plan** picks one (the newest is shown, and a plan just saved comes on screen); the line under it
  says when it was saved, its months, its first day and the share of its worlds that lasted then. **Delete plan**
  asks first (**Delete** with its name), then deletes it with its fan and every balance.
- **Put down a balance:** **Month** (1 to the plan's months; at first the last one whose date has passed), with its
  date under it, and **Balance ₪**: the account's value after that month's withdrawal. **Read from my portfolio**
  fills it from your portfolio's value on the last day on or before the month's date, for **Read from** (**All my
  accounts**, or one account of the Portfolio page); **Save balance** puts it down, replacing what the month had.
- The results: one sentence (where today's balance falls on the saved fan, and the share of the worlds lasting from
  today against at the save), this run's warnings, and **Assumptions** (the rule assumed kept, every asset growing
  alike between two balances with no dividend, the worlds made again with today's data). Then **The saved fan and
  the balances**: the median balance at the save with nine in ten of its worlds and the middle half around it, nominal,
  and a dot for each balance put down; the cards **Percentile today**, **Lasted at the save**, **Lasts from today**,
  **Months left**, **Paid that month** (with what was owed when less was paid), **Withdrawal rate now** against
  Guardrails' rails (**Above the upper rail**, **Below the lower rail** or **Inside the rails**) and **Next decision**
  for a rule that decides once a year; and **The balances put down**, each with its percentile, **Delete month** _n_
  and **Download CSV: tracked balances**.

  ![A plan tracked for two years: the balances on its saved fan, the cards and the table](img/planner-track.png)

- Running the plan from today takes up to a few seconds for a long plan, and runs again after each balance saved or
  deleted.
- The tracked plans and their balances stay in this app's database only: no Claude tool reads them.
- More in [The plan against reality](learn:plan-against-reality).

## Synthetic symbols

An invented series you can chart, backtest or plan with, as `SYN:<name>`. **Symbol search** opens **New synthetic
symbol…**; the watchlist row's menu edits or deletes one.

- **Kind:** **Lab scenario** (one of the lab's scenarios), **Dwelling prices (CBS)**, **Statistics (parametric)**,
  **Resampled copy of a symbol** or **Pair of two symbols (ratio or spread)** (below).
- **Name** (after `SYN:`, up to 12 letters, digits, ".", "-" or "_"), **Full name**, **Seed** (the same seed gives
  the same bars).
- **Bars (days)**, **First date** (a weekday from 1970; the last bar must be before today), **First price** and
  **Currency**, by kind.
- Dwelling: **Index** (all of Israel or a district), **Noise (% a day)**, **Between months** (**Interpolated**, which
  looks ahead to the next published value, or **Causal**, each value from its publication plus **Publication lag
  (months)**).
- Parametric: **Expected return (% a year)**, **Volatility σ (% a year)**, **Distribution** (normal, Student-t,
  uniform, Laplace or skew-normal shocks, with **Degrees of freedom ν** or **Skew α**), **Mean and σ** (expected,
  or exact in this path), and under **Layers: memory, jumps, GARCH**: **Memory φ (AR(1))**, **Jumps a year λ**,
  **Jump mean (%)**, **Jump spread (%)**, **GARCH α (shock)** and **GARCH β (persistence)**.
- **Fit to a symbol** (a fold under Parametric, TY5): **Fit source** (a market symbol), **Fit from** and **Fit to**
  (its whole range at first), then **Fit the fields** fills the fields above with the symbol's *twin*: the family
  with the lowest AIC (each family's AIC is listed), the memory φ by least squares, GARCH by quasi-likelihood (left
  at 0 when it finds no volatility clustering), the mean and σ matched to the range, jumps left at 0. A table puts
  the range's yearly mean, σ, skewness, excess kurtosis and lag-1 autocorrelation beside the twin's, with each
  parameter's method and anything held to a bound. **Create symbol** saves it as a parametric symbol.
- Resampled copy: **Source**, **From**, **To**, then **Method**: **Permutation** (the moves put in another order:
  the same total return, another path), or a bootstrap that draws with replacement: **one unit at a time**,
  **fixed blocks** or **stationary blocks** (random lengths, **Block** is their mean). **Unit** is a day, a week or
  a month of moves, and **Block** counts units (21 days, 4 weeks or 3 months at first). **Rescale** keeps the
  source's own returns, or shifts and stretches them to **Rescaled mean (% a year)** and **Rescaled σ (% a year)**,
  hit exactly on the copy's path. A **Preview** shows it beside the source, and how many days the rescale floored
  at a 99% fall. A copy saved before keeps its bars.
- **How it is built** shows the method in the dialog; **Cancel**; **Create symbol**.
- Each day has seven 1-hour bars from 09:30 to 16:00 New York time. More in
  [Synthetic symbols](learn:synthetic-symbols).

### Pair symbols

Two market symbols as one series (LP7): their ratio, A / B, or their spread, A − B. Type `AAPL/SPY` or `AAPL-SPY` in
the symbol search (or in Compare), or pick the kind **Pair of two symbols (ratio or spread)** here: **Symbol A**,
**Symbol B**, **Formula** (**Ratio, A / B** or **Spread, A − B**) and **Open pair**. Its name comes from the two
(`SYN:AAPL_SPY` for a ratio, `SYN:AAPL-SPY` for a spread); a saved pair is shown read only, with **Delete…**.

- **Its bars:** only the bars both symbols have (a bar missing in one is missing in the pair, never filled), adjusted
  as the chart is (ADJ), on every interval both have from 1 minute up (no seconds, no extended hours). The open is
  the pair of the opens and the close the pair of the closes; the high and low are only the larger and smaller of the
  two, because the legs' highs need not come at the same moment. So a pair opens as a line, and the legend says
  **Pair: drawn as a line** (candles can still be picked). No volume.
- **Currencies:** two symbols in the same currency stay in it (TEVA.TA against LUMI.TA, in shekels). A shekel
  symbol against a dollar one is first put in dollars, for the ratio too, at the dollar rate (Settings › Market
  data) published **before** each bar's day: no bar uses a rate that was not yet known. A bar with no earlier rate
  is left out.
- **Its price** shows 4 digits for a ratio, and the finer of the two symbols' ticks for a spread.
- **Where it works:** as any synthetic symbol: indicators, Compare, the backtester, alerts and watchlists. The
  Planner and the paper accounts refuse a pair (a ratio cannot be bought). A spread can go to zero or below: it is
  still drawn, takes indicators, is compared and alerted on, but the features that need a price above zero (the
  backtester, volatility, risk, the Trade plan and the like) say so and refuse it, and the log, % and indexed
  scales are off on it.
- **A hedge ratio** (A − k·B) is not offered: a β fitted on the whole history would know the future.

## What the Planner does not tell you

- **Your tax.** The tables are parameters with defaults; the conditions of the law are not modelled. Check your case
  with someone qualified.
- **The mortgage to the shekel.** A monthly model: no mid-month sale, no "known index" lag, no bank rounding; a
  variable track follows the Bank of Israel rate, not bond yields.
- **Survivorship.** The market data is today's tickers; nothing corrects for the ones that disappeared.
- **Independent history.** Overlapping windows share their months.
- **Simulation error only.** The intervals reflect the number of worlds, not how short the history is. A block
  bootstrap jumps where blocks meet; a modelled market pays no dividend tax.
- **Half an apartment.** A split between the options is an indication, not something you can buy.
