# Retirement in two phases

With **Run the deposit years in every realization** ticked (Withdraw, *What the Market tab’s plan accumulated*), Run history and Simulate run
the Market tab's plan from its first deposit: the deposit years until the switch day, then the withdrawals from what
they built, on the same window of history or the same simulated world. Each savings vehicle of the Market tab runs
beside the plain account, alone. This page is how the two phases meet, the withdrawal rules the planner follows and
where each comes from, and what is drawn when a plan runs past the data. Every rule was read from an official Israeli
document on 2026-12-04, except those marked **unverified** or chosen by the user. It is a model to start from, not tax or pension advice.

## What it answers

*"If I put this in every month until the switch day and then take that out, how long does it last, over every start
of history and every world, and in which vehicle?"*

A withdrawal study from a Market plan alone starts every realization from the same account: the one the plan built
on its own dates. Here each realization builds its own: a start in 1990 deposits through the 1990s and withdraws
after them, a world deposits through its own first years. So the money at the switch is a spread too, and what a bad
decade before the switch does to the withdrawals after it is in the answer.

## Formula

### The switch

Phase one is the Market tab's account (bought at the day's close: a realization has no intraday bars) and each
vehicle beside it, until the switch day. The switch hands each one over as **parts** $p$, each with its own lots,
fees and tax, so no gain is taxed twice and none is forgotten:

- the plain account: its lots as the Market tab would tax them on the switch day, and the loss it carries;
- a fund: one lot, its cost the vehicle's (the deposits moved by the CPI to the switch day, for a study
  fund's part above its ceiling and for a provident fund; the strict choice in Settings › Tax leaves the study fund's as
  they were);
- the capital on the first day: one more lot in the plain account, the oldest, at its cost share.

Every month $k$ of the withdrawals sells the same fraction $\psi_k$ of every part. With no commission and a fund's one
lot, what it leaves is

$$
R_k = \psi_k \sum_p H_{p,k} \big(1 - \tau_p(k)\,(1 - \eta_{p,k}) - \varepsilon_p(k)\big)
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $p$ | a part: the plain account, a fund's part within or above its ceiling | — |
| $H_{p,k}$ | part $p$'s value on month date $k$, before the month's sale | ₪ |
| $\eta_{p,k}$ | its cost share (a provident fund's cost is moved by the CPI: its gain is real) | 0 to 1 |
| $\tau_p(k)$ | the tax on the gain of what part $p$ gives in month $k$ | 0 or 25 % |
| $\varepsilon_p(k)$ | the tax on all that part $p$ gives in month $k$ | 0 or 47 % |
| $\psi_k$ | the fraction of every part sold in month $k$ | 0 to 1 |
| $R_k$ | what month $k$ owes, net | ₪ |

The plain account sells its oldest lots first, so its taxed share is theirs, not $1 - \eta$ (see the cost page).

### The tax by month

Counted from the switch day, with $k_{60}$ the month of age 60 and $k_{\text{lock}}$ the month a study fund's lock
ends: 6 years after its first deposit, or 3 once the member is of retirement age $A$ (67 by default, editable), so
$t_{\text{lock}} = \min(t_0 + 6,\ \max(t_0 + 3,\ t_A))$:

$$
\begin{aligned}
\text{provident fund, lump sum:}\quad & \tau_p(k) = \tau; \qquad \varepsilon_p(k) = 0 \\
\text{provident fund, annuity:}\quad & \tau_p(k) = \tau \text{ if } k < k_{60}, \text{ else } 0; \qquad \varepsilon_p(k) = 0 \\
\text{study fund:}\quad & \varepsilon_p(k) = \varepsilon \text{ if } k < k_{\text{lock}}, \text{ else } 0;
\qquad \tau_p(k) = \tau \text{ above the ceiling from } k_{\text{lock}}
\end{aligned}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\tau$ | the tax on the gain (the Market tab's) | 25 % |
| $\varepsilon$ | a study fund's rate before its lock (editable) | 47 % |
| $k_{60}$, $k_{\text{lock}}$ | the month of age 60, and the month the study fund's lock ends | months from the switch |
| $t_0$, $t_A$ | the first deposit's day, and the day of retirement age $A$ | dates |

### The months past the data

A plan of $T$ months in all (both phases) started on month $s$ reads its months from the data until the **splice**,
the last month start every series of the mix (and the CPI, when it is historical) covers, and draws them after it:

$$
\text{reading}(s) =
\begin{cases}
\text{history} & s + T \le \text{splice} \\
\text{history, then drawn} & s < \text{splice} < s + T \\
\text{drawn} & \text{otherwise}
\end{cases}
\qquad
n_{\text{eff}} = \frac{\text{history}}{T}
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $T$ | the plan's months, the deposit years and the withdrawals | months |
| $s$ | the month a realization starts on | — |
| $\text{splice}$ | the last month start the data covers | e.g. 11/2026 |
| $\text{history}$ | the months of history the draws are cut from (or a model estimated on) | months |
| $n_{\text{eff}}$ | the independent plans that history holds | — |

Run history starts on every month from the first the data allows to the one before the splice, so a long plan's later
starts all run past it; Simulate never reads history alone. The drawn months are cut from the history by block
bootstrap, or drawn from a modelled market, as the form chooses (see the simulated worlds page).

### The uncertainty of the mean

A mean measured on the history is only known to about its spread over its months. With **Shift each world's mean by
its uncertainty** ticked, each world draws one shift $\xi$ for the mix jointly, on its own random stream, and adds it
to the monthly log growth of every drawn month of the assets' prices:

$$
\xi \sim N\!\left(0, \frac{\Sigma}{\text{history}}\right), \qquad x'_k = x_k + \xi
$$

| Symbol | Meaning | Units / typical range |
|---|---|---|
| $\Sigma$ | the covariance of the assets' monthly log growths over the history | — |
| $x_k$, $x'_k$ | the assets' log growth in drawn month $k$, without and with the shift | — |
| $\xi$ | one world's shift of the mix's mean | a month |

A modelled market shifts its monthly log step by $N(0, \sigma^2/12/\text{history})$. The CPI and the shekel rate keep
their own. Unticked, the worlds are exactly the ones without it.

## Worked example

A fund handed over on the switch day worth ₪20,000, its cost ₪11,000 (so $\eta = 0.55$), a flat market, no fees, and
₪1,000 to take net in the month:

| The fund and the month | Sold | Tax | Left in it |
|---|---|---|---|
| A provident fund as a lump sum (or an annuity before 60): $\tau = 25$ % on the gain | 1,127 | 127 | 18,873 |
| A provident fund as an annuity from 60 | 1,000 | 0 | 19,000 |
| A study fund before its lock: $\varepsilon = 47$ % on all | 1,887 | 887 | 18,113 |

Before 60 the sale is $1{,}000 / (1 - 0.25 \times 0.45)$; before the lock it is $1{,}000 / (1 - 0.47)$. A study fund
after its lock gives its part within the ceiling untaxed, as an annuity from 60.

## How to read it

- **The value on the switch day** is a spread too: each realization's own deposit years. The results' figures are in
  shekels of the switch day.
- **Each vehicle over the realizations** gives each one alone beside the plain account: the median value on the switch
  day, what selling all of it would leave, and the share in which the plan lasts. *Find each vehicle's sustainable
  amount* searches the amount for each.
- **Drawn months** are said on screen, in the results' note and on the charts: a dashed line where they start, and the
  curves lighter where more realizations are drawn there. Every row of the CSV files has its `source` (`history` or
  `drawn`) and its drawn share. A study adds how long the money lasts over the starts of history alone.
- **The evidence** counts the plan's months in both phases: a 40-year plan on 25 years of history holds less than one
  independent plan, whatever the number of worlds.
- **Run** (a single run) is the Market tab's plan alone, without the capital: its switch is the Market tab's value.
- A run of many worlds takes time: 500 worlds of a 20-year plan and 20 years of withdrawals with three alternatives
  took about 36 s here, and a study of a 40-year plan about 21 s. A run above 10 s says how long it took and why.

## Where it comes from

- **A study fund before its lock withholds 47 %**: the Israel Tax Authority's 2026 withholding booklet, chapter 7
  ([PDF](https://www.gov.il/BlobFolder/generalpage/income-tax-monthly-deductions-booklet/he/generalInformation_income-tax-monthly-deductions-booklet_monthly-deductions-booklet-2026.pdf));
  its gains are income not from personal exertion (31 % to 47 % in 2026), the 2025 annual-return guide, section 11.
  The planner takes the rate entered on all that both parts give, more than the law: the employee's own deposits, already
  taxed, are not income. **Chosen by the user (2026-12-04).**
- **A study fund withholds 25 % on the gains of deposits above the ceiling**: the Tax Authority's directive to the study
  funds, 5 August 2020
  ([PDF](https://www.gov.il/BlobFolder/dynamiccollectorresultitem/employers-050820/he/IncomeTax_IncomeTaxEmployersInfo_employer_info_050820-1.pdf)).
  By section 3(e4)(1) of the Income Tax Ordinance it is the real gain that is taxed (read 2026-12-26, ADR 0275).
- **A provident fund's partial lump sum pays 25 % of its real gain**: the Civil Service Commission's retirement guide,
  11th edition, January 2026
  ([PDF](https://www.gov.il/BlobFolder/generalpage/retirement_guides/he/retirement_guide_11_edition_january_2026.pdf)).
  The planner takes a partial withdrawal's gain pro rata. Section 3(e4)(3) of the Ordinance says so in Wikisource's text;
  the official copy read is older and says it of another fund only. **Chosen by the user (2026-12-04), not confirmed in
  an official text.**
- **A lump sum pays 25 % at any age, after 60 too; a monthly annuity pays none**: the Civil Service Commission, January
  2026 ([PDF](https://www.gov.il/BlobFolder/reports/pension-insurance-2026-csc/he/pension-insurance-csc-2026.pdf)).
- **Whether the annuity must be a recognized one** (paid by a pension fund or an insurer) is not confirmed: the Tax
  Authority's circular 2/2013
  ([PDF](https://www.gov.il/BlobFolder/policy/income-tax-professional-inst-02-2013/he/Policy_IncomeTaxInst_hoz02-2013.pdf))
  predates the investment provident fund, and the conditions of section 22(a1) of the provident-funds law were not read.
  As an annuity, the planner takes every withdrawal from 60 as untaxed. **Unverified.**
- **The user's choice (2026-12-04)**: a provident fund is a lump sum by default, taxed at any age; the annuity is a
  choice on the form.
- **A proposal, not law**: the Ministry of Finance's savings-instruments team, in its final report of July 2026,
  recommends ending these benefits above a cumulative ₪200,000. Nothing found says it was enacted; the planner does not
  model it.

The ceilings, the lock and the fees are the savings vehicles page's. The code keeps each rule it models with its source
and date in `app/planner/vehicles.py` (`FACTS`); the proposal above is not one.

## Limits

- **The deposits are bought at the day's close** in every realization, whatever fill the Market tab uses.
- **The pension is not modelled**: as an annuity, a provident fund's withdrawals from 60 are untaxed, without its
  actuarial factor or its own monthly amount.
- **Retirement age is one number** for the study fund's 3 years: the law's own ages (by sex and birth year) are not
  modelled.
- **The fund's tax rule is for the whole plan**: a law that changes after the switch is not followed.
- **Each start and world moves the first year's ceilings by its own CPI**; the capital and a provident fund's money
  above its ceiling stay in the plain account.
- **The drawn months are assumptions**: cut from a few decades of one market's history, or a model with a fixed mean
  and volatility. A plan longer than its history draws most of its months, and the evidence says so.
- **No grade and no advice**: the screen gives the numbers and the share in which the plan lasts, not a verdict.
