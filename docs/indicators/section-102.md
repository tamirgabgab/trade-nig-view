# Section 102

> **Not verified.** A skeleton (ES0, ADR 0104), written in full in ES6. Every rule here is from secondary sources
> only (tax advisers' and lawyers' guides, calculators and the press), found in a search on 2026-12-04 whose pages
> could not be opened, and is `verified=False` until ES7 checks it against the Income Tax Ordinance, the Tax
> Authority's circulars and rulings and the National Insurance rulings. A model to start from, not tax advice.

## What it answers

*"My [ESPP](learn:espp) shares or [RSUs](learn:rsu) are held by a trustee under section 102. How is a sale taxed,
and what changes if I sell before 24 months?"*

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

Before the holding period ends, all of a gain $S - E$ is work income, and a loss is a capital loss.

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

## Limits

To be written in ES6.
