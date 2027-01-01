# One tax year: sell now, or in January

A tax year ends on 31 December, and a loss is worth most in a year that has something to set it against. This page shows how one year's tax
is made, what a sale takes off it today, and how far the price must move for the same sale in January to leave as much.

## What it answers

*"What does this year owe, and who takes it?"* and *"If I sell this holding next year and not today, what do I lose, and what price would make
up for it?"*

**The tax year**, at the top of the Portfolio's [Income & tax](learn:guide-portfolio#the-tax-year) tab, and **Now, or wait** in it compute
both. They are an estimate, they recommend no sale, and doing nothing at all is always a third choice.

## Formula

### The year

$$
Y = \sum_a B_a + O + D
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $Y$ | the year's tax: on its gains, less the dividend tax its losses return, and the surtax when it is counted | ₪ |
| $B_a$ | the tax of an account whose bank withholds it, closed alone | ₪ |
| $O$ | the tax of the accounts with none withheld, together, with the loss carried into the year and the surtax | ₪ |
| $D$ | **Only in a yearly return**: one account's loss against another's gains and dividends, and an earlier year's loss against gains. No bank does that | ₪, mostly below 0 |

How a loss is set against gains and dividends is in [Tax by year](learn:tax-years).

### What stays of a sale

$$
N = G - f - T, \qquad W = N_{\text{later}} - N_{\text{now}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $G$, $f$ | what the sale brings, and its fee | ₪ |
| $T$ | the tax it adds to its year: the year with the sale less the year without it. Below 0, what its loss saves | ₪ |
| $N$ | what stays | ₪ |
| $W$ | **Waiting is worth**: both sales at today's price | ₪; 0 when nothing changes |

A loss that its year does not use is given twice: worth nothing, and worth $S$, what gains of next year just enough to use it would have paid,

$$
W_1 = W + S(L_{\text{later}} - L_{\text{now}}), \qquad S(L) = \tau\,L + \text{the surtax on } L
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $L$ | the loss that the sale's year does not use | ₪ |
| $\tau$ | the gains' tax rate | 25 % |
| $S$ | the tax a later gain of $L$ would pay. The surtax is in it only when you typed a yearly income: 3 % of what passes the threshold, and 2 % more where gains alone do | ₪ |

### The price that leaves the same

$$
p^{*} = p - \frac{W}{U\,(1 - \varphi)(1 - \tau_p)}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p$, $p^{*}$ | today's price, and the later one that leaves as much as selling today | the holding's currency |
| $U$ | the units sold | units |
| $\varphi$ | the fee as a share of the sale | 0 to 0.5 % |
| $\tau_p$ | the tax on one more shekel of proceeds: $\tau$ on a gain or on a loss that is used, 0 on a loss that nothing uses | 0 or 25 % |

Waiting that loses ($W < 0$) needs a higher price. Where the rate changes on the way, ChartLab looks for the price itself, as what stays always
rises with it.

### An advance put off

A sale in an account with no tax withheld has an advance, due on 31 July for January to June and on 31 January for the rest. Selling half a year later moves it, and
only its interest is gained:

$$
A\,\big((1 + i)^{n / 365} - 1\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the advance that both sales have | ₪ |
| $i$ | a yearly rate: yours, or the Bank of Israel's | 0 to 10 % |
| $n$ | the days between the two due dates | about 180 |

## Defaults

- **The days compared:** 1 January; 1 July, for an account with no tax withheld; and the day a loss is no longer near a buy.
- **Smallest saving listed** ₪100, and the longest wait 365 days.
- **Your bank counts a sale by:** not known, so the last day shown is one whose sale also settles inside the year.
- **Next year:** the income of this year, and no inflation until the later sale.

All of them are in [Settings › Tax](learn:guide-settings#tax).

## Worked example

Invented numbers, one shekel account at a bank that withholds the tax, at 25 %, with no fee and no inflation. This year a sale
gained ₪6,000, and Israeli shares paid ₪8,000 of dividends, of which the bank withheld ₪2,000. You also hold 100 units that cost
₪40,000 and trade at ₪300.00, so a loss of ₪10,000 is waiting.

**1. The year so far.** $25\,\% \times 6{,}000 =$ **₪1,500** on the gain. The dividends' ₪2,000 is already paid.

**2. Sell today.** The loss goes first against the gain, then against the dividends:

- ₪6,000 against the gain: $25\,\% \times 6{,}000 =$ ₪1,500 is not paid;
- ₪4,000 against the dividends: $25\,\% \times 4{,}000 =$ ₪1,000 comes back.

Together **₪2,500**. The year ends at $1{,}500 - 2{,}500 =$ −₪1,000, and ₪32,500 stays of the sale.

**3. Sell in January at the same price.** Last year keeps its tax of ₪1,500. The new year has no gain yet, so the loss waits:

| | Today | January, no gain uses the loss | January, later gains use all of it |
|---|---|---|---|
| What the sale brings | ₪30,000 | ₪30,000 | ₪30,000 |
| What the loss saves | ₪2,500 | ₪0 | ₪2,500, in the year of the gains |
| **What stays** | **₪32,500** | **₪30,000** | **₪32,500** |
| **Waiting is worth** | | **−₪2,500** | **₪0** |
| **Price that leaves the same** | | **₪325.00** | **₪300.00** |

**4. The price.** The loss saves nothing in January, so every shekel of proceeds is yours: $300 + 2{,}500 / 100 =$ **₪325.00**, 8.33 % higher.
Check it: 100 units bring ₪32,500.

**5. A larger loss.** Had the units cost ₪50,000, the year could use ₪14,000 of the ₪20,000. Selling today saves **₪3,500**, and **₪6,000** is
left for later gains. Waiting is worth −₪3,500, or ₪0 with later gains, and the price is ₪335.00.

**6. A loss already carried in.** Say ₪5,000 came from earlier years. It is set against gains alone, so the year owes $25\,\% \times 1{,}000 =$
₪250 before the sale. The ₪10,000 then takes all of the gain and ₪4,000 of the dividends, and the old ₪5,000 waits again: the sale saves
**₪1,250**, half as much. A new gain is taxed from its first shekel although ₪5,000 is unused, as it takes the loss back from the
dividends.

## How to read it

- **Two amounts mean that nobody knows.** The truth depends on your gains in later years. They are two cases, and not the least and the most: see the
  limits.
- **Dividends are what is lost for good.** Only a loss of their own year returns their tax. A loss carried on is set against gains alone.
- **A holding with a gain is mostly not in the table.** Its tax is the same in both years, unless a loss waits to take it or the
  surtax starts.
- **The price is not a forecast.** **Moved that far in the past** says how often the holding did so in as many days. It is not a
  chance, and the price can fall as well.
- **File a yearly return for a year with a loss.** Without one the loss is not carried on.
- **The last day to sell comes before 31 December.** Ask your bank whether it counts the day of the trade or the day it settles.

## Limits

- **What the money earns meanwhile** is not counted, nor the spread of the market or of the dollar.
- **Next year's dividends are not counted.** A loss sold in January is set against them too, and one carried on is not. Where this year has nothing left to
  set the loss against and you expect dividends next year, waiting can be worth more than both amounts.
- **The later sale is at today's dollar and index,** unless you type an inflation.
- **One holding at a time.** Two losses share the same gains, so their savings do not add up: see
  [the year-end list](learn:guide-portfolio#the-year-end-list).
- **A loss bought back** near the sale may be refused. The table says how much of it is at risk.
- **Not modelled:** what [Tax by year](learn:tax-years#limits) lists, and a change of the law.

## Where it comes from

- **A loss goes on with no last year, against capital gains alone, once a return was filed for its year:** section 92(b) of the Income Tax
  Ordinance ([Hebrew Wikisource](https://he.wikisource.org/wiki/פקודת_מס_הכנסה)).
- **The order of the losses, and the dividends:** section 92(a) and Income Tax Circular 10/2025, as in [Tax by
  year](learn:tax-years#where-it-comes-from).
- **The advance:** section 91(d), and the Tax Authority's instruction 5/2025 on its set-off.
- **Why there is one such price.** One more shekel of proceeds pays less than a shekel of fee and tax, so what stays rises with the price.
- **Which day counts, the trade or the settlement:** no official text was found, so the app asks you.
- The code is `app/ledger/tax_year.py` and `app/ledger/wait.py`; the decisions are ADR 0310, 0311 and 0312.
