# ESPP

> **Not verified.** A skeleton (ES0, ADR 0104), written in full in ES6. Every rule it will explain is from secondary
> sources only and is `verified=False` until ES7 checks it against the primary sources. A model to start from, not
> tax advice.

## What it answers

*"My employer's plan buys its shares for me at a discount. What do I keep after tax, and when should I sell?"*

## Formula

The purchase price with a lookback and a discount $d$:

$$
P = (1 - d)\cdot\min(S_\text{start},\ S_\text{purchase})
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $P$ | the price the employee pays for a share | the share's currency |
| $d$ | the plan's discount | 0–15 % (a US plan: at most 15 %) |
| $S_\text{start}$ | the share's price when the offering starts, $L$ months (the lookback) before the purchase | the share's currency |
| $S_\text{purchase}$ | the share's price on the purchase day | the share's currency |

The tax of a sale splits as on the page [Section 102](learn:section-102). To be written in ES6.

## The rules

From `backend/app/planner/equity_rules.py` (each `verified=False`):

- `espp_work`: the discount is always work income. **Chosen by the user (2026-12-04), not confirmed officially:**
  measured against the price on the purchase day, less the price paid.
- `holding_period`: **chosen by the user (2026-12-04), not confirmed officially:** the 24 months run from the
  purchase day, when the shares are deposited with the trustee.
- `early_sale`: a sale before them makes the whole gain work income.
- `track_3i`: outside section 102 the discount is salary on the purchase day.
- `us_423`: a US plan's limits (the discount, the offering's length, \$25,000 a year).

## Limits

To be written in ES6.
