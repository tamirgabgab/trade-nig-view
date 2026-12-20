# Where the end value comes from

The waterfall starts from the money an option put in and adds every step that moved it, up or down, until it reaches
the end value. All the options share one axis, so the steps can be compared side by side.

## What it answers

*"The apartment ends with ₪2.1 million and the market with ₪2.5 million. Where did the difference come from: the
interest, the taxes, the fees, the rent saved, or just the market's growth?"*

Every step is money that came in or went out; the principal repaid on a mortgage is not a cost (it comes back in
the apartment's equity), so it is no step.

## Formula

### Nominal

$$
\begin{aligned}
W &= O + U - \tau_p - C_p - \textstyle\sum I - \sum L - \sum K + \sum R \\
  &\quad + (V_T - V_0) - \text{sell}\cdot V_T - \text{early}\cdot B_T - \beta_T + (\text{net} - \text{in})
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $W$ | the option's end value: cash after every cost and tax | ₪ |
| $O$ | the option's own money: equity, purchase costs, payments, owner costs less rent, deposits | ₪ |
| $U$ | its top-ups: what it invested to match another option's spending ([the same money rule](learn:same-money)) | ₪ |
| $\tau_p$, $C_p$ | the purchase tax and the other purchase costs | ₪ |
| $I$, $L$, $K$, $R$ | each month's mortgage interest, loan indexation, owner costs and rent received or saved | ₪ |
| $V_0$, $V_T$ | the apartment's price and its value on the sale day | ₪ |
| $\text{sell}$, $\text{early}$ | the selling costs and the early repayment fee, as shares | 0 to 3 % |
| $B_T$ | the loan's balance on the sale day | ₪ |
| $\beta_T$ | the betterment tax | ₪ |
| $\text{net} - \text{in}$ | the account's net value less all it was given: its growth less its costs and taxes | ₪ |

The account's part splits further:

$$
\text{net} - \text{in} = G - F_d - F_c - F_a - \tau_d - \tau_g
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $G$ | what the mix grew, dividends in, before fees and taxes (**Growth with dividends**) | ₪ |
| $F_d$, $F_c$, $F_a$ | the deposit fees, the commissions (buying and selling) and the account fees | ₪ |
| $\tau_d$, $\tau_g$ | the dividend tax and the capital gains tax | ₪ |

**Grouped**, the steps add into fewer rows: Own money, Top-ups, Interest and indexation, Rent, Costs and fees (the
purchase costs, owner costs, selling costs, the early repayment fee and the account's fees and commissions), Taxes
(the purchase tax, the betterment tax, the dividend tax and the gains tax), Growth (the apartment's appreciation and
the mix's growth with dividends) and, in real values, Inflation.

### Real

Each step is counted in shekels of the plan's first day at its own date, and one more step says what the money put in
early lost to prices:

$$
\delta(d) = \frac{\mathrm{CPI}(d_0)}{\mathrm{CPI}(d)}, \qquad
\text{Inflation} = \sum_i s_i \big( \delta(d_T) - \delta(d_i) \big), \qquad
\sum_{\text{steps}} = W\,\delta(d_T)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\delta(d)$ | the factor that turns shekels of day $d$ into shekels of the first day $d_0$ | about 0.5 to 1 |
| $s_i$, $d_i$ | each dated amount of the steps above, and its day (the account's costs and growth on the end day) | ₪, days |
| $d_T$ | the end day | days |

So the real steps add up exactly to the real end value. A step dated on the end day keeps its share of the
inflation; money spent years earlier loses more.

## Worked example

One deposit of ₪100,000 on 10 January 2000 into a mix growing 5 % a year; a deposit fee of 0.1 %, commissions of
0.2 % to buy and 0.3 % to sell, a 25 % tax on the gain; the end ten years later. The CPI rises 2 % a year.

| Step | Nominal | Real |
|---|---|---|
| Own money | ₪100,000 | ₪100,000 |
| Deposit fees | −₪100 | −₪82 |
| Commissions | −₪687 | −₪563 |
| Gains tax | −₪15,506 | −₪12,720 |
| Growth with dividends | ₪62,712 | ₪51,444 |
| Inflation | | −₪17,967 |
| **End value** | **₪146,419** | **₪120,111** |

Nominal, $100{,}000 - 100 - 687 - 15{,}506 + 62{,}712 = 146{,}419$. Real, the costs and the growth are on the end
day, so each is its nominal amount times $\delta(d_T)$; the ₪100,000 put in on the first day keeps its value, and
the Inflation step is $100{,}000 \times (\delta(d_T) - 1)$.

## How to read it

- **The first row is the money put in**; each row below moves it up or down (the readout gives its sign), and the
  last row is the end value, the same number as the cards'. Each option has its own bar in its colour.
- **Compare a row across the options.** The apartment's interest against the market's growth, the market's gains tax
  against the betterment tax: the rows where the bars differ most are where the comparison is decided.
- **Top-ups are their own row.** An option that spends less invests the difference; its top-ups are money put in, not
  a gain.
- **Real or nominal.** Nominal shows the shekels as paid; real puts them in today's shekels and adds the Inflation
  row. A row that is zero for every option is left out.
- **Detailed or grouped.** Grouped is the quick read; detailed shows every fee and tax on its own row.

## Where it comes from

- The waterfall (bridge) chart of financial statements: a start, the movements, an end.
- The steps are the ledger of [rent or buy](learn:rent-or-buy) and the account's costs, each summed over the plan;
  the real factor is the one every real value in the Planner uses.

## Limits

- **A sum hides the timing.** Interest paid early and late add the same nominal shekels; the real view weighs them by
  prices, not by what the money could have earned meanwhile.
- **The account's growth is one row.** It holds the gains of every asset and every dividend before tax; the fan and
  the histogram show how much it varies.
- **Monthly surplus.** A month in which an apartment's rent is more than its costs counts as negative own money; the
  other options' top-ups follow it.
