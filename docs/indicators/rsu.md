# RSU

> **Not verified.** Written in full in ES6 (ADR 0117); every rule it explains is from secondary sources only and is
> `verified=False` until ES7 checks it against the primary sources. A model to start from, not tax advice.

## What it answers

*"My employer grants me shares every year. What are they worth to me after tax, and is it better to sell them as
they vest or to hold them?"*

A restricted stock unit (RSU) is a promise of shares that the employee pays nothing for: a *grant* of a number of
shares, or of a value turned into shares, that *vests* in tranches over a few years, each tranche becoming the
employee's on its day. The Equity tab's **RSU** view (`rsu_lots` in `backend/app/planner/equity_lots.py`) makes the
same grant every year and taxes every vested lot as the page [Section 102](learn:section-102) splits it.

## Formula

### The grant's value

$$
A = \frac{1}{30}\sum_{i=1}^{30} S_{g-i}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $A$ | the grant's value per share, the 102 reference value | the share's currency |
| $S_{g-i}$ | the share's close $i$ trading days before the grant day $g$ | the share's currency |

A grant with fewer than 30 earlier days has no value and is skipped.

### The shares and the vesting

$$
n = \frac{V}{A}, \qquad J = \frac{12\,Y}{f}, \qquad
t_j = \max\big(g + f\,(j+1),\ g + K\big), \qquad j = 0, \ldots, J - 1
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the grant's value (a grant in shares gives $n$ itself) | the share's currency |
| $n$ | the granted shares, fractions kept | shares |
| $Y$ | the vesting years | 1–10 (4 by default) |
| $f$ | the months between tranches | 1, 3 or 12 (3 by default) |
| $J$ | the tranches, each $n/J$ shares | count |
| $K$ | the cliff: the tranches before it vest on it | 0–24 months (12 by default) |
| $t_j$ | tranche $j$'s vest date, in months from the grant; the first bar on or after it | months |

Tranches that vest on one date are one lot. A lot pays nothing ($E = 0$), its reference value is $A$, and its 24
months run from the grant, the day of the deposit with the trustee. The split of a sale into work income and capital
is the page [Section 102](learn:section-102)'s; this page only applies it.

## The rules

From `backend/app/planner/equity_rules.py` (each `verified=False`):

- `rsu_work`: nothing is paid, so the work-income part is the grant's value $A$.
- `holding_period`: the 24 months run from the grant, the day of the deposit with the trustee.
- `early_sale`: a sale before them makes the whole value work income.
- `tax_event`: no tax at the vest in the trustee track; the tax is withheld at the sale.

## Worked example

**The grant.** \$40,000 granted in 2026, when the 30 closes before the grant day averaged \$200: $n = 40{,}000 / 200
= 200$ shares. Four years of quarterly tranches with a 12-month cliff: $J = 16$ tranches of 12.5 shares; the first
four vest together on the cliff, a lot of 50 shares, and then 12.5 shares every 3 months to month 48. The dollar is
at ₪3.60, and the salary ₪30,000 a month (as on the page [ESPP](learn:espp)).

**Three sales of the cliff's lot.** The share closes at \$240 on the cliff and at \$260 a year later.

| The sale | Proceeds | Work income | Capital | Tax | Net |
|---|---|---|---|---|---|
| On the vest, month 12, at \$240 (before the 24 months) | ₪43,200 | ₪43,200 | 0 | ₪17,786.45 | ₪25,413.55 |
| Month 24, at \$240 (after them) | ₪43,200 | ₪36,000 | ₪7,200 | ₪17,066.45 | ₪26,133.55 |
| Month 24, at \$260 | ₪46,800 | ₪36,000 | ₪10,800 | ₪17,966.45 | ₪28,833.55 |

Sold on the vest, all ₪43,200 is work income: 35% income tax (₪15,120), and National Insurance and health only up to
the month's ceiling, ₪51,910, which the salary and the sale pass ($12.17\% \times 21{,}910 = ₪2{,}666.45$). At the
same price after the 24 months, the rise above the grant's value, \$40 a share, is capital at 25% instead of 35%:
₪720 less tax.

## How to read it

- **The grant's value is work income in every case.** Only the rise above $A$ can become capital, and only once the
  24 months from the grant have passed; a share that fell below $A$ leaves its whole price as work income.
- **Most of an early vest is not yet capital.** The cliff's lot vests at month 12, a year before its 24 months end;
  the later tranches vest after them, so a sale on their vest is already split.
- **A large sale passes the month's ceiling.** National Insurance stops at it, so the work part of a big lot pays
  the income tax's marginal rate and little more; the [Income tax](learn:income-tax) page has the formula.
- **Holding is concentration.** Every vest adds the employer's stock to savings that the salary already depends on:
  the Equity tab's **Worlds** view compares holding with selling each lot by its rule and buying the index.

## Where it comes from

The rules are `equity_rules`' (`rsu_work`, `holding_period`, `early_sale`, `tax_event`), from tax advisers',
lawyers' and calculators' guides listed in `docs/ES_PLAN.md` ("Secondary sources read"). The grant's value is the
[ESPP Price](learn:espp-price) indicator's dotted RSU line, one implementation for the chart and the planner; the
lots are `rsu_lots` (ADR 0114), taxed a year at a time with the ESPP's by ES1's engine.

## Limits

- **Not verified:** every rule is `verified=False` until ES7 reads the Ordinance, the Tax Authority's circulars and
  the plan's own documents.
- The same grant every year: refresh grants of other sizes, performance shares and an acceleration on leaving are
  not modelled; nor are the shares withheld to pay the tax.
- A grant with fewer than 30 earlier trading days is skipped; a tranche after the last bar is counted as unvested.
- The trustee track only: an RSU outside section 102, a holder of 10% or more and dividends are out of scope.
- Leaving the employer before a tranche vests forfeits it; the model assumes the employee stays.
