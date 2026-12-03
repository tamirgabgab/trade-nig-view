# ADR 0091 — Reconciliation against the final data, and execution realism

- Status: Accepted (2026-12-03)

## Context
AG3 (`docs/PHASE5_PLAN.md`): a live paper account (ADR 0090) decides on the bars as they were at the time: SIP's
newest bars, Yahoo's provisional tail, and a bar a provider revises later. Its journal (ADR 0086) is append-only.
The user wants to know, decision by decision, whether the account would have done the same on the final data, and
why not when it would not; and how far the engine's fills are from what the market really offered. The user's
answers 53 to 61 (PHASE5_PLAN "The user's answers before AG3") fix when it runs, where it shows, the closed list of
reasons and their order, consequences, the stored bars, the quote's moment, the tape check and the calibration.
Paper only (CLAUDE.md §10): the market data is Alpaca's market-data API at most (ADR 0040).

## Decision
- **What a run read, beside the journal.** Each live run of a forward agent appends to `agent_seen` (append-only,
  deleted only with its agent, like the journal) the bars it read that were not final: the new ones since its last
  run, the provisional tail, and those that were provisional at the last run, each only when it is new or changed.
  Its `run` row keeps the span it read per sleeve (`detail.seen`). A replay reads final bars only and has nothing
  to reconcile.
- **The final run** is the agent run again (`run_agent`, not live) from its start to R, the earlier of its last
  run's cursor and now minus `FINAL_S`, after every symbol's history is refreshed if it was fetched before R's bars
  were final. **The journal's decisions** are its `order` and `fill` rows known by R, as written when their bar was
  new; a row a later run appended for a bar before that run's last cursor is the journal's own restatement, not a
  decision taken then.
- **Matching** by identity (kind, strategy, symbol, interval, bar, action). Two rows are the **same** when side,
  reason, the place in the bar, the order kind, the limit, the units and the price agree to 1e-9 relative; else
  **changed**; one side only is **journal only** or **final only**; the same decision written more than `GRACE_S`
  after the open it was for is **late**.
- **One reason a difference, the first that fits** (answer 56): a corporate action (a bar the deciding run read is
  the final one times one factor k ≠ 1 on all of open, high, low and close, to 1e-6, and the prices of the two
  sides differ by their bars' k), a halt (E8's columns on the decision's bar or next to it), a missing bar (the bar
  is not in the final data, or the span the deciding run read has a bar the final data lacks or lacks one it has),
  revised (a provisional bar the deciding run read differs from the final one), late (an identical decision, written
  late). A difference with no evidence of its own **follows** the nearest one before it in its sleeve, else, when
  only its units or price moved, in the account (sizes read the account's equity), and takes its reason (answer
  57); with none, it is **unexplained**, never guessed.
- **Execution realism on the final run's fills** (answer 58): the SIP quote that would have filled the order (the
  ask for a buy, the bid for a sale) one second after the bar's open, one second before its close, or, for a level
  inside the bar, the second the tape first reached it. A quote is at its day's prices; it is taken to the bars'
  adjustment by c = f/F (the dividend factor of the bars over Alpaca's split factor since that day). The
  implementation shortfall is s·(Q − P)/P·10⁴ bps (s = 1 for a buy, −1 for a sale; positive when the market was
  worse than the engine), and the same against the official auction price (E7) at a session's open or close. The
  slippage that would have priced the fill at the quote is m = a + sf·(1 + s·a), exact since P = p(1 + s·a).
- **The tape check of each limit order** (answer 59), filled, expired, cancelled or still waiting, over the bars it
  waited: SIP trades that set the price, the volume strictly beyond the limit (**through**), at it only
  (**touched**), or neither (**not reached**); at most 20 pages of trades a bar, else **not checked**.
- **Costs, a proposal only** (answer 61): each kind of fill's assumed and measured slippage (mean, median), the
  auction's shortfall; from 20 fills of the kinds that pay slippage (open, close, stop), a proposed setting, the
  mean, never below 0. No button applies it: the profile's cost changes only by an edit the user approves.
- **When** (answer 53): `AgentService` reconciles each account once a day, at its first step after an NYSE session
  closed and its bars are final (close + 16 minutes), retired accounts too, outside the step's lock; a failure is
  logged and waits for the next session. **Reconcile now** (`POST /api/agents/{id}/reconcile`) runs it at once;
  `GET` returns the last report. The report is stored beside the journal (`agent_reconciliation`, one per agent),
  and each quote and verdict it holds is reused by the next one, so a day asks the tape only for new fills.
- **Where** (answers 54 and 55): a fifth tab, Reconciliation, in an account and in a forward agent (not a replay);
  no notification, the tab's label counts the unexplained differences.

## Consequences
- The journal, the engine, the indicators and every existing number stay as they were; the seen table and the
  report are written beside them.
- Without Alpaca keys the comparison runs and the realism says so on each row ("No SIP access").
- A decision's reason is evidence-based: a difference the bars cannot explain is shown unexplained, so a bug in the
  engine's determinism would surface there.

## Not done
A recommended portfolio and the risk manager (AG4), the band the backtest expected and an honest evaluation (AG5),
ML (AG6), Claude (AG7), Tel Aviv shares, crypto accounts, and everything the plan marks "not planned" or
"out of scope".
