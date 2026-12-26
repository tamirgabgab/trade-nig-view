# Income tax

> **Checked against the official sources on 26 December 2026** (ES7, ADR 0275): the tables of 2022–2026 against the Israel
> Tax Authority's monthly withholding booklets and the National Insurance Institute's pages. The modelling choices are
> the user's. An estimate, not tax advice.

## What it answers

*"I earn a salary. What does a sale of my [section 102](learn:section-102) shares add to my year's tax, and at what
marginal rate is the work-income part taxed?"*

The engine (`backend/app/planner/income_tax.py`) taxes an employee's year: the brackets less the credit points, the
surtax on work and on capital income, and the employee's National Insurance and health. A sale's work-income part is
a one-time amount on top of the salary; its capital part is capital income. What the sale adds is the difference
between the year with it and the year without it.

## Formula

### Income tax

$$
T_{\text{income}} = \max\Big(\sum_i r_i\,\big(\min(W, u_i) - l_i\big)^+ - 12\,p\,c,\ 0\Big), \qquad W = S + X
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $S$ | the year's taxable salary (after pension deposits, which are out of scope) | ₪ a year |
| $X$ | a one-time work-income amount: a 102 sale's work part | ₪ |
| $W$ | the year's work income | ₪ a year |
| $l_i$, $u_i$ | bracket $i$'s lower and upper bound | ₪ a year |
| $r_i$ | bracket $i$'s rate | 10% to 47% |
| $p$ | the credit points | 2.25 by default (a resident man; a woman 2.75) |
| $c$ | one credit point's value | ₪ a month (242 in 2026) |

### Surtax and capital

$$
T_{\text{surtax}} = s\,(W + K - H)^+ + s_K\,(K - H)^+, \qquad T_{\text{capital}} = 0.25\,K
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $K$ | the year's capital income: a 102 sale's capital part, gains and dividends | ₪ a year |
| $H$ | the surtax threshold | ₪ a year (721,560 in 2024–2027) |
| $s$ | the surtax on all income above $H$ | 3% |
| $s_K$ | the extra surtax on capital income that is above $H$ by itself, from 2025 | 2% (0 before 2025) |

The 2% counts the capital income against $H$ by itself, as the Tax Authority's booklet words it: a salary does not
push a capital gain into it. The real portfolio's tax reads it the same way. The other reading, the capital as the top
slice of the year, $s_K\,\min(K,\ (W + K - H)^+)$, is never less; until 2026-12-22 it was the one used here.

### National Insurance and health

$$
N(m) = a\,\min(m, R) + b\,\big(\min(m, C) - R\big)^+
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $m$ | a month's wage | ₪ a month |
| $R$ | the reduced-rate ceiling (60% of the average wage) | ₪ a month (7,703 in 2026) |
| $C$ | the maximum insured income | ₪ a month (51,910 in 2026) |
| $a$, $b$ | the employee's reduced and full rates, National Insurance and health together | 4.27% and 12.17% in 2026 |

By month (the default), the year pays $11\,N(S/12) + N(S/12 + X)$: the one-time amount joins the wage of the month it
is paid, so most of a large one is above that month's ceiling. By year, $N$ with $12R$ and $12C$ on $S + X$.

### The added tax

$$
\Delta T = T(S, X, K_0 + K) - T(S, 0, K_0)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T$ | the year's tax, each of its four parts | ₪ |
| $K_0$ | the year's other capital income | ₪ |
| $\Delta T$ | what the sale adds, part by part; $\Delta T / X$ is the work part's marginal rate | ₪ |

## Worked example

**2026, a salary of 300,000, no sale.** The brackets: $8{,}412 + 5{,}124 + 21{,}456 + 22{,}320 = 57{,}312$; the
credit points $2.25 \times 242 \times 12 = 6{,}534$; the income tax 50,778. A month of 25,000 pays
$4.27\% \times 7{,}703 + 12.17\% \times 17{,}297 = 2{,}433.96$ of National Insurance and health, 29,207.56 a year.

**A sale's work part of 50,000 on top.** The first 1,200 at 31%, the rest at 35%: 17,452 more income tax, a marginal
rate of 34.9%. Paid in one month, it adds the full rate up to that month's ceiling.

**2026, a salary of 700,000 and a capital gain of 100,000.** The income above $H$ is $800{,}000 - 721{,}560 = 78{,}440$,
which pays $3\% \times 78{,}440 = 2{,}353.20$. The gain by itself is below $H$, so it pays no 2%. The capital tax is
25,000.

## How to read it

The marginal rate of a sale's work part is the bracket it lands in, plus 3% above $H$, plus National Insurance and
health below the month's ceiling. A shekel of work never adds to the 2% on capital: only the capital's own size does.
Above the ceiling, a large one-time amount pays no more National Insurance; below
the brackets' top, the credit points are already used by the salary.

## Where it comes from

| Year | Brackets (₪ a year) | Credit point | $H$ | $s_K$ | $R$ / $C$ (₪ a month) | $a$ / $b$ |
|---|---|---|---|---|---|---|
| 2022 | 77,400 / 110,880 / 178,080 / 247,440 / 514,920 | 223 | 663,240 | 0 | 6,331 / 45,075 | 3.5% / 12% |
| 2023 | 81,480 / 116,760 / 187,440 / 260,520 / 542,160 | 235 | 698,280 | 0 | 7,122 / 47,465 | 3.5% / 12% |
| 2024 | 84,120 / 120,720 / 193,800 / 269,280 / 560,280 | 242 | 721,560 | 0 | 7,522 / 49,030 | 3.5% / 12% |
| 2025 | 84,120 / 120,720 / 193,800 / 269,280 / 560,280 | 242 | 721,560 | 2% | 7,522 / 50,695 | 4.27% / 12.17% |
| 2026 | 84,120 / 120,720 / 228,000 / 301,200 / 560,280 | 242 | 721,560 | 2% | 7,703 / 51,910 | 4.27% / 12.17% |

The brackets' rates are 10%, 14%, 20%, 31%, 35% and 47% above the last bound. The tax amounts are the booklets'
monthly ones times 12. January 2025's full rate was 12.16%; the engine takes February's 12.17% for the year.

- **Before 2022**: the 2022 table.
- **2027**: 2026's tax amounts (the Economic Efficiency Law of 26 December 2024 froze them for 2025–2027); National
  Insurance's limits move by the CPI, as every January.
- **From 2028**: every amount moves by the CPI from 1 January 2027, without catching up the frozen years. Without a
  CPI path, an assumed 2% a year.

The sources: the Israel Tax Authority's monthly withholding booklets of 2022–2026, and the National Insurance
Institute's pages of employees' rates, income limits and 2026 rates.

## Limits

- Pension deposits' credits and deductions, and every credit point beyond the default (children, a degree, a
  town), are left to the user's points and taxable salary.
- A holder of 10% or more, the self-employed and income from abroad are out of scope.
- The tax is the year's, not the month's withholding: a sale's withholding and the refund after the year are not
  modelled.
- National Insurance divides an extra payment of 25% of the minimum wage or more by 12, over its month and the 11
  before it. The engine measures a year's sales against that calendar year's twelve ceilings, which stands for them.
