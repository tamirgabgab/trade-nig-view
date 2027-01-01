# Phase 5 review (AG8)

A review of the paper agent (AG0 to AG7) against the principles of `docs/PHASE5_PLAN.md` and the safety rules of
`CLAUDE.md §10`: for each, the tests that enforce it and where it could break. Small findings are fixed, each with a
test (section "Fixed"); design changes are written down for the user's decision ("Open"). The user's answers 118 to
129 (PHASE5_PLAN "before AG8") set this scope.

## The principles and what enforces them

| Principle | Enforced by | Where it could break |
|---|---|---|
| No lookahead | `test_agents.py::test_an_agent_at_a_cursor_is_the_agent_to_the_end_cut_there` (hypothesis, daily, 1h, crypto), `::test_a_strategy_that_peeks_ahead_is_refused_before_it_starts`, `test_accounts.py::test_swing_decides_at_each_close_on_the_newest_bars_never_on_one_still_open`, `test_recommendations.py::test_a_past_days_board_reads_only_the_bars_closed_then`, `test_meta_filter.py` (each refit reads only known labels; `check_no_lookahead` on its features), `test_agent_limits.py::test_risk_parity_sizes_by_the_volatility_forecast`, `tests/golden/test_replay_no_lookahead.py` | `meta_filter.rows_of` (the features at `entry - 1`, a label known at `exit + H`) had no test of its own: now it has (Fixed 4). |
| No existing number moves | `tests/golden/test_backtest_golden.py` (the engine equals its golden model on every bar), `test_agent_limits.py::test_a_definition_from_before_hashes_as_it_did` (pinned hashes) | A change made to both the engine and its golden model passes (Open 5). The hash pin had a rules strategy only: a Python one is pinned too now (Fixed 5). |
| Deterministic, equals the backtest | `test_agents.py::test_an_agent_on_one_symbol_is_its_backtest` (rtol 1e-12), `::test_an_agent_on_symbols_is_their_watchlist_portfolio`, `::test_the_same_agent_writes_the_same_journal`, `test_accounts.py::test_a_new_account_runs_bar_by_bar_as_one_run_and_a_restart_takes_nothing_twice` | The measured spread table moved past fills (Fixed 2). A live run reads from the bar its first run began at (Open 3, done: ADR 0330). A live account's bars a year come from the year before its start, so it is the backtest of that setting, not of today's (documented in `runner.py`). |
| Append-only journal | `test_agent_journal.py::test_rows_come_back_in_order_and_are_never_changed` (UPDATE and DELETE fail on the triggers), `::test_a_batch_is_written_whole_or_not_at_all`, `test_reconcile.py::test_the_seen_table_is_append_only_and_goes_with_its_agent` | `DELETE /api/agents/{id}` deleted a live account with its journal: refused now (Fixed 3). |
| Pre-registration (frozen by a hash) | `test_agents.py::test_a_started_agent_refuses_any_change`, `::test_a_python_file_changed_since_the_start_is_refused`, `test_agent_journal.py::test_the_hash_changes_with_anything_that_decides_a_trade` | The spread curve was outside the hash (Fixed 2). Indicator versions are outside it, on purpose: a change is a journal row and a mark (Open 4, done: ADR 0332). |
| In-sample marked, "no edge" said, validated symbols only | `test_agents.py::test_bars_up_to_the_models_data_are_in_sample`, `::test_a_strategy_of_the_users_own_is_in_sample_until_it_was_saved`, `test_recommendations.py::test_a_model_that_does_not_beat_buy_and_hold_shows_no_edge`, `e2e/agents.spec.ts` (the ticket's In-sample mark), `api/accounts.py` (a no-edge model is refused) | A forward agent started in the past counted its in-sample years as forward evidence (Fixed 1). The Agents view did not show a paper agent's in-sample mark (Fixed 6). |
| Statistics only above their thresholds | `test_evaluate.py::test_not_enough_yet_below_each_threshold`, `::test_practice_needs_five_sessions`, `::test_only_final_sessions_count`, `test_evaluation.py::test_an_account_s_evaluation_says_what_it_needs` | Thresholds mean something only on a forward record (Fixed 1). |
| Paper only, market data only (ADR 0040) | `test_alpaca_safety.py` (a static scan: no other Alpaca host, no SDK, no trading path), the autouse `_block_network` fixture | None found. |
| Claude never sees a key, `.env` or the holdout (ADR 0043, 0098) | `test_why.py::test_the_guard_holds_back_a_key_or_a_dot_env_path`, `::test_the_guard_unit`, `::test_only_the_card_s_facts_are_sent_and_the_answer_is_kept`, `test_reviews.py::test_a_review_reads_the_account_by_letters_and_its_hypothesis_is_an_idea_and_a_family`, `test_assistant.py::test_the_key_is_never_logged` | The guard matches the holdout's key names, not its values: a forward agent started in the past sent holdout-period returns under `rec_*` keys (Fixed 1). The band's state is a coarse function of the holdout (Open 2). |

## Fixed

1. **A forward paper agent started in the past counted its in-sample record as forward evidence.** A forward agent
   from 2020 on a model whose data ends today showed 1,726 "forward" sessions, a Forward Sharpe and a Deflated
   Sharpe, fed the band, Compare and Claude's review (so holdout-period returns reached Claude). The forward record now
   starts at the first session after the in-sample cut (the rule that marks journal rows in-sample); the agent still
   runs and keeps its hash.
2. **The measured spread table re-priced past fills of intraday paper agents.** The curve moves with the clock (the
   20 newest sessions), the hash froze only `spread: "quoted"`, so each day every past fill got a new price, was
   written again as late, and every run reported diverged. A new agent's curve is frozen at its first run, in its
   hash, and read by every run, the reconciliation and the account's view; an agent started before keeps its
   behaviour. A symbol with no table at the first run is not frozen (it reads the table, rather than paying no
   spread for good: Open 10).
3. **`DELETE /api/agents/{id}` deleted a live account and its whole journal**, while the Reset dialog says a retired
   account stays in the history. It is refused (409) until the account is retired (the view never deletes one;
   the E2E retires its accounts before cleaning up).
4. **`meta_filter.rows_of` had no test**: a regression to the entry's own features or to the exit's time as "known"
   would leak into every refit with every test green. A unit test pins both.
5. **The hash pin covered a rules strategy only**: a field added to a Python strategy's frozen block would refuse
   every Python agent as changed. A Python definition's hash is pinned too.
6. **A paper agent's in-sample part was not shown** (the backend marks it; the view did not): an in-sample replay's
   "Since start" read like forward evidence. The agent's detail marks it.
7. **A kept Why could not be asked again** (the backend explains again when the card's facts changed; the view hid
   **Explain** once one was kept): **Explain** stays beside a kept explanation (`TicketWhy.test.tsx`).
8. **A forward paper agent's Reconciliation said it runs once a day**; only an account's does. The tab says so by
   kind (`ReconciliationTab.test.tsx`).
9. **Docs that did not match the code**, corrected:
   - PHASE5_PLAN AG6 said the meta-label's probability is "shrunk toward the base rate" and the take rule subtracts
     costs; the code moderates toward 0.5 (MacKay) on net returns, which already carry the costs.
   - ADR 0097 said "quantile knots"; the knots are equal steps on the rank scale (the same thing).
   - The `reconcile.py` docstring's match list left out the order kind and the limit.
   - PHASE5_PLAN answer 69 said the daily loss stop is Day and Swing only; it applies to any account with it set
     (as the guide and ADR say). Answer 56 said a halt is checked on the decision's or the fill's bar; the code
     checks the bar before, the bar and the bar after.
   - `definition.py`'s docstring said the hash is "without the copies"; it includes the frozen copies (ADR 0086).
   - "late" means two things (a run row written for a bar before the last cursor; a reconciliation fill written more
     than 2 minutes after the open): both glossaries say so.

## Open: design questions for the user

1. **"Cut by" shows the first limit only.** When two AG4 limits cut one entry (a cap, then a correlation cap), the
   ticket and the fill name the first. Showing every limit that cut it changes the journal's row shape (a list for a
   string): new rows only, the old ones keep one name.
2. **The band's state goes to Claude.** `rec_<x>_band` (below, inside, above) places a record against a band drawn
   from the models' out-of-sample and holdout returns. ADR 0098 sends the state and holds back the percentiles; the
   state is a coarse function of the holdout. Keep it, or send it only for bands built without the holdout.
3. **Done (2027-01-01, AG9, [ADR 0330](adr/0330-an-agents-bars-start-where-its-first-run-read-them.md)).** A live run
   loaded the newest 250,000 bars, so once a series was longer (a coin on 5-minute bars after about 2.4 years) its first
   bar moved each run and past decisions could change. An agent now keeps the first bar of each series its first run read.
4. **Done (2027-01-01, AG11, [ADR 0332](adr/0332-an-account-says-when-its-formula-changed.md)).** An indicator whose
   numbers changed re-decided frozen agents silently. By the user's decision the account goes on and says so: a journal
   row with the version before and after, and a mark on its card. The versions stay out of the hash, which would have
   refused it. Every indicator's numbers are recorded with its version, and the engine's, so none moves without one.
5. **Done (2027-01-01, AG10, [ADR 0331](adr/0331-the-backtests-numbers-are-recorded.md)).** The golden test compares the
   engine with its model, so a change to both passed. Six runs of `/backtest` are recorded (Day, a coin, every exit but
   ruin, priced orders, sizes and typed costs); they move only on purpose, by a command that shows before and after.
6. **`FillCheck.assumed` is the slippage only.** With the half-spread or range slippage on, the engine's price also
   carries them, so the measured-against-assumed line is not exact then (accounts leave both off, so it is exact
   for them).
7. **The Close card's expected value** is always the fee alone (no forecast term), even when the forecast is negative;
   the board sorts it after entries, but the number reads as a small loss rather than "the fee to get out".
8. **"Does not beat buy-and-hold out of sample"** (the no-edge headline) is shorter than the rule: more than half the
   symbols must beat it both out of sample and on the holdout.
9. **A restore in the hidden backend's hours.** `restore.ps1` stops the hidden backend, but the scheduled task
   (`agents-background.ps1`, every 15 minutes) can start it again while the restore waits for its prompts. The
   guide says to run `install-agents.ps1 -Remove` first; a guard in the restore (a lock file the task respects)
   would make it safe on its own.
10. **A symbol with no spread table at an agent's first run** reads the rolling table on each run (the old
    behaviour, for that symbol only), so its past fills can still be re-priced once its table fills. Freezing it
    when its table first appears would need the hash to accept a later addition.
11. **HRP's order of symbols with no correlation follows the processor** (found in AG11). The diagonal of its
    first distances should be 0 and comes out as about 1e-8 (the square root of a rounding), so distances that
    should tie differ by about 1e-8, far above the 1e-12 of a tie (`TIE` in `app/backtest/portfolio.py`), and the
    names do not decide. On the E2E data, whose symbols are not correlated, two kernels of the matrix library gave
    three symbols a different order and weights up to 0.3% apart. Setting the diagonal to 0 would fix it; it can move an HRP
    account's numbers, so it waits for the user's decision (a new `ENGINE_VERSION`).

## The code review of AG8 (high)

Six findings, all fixed: the live account's view ran on today's spread table (it reads the frozen curves now); a
symbol with no table at the first run paid no spread for good (now left out, Open 10); a sleeve's trades and
forecasts were cut at the latest strategy's data, not their own (as the journal marks them now); `DELETE` validated
the whole stored definition (it reads the account field only); a test asserted before Claude's state was known; a
comment named the wrong commit.
