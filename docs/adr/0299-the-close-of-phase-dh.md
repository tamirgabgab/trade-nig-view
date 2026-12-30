# ADR 0299 — The close of Phase DH: windows that agree, and a dollar that is never a shekel

- Status: Accepted (2026-12-30)
- Round: DH9 of Phase DH ([DH_PLAN.md](../DH_PLAN.md), the review: [DH_REVIEW.md](../DH_REVIEW.md)). Builds on ADR 0091 and 0291 (backups), 0119 (the settings' document), 0194 (dividends expected),
  0274 (one number on every screen), 0297 (windows) and 0298 (the status, the monthly report). No change of `app.db`, no new dependency.

## Context
The rounds of the phase were read together. Most of what was found is a gap between two of them. The user's answers before the round: the plan by currency stays as it is; a wrong number is mended and
reported; the steps for the eye stay as they are.

## Decisions
- **With no Bank of Israel rate at all, every answer in shekels that has a dollar in it is refused** (ADR 0274's rule): the allocation, Risk, the VaR, Stress, Income & tax, a plan's start, the costs, the sales and the
  tax papers too. A ledger in shekels alone needs no rate.
- **A dividend typed stands for one announced dividend:** of its symbol and its account, the one whose payment is nearest to its day. The others stay expected, account by account.
- **What a screen leaves out is said on it:** the employer's shares on the printed net worth, what was before the portfolio's first month, a row typed ahead.
- **A window that saved the settings or changed the ledger says so to the others, and only that:** each reads them again by itself, under its own unsaved changes. No amount passes between windows.
- **A plan of the Planner is moved by a setting only when that setting's value changed,** and over the newest plan in the browser, whichever window typed it.
- **The second folder's copy is looked at every hour:** when the newest backup is not there, it is copied. This is quiet; the backup's own failure wrote the message.
- **A fault of a background service ends after 15 minutes with none,** and only then can it be told again.
- **A provider that answered and had nothing of a symbol is no fault** of History.

## Consequences
- On a ledger with a row of every kind, no number moved (27 answers, field by field). The numbers that can move: the dividends expected, when a dividend was typed while another was announced; and the first month's
  "Before" and "Change" on the printed net worth.
- A start with no network and nothing kept shows an error on the portfolio's pages instead of a wrong total. The rate is kept once it was read, so this is the first start alone.
