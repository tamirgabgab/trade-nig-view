# Section 102

> **Not verified.** Written in full in ES6 (ADR 0118). Every rule here is from secondary sources only (tax
> advisers' and lawyers' guides, calculators and the press), found in a search on 2026-12-04 whose pages could not be
> opened, and is `verified=False` until ES7 checks it against the Income Tax Ordinance, the Tax Authority's circulars
> and rulings and the National Insurance rulings. A model to start from, not tax advice.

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
Outside section 102 (the 3(i) track, an ESPP option) the discount $W_0 - E$ is salary on the purchase day, and the
sale's part is all capital: $w = 0$, $k = S - W_0$.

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

From `backend/app/planner/equity_rules.py`. Every rule is `verified=False`; those that rest on a rule already read
from an official source (the page [Tax by year](learn:tax-years)) name it.

| Rule | What it says |
|---|---|
| `split_work` | The work-income part: the 30-day mean before the grant less what was paid, at the marginal rate, capped by the gain (an ESPP's reference is the purchase day's price, `espp_work`). |
| `split_capital` | The rest at 25 % (`capital_gains.rate`). A holder of 10 % or more pays 30 %: **out of scope, chosen by the user (2026-12-05).** |
| `surtax` | 3 % above 721,560 a year on both parts, and 2 % more on the capital part only, frozen in 2025–2027 (`capital_gains.surtax`). |
| `rsu_work` | An RSU's work-income part is the grant's value. |
| `espp_work` | An ESPP's discount is always work income. **Chosen by the user (2026-12-04), not confirmed officially:** against the purchase day's price. |
| `holding_period` | 24 months. **Chosen by the user (2026-12-04), not confirmed officially:** an ESPP's from the purchase day, an RSU's from the grant. |
| `early_sale` | Before them the whole gain is work income. **Chosen by the user (2026-12-05), not confirmed officially:** a loss is offset at the capital rate. |
| `tax_event` | The earlier of the sale and the transfer from the trustee; no tax at the vest. |
| `capital_loss` | A capital loss offsets only capital income: capital gains, and the same year's dividends and interest taxed at up to 25 % (`capital_gains.set_off`), never the work-income part. **Chosen by the user (2026-12-04), not confirmed officially:** a lot's loss is offset at the capital rate. |
| `ni_health` | The capital part pays no National Insurance or health tax. **Chosen by the user (2026-12-04), not confirmed officially:** the work-income part pays them by default. |
| `track_3i` | Outside section 102 the discount is salary on the purchase day. **Chosen by the user (2026-12-04), not confirmed officially:** the 102 trustee track by default, 3(i) an option. |
| `foreign_share` | The capital part as M4 taxes a foreign share (`capital_gains.currency_index`). **Chosen by the user (2026-12-05), not confirmed officially:** the work-income part at the sale day's exchange rate. |
| `brackets_2026` | The 2026 monthly brackets, 10 % to 47 %, then the surtax. |
| `credit_point` | 242 a month in 2026 (frozen). |
| `us_423` | A US plan: a discount of at most 15 %, an offering of at most 27 months, \$25,000 a year, and the qualifying disposition's dates (from the U.S. Code, not opened either). |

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
| ESPP, 3(i) | any time | 150 | 0 (45 was salary on the purchase day) | 20 |
| RSU | after the 24 months | 260 | 200 | 60 |
| RSU | after the 24 months | 180 | 180 | 0 |
| RSU | before them | 260 | 260 | 0 |

The ESPP lot's 58 shares sold at \$80 after the 24 months lose $58 \times 5 \times 3.6 = ₪1{,}044$ at ₪3.60 a dollar:
a capital loss offset at 25%, ₪261 less tax. The same lot sold at \$150 adds ₪9,396 of work income and ₪4,176 of
capital to a salary of ₪360,000 a year: ₪3,288.60 income tax and ₪1,143.49 National Insurance and health on the work
part (47.17%), and ₪1,044 on the capital part (25%).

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

The rules below come from secondary sources (`docs/ES_PLAN.md`, "Secondary sources read"); where they disagreed the
user chose, and the choice is the default of a field on the Equity tab. The rates and the year's tables are ES1's,
the page [Income tax](learn:income-tax); the 25% and the surtax are M4's, the page [Tax by year](learn:tax-years).

## Limits

- **Not verified:** every rule is `verified=False` until ES7.
- The capital track with a trustee, a listed company: the work-income track, a company not listed, and a holder of
  10% or more (30% on the capital part) are out of scope.
- A capital loss is offset at 25% on its own lot; the Ordinance's order of offsets across a year's other gains and
  losses, and carrying a loss to later years, are not modelled.
- The work part is converted at the sale day's rate and the capital part with it (the user's choice); M4's
  indexation of a foreign share is not applied to these lots.
- The tax is the year's, not the trustee's withholding at the sale and the refund after the year.
