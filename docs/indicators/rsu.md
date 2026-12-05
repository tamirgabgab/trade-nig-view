# RSU

> **Not verified.** A skeleton (ES0, ADR 0104), written in full in ES6. Every rule it will explain is from secondary
> sources only and is `verified=False` until ES7 checks it against the primary sources. A model to start from, not
> tax advice.

## What it answers

*"My employer grants me shares every year. What are they worth to me after tax, and is it better to sell them as
they vest or to hold them?"*

## Formula

A grant is valued at the mean of the 30 trading days before the grant day:

$$
A = \frac{1}{30}\sum_{i=1}^{30} S_{g-i}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the grant's value per share, the 102 work-income part | the share's currency |
| $S_{g-i}$ | the share's price $i$ trading days before the grant day $g$ | the share's currency |

The tax of a sale splits as on the page [Section 102](learn:section-102). To be written in ES6.

## The rules

From `backend/app/planner/equity_rules.py` (each `verified=False`):

- `rsu_work`: nothing is paid, so the work-income part is the grant's value $A$.
- `holding_period`: the 24 months run from the grant, the day of the deposit with the trustee.
- `early_sale`: a sale before them makes the whole value work income.
- `tax_event`: no tax at the vest in the trustee track; the tax is withheld at the sale.

## Limits

To be written in ES6.
