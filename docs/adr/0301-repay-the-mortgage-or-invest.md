# ADR 0301 — The Mortgage tab: repay and shorten, repay and lower, or invest

- Status: Accepted (2026-12-31)
- Round: MG2 of Phase MG ([MG_PLAN.md](../MG_PLAN.md)). Builds on ADR 0300 (the fee and the bar), 0024 (the Planner's page), 0218 (a simulated sale) and 0294 (the loans of Net worth). No change of `app.db`,
  no new dependency, no trade and nothing written. No number of another screen moves.

## Context
MG1 left an engine with no screen: the loan after a repayment, the fee by the law and the return from which investing wins. MG2 is the screen, and the one thing the engine did not have: money that is invested
already, and so carries a tax that a repayment brings forward.

The user chose (2026-12-31): a tab of its own, which Apartment and Net worth open with their loan; an example of three tracks; 2% inflation at first, not the Planner's 2.5%, said on the screen; the money of one holding, which
they pick; a return of their own with a graph over every return; a repayment of one track; 2% a year until the repayment, always; and a rate that stays, with a button that draws worlds.

## Decisions
### Three ways, one household
- **Invest**, **Repay and shorten**, **Repay and lower**: until the day the repaid track would have ended, all three take the same money out of the household every month. What a repayment saves goes into the account
  when it is saved. So one number at the end answers, and the bar is where the two numbers meet.
- `POST /api/planner/mortgage` answers for new money. `POST /api/ledger/repay-mortgage` is the same request with a holding in it. Both go through one function (`answer`), which asks its caller what is invested in each
  way. The second is under `/ledger`: it reads the ledger, so no Claude tool has it.

### Money that is invested already
- A lot is worth $v$ today, cost $c$, and $x$ after its linkage. New money is a lot with $v = c = x$. At the end its tax is on $v(1+g)^n$ against $c$ and $x\,I_n/I_0$: the real gain **since the purchase**.
- The units sold are the fewest that leave the repayment and its fee after the sale's commission and this year's tax: the Portfolio's simulated sale, not a second model. The first bought are sold first, in both ways.
- **Keeping a lot that was sold for $P + c$ after a tax $\tau(v - x)$ leaves**
  $$\tau(1-\tau)(v - x)\big((1+g)^n - I_n/I_0\big)$$
  **more than new money of $P + c$ would.** It is what the tax not paid yet earns above the index. So a real gain lowers the bar as long as the bar is above the index, and a lot with no real gain has new money's bar.
- A lot with no shekel cost has no known tax, so the holding is refused, with the reason.

### Until the repayment
- **An amendment of ADR 0300.** Where the rate and the index are not published yet, the last rate stays and prices rise by **2% a year whatever is typed**; the typed inflation counts from the repayment on. In MG1 the typed one
  counted from the last index, so it moved what is owed on the day and the fee. No screen had shown that number.
- **A fault of MG1's engine, fixed:** a rate that changes every few years pays only ₪60 on the day it changes (section 4(3)). The engine counts a repayment after the last payment before its day, and so took a repayment
  in the weeks after a change as one on the day. Now only the day itself counts; after it, the fee is discounted to the next change.
- A repayment further ahead than the published index uses the last twelve indices that are known, for section 5.

### The screen
- The graph is **At constant rates**' (ADR 0277): the difference at the end by the return, with its zero at the bar. Its points come from the engine that finds the bar.
- **Draw worlds** runs the same request with `draw`, and so the same inputs as the results on screen, also after an input changed. It adds the lowest and highest tenth and the middle of the bars. The number of worlds, the seed
  and the block are those of Settings › Planner.
- The tab keeps its form in this browser, and never the results.
- The words say what is certain: a repayment earns the loan's rate, an investment's return is not known. The tab gives no advice.

## What the two assumptions of a holding are worth
Measured on ₪100,000 of a 4.8% unlinked track with 240 payments left, prices rising 2% a year. The bars, shorter and lower:

| The holding's gain, of its value | As the app counts | The dollar stays where it is | The dollar rises 4% a year |
|---|---|---|---|
| New money | 5.57% / 5.53% | — | — |
| 25% | 5.36% / 5.17% | 5.63% / 5.64% | 4.93% / 4.35% |
| 50% | 5.15% / 4.84% | 5.34% / 5.16% | 4.86% / 4.31% |
| 75% | 4.94% / 4.53% | 5.04% / 4.69% | 4.79% / 4.27% |

- **The dollar rises with the CPI from the repayment on.** The law links a dollar holding's cost to the dollar, and nobody knows its rate in twenty years. A dollar that stays raises the bar by 0.1 to 0.5 points; one that rises 4% a
  year lowers it by 0.15 to 0.8. The screen states the assumption, and the guide its size.
- **One rate of tax at the end.** This year's tax is the ledger's, surtax included; the end's is the field's. A sale taxed at 28% now and 25% at the end has a bar lower by 0.06 to 0.3 points; 28% at both moves it by about 0.1
  either way. A sale whose tax this year's losses cover has a higher bar, 5.8% to 6.8% on this example.

## Tests
- The deferral formula against the engine, on random lots; a real gain never raises a bar that is above the index; no gain gives new money's bar; an account that pays no tax gives its own.
- The bar is where the two ways leave the same, typed back through the route, and it is where the graph crosses 0.
- The holding's route: its tax is the simulated sale's for the same units, the units leave the repayment and its fee, and it refuses a holding that is not enough, one with no price and one with no shekel cost.
- The day a rate changes against the days after it.
- `e2e/demo-mg.spec.ts` (steps 2378 to 2386) and the demo day's 2387 on real holdings.

## Left out
Which track to repay first and the bar against history (MG3); refinancing (MG4); money from several holdings; the days of interest between a payment and the repayment; the commission of the sale at the end.
