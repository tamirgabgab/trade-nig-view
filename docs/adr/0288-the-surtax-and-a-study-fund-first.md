# ADR 0288 — Hindsight: the surtax, and a study fund first

- Status: Accepted (2026-12-28)
- Round: MX9 of Phase MX ([MX_PLAN.md](../MX_PLAN.md)). Builds on ADR 0279 to 0287, and on 0096 (the savings vehicles), 0106 (the surtax's tables) and 0218 (the portfolio's surtax). No new dependency, no change of `app.db`, and no number of a run moves until the surtax is ticked. No Claude tool reads it.

## Context
Two things were left out of Hindsight on purpose: accounts in which a switch is not taxed, and the surtax. The first is most of what a switch costs; the second matters because the gains here are large.

Asked before building, the user chose: the study fund **with no limit on one stock**; as **a comparison on a click**; the money **into the fund first, up to its ceiling**; and the surtax as **a tick that starts off, with one yearly income**. The investment provident
fund was left out: no source was found that one may be managed by its owner.

## Decisions
### The surtax is settled with the year
Section 121B: 3% on what a year's income has above the threshold, and 2% more on income from capital that passes it by itself (`spec.Surtax`, the same sum as `income_tax.year_tax`). The replay settles it with the year so far, after a sale and at the year's end, as it does the losses. What
counts is what the portfolio's tax page counts (`ledger.tax`): the gains the year is taxed on, the dividends no loss was set against, and a bank deposit's interest. Where Settings › Tax gives no dividend tax back, the dividends stay whole.

It ties every sale of a year to the others, so the search leaves it out, as it does the flat fee. The search's sum is still a bound, since a tax only takes money: with the surtax on, the answer is a range, and the page says how much it took.

**2026's rule in every year.** The threshold (721,560) and the income typed are 2026's, and move to each year by the CPI. A later year has its own threshold. The tables of each year were not used: they start in 2022, and a plan from 2010 would mix two rules.

### A study fund first
`fund.py` splits the deposits by the fund's yearly ceiling, first come first in (`vehicles.split` and `ceilings`, as the Market tab), and runs two accounts:

- **The fund:** no tax on a sale, a dividend (but for what is withheld abroad) or cash. So no sale ties another, and the search's answer in it is exact. It takes its own fees, and the plan's commissions. Money that waits in it pays the fee too: it cannot step out (`Cash.locked`).
- **The account**, with what is above the ceiling, under the plan's own costs, tax and surtax.

Each is searched by itself under the plan's rhythms and limits, and the two are added day by day. The account's first deposit may come later than the plan's, and then its days of decision, and a standing order's first choice, would not be the plan's. A millionth of a shekel on the plan's first day keeps them.

The ceiling and the fee start from Settings › Planner's study fund.

### What the page says and does not count
- The money is exempt six years after the fund's first deposit. When the plan ends before that, the page says so, and the sums are as if it were exempt.
- Picking stocks takes a self-managed fund (IRA). A quotation of regulation 5 on a forum holds the securities of one company to 10%, ETFs aside. **No official text of it was found.** The draft amendment of 2025 confirms that such a fund has limits in regulation 5, and that a
  study fund may be managed by its owner from the first shekel ([gov.il](https://www.gov.il/BlobFolder/legalinfo/regulation_0059/he/regulation_ira_pdf.pdf), read 2026-12-28). So the limit is said and not counted.
- An employee's deposits come through the salary: 2.5% from the employee and 7.5% from the employer.

## The review
Six findings, all fixed, each held by a test that fails without the fix: limits that crashed when nothing above the ceiling could be bought with; better deposit days that a standing order no longer bought on; a standing order that left the money above the ceiling idle; cash in the fund that paid no fee;
a surtax too low under the strict loss rules; and six years counted from a deposit of nothing. The first three had one cause, the account run as a plan of its own days, and one answer.

## How it is held
- The surtax equals `income_tax.year_tax`'s for any income, a scalar model of whole plans, and cases by hand; far above every gain the plan is the one without it, to the bit.
- The net line of any day is the plan ended on that day, with the surtax too, and every step adds up.
- No plan passes the search's bound.
- The fund with every deposit held is the Market tab's study fund (`run_vehicles`); with no fee of its own it never leaves less than the account.
- Cash in the fund falls by its fee to the day.
- The demo's steps 2309 and 2310 as an E2E test, and 2311 on the user's own data in the demo day.

## Consequences
- *Not done:* the investment provident fund, and the taxed part of a study fund above its ceiling (that money goes to the account); the 10% limit; a tax on money taken out before the six years; an income for each year.
- Next: MX10, the close.
