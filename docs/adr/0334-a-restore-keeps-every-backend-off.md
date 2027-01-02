# ADR 0334 — A restore keeps every backend off, and Recommendations names its limits, its fee and its rule

- Status: Accepted (2027-01-02)
- Round: AG13, items 1, 7, 8 and 9 of "Open" in [PHASE5_REVIEW.md](../PHASE5_REVIEW.md), on ADR 0090 (the hidden backend), 0091 (backups), 0176 (rollback), 0089 and 0094 (the board) and 0259 (roles). No
  number, no order of the board and no trading rule changes. `app.db` stays at version 21 and `ENGINE_VERSION` at 2.

## Context
1. `restore.ps1` and `rollback.ps1` stopped the hidden backend, but the accounts' task looks every minute whether one answers, and starts another: while a restore waited at its questions, or in the middle of
   replacing `app.db`. The guide told the user to remove the task first.
2. "Cut by" on the Capital split named the first limit only. With the default limits, five calm symbols by risk parity are cut by both the per-symbol limit and the exposure.
3. A Close's "Expected value after costs" is the fee alone (a close leaves no position for the forecast), and reads as a small expected loss.
4. "No edge found" gave neither the rule nor where the model failed it, and its sentence said "out of sample and on the holdout" also of a model that failed one of them. The rule has depended on the role
   since BT1 (ADR 0259): the one this list had quoted, more than half the symbols, is only for models saved before it.

## Decision (the user's, 2027-01-02)
- **A lock for a restore and a rollback, for the task and for the desktop icon.** `Invoke-Restore` in `_common.ps1` writes `data\restore.pid` the way the backends write theirs: a process id and its start time,
  so a window that was closed holds nothing. `agents-background.ps1` starts no backend while it is held, `dev.ps1` stops with a message (thrown, so the icon's window stays to be read), and a second restore
  refuses. Each side writes its own file before it reads the other's, so one of the two always sees the other; the task looks once more after it started one.
  A task that runs is also stopped until the end and started again: its loop was read when it began, often before the update that brought the lock, and would look at none. The icon's window that
  refused removes its own PID file before it waits to be read: it is no open ChartLab.
- **Every limit in "Cut by", on the Capital split only.** `portfolio.admit`, the journal's `block` rows and the Risk card keep the first limit: `reason` is part of what a decision is, and a past row that changed
  would read as decided again. The board asks `admit` twice, the second time without the exposure and the cash: what differs is the exposure's. `Allocation.cut` is a list; a board stored before reads its one name.
- **A Close shows "Fee" in the list and "Fee to get out" on the ticket.** The same number, in the same place in the order.
- **"No edge found" says the rule of the model's role and where it failed.** `BoardOut.no_edge` is computed from the saved evidence by the function that named the model (`backtest.account.passes`) with its run's
  threshold. Its fields are named so that the check before a call to Claude catches them (`fails_holdout`), and no tool, skill or review reads them (ADR 0043, 0098).

## Limits
- The lock covers the Windows scripts: on Linux there is no hidden backend, and `restore.sh` only asks that none answers. The collector and the backfill do not look at it: they write `bars.db`, and a file they
  hold open makes the restore say that nothing changed. A restore's window closed in the middle leaves the task stopped until its next start, at most 15 minutes later.
- Claude's explanation of a ticket and the `chartlab-agents` skill still call a close's number the expected value after costs.
- A period with no account to judge is not named as failed.

## Tests
- On Windows (CI, PowerShell 5.1): the icon's script and a second restore refuse while the lock is held, the background task starts nothing in 15 seconds, a stale lock holds nothing, and neither script leaves one;
  the refused icon's window waits with no PID file of its own, and a scheduled task that runs is stopped and started again.
- `test_the_board_names_every_limit_that_cut_an_entry`, `test_the_cash_running_out_is_no_limit`, a stored board of before in `test_update_now_is_the_step_and_the_board_is_stored`; `admit`'s golden model is
  untouched, and the recorded runs do not move.
- `test_why_a_model_has_no_edge_is_the_period_its_account_fails`, `test_why_a_model_of_before_roles_has_no_edge_is_half_its_symbols`, and a saved model's periods against its two accounts; the screen's sentences
  in `Recommendations.test.tsx`, and the sentence in `e2e/agents.spec.ts`.
