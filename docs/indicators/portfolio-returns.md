# The real portfolio's returns

The Portfolio page's **Performance** tab measures your real holdings in two ways: how well the investments did
(time-weighted) and how well your money did (money-weighted). It also splits a profit in shekels into what the prices
made and what the dollar's move made, and moves a fund between the balances it reports with a basket.

## What it answers

*"How did my portfolio do, apart from when I added or took out money? And how did my money do, given when I added
it?"* The two answers differ when deposits come before a good or a bad year. A third question, *"How much of my
shekel profit came from the dollar?"*, matters for anyone who holds US securities and spends shekels.

## Formula

**The value** each calendar day is the sum over accounts. An account of securities is each holding's units times its
close, plus its cash per currency. A fund (an account of balances) takes each balance you type as its value; between
balances its basket moves it:

$$
V_t = V_{t-1}\,\Big(1 + \sum_i w_i\, r_{i,t}\Big)\,(1 - \mu)^{1/365.25} + D_t\,(1 - \phi) - W_t
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V_t$ | the fund's value at the end of day $t$ | ₪ |
| $w_i$ | the basket's weight of member $i$ (rebalanced daily) | fraction, sum 1 with the cash |
| $r_{i,t}$ | member $i$'s return on day $t$ from its dividend-adjusted close, in the fund's currency | fraction |
| $\mu$ | the yearly management fee, taken by calendar day | fraction, 0.5 % to 1 % |
| $D_t$, $W_t$ | the day's deposits and withdrawals | ₪ |
| $\phi$ | the fee taken off each deposit | fraction |

**The time-weighted return** (TWR) puts each day's flows at the start of the day and chains the days:

$$
r_t = \frac{V_t}{V_{t-1} + F_t} - 1, \qquad 1 + R_{\text{TWR}} = \prod_t (1 + r_t)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $F_t$ | the day's external flows: deposits in, withdrawals out, an opening lot at its cost, a fund's first balance | ₪ |
| $r_t$ | the day's return (0 on a day nothing was invested) | fraction |
| $R_{\text{TWR}}$ | the period's time-weighted return | fraction |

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

## Defaults

- **Currency:** ILS (USD shows the same values at each day's rate).
- **Benchmark:** `^SP500TR`, the S&P 500 with its dividends; an empty field shows none.
- **A fund's fees:** Settings › Planner's management fee of its kind (a study fund 0.55 % a year), no deposit fee, no
  currency hedging, all changeable in its basket.
- **The periods:** since the start, the year to date and one year; a yearly figure only for a period longer than a
  year.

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

## How to read it

- **TWR** is the one to compare with a benchmark or with another manager: it ignores the timing of your deposits.
- **MWR** is what your money earned. A gap between the two says your timing helped (MWR above) or hurt (below).
- **From the dollar** large against **From the prices**: much of the shekel result is the exchange rate, not the
  securities.
- A **Gap** on a fund's balance is how far the basket was from the fund's real value; a small gap means the basket
  describes the fund well.

## Limits

- A split missing from the ledger makes the days before it wrong (the bars are split-adjusted): **Check splits** on
  the Holdings tab.
- A holding with no bars counts at its cost until you type prices for it; a close older than a week is carried.
- A basket is an estimate between balances: a fund's real holdings change and its fees differ by track.
- Dividends come in as cash on their day; a fund reinvests them through its members' adjusted closes.

## Where it comes from

- `backend/app/ledger/performance.py` (`daily_returns`, `mwr`, `split`, `balances`), the money-weighted return
  through the Planner's `xirr`; ADR 0191 (XY13).
- The time-weighted return as the CFA Institute's GIPS standards define it (each sub-period between flows chained),
  the flows at the start of the day.
