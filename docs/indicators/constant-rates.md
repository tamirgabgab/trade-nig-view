# Constant rates

An apartment against the market when every rate is one number: the market's return, the apartment's appreciation, the
loan's rate, the inflation, the fees and the taxes. The whole comparison is then one sum, so every input can be moved
and every point where the two end equal can be found at once.

## What it answers

*"Forget the crashes and the lucky decades: at 6 % a year in the market, 3 % on the apartment and a loan at 4.5 %, which
one wins, by how much, and what makes the difference? How long must I hold, how much must I put down, what fee is too
much?"*

It starts from the plan as typed. A path (history, a drawn one, a prime rate that moved) becomes its average yearly
rate, and the sliders move this section only.

## Formula

### The difference

Both options spend the same money on the same months ([the same money rule](learn:same-money)). Without fees and taxes
the two accounts differ by the apartment's own flows alone:

$$
A - B = N_T - \sum_{k=0}^{T} h_k\, M^{T-k}, \qquad M = (1 + m)^{1/12}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A - B$ | the apartment's end value less the market's, on the day of the sale | ₪ |
| $N_T$ | what the sale leaves: the price less its costs, the loan's balance and the betterment tax | ₪ |
| $h_0$ | the equity and the purchase costs | ₪ |
| $h_k$ | month $k$'s bill: the mortgage payment and the owner costs, less the rent (saved or received) | ₪ |
| $T$ | the months from the purchase to the sale | 12 to 360 |
| $m$, $M$ | the market's yearly return, dividends in, and its monthly factor | −5 % to 15 % |

In words: every shekel the apartment took is grown at the market's return to the day of the sale, because that is
what it would have become there.

### The fees and the taxes

$$
A - B = N_T - \sum_{k=0}^{T} h_k\, M^{T-k} + \big( C_B - C_A \big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $C_B$ | what the market option's account lost by the last day to its fees, the dividend tax, the gains tax and the surtax, with the growth they took | ₪ |
| $C_A$ | the same for the account beside the apartment (what it holds when a month's rent is above its bills, or its own deposits) | ₪ |

The chart of the parts shows these terms one by one. Each is computed on its own, and they add up to the difference.
Every deposit is a lot with its own gain, taxed at the end as the plan says: on the nominal gain, on the real one, or
by the law with its caps ([cost basis](learn:cost-basis)).

### The points where they are equal

$$
x^*:\ (A - B)(x^*) = 0
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x$ | any one input, the others as they stand | its own |
| $x^*$ | a value at which the two end equal: none, one or several in the input's range | its own |

The difference is computed at 41 points of the range and at the value now. Between two points where the leader changes,
the crossing is found by halving. The holding time is searched in whole months: the one shown is the first in which the
new leader is ahead.

### A loan at the market's rate

$$
1 + m = \Big( 1 + \frac{r}{12} \Big)^{12} \;\Rightarrow\; A - B \text{ does not depend on the equity}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $r$ | the loan's yearly rate as the bank writes it, paid monthly | 0 % to 10 % |

Borrowing a shekel at the market's own return and leaving a shekel in the market cancel out. Above that return the loan
helps the apartment's side; below it, it costs. Without fees and taxes the difference is a straight line in the equity,
so the best equity is one of the two ends. The case **The market earns the loan's rate** sets this return.

### The refinancing and the surtax

These two are in this section only.

- **Refinancing:** after the payment of the month you choose, every track still running is borrowed again for the
  months it has left, its rate moved by the same number of points, at a cost that is a share of the balance.
- **Surtax:** what the sale adds to the year's income pays the additional 3 % and, on capital income, 2 % more above the
  year's threshold ([income tax](learn:income-tax)). An apartment's gain joins only when the sale is not exempt and its
  price is above about ₪5.38 million.

## Worked example

An apartment of ₪1,000,000 with ₪400,000 down and a loan of ₪600,000 for 20 years at 5 %, sold after 10 years.
Appreciation 4 %, market 6 %, with no rent, costs, fees or taxes. The payment is ₪3,960 a month and ₪373,329 is still
owed at the sale.

$$
A - B = 1{,}000{,}000 \times 1.04^{10} - 373{,}329 - 400{,}000 \times 1.06^{10} - 3{,}960 \sum_{k=1}^{120} 1.06^{(120-k)/12}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $1{,}000{,}000 \times 1.04^{10}$ | the price at the sale: ₪1,480,244 | ₪ |
| $400{,}000 \times 1.06^{10}$ | the equity, had it been in the market: ₪716,339 | ₪ |
| $3{,}960 \sum 1.06^{(120-k)/12}$ | the 120 payments, had they been there: ₪643,352 | ₪ |

which is **−₪252,776**: the market ahead. The two are equal at a market return of **3.21 %**, which is also the
apartment's own yearly return on the money put into it.

The same apartment bought in cash ends at **−₪310,603**: at 6 % the market earns more than the loan costs, so
the loan helped by ₪57,828. At a market return of 5.12 %, the loan's 5 % with its monthly compounding, both ways of
buying give −₪166,765.

## How to read it

- **The parts, before the total.** A long bar is an input worth getting right; a short one can be wrong without changing
  the answer.
- **The ring against the dots.** The ring is the input now, a dot is a point where the two are equal. A ring near a dot is
  a close call.
- **More than one dot** means the answer turns twice: the line under the chart says who leads on each stretch.
- **The day-by-day line.** The comparison's own engine is run at the same rates; the gap is what counting calendar days
  instead of equal months changes. The third number, on the plan's own paths, is what the order of the returns adds.
- **The cases** set several inputs at once: no taxes or account fees, no inflation, no loan, a market that earns the
  loan's rate, an apartment that grows like the market.

## Where it comes from

- The future value of a stream of payments, and the net present value it equals at the last day: standard finance
  mathematics.
- The mortgage's payments and balance are the Apartment tab's ([mortgage tracks](learn:mortgage-tracks)), and the
  account's lots, fees and taxes the Market tab's.
- The surtax's rates and threshold are the income tax tables'. The ₪5.38 million condition for an apartment is taken from
  accountants' summaries, not read in the law.

## Limits

- **Constant rates are not a history.** Two plans with the same average can end far apart, because money goes in along
  the way. Run history and Simulate show that spread.
- **The market is one asset in shekels.** By the law a dollar asset's gain is linked to the dollar; here it is linked to
  the CPI.
- **One tax, at the end.** A plan that is taxed as it goes is taken as sold once.
- **The rates do not know each other.** Moving the inflation does not move the loan's rate, the market or the
  appreciation, though in life they often move together.
- **The refinancing assumes the bank agrees**, and an early-repayment commission is only what you put in its cost.
