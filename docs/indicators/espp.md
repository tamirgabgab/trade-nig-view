# ESPP

> **Not verified.** Written in full in ES6 (ADR 0118); every rule it explains is from secondary sources only and is
> `verified=False` until ES7 checks it against the primary sources. A model to start from, not tax advice.

## What it answers

*"My employer's plan buys its shares for me at a discount. What do I keep after tax, and when should I sell?"*

An employee stock purchase plan (ESPP) puts a share of each month's salary aside during an *offering* of a few
months, and on its last day, the *purchase day*, buys the employer's shares at a discount off the lower of the
offering's first and last prices (the *lookback*). The Equity tab's **ESPP** view (`espp_lots` in
`backend/app/planner/equity_lots.py`) runs the plan over the stock's history, offering after offering, and taxes
every lot it buys as the page [Section 102](learn:section-102) splits it.

## Formula

### The purchase price

$$
E = (1 - d)\cdot\min(S_\text{start},\ S_\text{purchase})
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $E$ | the price the employee pays for a share | the share's currency |
| $d$ | the plan's discount | 0–50 % (15 % by default; a US plan at most 15 %) |
| $S_\text{start}$ | the share's close when the offering starts, $L$ months (the lookback) before the purchase | the share's currency |
| $S_\text{purchase}$ | the share's close on the purchase day | the share's currency |

The effective discount, $1 - E/S_\text{purchase}$, is never below $d$; it grows when the share rose over the
offering, because the plan then buys at the old price.

### The money put aside and the shares

$$
D = \frac{1}{x}\Big(\sum_{m} c\,M\,(1+g)^{y_m - y_0} + C\Big), \qquad
n = \left\lfloor \frac{\min(D,\ n^{\max} E)}{E} \right\rfloor, \qquad
n^{\max} = \frac{25{,}000 - U_y}{S_\text{start}}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c$ | the share of the gross salary put aside | 0–50 % (15 % by default; plans usually allow up to 15 %) |
| $M$ | the gross salary a month in the year $y_0$ | ₪ a month |
| $g$ | the salary's growth a year | −50 % to 100 % (0 by default) |
| $y_m$ | the calendar year of the offering's month $m$ | year |
| $C$ | the cash carried from the previous offering (shekels) | ₪ |
| $x$ | the exchange rate on the purchase day (1 for a shekel stock) | ₪ per unit of the share's currency |
| $D$ | the money that buys this offering's shares | the share's currency |
| $U_y$ | the year's purchases so far, valued at their offerings' start | \$ (a dollar stock only) |
| $n^{\max}$ | the shares the \$25,000 limit (section 423) still allows this year | shares |
| $n$ | the shares bought: whole ones, or the fraction when the plan buys fractions | shares |

What is left, $D - nE$, is carried to the next offering, refunded at once, or 0 with fractions (the **Leftover**
field); what the limit leaves is refunded, and so is the last carry. Offerings run back to back from the first one's
start, each $L$ calendar months long, each date the last bar on or before it.

### The work-income part at a sale

A lot's 102 reference value is the purchase day's close, $R = S_\text{purchase}$, so its discount $R - E$ is the
most of a sale's gain that can be work income; the split itself is the page [Section 102](learn:section-102)'s.

## The rules

From `backend/app/planner/equity_rules.py` (each `verified=False`):

- `espp_work`: the discount is always work income. **Chosen by the user (2026-12-04), not confirmed officially:**
  measured against the price on the purchase day, less the price paid.
- `holding_period`: **chosen by the user (2026-12-04), not confirmed officially:** the 24 months run from the
  purchase day, when the shares are deposited with the trustee.
- `early_sale`: a sale before them makes the whole gain work income.
- `track_3i`: outside section 102 the discount is salary on the purchase day.
- `us_423`: a US plan's limits (the discount, the offering's length, \$25,000 a year).

## Worked example

**The plan.** A gross salary of ₪30,000 a month in 2026, 10% put aside, offerings of 6 months, a 15% discount with
the lookback, a dollar stock, and the dollar at ₪3.60 every day (to keep the numbers round).

**One offering.** Six months of ₪3,000 put aside are ₪18,000, $D = 18{,}000 / 3.6 = 5{,}000$ dollars. The share closed at
\$100 when the offering started and at \$130 on the purchase day: $E = 0.85 \times 100 = 85$ dollars, an effective discount
of $1 - 85/130 = 34.6\%$. The plan buys $n = \lfloor 5{,}000 / 85 \rfloor = 58$ shares for \$4,930 (₪17,748) and
carries \$70 (₪252) to the next offering; the limit allows $25{,}000 / 100 = 250$ shares, so it does not bind.

**Three sales of the lot.** Its discount is $58 \times (130 - 85) \times 3.6 = ₪9{,}396$. On top of a salary of
₪360,000 a year, a shekel of work income pays 35% income tax and 12.17% National Insurance and health (the month's
wage stays under its ceiling): 47.17%.

| The sale | Proceeds | Work income | Capital | Tax | Net |
|---|---|---|---|---|---|
| On the purchase day, at \$130 (**quick**) | ₪27,144 | ₪9,396 | 0 | ₪4,432.09 | ₪22,711.91 |
| Before the 24 months, at \$150 | ₪31,320 | ₪13,572 | 0 | ₪6,401.91 | ₪24,918.09 |
| After the 24 months, at \$150 (**capital**) | ₪31,320 | ₪9,396 | ₪4,176 | ₪5,476.09 | ₪25,843.91 |

The quick sale keeps the discount, ₪22,711.91 for ₪17,748 paid, a gain of ₪4,963.91 in six months. Selling at \$150
after the 24 months rather than before them saves ₪925.82: the rise from \$130 is capital at 25% (₪1,044) instead of
work income at 47.17% (₪1,969.82).

## How to read it

- **The discount is work income whenever the lot is sold.** Waiting 24 months moves only the rise *after* the
  purchase from the marginal rate to 25%; it never lowers the tax on the discount itself.
- **The quick sale has no market risk.** It locks the discount on the purchase day. Holding is a bet on one stock,
  usually the same company that pays the salary: the Equity tab's **Worlds** view measures what holding against
  selling did over many histories, and how much of the savings the stock became.
- **The lookback pays for a rising stock.** The effective discount is $d$ when the stock fell over the offering and
  more when it rose; the chart's [ESPP Price](learn:espp-price) line shows it at every bar.
- **The limit binds a high salary.** Above about \$25,000 a year at the offerings' start prices, the extra cash is
  refunded, not invested.

## Where it comes from

The rules are `equity_rules`' (`espp_work`, `holding_period`, `early_sale`, `track_3i`, `us_423`), from tax
advisers', lawyers' and calculators' guides listed in `docs/ES_PLAN.md` ("Secondary sources read"); the user chose
where they disagree. The engine is `espp_lots` (ADR 0113); the purchase price is the
[ESPP Price](learn:espp-price) indicator's, one implementation for the chart and the planner (ADR 0109). The tax of
the year is ES1's engine, the page [Income tax](learn:income-tax).

## Limits

- **Not verified:** every rule is `verified=False` until ES7 reads the Ordinance, the Tax Authority's circulars and
  the plan's own documents.
- Each plan has its own terms. A plan that resets its offering when the price falls, overlapping offerings, a cap on
  the shares an offering buys, and broker fees are not modelled.
- The money put aside earns no interest, comes from the gross salary (the taxable one: pension deposits are left
  out), and is converted at the purchase day's rate only.
- US tax (a qualifying disposition) applies to a US taxpayer and is out of scope; a holder of 10% or more and
  dividends are out of scope too.
- The prices are daily closes; the plan's own purchase price may be another day's or another market's.
