# Repay a mortgage early, or invest

You have money and a mortgage. Repaying a part of the loan saves its interest for certain. Investing the money may earn
more, or less. One number separates the two: the yearly return your money needs for investing to leave more.

## What it answers

*"I have ₪100,000 and a loan at 4.8 %. What must an investment earn to beat repaying, after the bank's fee and after the
tax?"*

The Planner's [Mortgage](learn:guide-planner#mortgage) tab computes it for each track. This page builds it in three steps:
what a repayment saves, what the bank takes for it, and the return that is left to beat. Replacing the loan by a cheaper
one is [Refinancing a mortgage](learn:refinancing).

## Formula

### What a repayment saves

You owe $B$ and repay $P$ of it. From then on you pay less every month (**lower**), or the same for fewer months
(**shorter**). Either way the payments saved are worth exactly what you repaid, at the loan's own rate:

$$
\sum_{k=1}^{n} \frac{s_k}{(1 + r)^k} = P
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | what is repaid today | ₪, up to all that is owed |
| $s_k$ | what month $k$ pays less than it would have | ₪ |
| $r$ | the loan's rate for a month: its yearly rate over 12 | 0.2 % to 0.7 % |
| $n$ | the payments left | 1 to 360 |

### The bank's fee

When new mortgages are cheaper than yours, the bank loses by getting its money back early: it can lend it again only at
today's lower rate. The law lets it take that loss, called the **discounting**:

$$
F = \sum_{k=1}^{h} \frac{f_k}{(1 + A)^k} - \max\!\left( \sum_{k=1}^{h} \frac{f_k}{(1 + r)^k},\ \sum_{k=1}^{h} \frac{f_k}{(1 + C)^k} \right)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $F$ | the discounting; below 0 when new mortgages are dearer than yours | ₪ |
| $f_k$ | the payments that the repayment takes from the bank | ₪ |
| $A$ | the average rate of new mortgages on the day, for the time that is left, for a month | 0.2 % to 0.6 % |
| $C$ | the same average on the day your rate was granted, for the time that is left now | 0.2 % to 0.6 % |
| $h$ | the months it counts: all that are left of a fixed rate; for a rate that is set again, only until then, with the balance of that day as its last payment | 0 to 360 |

The Bank of Israel publishes the averages as effective yearly rates $e$, so $A = (1 + e)^{1/12} - 1$. The fee is then

$$
c = \max\big( 0,\ 60 + w + F - d\,\max(F, 0) \big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c$ | the fee | ₪ |
| 60 | the most an operational fee may be | ₪ |
| $w$ | the parts you can avoid: 0.1 % of $P$ without ten days' notice, and on a CPI-linked track half the index's average monthly rise when you repay on the 1st to the 15th | ₪ |
| $d$ | the reduction for the time since the grant: 0, then 20 % after three years and 30 % after five | 0 to 0.3 |

Prime has no discounting, nor has a rate that is set again every year or more often. On the very day a rate is set again,
only the ₪60 are paid.

### The return needed

Both ways take the same money out of the household every month: a payment that is saved is invested when it is saved. So
at the end investing is ahead by

$$
D(g) = (P + c)\,(1 + g)^n - \sum_{k=1}^{n} s_k\,(1 + g)^{n-k} - (T_1 - T_0)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $D(g)$ | what investing leaves above repaying, on the day the loan would have ended | ₪ |
| $g$ | what the money earns in a month, after the account's fees | −1 % to 1.5 % |
| $T_1$, $T_0$ | the tax at the end on each account's gain above the rise of prices, when investing and when repaying | ₪ |

The **return needed** is the $g$ at which $D(g) = 0$, written for a year: $(1 + g)^{12} - 1$. Above it investing leaves
more, below it repaying does.

## Worked example

The last three payments of a loan taken five years ago at 12 % a year, which is 1 % a month. ₪300,000 are left and prices
do not move, so a calculator is enough. The numbers are extreme on purpose: a real loan is at the end.

**1. What is saved.** A payment is $300{,}000 \times 0.01 / (1 - 1.01^{-3}) =$ ₪102,006.63. Repay ₪100,000, a third, for
lower payments: each falls to ₪68,004.42, so ₪34,002.21 are saved three times. Check it: at 1 % a month they are worth
$34{,}002.21 \times 2.940985 =$ ₪100,000.

**2. No fee, no tax.** Invest the ₪100,000, or repay and invest each payment that is saved:

| The money earns in a month | ₪100,000 invested | The payments saved, invested | Investing is ahead by |
|---|---|---|---|
| 0.5 % | ₪101,507.51 | ₪102,517.52 | −₪1,010.00 |
| 1.0 % | ₪103,030.10 | ₪103,030.10 | ₪0.00 |
| 1.5 % | ₪104,567.84 | ₪103,544.38 | +₪1,023.45 |

They are equal at the loan's own rate: 1 % a month, 12.68 % a year.

**3. The bank's fee.** New mortgages now cost 0.5 % a month (published as 6.17 % a year), and cost no less than yours when
you took it. The bank loses ₪34,002.21 three times and values them at the lower rate: $34{,}002.21 \times 2.970248 =$
₪100,995.00. So $F =$ ₪995.00. Five years have passed, so 30 % of it (₪298.50) is let off:
$c = 60 + 995.00 - 298.50 =$ **₪756.50**.

**4. With the fee** the return needed falls from 1 % to **0.619 %** a month: 7.69 % a year. Repaying costs ₪100,756.50 to
save what is worth ₪100,000, so investing has less to beat.

**5. With a tax** of 25 % on the gain, and no fee, it rises to **1.328 %** a month: 17.15 % a year. The account pays tax on
what it earns, and the interest that is saved pays none. With both it is **0.823 %** a month, 10.34 % a year.

**A loan of a real size.** ₪500,000 left for 20 years at 4.80 %, taken four years ago. ₪100,000 are repaid when new
mortgages cost 4.00 % (published as 4.07 %), and prices rise 2 % a year:

| | Lower payments | A shorter loan |
|---|---|---|
| The bank's fee | ₪5,734 | ₪11,676 |
| Return needed: no fee, no tax | 4.91 % | 4.91 % |
| With the fee | 4.23 % | 4.23 % |
| With 25 % tax on the real gain | 5.53 % | 5.58 % |
| **With both** | **4.75 %** | **4.78 %** |

A shorter loan costs twice the fee, because it gives up the last payments, which are the farthest away. It hardly moves the
return needed, because it also saves them for longer.

## How to read it

- **It is a line to pass, not a forecast.** Repaying earns the loan's rate for certain. An investment that is expected to
  earn a little more than the return needed is still a risk taken for a little.
- **A fee pulls it down, a tax pushes it up.** Without them it is the loan's rate as a yearly one, whatever the amount, the
  time left or the way of repaying.
- **On a CPI-linked track the rate is real,** so the return needed is above the rise of prices: look at the line under it.
- **Which track first:** the one with the highest return needed. It is the hardest for an investment to beat.
- **Money that is invested already** needs a lower return. Selling pays the tax of its gain today; keeping it puts the tax
  off.
- **A return needed below 0** means that even money that loses a little would leave more: the fee is above all the
  interest that a repayment saves.

## Where it comes from

**Why the amount does not matter.** Without a fee and a tax, divide $D(g)$ by $(1 + g)^n$: what is left is $P$ less the
payments saved, valued at $g$. That value falls as $g$ rises and is exactly $P$ at $g = r$. So $D$ crosses 0 once, at the
loan's rate, for any $P$ and any $n$.

**Why a fee lowers it.** Now the value of the payments saved has to reach $P + c$, which is more. It does so at a lower
rate.

**Why a tax raises it.** At the loan's rate both accounts end equal before tax. The one that was invested from the first
day put in $P$, less than the sum of the payments saved, so it has the larger gain and pays more tax. It needs a higher
return to make up for it.

**The fee** is the Banking Order (Early Repayment of a Housing Loan), 2002, as amended in 2014:
[its text at the Bank of Israel](https://boi.org.il/media/qy5cow0l/116.pdf), and the
[Bank's average rates](https://www.boi.org.il/information/interestrates/mortgage/).

## Limits

- **The fee is the most the law allows, an estimate.** The bank's own statement decides. For a shorter loan the bank may
  choose between two ways of counting; the app takes the dearer one until you pick the other.
- **A rate that moves has no single rate.** For prime and a variable rate the answer holds for the Bank of Israel's rate
  that you assume. **Draw worlds** shows how far it moves.
- **A CPI-linked variable rate** is moved here with the Bank of Israel's, point for point, when it is set again. In life it
  follows the real yield of government bonds, which usually moves less. Read its two outer columns in the table of tracks as
  an estimate.
- **Tracks are counted apart.** The law speaks of a loan. Here each track is one, with its own ₪60.
- **What is not here:** the insurance of a mortgage, loans of the state, and the value of money you can reach in a bad year.
  Money that was repaid does not come back when you need it.

## Exercise

1. **The fee.** The same loan of the example, but it was taken four years ago, and new mortgages cost 0.8 % a month. You
   repay ₪100,000 for lower payments. How much is the fee?
2. **The return needed.** Back in the example, with its fee of ₪756.50 and no tax, your money earns 0.5 % a month. Which way
   leaves more, and by how much? And if the bank gave up its fee and the loan had 120 payments left and not three, what would
   your money need?

## Answers

1. At 0.8 % a month the three payments saved are worth $34{,}002.21 \times 2.952632 =$ ₪100,396.03, so $F =$ ₪396.03. After
   four years 20 % of it (₪79.21) is let off. The fee is $60 + 396.03 - 79.21 =$ **₪376.82**.
2. Investing: $100{,}756.50 \times 1.005^3 =$ ₪102,275.42. Repaying: ₪102,517.52, as in the first row of the table.
   **Repaying leaves ₪242.10 more**, as it must: 0.5 % is below the 0.619 % needed. With no fee the money needs 1 % a month,
   for 120 payments as for three.
