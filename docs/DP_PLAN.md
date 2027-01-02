# Phase DP — The portfolio, day to day (plan)

- Status: **DP1 done** (2027-01-02, [ADR 0335](adr/0335-the-portfolio-within-reach.md); [its answers](#the-answers-for-dp1)). DP2 to DP6 are planned, each with its own questions before it.
- Asked for by the user on 2027-01-02, after a review of the interface: what the real portfolio still asks of its owner day by day. It has the numbers; getting to them, typing into it and taking them out are the slow parts.
- **An estimate, not tax or financial advice**, as every page of the portfolio says. No round recommends a trade.
- **Safety, unchanged** (CLAUDE.md §10): the ledger is typed in a form or read from a file, no broker, no credential. Nothing new goes into `app/tools/catalog.py`, and every route added stays shut to the phone until its
  list has it (ADR 0320).

## Rounds

| Round | What | Model |
|---|---|---|
| **DP1** | Today and Portfolio one click away on every page; the portfolio's headline in one line where it is not the subject, and what is said of it once; nine tables to a file and to Excel; a shorter Today; two spacing faults | Sonnet 5.6, medium |
| DP2 | A purchase tried out before it is made, as a sale is: the holding's weight and the concentration after it, the rules it would cross, the risk, the fee, the conversion, and the cash left | Opus 5.6, high |
| DP3 | Typing less: **Add transaction** from `Ctrl+K`, rows pasted from Excel, a file dragged onto the page, a monthly deposit that repeats; and a check of the units and the cash against the bank's page | Opus 5.6, high |
| DP4 | The year ahead in amounts (dividends, tax dates, deposits), and two alerts: a holding some percent below its cost, the portfolio some percent below its peak | Opus 5.6, high |
| DP5 | The ledger's history of changes: what was added, edited and deleted, and putting one back | Opus 5.6, high |
| DP6 | A chart's pane folded and enlarged (Lightweight Charts 5.3 to 5.4), and the phase's close | Sonnet 5.6, high |

A Telegram message still never holds an amount, a holding or an account's name (Phase RM), DP4's alerts included.

## The answers for DP1
Asked on 2027-01-02, all four as recommended:

1. **The way to Today and Portfolio:** the two words after Agents on every page but the chart; on the chart, whose bar is full, Portfolio joins the rail beside Today. `Alt+Shift+0` opens Today.
2. **The headline:** large on Holdings and Performance, one line of the same four numbers on the other seven tabs.
3. **What is said of the numbers:** once, under the headline, in view and not folded away. A tab keeps only its own. Nothing said before is dropped (the rule of DH0).
4. **Tables out:** Download CSV and Copy for Excel on the main tables (Holdings, Transactions, Allocation, Cash and balances, Employer's shares, Tax by year, the dividends, Each sale), always with the full numbers.

## Left out, by the user
A reminder to sell at a loss before the year ends, the tax withheld from a dividend in two fields, and more ready-made screens.
