# Savings vehicles

The Market tab can put the same deposits, in the same mix and at the same prices, in an employee's **study fund**
(keren hishtalmut) and an **investment provident fund** (kupat gemel lehashkaa) too, and show the three side by side.
This page is the rules the planner follows, where each comes from, and what it leaves out. Every number was read from
an official Israeli document in December 2026, except those marked as chosen by the user or not confirmed. An estimate, not
tax or pension advice.

## What it answers

*"I put the same money in every month. Where does it end bigger after tax and fees: a plain market account, a study
fund, or a provident fund?"*

The three hold the same assets, so the market makes no difference between them. What does is the tax (a study fund's
money within its ceiling is exempt; a provident fund is taxed on its real gain, or not at all as an annuity; the
account pays on every gain and dividend), the fees (a fund takes a yearly fee from the balance), and the ceiling
(what is above it is taxed like the account).

## Formula

### The ceiling

A calendar year's deposits fill its ceiling first come, first in; a deposit that crosses it is split on its own
day. A ceiling moves on every 1 January by the plan's index over the year before, from 2026's both ways, except
on a frozen 1 January:

$$
c_y = c_{y-1} \cdot \begin{cases} 1 & y \in F \\ I(\text{1 Jan } y) / I(\text{1 Jan } y-1) & \text{otherwise} \end{cases}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $c_{2026}$ | the 2026 ceiling (editable) | ₪ a year: 18,854 and 81,711 |
| $I(t)$ | the plan's CPI on day $t$ | — |
| $F$ | the frozen updates: 2025, 2026 and 2027 for a study fund, none for a provident fund | years |
| $c_y$ | the ceiling of year $y$ | ₪ |

So a study fund's ceiling is 18,854 from 2024 to 2027; 2028's moves on from it by 2027's inflation, without catching
up the frozen years (an assumption: the booklet does not say how the indexation resumes).

### Inside a fund

Nothing is taxed on the way: dividends are reinvested whole (less a tax withheld abroad, which a fund pays too), and a
rebalance is not a sale. The management fee $\mu$ a year is taken monthly, as in the account. At the end, a part
holds $V$ from deposits $D_j$ made on days $t_j$:

$$
T_{\text{study, above}} = T_{\text{provident}} = \tau \max\Big(V - \sum_j D_j \frac{I_{\text{end}}}{I(t_j)},\ 0\Big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $V$ | the part's value at the end, after its fees | ₪ |
| $D_j$, $t_j$ | its deposits and their days | ₪ |
| $\tau$ | the tax on the gain (editable) | 25 % |
| $I_{\text{end}}$ | the CPI on the last day | — |
| $\mu$ | the yearly management fee (editable) | 0.55 % and 0.64 % |

A study fund's part within its ceiling pays no tax; its part above pays $T_{\text{study, above}}$, on the real gain (its
deposits never count for less than what was put in, so a CPI that fell does not enlarge the gain). The strict choice in [Settings › Tax](learn:guide-settings#tax) taxes the nominal one, $\tau \max(V - \sum_j D_j,\ 0)$. A provident fund
taken as a lump sum pays $T_{\text{provident}}$ on its part within the ceiling, and nothing as an annuity; its money
above the ceiling waits in the market account, with the account's fees and taxes.

## Worked example

₪10,000 put in on 2020-01-01, the price doubles by the end, the CPI rises 10 %, no fees. The study fund's ceiling is
₪6,000 and the provident fund's ₪100,000.

| Vehicle | Value | Tax | Net value |
|---|---|---|---|
| Study fund: 6,000 within, 4,000 above | 20,000 | 0.25 × (8,000 − 4,400) = 900 (strict: 1,000) | 19,100 (19,000) |
| Provident fund, a lump sum | 20,000 | 0.25 × (20,000 − 11,000) = 2,250 | 17,750 |
| Provident fund, an annuity | 20,000 | 0 | 20,000 |

The study fund is less than 6 years old on the last day, so the table says it is locked until 2026-01-01.

## How to read it

- **Against the account** is the vehicle's net value less the market account's: what choosing it would have made.
- **Above the ceiling** is a study fund's taxed part, and a provident fund's money that stayed in the account.
- **Without tax and fees the three are the same money.** A difference comes from the tax, the fees or the ceiling.
- **Locked until**: a study fund's exempt money can be taken 6 years after its first deposit. Before then the table
  shows what it is worth, not what can be taken out.
- **As an annuity** is the provident fund's value with no tax on it; the pension itself (its monthly amount and its
  start at 60 or at retirement age) is not modelled.

## Where it comes from

- **A study fund is exempt 6 years after its first deposit** (3 at retirement age or for studies): the Israel Tax
  Authority's 2025 annual-return guide, its exemptions table, section 9(16a)
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-guide-knowyourright/he/Guides_IncomeTax_da-2025.pdf)).
- **Its ceiling, 18,854 a year** (7.5 % and 2.5 % of a salary of 188,544): the 2026 withholding booklet, and the
  Ministry of Finance's chief economist, October 2025
  ([PDF](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/review-15102025/he/reviews-and-publishes_review-15102025.pdf)),
  which gives the average fee too, 0.55 % (2024).
- **The amounts are frozen for 2025 to 2027**: the 2026 withholding booklet
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf)),
  which covers the amounts of the Income Tax Ordinance: the study fund's. No freeze of the provident fund's ceiling
  was found, so it moves every year.
- **The gain above a study fund's ceiling is taxed at no more than 25 %** (the 2025 guide, section 15), **on the real
  gain**: section 3(e4)(1) of the Income Tax Ordinance makes the part of it equal to the deposits' linkage differences not
  interest ([PDF](https://www.btl.gov.il/Laws1/02_0103_000000.pdf), read 2026-12-26). The Ministry of Finance's chief economist
  reads it the same way (October 2025, a footnote). Until ES7 (ADR 0275) the planner taxed the nominal gain; that is now the
  strict choice.
- **A provident fund's ceiling, 81,711 in 2026**: the Civil Service Commission's January 2026 document
  ([PDF](https://www.gov.il/BlobFolder/reports/pension-insurance-2026-csc/he/pension-insurance-csc-2026.pdf)).
  Secondary sources say 83,641 (2016's 70,000 moved by the CPI); the field takes either.
- **A provident fund can be withdrawn at any time with 25 % on the real gain**: the Capital Market Authority's 2016
  report, chapter 1
  ([PDF](https://www.gov.il/BlobFolder/reports/head-of-the-authority-reports/he/Home_memone-reports_2016_report2016_chapter1.pdf)).
- **As an annuity after 60 it is exempt, its average fee is 0.64 %, and a switch is not a tax event**: the Ministry
  of Finance, February 2025
  ([PDF](https://www.gov.il/BlobFolder/news/press_13022025/he/press_13022025_file.pdf)).

The code keeps each with its source and date in `app/planner/vehicles.py` (`FACTS`).

## Limits

- **An employee's study fund only**: the self-employed's ceiling and deduction are not modelled, nor the employer's
  share as a benefit.
- **The deposits are the account's**: a study fund takes a share of the salary each month; the planner takes the
  plan's own deposits, up to the ceiling.
- **The fund's tax is once, at the end**, whatever the account's tax timing, and the tax shield does not apply to it.
- **The ceilings follow the plan's CPI** on every 1 January but the frozen ones. The index is drawn back to 1 January
  of the plan's first year and on to 2026 when the plan does not reach them: a rate path holds before its own start,
  and a random path there is a draw of its own. A window of history moves the frozen years with the plan.
- **Tax** is Israel's: a tax withheld abroad on dividends is out of every value alike, the funds' included.
- **The Market tab's study fund is locked 6 years** from its first deposit: it has no birth date, so the 3 years at
  retirement age are only on Withdraw's two phases (**Retirement age**).
- **The pension is not modelled**: the annuity line is the fund's value, untaxed, on the last day of the plan,
  although only a pension from 60 (or retirement age) gets it.
- **Fees**: the averages of all funds; a fund's own fee, and a deposit fee on a provident fund (up to 4 %), are
  typed.
