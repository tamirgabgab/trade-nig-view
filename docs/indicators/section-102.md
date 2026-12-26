# Section 102

> **Checked against the official sources on 26 December 2026** (ES7, ADR 0275): the Income Tax Ordinance, the Tax
> Authority's circulars and forms, the National Insurance Law and the U.S. Code. Where the model chooses between readings,
> or the law says nothing, the table below says so. An estimate, not tax advice.

## What it answers

*"My [ESPP](learn:espp) shares or [RSUs](learn:rsu) are held by a trustee under section 102. How is a sale taxed,
and what changes if I sell before 24 months?"*

Section 102 of the Income Tax Ordinance taxes an employee's shares held by a trustee (the capital track) at the sale,
not when they are bought or vest. A sale splits into two parts: the benefit the employer gave, which is work income
at the employee's marginal rate, and the rise after it, which is a capital gain at 25% once the shares were held 24
months. The planner applies one split to every lot of both plans (`split` in `backend/app/planner/equity_lots.py`)
and taxes each year's lots together with the salary (`tax_lots`, ES1's engine).

## Formula

A lot bought for $E$ (0 for an RSU) with the reference value $W_0$ and sold for $S$ after the holding period splits
into a work-income part $w$ and a capital part $k$:

$$
w = \min\big(\max(W_0 - E,\ 0),\ \max(S - E,\ 0)\big), \qquad k = (S - E) - w
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E$ | what was paid for a share: the ESPP's price, 0 for an RSU | ₪ or the share's currency |
| $W_0$ | the 102 reference value: an RSU's 30-day mean before the grant, an ESPP's price on the purchase day | ₪ or the share's currency |
| $S$ | the price of the sale | ₪ or the share's currency |
| $w$ | the work-income part, at the marginal rate, never negative | ₪ |
| $k$ | the capital part at 25 %, a capital loss when negative | ₪ |

Before the holding period ends, all of a gain is work income, $w = \max(S - E,\ 0)$, and a loss is a capital loss.
Without a trustee (section 102(c), an ESPP option) the discount $W_0 - E$ is salary on the purchase day, and the
sale's part is all capital: $w = 0$, $k = S - W_0$. An RSU without a trustee is not modelled.

### Linked to the dollar or to the CPI

The law moves what was paid and the reference value to the day of the sale. **Cost linked to** picks by what:

- **The share's currency** (the default): every number above is in dollars, and both parts become shekels at the
  sale day's rate. The company may choose this for a share listed abroad and priced in its currency, when it files
  the plan.
- **The CPI:** the general rule. $E$ and $W_0$ are written in shekels on the day they were set, at that day's rate,
  and move by the CPI from then:

$$
G = \text{real}\big(S x_s,\ E x_0,\ \rho\big), \qquad
w = \min\big((W_0 - E)\,x_0\,\rho,\ \max(G,\ 0)\big), \qquad k = G - w
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $x_0$, $x_s$ | the exchange rate on the day of the grant (an ESPP's: of the purchase) and of the sale | ₪ per unit of the share's currency |
| $\rho$ | the CPI on the sale's day over the CPI on that first day | about 1.0–1.3 over a few years |
| $G$ | the real gain: $S x_s - E x_0\,\rho$; a gain in shekels is never made a loss by the index, a loss is the one in shekels, and a fallen index does not enlarge a gain ([Tax by year](learn:tax-years)) | ₪ |

Before the 24 months end $w = \max(G, 0)$. The company's trustee knows which of the two its plan uses. The track
without a trustee is always taxed in the share's currency here.

### The year's tax and each lot's share

$$
T_y = \text{tax}(12M_y,\ W_y,\ K_y) - \text{tax}(12M_y,\ 0,\ 0)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $M_y$ | the gross salary a month in the year $y$ | ₪ a month |
| $W_y$ | the work-income parts of every lot sold in the year, both plans | ₪ |
| $K_y$ | their capital gains (each lot's $k$ when positive) | ₪ |
| $\text{tax}$ | the year's income tax, surtax, capital tax and National Insurance and health ([Income tax](learn:income-tax)) | ₪ |
| $T_y$ | what the year's sales add to the salary's tax | ₪ |

Each lot carries the share its base gives it: the income tax and National Insurance by $w_i / W_y$, the capital tax
by $k_i / K_y$, the surtax by $(w_i + k_i) / (W_y + K_y)$. A lot's capital loss is its own, offset at 25%. A lot unsold
on the last bar is valued as if sold on it, a layer on top of that year's sales.

## The rules

From `backend/app/planner/equity_rules.py`, each with the documents it was read in. **The choice** is the user's, where
the law allows two ways, says nothing, or the form lets you leave it.

| Rule | What it says | Read in | The choice |
|---|---|---|---|
| `split_work` | The work-income part of a listed company's share: the mean of the 30 trading days before the grant less what was paid, at the marginal rate, capped by the gain. | The Ordinance, 102(b)(3) | |
| `split_capital` | The rest at 25%. A controlling holder (10% or more) is no employee to section 102. | The Ordinance, 102(a), (b)(3) | A controlling holder is out of scope. |
| `surtax` | 3% above 721,560 a year on both parts, and 2% more on the capital part only, frozen in 2025–2027. | The Ordinance, 121B; reportable position 05/2025 | |
| `rsu_work` | An RSU is an option to section 102; nothing is paid, so its work part is the grant's value. | Circular 9/2025, 3.4 | |
| `espp_work` | With a trustee, the work part is the close of the purchase day less the price paid: the whole discount, the lookback's gain included. | Form 926 | |
| `holding_period` | 24 months from the grant and the deposit with the trustee; an ESPP's start at the purchase. | The Ordinance, 102(a); form 926; circular 18/2018 | The form can count an ESPP's from the offering's start. That is against form 926, and the plan says so. |
| `early_sale` | A sale before them makes the whole gain work income. | The Ordinance, 102(b)(4) | The law does not speak of a loss then: it is offset at the capital rate. |
| `tax_event` | The earlier of the sale and the transfer from the trustee; no tax at the vest. | The Ordinance, 102(a), (b); form 926 | |
| `capital_loss` | A capital loss offsets only capital income, never the work part. | Circular 10/2025 | A lot's loss is offset at the capital rate. |
| `ni_health` | The work part pays National Insurance and health tax, added to the month's wage; the capital part pays none. | The National Insurance Law, 345A; circular 1460/1479 | The form can leave them out. That is against section 345A, and the plan says so. |
| `track_3i` | Without a trustee the discount is salary on the purchase day and the rise after it a capital gain. The name was wrong until ES7: section 3(i) does not apply to an employee. | The Ordinance, 102(c), (e); form 927 | The trustee track by default. |
| `foreign_share` | What was paid and the reference value move by the CPI, or by the exchange rate when the company chose it. | Form 926; circular 1/2024, 4.3.3.8 | The currency by default, the CPI on the form. |
| `brackets_2026`, `credit_point` | The 2026 brackets, 10% to 47%, and 242 a month for a credit point. | The 2026 withholding booklet | |
| `us_423` | A US plan: a discount of at most 15%, an offering of at most 27 months, \$25,000 a year. | 26 U.S.C. 423 | |

## Worked example

**An ESPP lot** bought for \$85 ($E = 85$) when the share closed at \$130 ($W_0 = 130$) (the page [ESPP](learn:espp)), and **an
RSU lot** with $E = 0$ and the grant's value \$200 ($W_0 = 200$) (the page [RSU](learn:rsu)), each sold at a few prices,
in dollars a share:

| The lot | The sale | $S$ | Work income $w$ | Capital $k$ |
|---|---|---|---|---|
| ESPP | after the 24 months | 150 | 45 | 20 |
| ESPP | after the 24 months | 120 | 35 | 0 |
| ESPP | after the 24 months | 80 | 0 | −5 |
| ESPP | before them | 150 | 65 | 0 |
| ESPP | before them | 80 | 0 | −5 |
| ESPP, no trustee | any time | 150 | 0 (45 was salary on the purchase day) | 20 |
| RSU | after the 24 months | 260 | 200 | 60 |
| RSU | after the 24 months | 180 | 180 | 0 |
| RSU | before them | 260 | 260 | 0 |

The ESPP lot's 58 shares sold at \$80 after the 24 months lose $58 \times 5 \times 3.6 = ₪1{,}044$ at ₪3.60 a dollar:
a capital loss offset at 25%, ₪261 less tax. The same lot sold at \$150 adds ₪9,396 of work income and ₪4,176 of
capital to a salary of ₪360,000 a year: ₪3,288.60 income tax and ₪1,143.49 National Insurance and health on the work
part (47.17%), and ₪1,044 on the capital part (25%).

**The dollar against the CPI.** An RSU granted at \$200 when the dollar was at ₪3.60, sold after the 24 months at \$260
when it is at ₪3.40 and the CPI rose 8% ($\rho = 1.08$), a share:

| Cost linked to | Work income $w$ | Capital $k$ |
|---|---|---|
| The share's currency | $200 \times 3.40 = ₪680.00$ | $60 \times 3.40 = ₪204.00$ |
| The CPI | $200 \times 3.60 \times 1.08 = ₪777.60$ | $884 - 777.60 = ₪106.40$ |

The proceeds are ₪884 either way. A dollar that fell while prices rose moves income from the 25% part to the marginal
rate; a dollar that rose faster than the CPI does the opposite. When something was paid (an ESPP), the CPI also changes
how much of the gain is real.

## How to read it

- **The work part is capped twice:** by the benefit, $W_0 - E$, and by the gain itself. A sale below $W_0$ after the
  24 months is all work income up to the gain; a sale below $E$ has no work part at all.
- **The 24 months change only the rise above $W_0$:** before them it is work income at the marginal rate, after them
  capital at 25%. The benefit is work income either way.
- **A loss is never work income.** It is a capital loss, offset at 25% against capital gains only.
- **Lots of one year share its brackets.** Both plans' sales in one year are taxed together on top of the salary, so
  their work parts together can reach a higher bracket than each would alone; spreading sales over years can lower
  the tax.

## Where it comes from

- **The Income Tax Ordinance**, section 102, 102(b)(3) and (4), 102(c), 102(e) and 121B
  ([PDF](https://www.btl.gov.il/Laws1/02_0103_000000.pdf), the National Insurance Institute's copy). The copy is older than the
  law; its section 102 was compared with the current text on Wikisource, which is not an official copy.
- **Form 926**, the green track for an ESPP with a trustee
  ([PDF](https://www.gov.il/BlobFolder/service/pre-ruling-green-lane-tax/he/GreenLane_itc926yarok.pdf)), and **form 927**, without
  one ([PDF](https://www.gov.il/BlobFolder/service/pre-ruling-green-lane-tax/he/GreenLane_itc927yarok.pdf)).
- **Circular 9/2025** on RSUs
  ([PDF](https://www.gov.il/BlobFolder/policy/professional-directives-111125-1/he/IncomeTax_professional-directives-111125-1.pdf)) and
  **circular 1/2024**, 4.3.3.8, on the CPI and the exchange rate
  ([PDF](https://www.gov.il/BlobFolder/policy/procedures-091224/he/IncomeTax_procedures-091224.pdf)).
- **The National Insurance Law**, section 345A ([PDF](https://www.btl.gov.il/Laws1/00_0001_000000.pdf)).

The rates and the year's tables are ES1's, the page [Income tax](learn:income-tax); the 25% and the surtax are M4's, the page
[Tax by year](learn:tax-years). The code keeps every rule's sources and the day they were read in `equity_rules.py`.

## Limits

- A form is what the Tax Authority approves for a plan that asks for it. Your plan's own approval can differ, and its
  trustee's statement is the number to trust.
- The capital track with a trustee, a listed company: the work-income track, a company not listed, and a holder of
  10% or more (30% on the capital part) are out of scope.
- A capital loss is offset at 25% on its own lot; the Ordinance's order of offsets across a year's other gains and
  losses, and carrying a loss to later years, are not modelled.
- The chart's Equity compare panel and its Sweep stay in the share's currency: **Cost linked to** is for the plans.
- Out of the forms and not modelled: spreading the work part over earlier years, dividends on shares the trustee
  holds, and a transfer that breaks the trustee's terms.
- The tax is the year's, not the trustee's withholding at the sale and the refund after the year.
