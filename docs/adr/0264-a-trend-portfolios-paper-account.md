# ADR 0264 — A trend portfolio's paper account

- Status: Accepted (2026-12-25)
- Round: BT4 (`docs/BT_PLAN.md`). Builds on ADR [0090](0090-live-paper-accounts.md) (live accounts) and
  [0261](0261-one-account-of-many-assets.md) (the Portfolio board). No `app.db` migration, no new dependency. Paper only.

## Context
BT2's board says how one account of many assets would have done. It could not be tried on days that had not happened yet:
an account ran saved models, and a portfolio that shares its money between assets is not a model with entries and exits.

## Decision
**It is one of the live accounts:** the same journal, shekels, band, controls and page. Its definition holds a `trend` block in
place of strategies: which row, the symbols that loaded, what it trades (one choice, or one a rhythm for **Average**), the last
day its row read and the key of its record. All of it is frozen and hashed at the opening; a later Run of the board changes
nothing in it.

- **Any row of the board can have one,** several at once (the user's answer), so the three ways can be compared live. What a
  row lacks (it did not do its role out of sample, its robustness was not checked or failed) is ticked before the opening, as
  for a model (ADR [0262](0262-a-robustness-check-before-an-account.md)), and stays written beside the account.
- **Its run is the board's own account** (`trend_portfolio.follow`) from its first session, on the bars closed by the cursor.
  The decision days come from the exchange's calendar, so a month's last trading day is known at its own close and the
  orders are on the screen before the next open. The first decision is the close before the first session.
- **Its journal** has an `order` row (`buy` or `sell`) for each asset a decision moves, and a `fill` row at the next open, with
  the asset's share of the account before and after. A dividend rescales past prices and units but not the shares, so two
  rows are the same decision when their shares agree to 0.05 points.
- **Units may be parts of one,** as on the board. It has no limits (the user's answer in BT2) and no Reset: a new account opens
  from its row.
- **Paused, a rebalance only sells.**
- **An asset that stops trading** is sold at its last price and the account goes on (ADR
  [0270](0270-what-the-phase-review-corrected.md)).

## Consequences
- The Reconciliation tab, the closed trades and the forecast's calibration are not shown: it has no entry signal to compare.
  What the data changed afterwards is in the journal's run rows.
- Its band is drawn from its row's own daily returns, walked again at the opening: out of sample, and the holdout only when the
  board had already read it.
- An order's units are an estimate at the close; the fill at the open is what counts.
