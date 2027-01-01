# ADR 0218 — A sale tried out, and the portfolio if sold today

- Status: Accepted (2026-12-22); the surtax's income is one for each year since [ADR 0313](0313-an-income-of-its-own-for-each-year.md)
- Round: RM1 of Phase RM ([RM_PLAN.md](../RM_PLAN.md), "Answers (2026-12-22, before RM1)"). Extends ADR 0194 (the real
  portfolio's tax and plan) and ADR 0216 (a year's losses). **Numbers move by the user's decision**: the rebalancing
  plan's tax. `app.db` stays at schema version 10.

## Context
Before a sale the question is what stays, and "25% of the gain" is wrong whenever the year has other sales, a carried
loss or dividends. The rebalancing plan taxed its sales alone and said so. The surtax was named as not computed.

## Decisions
- **A sale's tax is what it adds to its year:** `tax(s) = Y(year + s) - Y(year)`, with `Y` the gains tax less the
  dividend tax returned plus the surtax. One function (`tax.Taxed.added`) answers the simulator, Holdings' **Tax if
  sold**, everything sold at once, January, each sale of the rebalancing plan (one after another) and Claude's tool.
- **A saving is not money in hand.** A tax below 0 is shown as **saves**; it is not in what stays, not in the value
  after the tax, and not spent by the plan. It lowers another sale's tax or comes back with the year's return.
- **January** is the same sale at the same price, dollar rate and index in the next tax year, with this year's unused
  loss carried and no dividends assumed.
- **The units for an amount** are the fewest whose net reaches it, by bisection: whole units, or ten-thousandths of a
  coin and of a holding that is not whole. **From which holding** lists all of them in the ledger's order: no best one.
- **The surtax** counts once the user types a yearly income besides the portfolio (Settings › Tax; 0 is "not counted",
  as the user asked of an empty field): 3% of what is above the threshold and 2% more of capital income that is above
  it by itself, for the current year only, since the income typed is this year's. It is the Tax Authority's own wording
  (the 2026 deductions booklet, the guide to the 2025 return): capital income alone against the threshold for the 2%.
  The Equity tab kept its own default until the user aligned it on 2026-12-22 (ADR 0106).
- **What is not known is not 0.** A lot with no shekel cost leaves its holding's tax empty with a warning, and a sale of
  it says neither its tax nor what stays; a holding with no price is refused until one is typed; and dollars without the
  Bank of Israel's rate are refused, a dollar close of a holding bought in shekels included.
- **A Model portfolio** has nothing real to sell: no button, no number.
- **Net worth after the tax** takes the portfolio sold together and the apartment's betterment tax, selling costs and
  early-repayment fee from its Planner scenario. A fund and a holding with no price stay whole, and are listed.
- **The Planner counts a security as confirmed** in Income & tax (the open question of RM0; the user said yes). The page
  sends the kind and country of the plan's own assets with the request, opens its tabs once they were read, and reads
  them again after each change in Income & tax; no Planner
  endpoint reads the ledger, so a plan run by Claude still has the app's suggestion.
- **Claude** gets `portfolio_sale`, read only, behind XY16's switch (off at first). `POST /ledger/sale` computes and
  writes nothing.

## How it is checked
- The oracle: the same sale written in the ledger moves the year by exactly the simulated tax, for three sets of rules,
  with and without an income; through the API too, where the simulation leaves the ledger unchanged.
- A scalar golden model of the year with its surtax, on random years; hand vectors of the surtax from the booklet's
  rule; the unit search against trying every number of units.
- The plan's sale after a loss, and after a gain, of the same year; a loss's saving never becomes cash.
- The learn page's examples are computed by the app's code (`test_xy17_learn_examples.py`).
- The demo day (step 1750): the value if sold is Allocation's total less the fees and the tax, and a holding's tax is
  the simulator's, on the user's own ledger.

## Not done, and said on screen
- The conversion spread of a bank, the bid and the ask, and a price that moves while selling.
- The statute's own text of the surtax was not opened: it stays `verified=False`.
- The foreign tax credit above Israel's tax, a substantial shareholder's rate, a bank's own set-off.
