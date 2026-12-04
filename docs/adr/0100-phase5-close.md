# ADR 0100 — Phase 5's close: a forward record after its models' data, frozen spread curves, accounts kept

- Status: Accepted (2026-12-04)

## Context
AG8 (`docs/PHASE5_PLAN.md`, answers 118 to 129) closes Phase 5 with learn pages, the guide's read-through and a
review of the phase against its principles (`docs/PHASE5_REVIEW.md`). The review found two bugs that broke a
principle: a forward paper agent may start in the past, and its whole record counted as forward evidence (Claude's
review read its in-sample and holdout-period returns); and the measured spread table rolls on with the clock, so an
intraday paper agent's past fills changed price on every run and each run reported diverged. It also found that
`DELETE /api/agents/{id}` deleted a live account and its journal, while the view says a retired account stays.

## Decision
- **The forward record starts after the models' data.** An agent's record (`evaluate.record`) is its final sessions
  after the latest `data_until` of its strategies (`forward_from`), from the equity at the close before; the
  evaluation, the band (drawn on the curve itself before the cut), Compare and Claude's review read only that part.
  Each sleeve's trades and forecasts count after its own strategy's day, as the journal's `in_sample` marks them.
  Such an agent is not refused: an agent started before keeps running and keeps its hash. A live account (started
  now, on models made before) is unchanged.
- **An agent freezes its spread curves.** With the spread on, the first run freezes each intraday symbol's measured
  spread curve as read then (`FrozenSpread`, beside the frozen strategies, in the hash); every later run, the
  reconciliation and the account's view price fills on it. A symbol with no table at the first run is not frozen
  (it reads the table on each run, as before), rather than paying no spread for good. The hash of a definition with
  no frozen curves is unchanged, so an agent started before AG8 keeps reading the tables.
- **An account is retired before it is deleted.** `DELETE /api/agents/{id}` refuses a live account that is not
  retired (409 `account_kept`); the view never deletes an account.
- **The paper agent's in-sample part is shown**: each strategy is marked In-sample, Partly in-sample or Out-of-sample
  in the agent's header.

## Consequences
- A forward agent started on its models' data has "Not enough yet" until enough sessions after the cut exist.
- An agent whose symbol had no spread table at its first run can still report a past fill re-priced once the table
  fills (the old behaviour, for that symbol only).
- The design questions the review raised (the limit named by "Cut by", the band's state sent to Claude, the
  250,000-bar window, indicator versions in the hash, an engine snapshot, a restore guard) are listed in
  `docs/PHASE5_REVIEW.md` for the user's decision.
