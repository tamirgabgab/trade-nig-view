# The real portfolio's returns

The Portfolio page's **Performance** tab measures your real holdings in two ways: how well the investments did
(time-weighted) and how well your money did (money-weighted). It also splits a profit in shekels into what the prices
made and what the dollar's move made, and moves a fund between the balances it reports with a basket. The **Decisions**
tab puts the same money in an index, and in the portfolio you had, says how much of the gap can be told from luck, and
follows what each sale's money made after it.

## What it answers

*"How did my portfolio do, apart from when I added or took out money? And how did my money do, given when I added
it?"* The two answers differ when deposits come before a good or a bad year. A third question, *"How much of my
shekel profit came from the dollar?"*, matters for anyone who holds US securities and spends shekels.

## Formula

**The value** each calendar day is the sum over accounts. An account of securities is each holding's units times its
close, plus its cash per currency. A fund (an account of balances) takes each balance you type as its value; between
balances its basket moves it:

$$
V_t = \big(V_{t-1} + D_t\,(1 - \phi) - W_t\big)\,\Big(1 + \sum_i w_i\, r_{i,t}\Big)\,(1 - \mu)^{1/365.25}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_t$ | the fund's value at the end of day $t$ | ₪ |
| $w_i$ | the basket's weight of member $i$ (rebalanced daily) | fraction, sum 1 with the cash |
| $r_{i,t}$ | member $i$'s return on day $t$ from its dividend-adjusted close, in the fund's currency | fraction |
| $\mu$ | the yearly management fee, taken by calendar day | fraction, 0.5 % to 1 % |
| $D_t$, $W_t$ | the day's deposits and withdrawals | ₪ |
| $\phi$ | the fee taken off each deposit | fraction |

**The time-weighted return** (TWR) puts a day's money in at its start and its money out at its end, and chains the days:

$$
r_t = \frac{V_t - \min(F_t, 0)}{V_{t-1} + \max(F_t, 0)} - 1, \qquad 1 + R_{\text{TWR}} = \prod_t (1 + r_t)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $F_t$ | the day's external flows: deposits in, withdrawals out, an opening lot at its cost, a fund's first balance | ₪ |
| $r_t$ | the day's return (0 on a day nothing was invested) | fraction |
| $R_{\text{TWR}}$ | the period's time-weighted return | fraction |

A withdrawal from a fund that follows a basket leaves before the basket moves (the formula of the value above), so money
moved between two funds earns its day once. That day's return is then $r\,(1 - W_t/V_{t-1})$ and not the basket's $r$: a
tenth taken out on a day of 1% reads 0.9%.

**The money-weighted return** (MWR) is the [XIRR](learn:xirr) of the value before the period (put in), the flows and
the value at its end (taken out):

$$
-V_{s-1}\,(1 + r)^{-\tau_{s-1}} - \sum_{t=s}^{e} F_t\,(1 + r)^{-\tau_t} + V_e\,(1 + r)^{-\tau_e} = 0
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $s$, $e$ | the period's first and last day | day |
| $\tau_t$ | day $t$'s time from the first flow | years of 365.25 days |
| $r$ | the money-weighted yearly return | per year |

**What the prices made and what the dollar made**, in shekels, for the shekel part $S$ and the dollar part $U$ of the
value, with $X_t$ shekels per dollar (the Bank of Israel's rate):

$$
\text{prices}_t = \Delta S_t - F^S_t + \big(U_t - U_{t-1} - F^U_t\big)\,X_t, \qquad \text{dollar}_t = U_{t-1}\,\big(X_t - X_{t-1}\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S_t$, $U_t$ | the value held in shekels and in dollars | ₪, $ |
| $F^S_t$, $F^U_t$ | the day's flows in each currency | ₪, $ |
| $X_t$ | shekels per dollar on day $t$ | about 3.2 to 4.0 |

The two add up to $V_t - V_{t-1} - F_t$ exactly, the day's profit in shekels.

**What a holding made** (Decisions) is the same split with the holding's own money as its flows: a buy with its commission,
less a sale's net and a dividend after its tax. What is left of an account is its cash. The holdings, the funds, the cash
and the accounts' fees and taxes add up to the period's profit.

**The same money elsewhere.** Each flow buys the index at that day's close:

$$
M_e = V_{s-1}\,\frac{I_e}{I_{s-1}} + \sum_{t=s}^{e} F_t\,\frac{I_e}{I_t}, \qquad \text{ahead} = V_e - M_e
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $M_e$ | what the same money would be worth there at the end | ₪ |
| $I_t$ | the index on day $t$ with its dividends back in it, in the view's currency | ₪ |
| $V_{s-1}$ | your value the day before the period (0 since the start) | ₪ |

The index's dividends go back in after their tax, for the money of the taxed accounts:

$$
\frac{I_t}{I_{t-1}} = \frac{C_t}{C_{t-1}} + (1 - \delta)\Big(\frac{A_t}{A_{t-1}} - \frac{C_t}{C_{t-1}}\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_t$, $A_t$ | the close, and the close adjusted for dividends | $ |
| $\delta$ | the dividend tax of Settings › Planner | fraction, 0.25 |

**For each ₪1 there** is the public-market equivalent of Kaplan and Schoar: the withdrawals carried to the end by the index
and your value, over the value before and the deposits carried the same way. **A year** is the direct alpha: the XIRR of
those same carried flows, 0 when your money did as the index.

The portfolio **left untouched** uses the same formula. Its $I_t$ is the growth of the securities and cash held the day
before the period, with their later dividends, splits and account fees and no trade. A dividend you were paid counts for
the units held before its ex day. The account fees are the same shekels as yours.

**Skill or luck** is read from the full calendar months, on the difference of the two time-weighted returns:

$$
a = 12\,\bar d, \qquad \tau = \sqrt{12}\,s_d, \qquad a \pm t_{0.975,\,n-1}\,\frac{\tau}{\sqrt{n/12}}, \qquad Y = \Big(\frac{2\tau}{a}\Big)^2
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar d$, $s_d$ | the mean and the standard deviation of the monthly differences | fraction |
| $n$ | the number of full months (at least 12) | months |
| $a$ | the gap a year | fraction |
| $\tau$ | the tracking error: how much the gap moves in a year | fraction, 0.05 to 0.40 |
| $t_{0.975,\,n-1}$ | Student's t for a 95 % range | 2.20 at 12 months, 1.98 at 120 |
| $Y$ | the years until the gap is twice its error | years |

**After each sale.** A sale's money, after its commission, goes to the same account's buys of the next 30 days, in order,
until it is used; the rest is cash. Units bought and sold in one day are money again by its close, and are left out. $h$
months after the sale on day $s$:

$$
\text{sold}_h = \frac{G_{s+h}}{G_s} - 1, \qquad
\text{into}_h = \sum_j w_j\,\frac{K_{b_j}}{K_s}\,\frac{G_{j,\,s+h}}{G_{j,\,b_j}} + \Big(1 - \sum_j w_j\Big)\frac{K_{s+h}}{K_s} - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $G_t$, $G_{j,t}$ | the close with its dividends, of the symbol sold and of a symbol bought, in the view's currency | ₪, $ |
| $w_j$ | the share of the sale's money that bought $j$, on day $b_j$, in the sale's currency | fraction, 0 to 1 |
| $K_t$ | one unit of the sale's currency in the view's currency | 1, or shekels per dollar |

The gap is $\text{into}_h - \text{sold}_h$, and the index's return less $\text{sold}_h$. Above 0, selling paid.

**The average of $n$ gaps** $e_i$. Two sales a week apart followed for a year live through nearly the same market. So the
interval counts them by how much of their months they share:

$$
\bar e \pm t_{0.975,\,m-1}\sqrt{\frac{m}{m-1}\,\frac{1}{n^2}\sum_{i,j}\max\Big(0,\,1 - \frac{|s_i - s_j|}{h}\Big)(e_i - \bar e)(e_j - \bar e)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $n$ | the sales that are $h$ months old (at least 10) | sales |
| $m$ | the sales whose months do not overlap (**apart**); with one there is no range | 1 to $n$ |

**Gains sold more readily than losses.** On each day of a sale, each holding of that account is a gain or a loss: a sold
one by its sale's price against its average cost, any other by the close of that day.

$$
\text{PGR} = \frac{\text{gains sold}}{\text{gains there were}}, \qquad \text{PLR} = \frac{\text{losses sold}}{\text{losses there were}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\text{PGR}$, $\text{PLR}$ | the share of the gains, and of the losses, that were sold, over the days of a sale | fraction, 0 to 1 |

A blind pick of as many holdings on each day sells a hypergeometric number of gains. The exact sum over the days gives what
it would have sold and the chance, both ways, of being as far from it as you were.

**What breaking a rule of yours cost.** Each trade against the index, $h$ months on: a buy's symbol less the index, a sale's
index less the symbol. The trades that broke the rule less the ones that kept it:

$$
\Delta = \bar e_B - \bar e_K, \qquad
\Delta \pm t_{0.975,\,m-1}\sqrt{\frac{m}{m-1}\sum_{i,j}\max\Big(0,\,1 - \frac{|s_i - s_j|}{h}\Big)\,c_i r_i\,c_j r_j}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\bar e_B$, $\bar e_K$ | the means of the trades that broke the rule, and of those that kept it (at least 10 of each) | fraction |
| $r_i$ | a trade's gap less the mean of its own group | fraction |
| $c_i$ | its weight in $\Delta$: 1 over the broken's number, or −1 over the kept's | fraction |
| $s_i$, $h$ | the trade's day, and the months followed | days |
| $m$ | the trades whose months do not overlap, in the group that has fewer of them | 1 to its number |

## Defaults

- **Currency:** ILS (USD shows the same values at each day's rate).
- **Benchmark:** `^SP500TR`, the S&P 500 with its dividends; an empty field shows none.
- **A fund's fees:** Settings › Planner's management fee of its kind (a study fund 0.55 % a year), no deposit fee, no
  currency hedging, all changeable in its basket.
- **The periods:** since the start, the year to date and one year; a yearly figure only for a period longer than a
  year. Decisions takes a day of your own too.
- **Decisions:** SPY, its dividends after Settings › Planner's dividend tax, the funds in, no commission on the index's
  side.
- **After each sale:** 1, 3, 6 and 12 months; an average from 10 sales; every sale of the ledger, whatever the period.
- **My rules:** all off; the same months; a cost from 10 trades that kept the rule and 10 that broke it.

## Worked example

**TWR against MWR.** ₪1,000 put in on 2024-01-01 grows 10 % to ₪1,100 by 2024-12-31; another ₪1,000 goes in on
2025-01-01 (₪2,100); the next year loses 5 %, to ₪1,995 on 2026-01-01. As four days (values 1,000, 1,100, 2,100,
1,995; flows 1,000, 0, 1,000, 0):

- the days' returns: $1{,}100 / 1{,}000 - 1 = 10\,\%$; $2{,}100 / (1{,}100 + 1{,}000) - 1 = 0$;
  $1{,}995 / 2{,}100 - 1 = -5\,\%$;
- $R_{\text{TWR}} = 1.10 \times 1 \times 0.95 - 1 = 4.50\,\%$ over the two years, **2.22 %** a year;
- the MWR solves $-1{,}000 - 1{,}000\,(1+r)^{-1.0021} + 1{,}995\,(1+r)^{-2.0014} = 0$: **−0.17 %** a year.

The investments made 2.22 % a year; your money lost 0.17 % a year, because the second ₪1,000 went in just before the
bad year and never saw the good one.

**Prices against the dollar.** $100 of a US fund bought on day 1 at ₪3.50 per dollar (a flow of $100), worth $110 the
next day at ₪3.60:

- prices: $(110 - 100 - 0) \times 3.60 = ₪36.00$;
- dollar: $100 \times (3.60 - 3.50) = ₪10.00$;
- together ₪46.00, which is $110 \times 3.60 - 100 \times 3.50 = 396 - 350$.

**A fund's day.** A study fund worth ₪10,000 whose basket rose 1 % on a day, with a 0.55 % yearly fee:
$10{,}000 \times 1.01 \times (1 - 0.0055)^{1/365.25} = ₪10{,}099.85$. The next balance you type replaces this
estimate, and the gap shows on the Performance tab.

**The same money in SPY.** ₪1,000 goes in when the index is at 100 and ₪500 when it is at 125; it ends at 150, and you
have ₪2,000:

- there: $1{,}000 \times 150/100 + 500 \times 150/125 = 1{,}500 + 600 = ₪2{,}100$, so you are ₪100 behind;
- for each ₪1 there: $2{,}000 / 2{,}100 = ₪0.95$.

**Skill or luck.** Someone who put $1,000 a month into QQQ from January 2016 to December 2026 was ₪318,285 ahead of SPY.
Over the 130 full months the gap was 4.52 % a year with a tracking error of 8.25 %: a 95 % range of −0.44 % to 9.48 %, and
$(2 \times 8.25 / 4.52)^2 = 13.3$ years to tell. Eleven years of a large gap still cannot be told from luck.

**After a sale.** You sold A for $1,000, bought B with $800 of it a week later and kept $200 in cash. Three months after the
sale A is 10 % up, and B is 20 % up from the day you bought it:

- what the money made: $0.8 \times 20\,\% + 0.2 \times 0\,\% = 16\,\%$;
- the gap: $16 - 10 = 6\,\%$ of the money sold, before the sale's tax and commission.

**The average.** Ten sales a year apart with gaps of 4, −6, 9, 1, 12, −3, 7, 2, −8 and 5 %: 2.30 % on average, and a 95 %
range of −2.32 % to 6.92 %. Seven of the ten paid, and it still cannot be told from luck.

**What a broken rule cost.** Twenty buys, each in a month of its own, followed one month. The ten that kept the rule have the gaps
above, 2.30 % on average. The ten that broke it have −5, 3, −9, 2, −12, 4, −7, −1, −10 and 0 %: −3.50 % on average. Broken less
kept is **−5.80 %**, with a 95 % range of −12.04 % to 0.44 %. It looks expensive, and it still cannot be told from luck.

**Gains and losses.** On each of 8 days you held 2 gains and 3 losses and sold one of the gains. PGR is $8/16 = 50\,\%$ and PLR
is $0/24 = 0$. A blind pick would have sold $8 \times 2/5 = 3.2$ gains; the chance of all eight is $0.4^8 = 0.07\,\%$, twice
that counting both ways. With 6 gains and 2 losses sold the chance is 9.96 %: not enough to tell.

## How to read it

- **TWR** is the one to compare with a benchmark or with another manager: it ignores the timing of your deposits.
- **MWR** is what your money earned. A gap between the two says your timing helped (MWR above) or hurt (below).
- **From the dollar** large against **From the prices**: much of the shekel result is the exchange rate, not the
  securities.
- **Ahead** of the index with a range that has 0 in it: you have more money, and it does not yet say you choose better.
- **Ahead of untouched** is about your trades alone: the same securities, left where they were.
- **After each sale** above 0 on average, against what you bought: your switches paid, before their tax. Above 0 against the
  index only: leaving was right, and the replacement was not.
- **Gains are sold more readily** is a habit and not a loss by itself: it brings tax forward, and it costs money only if what
  you sold went on to do better than what you kept.
- **Broken less kept** below 0: the trades that broke your rule did worse than the ones that kept it. Read it on the trades
  since the rule; on those before it, it may be why you chose the rule.
- A **Gap** on a fund's balance is how far the basket was from the fund's real value; a small gap means the basket
  describes the fund well.

## Limits

- A split missing from the ledger makes the days before it wrong (the bars are split-adjusted): **Check splits** on
  the Holdings tab.
- A holding with no bars counts at its cost until you type prices for it; a close older than a week is carried.
- A basket is an estimate between balances: a fund's real holdings change and its fees differ by track.
- The index's side pays no commission and no management fee but its own, so Decisions is a little hard on you.
- The portfolio left untouched takes the dividends from your ledger while you still hold the security and from the bars
  after you sold it. The tax of your sales is yours alone.
- Two portfolios that move together (a low tracking error) are told apart sooner; a range from few months is wide.
- After each sale reads closes and not your trades' prices, and follows what was bought as if it were still held. Money you
  took out counts as cash. Your ledger does not say why you sold: a sale to pay for a car is judged like any other.
- The averages of few sales are wide: with 10 of them, about ±5 % after a month and ±40 % after a year.
- Eight rules at four lengths are many ranges: about one in twenty leaves 0 out by luck. The trades that broke a rule may differ
  from the ones that kept it in more than the rule.
- The habit of selling gains was measured on US accounts of 1987 to 1993; how much it costs is still argued about.
- Dividends come in as cash on their day; a fund reinvests them through its members' adjusted closes.

## Where it comes from

- `backend/app/ledger/performance.py` (`daily_returns`, `mwr`, `split`, `balances`), the money-weighted return
  through the Planner's `xirr`; ADR 0191 (XY13).
- `backend/app/ledger/decisions.py` (`contributions`, `same_money`, `untouched_growth`, `evidence`); ADR 0234 (RM7).
- `backend/app/ledger/after_sale.py` (`sales`, `after`, `mean_of`, `habit`); ADR 0238 (RM8).
- Odean, "Are Investors Reluctant to Realize Their Losses?" (1998), gains and losses sold; Newey and West (1987), the
  weights of gaps that overlap.
- Kaplan and Schoar, "Private Equity Performance: Returns, Persistence, and Capital Flows" (2005), the public-market
  equivalent; Gredil, Griffiths and Stucke, "Benchmarking Private Equity: The Direct Alpha Method" (2014).
- The time-weighted return as the CFA Institute's GIPS standards define it (each sub-period between flows chained),
  money in at the start of the day and money out at its end (ADR 0247, RM11; both were at the start before, and a day that
  took nearly everything out read as a loss of nearly all).
