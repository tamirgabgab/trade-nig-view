# Phase MX — Hindsight: what the best decisions would have earned (plan)

- Status: **done and approved by the user** (2026-12-28). MX1 to MX7 (ADR [0279](adr/0279-the-best-route-in-hindsight.md), [0280](adr/0280-the-replay-of-a-route-day-by-day.md),
  [0281](adr/0281-the-hindsight-tab.md), [0282](adr/0282-the-money-over-time-and-between-deposits.md), [0283](adr/0283-the-limits-and-the-weights-of-the-portfolio.md), [0284](adr/0284-one-thing-changed-at-a-time.md), [0285](adr/0285-other-periods-and-the-best-days-to-deposit.md) and [0286](adr/0286-could-it-have-been-known.md)): the search, the replay, the Planner's Hindsight tab, its pictures, the limits and the weights, the ladder and the inputs, other periods, could it have been known. MX7b and MX8 were dropped by the user on 2026-12-28 ([left out](#left-out)), and in their place a whole index of today is added in one choice ([0287](adr/0287-a-whole-index-in-one-choice.md)). MX9, the surtax and a study fund, is done ([0288](adr/0288-the-surtax-and-a-study-fund-first.md)). MX10, the close, is done ([0289](adr/0289-the-close-of-phase-mx.md)): a learn page, a review of the whole, one demo.
- Asked for by the user on 2026-12-27: choose a group of stocks, a period and the constraints, type the amounts, and see the way
  that would have left the most money, net of capital-gains tax and inflation; then the same over other lengths and other periods.
  Later the same day: a limit on **how often one may decide** (buy once a year, or once in half a year), the best algorithm for
  it, and a plan as general as possible: the final sum from typed amounts, with or without the currency's effect, deposit
  fees, management fees and more. Then, the same day: **cash in a money-market fund** at a typed yield (2% gross, say), a **graph of
  the net money** over time, linear or logarithmic, **painted by what was held**, a **table of every purchase, sale and stay in cash** by
  date, the **net profit between deposits**, and **deposits on any dates and in any amounts**, down to one deposit at the start.
- **What the number is.** A ceiling, computed with prices nobody knew. It is never a forecast, a signal or a strategy, and no
  agent, leaderboard or recommendation reads it. The screen says so beside the headline.
- **Safety, unchanged** (CLAUDE.md §10): history only, no order, no broker, no credential.

Contents: [what exists](#what-exists-and-what-is-missing) · [the algorithm](#the-algorithm) · [measured](#what-was-measured) ·
[every input](#every-input) · [what the screen shows](#what-the-screen-shows) · [rounds](#rounds) · [tests](#how-it-is-tested) ·
[questions and answers](#questions-before-mx1) · [left out](#left-out)

## What exists, and what is missing

| Needed | Today | Missing |
|---|---|---|
| Deposits: one sum, on given dates, every 1 to 12 months, linked to the CPI | `app/planner/deposits.py` (`Deposit`, `Recurring`): up to 2,000 dates and 20 schedules | An interval in days or weeks, an amount that changes after every interval, a list pasted at once |
| Cash that earns | Buy the dip's cash, at the Bank of Israel's rate less a spread | A money-market fund at a typed yield, held between stocks |
| Deposit fee, commissions, management fee, a flat monthly fee | `Fees` in `app/planner/market.py` | A minimum commission, a currency conversion fee, whole shares |
| Capital-gains tax by the law, dividend tax, tax withheld abroad | `app/planner/capital_gains.py`, `Taxes` | A sale in the middle of the plan, chosen by the user or by a search |
| With or without the dollar | `use_fx` of the Market plan | The dollar's part of the profit, as a number |
| The CPI, real shekels, the yearly return | `app/planner/inflation.py`, `xirr.py` | — |
| Rolling starts and a win map | `app/planner/study.py`, `PlannerWinMap.tsx` | The same for a search instead of a fixed mix |
| Background runs with progress and Cancel | `app/api/jobs.py` | — |
| A graph over time with Auto, Linear and Log | `EquityChart.tsx`, `plotScale.ts`. The Planner's own graph (`PlannerLinesChart.tsx`) is linear, three lines at most | A graph painted by what was held |
| Colours that tell names apart | Four in each theme (`--color-series-1` to `4`; twelve since MX3b) | Twelve in each theme, and one of the user's own for any name |
| **Which stock, when to buy and when to switch** | Nothing. The backtest's hindsight ceiling only decides a strategy's own reversals | **This phase** |

## The algorithm

### The problem
Time is a list of **dates** $t_0 < t_1 < \dots < t_n$: every deposit's day, every day a decision is allowed, and the end. Two calendars
say what is allowed: $B$, the dates one may **buy**, and $S$, the dates one may **sell** (the end is always in $S$). "Buy once a year"
is a $B$ with one date a year.

### One leg
A **leg** is: buy stock $a$ on date $i$, hold it, sell it on date $j$. $M_a(i,j)$ is the net shekels in hand after the sale and its
tax, for each shekel put in. With close $p_s$, the exchange rate $x_s$ (1 without the currency), net dividend growth $G_s$ (as
`market.growth`), the monthly management fee $\varphi = 1 - (1-\mu)^{1/12}$, $K_s = (1-\varphi)^{\text{month ends before } s}$, and the
buy and sell costs $\beta, \sigma$:

$$u_i = \frac{1}{(1+\beta)\,p_i\,x_i\,G_i\,K_i}, \qquad H_a(i,j) = u_i\,K_j\,G_j\,p_j\,x_j, \qquad
M_a(i,j) = (1-\sigma)\,H_a(i,j) - \tau\,\max\big(\text{taxable}(i,j),\,0\big)$$

`taxable` is the law's own function (`capital_gains.taxable`) on what the leg sold (the fee sales too) against its cost with the
reinvested dividends, plain and linked to the index. Both costs are differences of running sums over the bars, so **every leg costs
$O(1)$**: all legs of $N$ stocks over $n$ dates take $O(N n^2)$, with no simulation.

### The search: dynamic programming
Let $f_i$ be the most that one shekel in cash on date $i$ can be worth at the end. Working backwards from $f_n = 1$:

$$f_i = \max\Big(\underbrace{\max_{j \in B \cup \{n\},\; j > i} M_0(i,j)\,f_j}_{\text{wait in cash until } j},\;\;
\underbrace{\max_{a \ge 1,\; j \in S,\; j > i} M_a(i,j)\,f_j}_{\text{buy, if } i \in B}\Big),
\qquad \text{final sum} = \sum_d D_d\,(1-\delta)\,f_d$$

with $D_d$ the deposits, on any dates and of any size, and $\delta$ the deposit fee. The choices behind the maxima are the route. A minimum or a
maximum holding time only removes some $j$.

**Cash is asset number 0.** A money-market fund at a typed yearly yield $r$ is a share whose price is $(1+r)^t$: its leg $M_0$ is the formula
above, with the same tax at its sale and no commission; the management fee comes off its yield, and cash never earns less than nothing. It may be entered on any date (a deposit goes in at once) and is left when something is bought.
Nothing special is needed in the search, and it stays exact. Money outside any fund is $M_0 = 1$.

**Why it is exact, tax included.** The usual obstacle is that the tax depends on what was paid. A purchase starts a new cost, so all
of a leg's tax is inside its $M$, and a shekel after a sale carries nothing but itself. Every cost in the formula is a percentage, so
each shekel's best route does not depend on the others.

**Losses, and what is exact.** The law sets losses against gains, which ties legs together. This plan first said that a losing leg is never on the best
route. MX1 found that wrong: a stock can end above what was paid and still be a loss to the tax, as its reinvested dividends were added to its cost. So
the search runs twice: every sale taxed by itself, and every loss given back whole on its own day, the most it can ever save. The second sum is a bound
no plan can pass, and the answer is **exact** when the two meet, which is nearly always (ADR 0279). "Always invested" is a separate mode, shown as a range.

### Is there a better algorithm?
**For this problem, no.** Any leg may turn out to be the best one, and no leg tells anything about another, so an exact method must
look at every leg. The recursion does that once. A decision calendar makes it smaller, not harder: twenty years of yearly decisions on
60 stocks are 12,600 legs.

| Alternative | Verdict |
|---|---|
| Greedy: hold whatever rises most until the next decision | Exact without tax and costs. With them it sells winners too early: usually equal to the best, up to 13% below it at worst ([measured](#what-was-measured)) |
| Linear programming (HiGHS through `scipy`) | Exact and more general, but a heavy native dependency the project has refused three times (ADR 0010, 0011, 0143) and Smart App Control may block. Used outside the repo, to record the tests' answers |
| Mixed-integer programming | Only for whole shares and minimum commissions, a few shekels of difference. The replay counts them instead |
| Genetic search, annealing, reinforcement learning | No guarantee and no way to know how far the answer is from the best. Rejected |
| **DP with prices on the constraints** (Lagrangian relaxation) | **Added** for the one group of limits plain DP cannot hold: a weight cap kept along the way |

### Which method answers which constraint
The solver reads the plan and picks the strongest method that fits. Every result says **Exact**, or shows a **range**: a plan that keeps
every limit (from below) and a bound no plan can pass (from above). "Exact" below is but for the losses above, which each run checks for itself.

| Constraint | Method | Answer |
|---|---|---|
| How often to buy and to sell, separate calendars, a minimum or maximum holding time | Route DP | Exact |
| Costs in percent, deposit fee, management fee, currency, cash at a yield, deposits on any dates, a stock that starts trading in the middle, forbidden periods | Route DP | Exact |
| At least and at most w% of **each purchase** in one stock | Route DP; every purchase fills its best stocks in order | Exact, or a range when a later lot was to be sold before an earlier one (found in MX4) |
| **Standing order:** decide once a year, every monthly deposit buys the stock decided | Route DP, one choice a period | Exact; a range when a stock stops trading |
| One purchase in any N months, on any date, never sold | DP over the purchase dates | Exact |
| At most K switches in the whole plan, where a switch moves the whole account | DP over (date, switches used) | Exact |
| At most m different stocks in the whole plan | Route DP on every group of m, while there are at most 20,000 groups; above it, a range | Exact or range |
| A range of weights **kept on every switch day** (trim what grew) | DP with prices on the shares, and a feasible plan | Range |
| Fixed weights, typed | None: the account is run | Given |
| The best fixed weights | Many mixes at once, moved in whole percents | Found, with no bound |
| One trading day in any N months, on any date, older holdings kept | The best calendar, its dates then moved, below; the minimum-holding DP above | Range |
| Always invested, no cash | Route DP with no cash while a stock may take money | Exact or range |
| Flat monthly fee, minimum commission, whole shares, surtax | Not in the search; counted by the replay | The replay's sum; the search's sum is the bound, since each of these only takes money |

### The replay
Every sum on screen comes from a **second implementation**: the account run day by day on the chosen route, as a broker's statement
would show it, with the flat and minimum fees, whole shares and the surtax that the search leaves out. When none of those is on, the
replay and the search must agree to $10^{-9}$, checked on every run and not only in the tests. It is the scoreboard of this DUT.

## What was measured
A prototype outside the repo, on the app's own engine and **invented prices** (random walks with dividends and an exchange rate). It
proves the method and its speed. It says nothing about real stocks.

| Check | Result |
|---|---|
| A leg against `run_market`, by the law, 0.6% management fee, with and without the currency | 113 legs, largest difference 1e-15 |
| Route DP against linear programming, three calendars | 75 cases, equal to 1e-15 |
| At most 40% of each purchase in one stock, against linear programming | 75 cases, equal to 1e-15 |
| At most K switches, against every possible plan | 160 cases, 0 differ |
| One purchase in any N dates, against every set of dates | 30 cases, 0 differ |
| Standing order, against every choice | 30 cases, 0 differ |
| A 40% cap kept on every decision date: the range's width | Median 1.0%, worst 4.2%; the true best was inside in all 75 |
| Cash in a fund at 2%, taxed by the law, deposits of random sizes, against linear programming | 60 cases, equal to 1e-15 |
| Greedy against the best route, deciding once in 12, 6 and 3 months | Median 0.0% to 0.1% below, worst 7.4%, 12.5% and 5.9% |
| 60 stocks, 30 years | All legs on monthly dates 0.4 s; a route 0.01 s, a yearly one 0.001 s |

Not measured yet, only argued: cash kept in dollars, a maximum holding time, the always-invested range, the range for
m stocks, and the range for free trading days.

**How often one may decide is the strongest input of all.** 20 invented stocks, ten years, ₪1,000 a month (₪125,000 in all), 0.1% a
trade each way, 0.6% a year, tax by the law. An equal split ends at ₪227,000. Each cell is the median over the calendar's possible months:

| Decide once in | Buy only, never sell | Buy and switch | Buy and switch, at most 20% of a purchase in one stock |
|---|---|---|---|
| 2 years | ₪563,000 | ₪2.1M | ₪0.80M |
| 1 year | ₪639,000 | ₪8.3M | ₪2.1M |
| 6 months | ₪685,000 | ₪49M | ₪6.6M |
| 3 months | ₪704,000 | ₪458M | ₪28M |
| 1 month | ₪746,000 | ₪316 billion | ₪1.4 billion |

- A free monthly switch gives a number with no meaning, so the default is **once a year**, and the screen always shows the row's neighbours.
- **The month matters too:** the same yearly plan ended between ₪4.4M and ₪15.6M by the month of the decision. The screen shows the best, the
  median and the worst month, not only the best.
- **A standing order** beat waiting in cash by 25% (median of 40 invented worlds, 18% to 43%), since the deposits do not sit idle for months.

**When the best route sits in cash.** The same invented worlds, 40 of each, the fund at 2% gross. The share of the time the first deposit spends in the
fund, and what the fund adds to the final sum against cash at 0% (medians):

| Names to choose from | Decide yearly | Half-yearly | Monthly |
|---|---|---|---|
| 1 | 39% of the time, +3.4% | 43%, +3.7% | 47%, +4.7% |
| 3 | 3%, +1.0% | 5%, +0.9% | 12%, +1.3% |
| 10 | 0%, +0.6% | 0%, +0.2% | 0%, +0.0% |

With many names something nearly always rises, so the route is hardly ever in cash. **One index fund and cash** is where cash matters, and it is a
question of its own: when to be in the market and when to be out. The form gets it as a ready choice, **One fund, in or out**.

## Every input
Everything a Market plan has already is reused with its defaults from Settings; **new** marks what the phase adds.

**Money.** Five ways to say when and how much, from the simplest, and they can be combined:
- **Once, at the start:** one sum and nothing after it.
- **Every interval:** an amount every N days, weeks, months or years (days and weeks are **new**), from a date, until a date or a number of times.
- **An amount that changes after every interval** (**new**): by x% or by a sum each time or each year, linked to the CPI, or a typed list of amounts,
  one after each interval (₪1,000, then ₪1,500, then ₪800); the last one repeats, or the deposits end with the list.
- **Periods:** a row for each, with its own interval and amount: ₪1,000 a month for three years, then ₪5,000 every half year, then nothing for a year.
- **Exact dates:** a table of date and amount, typed or pasted from a spreadsheet, up to 2,000 rows.

A graph of the deposits over time and their sum are shown before a run. A date with no trading buys on the next trading day, as in the Market plan.
Amounts in shekels, or in dollars (**new**). **A deposit's date is not a decision date** unless the plan says so: "buy with every deposit" makes it one.

**Stocks.** Typed tickers, a watchlist, a sector's group, or the names held in the portfolio (names only, no amounts). Up to 60, priced in
dollars or in shekels (the Planner refuses other currencies today). A stock joins on its first bar and leaves on its last. In MX7: the S&P 500's members **as they were on each date**.

**When one may decide** (**new**):
- **Buy:** with every deposit, monthly, quarterly, half-yearly, yearly, every N months, or once at the start.
- **Switch:** never, or any of the same rhythms, apart from the buying one.
- **The date:** the first trading day of the period, a chosen month, the plan's anniversary, or every month tried in turn.
- **Free dates:** at least N months between purchases, on the best day.
- **Money that arrives between decisions:** waits in cash, buys the stock last decided (a standing order), or buys an index until then.

**Limits** (**new**): the least and the most of a purchase in one stock; the same kept along the way; fixed weights, typed or the best; at most K switches; at most m stocks; a shortest and
a longest holding time; cash allowed or always invested.

**Costs.** Deposit fee %, management fee % a year, a flat fee a month, buy and sell commission % (0.08% and 0.06% at first, here only); **new:** a minimum commission a trade,
half the spread %, a currency conversion fee %, whole shares only.

**Currency:**
- **With the dollar** (default): the Bank of Israel's rate on every date, and by the law the tax index of a dollar share is the rate.
- **Without it:** each share in its own currency, as `use_fx` off does today. The tax index of a dollar share is then flat.
- **What the dollar did** (**new**): the same route with and without it, and the difference as its own line. Beside it, whether the best
  route itself changes without the dollar.
- **Dollars kept between two dollar shares** (**new**), so the conversion fee is paid only when shekels are really bought or sold. The
  search then has cash in two currencies on each date (done in MX1).

**Tax.** The rate, the dividend rate, tax withheld abroad, and the four tax bases there are (nominal at first, as in Market; real, currency, by the law). Tax is paid
at each sale, as an Israeli broker withholds it. In MX9: the surtax and the tax-free vehicles.

**Inflation.** The CBS index or an assumed rate. With typed deposits it never changes which route wins, except through the tax's index; it
changes what the profit is worth.

**Cash** (**new**), where money waits between two holdings, before the first and after the last:
- **A money-market fund at a typed gross yield a year** (since MX3a cash earns 0% at first, the user's choice; 2% is what the field opens with). "Gross" is before tax and after the fund's own fees. The account's management fee
  applies to it, as to any holding, with a tick that leaves it out.
- **The Bank of Israel's rate as it was**, less a spread. A fixed 2% is a simplification: the rate averaged 0.1% in 2021
  and 4.5% in 2024, and 1.55% over 2016 to 2025 (the committed snapshot).
- **Nothing**, 0%.
- **The tax:** on the fund's gain when it is sold, at the capital-gains rate and on the plan's base (real by the law, as a mutual fund in shekels). A bank deposit
  instead: 15% of the nominal interest. Both were read in an official source in MX1 (the Income Tax Ordinance, sections 88 and 91(b)(1); the 2025 guide).
- **When it may be used:** whenever it is the best (default), never (always invested), or only between holdings and not for new deposits.

**Colours** (**new**): every name gets one, and any of them can be changed. Cash is always grey.

## What the screen shows
A seventh Planner tab, **Hindsight**, after Market. English, as the rest of the app; every number through `format`.

1. **The final numbers:** the final sum, net, and the yearly return equal to it, with the rest of [the table below](#the-final-numbers); **Exact** or the
   range; and "computed with prices nobody knew".
2. **From the deposits to the final sum:** put in, price gains, the dollar, dividends, each fee, each tax, the final sum. They add up exactly.
3. **The ladder:** an equal split; an index; the one best stock; the best stock for each deposit, never sold; your calendar; your calendar with your
   limits. Each step is one more thing known in advance, and what it was worth.
4. **My money, net, over time:** the graph below.
5. **What was done, by date:** the table below, and under it a row a holding: bought, sold, held, gain, tax, share of the profit.
6. **Net profit between deposits:** the bars and the table below.
7. **How often:** the table above for the user's own plan, with the best, median and worst month.
8. **What each input costs:** the final sum with each fee, the tax, the dollar and each limit removed in turn.
9. **Other periods** (MX6) and **Could it have been known** (MX7).

### The final numbers
Three large, the rest in one table, each beside the equal split and the index on the same deposits:

| Group | What |
|---|---|
| **The sum** | **The final sum, net**; everything put in; the net profit in shekels; how many times the money put in; the final sum in shekels of the first day; the sum before tax |
| **The return** | **The equivalent yearly return, net:** the one fixed yearly return that, on the same deposits on the same dates, gives the same final sum (`xirr.py`). The same after inflation, and before tax. Beside it the time-weighted return a year, which leaves the size and the timing of the deposits out; with one deposit at the start the two are the same number |
| **What it cost** | The capital-gains tax, the dividend tax, every fee, and each as a share of the gross profit; the yearly return that costs and taxes took |
| **The way there** | The deepest fall of the net line, its dates and how long until it was made up; the best and the worst calendar year; the share of months with a gain |
| **What was done** | The number of purchases and sales, the average holding time, the share of the time in cash and what the fund earned, the names held, and the share of the profit that came from the best one |
| **Against the others** | How much more than the equal split and the index, in shekels and in yearly return |

The equivalent return is defined only when there is a sum left and at least a day between the deposits and the end; under a year it is shown for the period, not
stretched to a year. A sentence says it in words: "The same as a fixed 11.40% a year on your deposits, net."

### The graph: my money, net, painted by what was held
- **The line is the money in hand if everything were sold that day:** after the selling commission and the tax. So a switch does not make it jump,
  since the tax was already off it; only the commission shows. Gross and real are a click away.
- **Linear or logarithmic,** with Auto, as the backtest's equity graph has. On a log scale the same slope is the same yearly growth.
- **Painted by the holding.** One holding at a time: the area under the line has its colour, and the change of colour is the switch. Several at once,
  linear: the area is split between them, one over the other, and the parts add up to the line. **On a log scale parts do not add up by eye,** so
  there the area has the colour of the largest holding, and a strip under the graph shows every share out of 100%.
- **Cash is grey and hatched,** so it is seen at once when the money was out of the market.
- **On the line:** a step line of what was put in, a mark at each deposit, purchase and sale. The equal split and the index can be added as thin lines.
- **Colour is never the only sign:** the name is written on every stretch wide enough for it, and the pointer reads the date, the holdings, the net sum, the profit so
  far and what was put in. The twelve colours are checked for contrast in the eight themes; past twelve names, the ones held the most (money times days) get a
  colour and the others share one, each still named in the table. A colour belongs to its name everywhere in the tab, and stays for the next plan.

### The table: what was done, by date
A row for every date on which something happened: **Deposit, Buy, Sell, To cash, Stayed in cash.** The columns: the name with its colour, units, price, the
dollar's rate, the amount, the costs, the tax, the sale's net profit, the cash after it, the net money after it.
- **Stayed in cash** is a row of its own on a decision date that bought nothing: how long, what the fund paid net, and what the best stock would have done by the next
  decision. A decision that kept what was held is there too, hidden at first.
- A row a year, which opens (as the Market plan's long tables), filters by name and by action, and **Download CSV**. A click on a row marks its day on the graph, and
  a click on a mark finds its row.

### Net profit between deposits
Between one deposit and the next, with $W$ the net line just before a deposit and $D$ the deposit:

$$P_k = W_{k+1} - W_k - D_k, \qquad \sum_k P_k = \text{final sum} - \text{everything put in}$$

A bar a stretch in the gain and loss colours, and a row: from, until, what was held, the money at the start, the deposit, the money at the end, the net profit in shekels
and in percent of $W_k + D_k$, and the same after inflation. The profits add up to the whole net profit exactly, and the last row says so. With monthly
deposits it is a row a year which opens; with one deposit at the start, one can ask for a row a month, a quarter or a year.

## Rounds
The model is the one recommended for the round's session: **Opus 5.6** where the mathematics is new and a mistake would be silent, **Sonnet 5.6** where the
parts exist and the round puts them together (half the price a token).

| Round | What | Main risk | Model | Effort | Size | Needs |
|---|---|---|---|---|---|---|
| MX1 | **The search:** legs, route DP, calendars, percent costs, the currency, cash as a fund, deposits on any dates, holding times. No screen | A leg that is not what the account pays | Opus 5.6 | high | L | — |
| MX2 | **The replay:** a day-by-day account for any route, with flat and minimum fees, whole shares, and the losses set off by the law | The replay copying the search's mistake: it shares no code with it but the law's `taxable` | Opus 5.6 | high | L | MX1 |
| MX3a | **The tab:** the form with the five ways to deposit, the final sum, the way from the deposits, the table of what was done | A form with too many fields: three open, the rest folded | Sonnet 5.6 | high | L | MX2 |
| MX3b | **The pictures:** the net money over time, linear or log, painted by the holding; a colour a name; the net profit between deposits | An area that misleads on a log scale, and twelve colours that must differ in eight themes | Sonnet 5.6 | high | M | MX3a |
| MX4 | **The limits and the weights:** a range, fixed weights, the best ones, standing order, K switches, m stocks, free dates, a kept range | A range shown as if it were exact | Opus 5.6 | high | L | MX1, MX2 |
| MX5 | **The ladder and the inputs:** how often, which month, what each input costs, one sum against monthly against yearly deposits of the same total | Comparing deposit plans by profit only: more months in the market always look better, so the yearly return is beside it | Sonnet 5.6 | high | M | MX3b, MX4 |
| MX6 | **Other periods:** a map of start by length, every start in history, the same constraints | Overlapping periods read as independent ones | Opus 5.6 | high | L | MX5 |
| MX7 | **Could it have been known:** last period's winner bought in the next, simple rules without the future, random routes, S&P 500 members by date | A rule that sees the future by one bar | Opus 5.6 | high | L | MX6 |
| MX9 | **Optional: the vehicles and the surtax:** a study fund and a provident fund, where switches are not taxed; the surtax by year | A fund that lets one hold single stocks is a managed (IRA) one, with its own terms | Opus 5.6 | high | M | MX4 |
| MX10 | **The close:** the learn page, the guide and its pictures, a review of the phase, one demo (the skill was dropped by the user on 2026-12-28) | — | Sonnet 5.6 | medium | S | all |

**Order.** MX1 to MX3a give a working tab: amounts in, a final sum and every action out, for any calendar, cost and currency. MX3b draws it. MX4 and MX5 make it general. MX6 and
MX7 answer whether it means anything. MX4 can run beside MX3a and MX3b in another session.

### MX1 — the search (done 2026-12-27, ADR 0279)
- `backend/app/hindsight/`: `spec.py` (the plan, frozen dataclasses), `dates.py` (the dates one may decide), `legs.py`, `route.py`. Pure numpy,
  the formulas in the docstrings. It reads `AssetData` from `app.planner.data` and never fetches.
- Cash is a leg like any other (`legs.py`), from a typed yield or from the Bank of Israel's rate (`app.macro`). The tax of a money-market fund and of a bank
  deposit is read in an official source and kept with it, as `capital_gains.RULES` does.
- Deposits on any dates and of any size: each date joins the list of dates. `Recurring` gets days and weeks, and an amount that changes after every interval,
  without moving a saved plan.
- The calendars take the exchange's own trading days; a mix of New York and Tel Aviv decides on the first day both trade.
- **Done when:** the prototype's checks are tests, and a leg equals `run_market` on every tax base, cost and currency mode.

### MX2 — the replay (done 2026-12-27, ADR 0280)
- `replay.py`: a plain loop over days, lots and orders. Money that arrives, orders on their dates, a month's fee, a dividend, the fund's yield, a sale's tax.
- It keeps, for every day, each holding's value and what everything would leave if sold that day: the net line, its colours and the profit between deposits come from it.
- The final numbers are in `summary.py`: `xirr.py` gives the equivalent return, and the fall is read on the growth of one shekel, with its dates.
- The user's answers: no least commission at first, with a field; parts of a share, with a switch for whole ones; first in, first out; the flat fee out of cash first.
- With whole shares the search's sum is no bound, as their dividends wait in cash: the tab must not call it one.
- Every shekel has a name (price, dollar, dividend, each fee, each tax), so the way from the deposits adds up by construction.
- **Done when:** it equals the search to $10^{-9}$ with the percent costs, and hand-worked cases with whole shares and a minimum commission match.

### MX3a — the tab (done 2026-12-27, ADR 0281)
- `POST /api/planner/hindsight`, as a job with progress and Cancel, on the request models Market has (`AssetIn`, `DepositIn`, `RecurringIn`, `FeesIn`, `TaxesIn`,
  `InflationIn`). `frontend/src/planner/hindsight/`.
- Open from the start: Money (**Once, at the start** or **Every interval**, the rest behind More), Stocks, How often. Folded: Limits, Cash, Costs, Tax, Currency, each with its state in a word.
- **Use the Market plan's inputs** copies the deposits, the stocks and the costs from Market in one press.
- **Done when:** the user types amounts and stocks and gets a final sum that can be followed row by row to its tax.
- The user's answers: cash at 0%; beside an equal split and the S&P 500; the form opens with no stock; only the last form is kept; deposits in shekels or dollars.
- The plain ways buy on each deposit's own day, so they can pass a route whose deposits wait for a decision. Moved to MX5: the graph of the deposits before a run.

### MX3b — the pictures (done 2026-12-27, ADR 0282)
- One new graph, `HindsightChart.tsx`, on the page-chart kit (`ChartFrame`, `usePageChart`, `plotScale`), so the zoom, the PNG and the keys are the app's. The canvas
  chart is not used: this is a Planner graph.
- Eight more `--color-series` tokens in each theme, checked by the contrast tests there are; the picker is the one the drawings use.
- **Done when:** the parts of the area add up to the line on every date, the net line does not jump at a switch by more than the commissions, the profits between deposits add
  up to the net profit, and the graph can be read with the colours off.
- The user's answers: the scale opens on Auto; the equal split and the S&P 500 are off until asked for; with one deposit the profit is cut by year.

### MX4 — the limits and the weights (done 2026-12-27, ADR 0283)
- `split.py`, `account.py`, `subset.py`, `free.py`, `kept.py`, `mix.py`, and `search.py`, which picks. The range's lower end is always a route the replay ran.
- The user added the weights of the portfolio: a range for each stock, their own fixed ones, and the best fixed ones, kept with new money unless said otherwise.
- The user's answers: no limit stays the default; first in, first out, with a range when it matters; every sale of the whole account is one switch; limits that clash are blocked with the reason; all in one round.
- Left for later: buying an index between two decisions.
- **Done when:** each method equals the recorded answers of the linear programme, and every range holds the recorded best.

### MX5 — the ladder and the inputs (done 2026-12-27, ADR 0284)
- `compare.py`, `POST /planner/hindsight/compare` and `HindsightCompare.tsx`: the plan again with one thing changed, a job each.
- The ladder is **not** nested by definition, as this plan had said: a plan that waits for its calendar can end under an equal split. Every rung buys on the deposits' own days, and what the rung before left is a floor. The one best stock alone may end under the equal split.
- Deposits compared at the same total: once, monthly, quarterly, half-yearly, yearly, each with its profit **and** its yearly return.
- The user's answers: each comparison on its own click; every rung on the deposits' days; an input's cost is a new search without it; the total and the period from the form.
- The deposits are drawn before a run (from MX3a).

### MX6 — other periods (done 2026-12-28, ADR 0285)
- The map: start by length, a cell the best plan's yearly real return, and how many times an equal split it is. A cell opens its route.
- Every start in history: the spread of the ceiling, of the equal split and of the gap, with the effective number of separate periods (`study.py`'s rule).
- `periods.py`, `POST /planner/hindsight/periods` and `/period`, `HindsightPeriods.tsx`: a cell is the run of its own dates.
- Added by the user: the best days to deposit (`timing.py`), for the run and for each cell. They matter only for money that buys on the day it comes; in the plan, waiting in cash is never worse than coming later.
- The user's answers: the deposits move with the start and are cut at the end, in the same shekels; a cell opens a short view; the map is painted by the gap or by the real return.

### MX9 — the surtax and a study fund (done 2026-12-28, ADR 0288)
- `spec.Surtax` in `replay.py`: settled with each year, a step of its own, off until ticked; the answer is then a range.
- `fund.py`, `POST /planner/hindsight/fund` and `HindsightFund.tsx`: the deposits in a study fund first, up to its yearly ceiling, and the rest in the account; two searches, added day by day.
- The user's answers: no limit on one stock in the fund; on a click; the fund first; one yearly income for the surtax.
- Left out: the investment provident fund, as no source says its owner may manage it.

### MX7 — could it have been known (done 2026-12-28, ADR 0286)
- `known.py`, `repeat.py`, `POST /planner/hindsight/known` and `HindsightKnown.tsx`; `HindsightPicker.tsx` and `GET /planner/hindsight/lists`.
- The user's answers: their own list now, with stocks picked from the S&P 500 and the Nasdaq-100 and whole ETFs; the look-back is typed; random routes and the rules may hold cash, unless it is unticked.
- **A whole index in one choice (ADR 0287, the same day):** today's S&P 500 or Nasdaq-100, up to 600 stocks a run, instead of the last item below, which was dropped.
- **Persistence:** the best stock of one period, and its rank in the next, over every pair of periods; against chance.
- **Rules without the future**, on the same calendar and costs: last period's winner, last period's loser, equal split, the index. The share
  of the ceiling each one reached.
- **Random routes:** 10,000 routes under the same constraints, and where the equal split and the user's own plan stand among them.
- **The list is hindsight too:** choosing today's giants is already knowing the future. With the S&P 500's members by date (`app.data.research`,
  since 2016) the search may only buy what was a member on that day; past members with no bars are counted and said.

## How it is tested
Each piece as a DUT, as the indicators are:
- **Golden model:** a scalar loop for the legs and the recursion, against the numpy code on every date (`rtol=1e-9`).
- **The equivalent return, put back:** a fund that grows at exactly that rate, on the same deposits, ends at the same final sum (`rtol=1e-9`).
- **Identities on the replay:** the holdings and the cash add up to the net line on every day; the profits between deposits add up to the final sum less what was put in; every
  row of the table is an order the replay ran, and running the table's rows again gives the final sum.
- **Every possible plan** on small cases: calendars, K switches, m stocks, free dates, standing order.
- **Recorded answers of a linear programme** (`tests/fixtures/hindsight/`), written once by a script run with `uv run --with scipy`: no
  dependency is added.
- **The app's own engine:** one leg, and a plan that never sells, against `run_market`.
- **Properties:** another stock, another date or a looser limit never lowers the sum; a higher fee or tax never raises it; a higher yield on cash never lowers it; one schedule and the same dates
  typed one by one give the same sum; twice the deposits give twice the
  sum when every cost is a percentage; without foreign shares the currency changes nothing; no random route passes the best one; the
  bound is never below the plan.
- **No look-ahead** for MX7's rules: prices after a date never change what a rule chose on it. The search itself looks ahead by design, and nothing but this tab imports it (a test).
- **Speed:** 60 stocks over 30 years on monthly dates in under 2 s, in the time budgets (ADR 0174).

## Questions before MX1

| # | Question | Recommended |
|---|---|---|
| 1 | The default rhythm | Buy once a year and switch once a year, with half-yearly and two-yearly beside it |
| 2 | Money that arrives between two decisions | Waits in cash, which is what buying once a year means. The same plan with a standing order (it buys the stock last decided) is shown beside it |
| 3 | The date of a yearly decision | The first trading day of January, with the best, median and worst month beside it |
| 4 | The default of the currency | With the dollar, and "what the dollar did" as its own line |
| 5 | The default diversification | None in the headline, and a purchase split at 20% as the ladder's next step |
| 6 | When the tax is paid | At each sale, as an Israeli broker does. The exact search rests on it |
| 7 | Cash between two holdings | Allowed, in a money-market fund at 2% gross a year (typed), taxed on its real gain |
| 8 | MX9 (vehicles and surtax) | Decide after MX7 |
| 9 | What "net" is on the graph | The money left if everything were sold that day, after the commission and the tax |
| 10 | The deposits the form opens with | One sum at the start, with "every interval" one press away |

The user took every recommendation (2026-12-27), and answered four more before MX1:

| Question | Answer |
|---|---|
| Commissions | 0.08% to buy and 0.06% to sell, the defaults of this tab only |
| The tax base it opens on | Nominal, as in Market (by the law was recommended) |
| The price and the day of a switch | The sale and the purchase on the same day, at the close |
| The conversion fee | In MX1, 0% at first; dollars stay dollars between two dollar stocks |

Decided unless the user says otherwise: the plan's first day always counts as a decision, so the first deposit does not wait for the calendar.

## Left out
- **Short selling, margin and options:** a ceiling with leverage is infinite.
- **Daily decisions:** possible (about 9 s for 20 stocks over ten years) but meaningless, as the table of rhythms shows. Monthly is the finest rhythm.
- **The least risky best plan:** a limit on the deepest fall ties every shekel to the others on every day. The fall is shown, not searched.
- **Tax paid a year later** (a foreign broker): the money keeps working until it is paid, which ties legs together. The plan says it assumes tax at the sale.
- **Forecasts:** nothing here is carried forward to the future.
- **Every member of an index as it was on each day (it was MX7b; dropped by the user on 2026-12-28):** today's members are taken as they are. The list stays hindsight too, and the screen says so.
- **Your own plan against the best (it was MX8; dropped by the user on 2026-12-28):** a typed route, and the ledger's real deposits. No round needs it, and MX7 answers whether
  the best route could have been known. The ledger's part also needs withdrawals, which neither the search nor the replay has. The number MX8 stays unused.
