# Phase NT review: the findings register (NT8)

> Created by NT8 (2026-12-15), the close of Phase NT ([NT_PLAN.md](NT_PLAN.md)). Rounds NT1 to NT7 were read against
> `CLAUDE.md`, the plan's "Answers" sections and the rounds' ADRs (0162, 0165 to 0170). The reading followed the
> joins between rounds, where one round hands work to another. Each finding has an id, a severity, a location and a
> status. A fix names its commit and the test that failed before it.
>
> **Severity:** high = a wrong number or a broken promise the user would act on; medium = wrong in some cases;
> low = a small inaccuracy, a misleading text or a gap in the tests; info = measured, nothing to fix.
> **Status:**
> - **fixed**
> - **asked**: the fix would move a pinned number (a snapshot, a golden value or a number on screen). Under the
>   user's answer before NT8, these were collected and asked once, and what the user approved was fixed in NT8.
> - **documented**: a known limit, kept and written where the user reads it.
> - **deferred**: changes no number, but is not fixed here, with the reason.

## How it was read

One reader (the user's answer before NT8: no parallel readers). The reading went along each join between the rounds
and checked both sides of the hand-off:

- NT1 ↔ NT2, NT3, NT4 and NT7: what each round hands the Telegram outbox, which rows count toward the daily cap
  (firings, follow-ups and the agent's message count; the gap, alive and cap notices do not) and the quiet hours.
- NT2 ↔ NT4 ↔ NT6: a watcher's firing opening a follow-up trade, the board's Pause and Mute, and what each of them
  holds back.
- NT5 ↔ NT7 ↔ NT4: Watch this and Approve both make a watcher through `alerts.create` with a `ResearchLink`. The
  live record's flag comes from the same `against()`, and both refuse a set of several symbols with the same text.
- NT7 ↔ the Claude seed: the payload sends the goal only, never market data (pinned by
  `test_claude_narrows_the_space_from_the_goal_alone`).

Every join was then checked against the same matrix: concurrency (two requests or two threads at once), restart and
storage (every NT store is in `app.db`, so the daily backup covers it, and shutdown closes it), deletion (a watcher
deleted takes its board rows and its live trades with it), switches off (a channel, a mute, the agent's nightly run),
numbers on screen (`format`/`fmt`, at most 2 decimals, statistics inside `data-digits`), plurals in text, and the
guide.

The findings each round's own code review already fixed (in `HANDOFF.md`'s session logs) are not reported again.

## Findings

| Id | Sev | Where | Finding | Status |
|---|---|---|---|---|
| NT-1 | medium | `backend/app/api/agent.py` (`decide`) | Two Approve requests at once (a double click) each read the proposal as pending, so each made a watcher. Only one was recorded on the proposal, and the other kept running, firing and sending to Telegram with nothing pointing at it. | fixed in `53de468e` (one decision at a time); `test_two_approvals_at_once_make_one_watcher` failed before |
| NT-2 | low | `agent.py` (`telegram_text`, `luck`), `backend/app/data/alerts.py` (the watchers' notes) | The text read "1 new proposals", "1 runs have looked at this holdout" and "1 symbols without bars now". | fixed in `f9c77b33` (`app.display.plural`, the frontend's `plural` on the backend); `test_plural_counts_one_in_the_singular` and two agent tests failed before |
| NT-3 | low | `frontend/src/research/EventResults.tsx`, `frontend/e2e/digits.spec.ts` | `digits.spec` never opened the NT screens (the watch board, Follow-ups, Events and Agent). Once it did, the event study's p, q and Newey-West p (statistics, 3 digits) were found outside `data-digits`. | fixed in `dd009ef3`; the new digits test failed before |
| NT-4 | medium | `backend/app/data/follow_ups.py` (`step`), `alerts.py` | A board row muted in NT6 still sent its follow-up's check-ins and exit to Telegram, because Mute held only the firings. Asked once: the user chose "Mute silences everything". Now a muted row sends nothing to Telegram. The firing is still logged, and the follow-up still runs and shows in Follow-ups; its lines are marked as said, so unmuting sends no backlog. | fixed in `271b8aab`; `test_a_muted_row_sends_no_check_in_or_exit_but_is_still_followed` and `test_a_muted_row_reaches_the_follow_ups_as_muted` failed before |
| NT-5 | info | `backend/tests/api/test_nt5_unchanged.py`, `test_watchers_timing.py`, `test_planner_defaults.py` | Three CI failures at NT7's close, all in tests: the NT5 snapshot compared sums whose last bit moves (now `rtol=1e-12`, the user approved it before NT8); the timing test counted another thread's clock calls; a slow runner added the planner's "This run took" warning. Each was reproduced before the fix. No number on screen moved. | fixed in `f416bd0c` and `92ff3fd7` |
| NT-6 | info | `app/api/event_research.py`, `app/api/agent.py` | The event study's trials and the agent's are counted in separate families ("event-study" and "agent"), so a condition studied by hand and then found by the agent is counted once in each. This is the design (each holdout counts its own looks). | documented in the learn pages `event-study` and `research-agent` |
| NT-7 | info | the backend's test run | The backend tests warn about about 270 `unclosed database` ResourceWarnings, attributed by the garbage collector across about 30 test files, most from before NT (266 at `22bcb817`). The app closes every store at shutdown (`test_the_schema_leaves_no_database_open`). A tracemalloc hunt for the remaining test fixtures ran out of its 30 minutes. | deferred: changes no number and no app behaviour; the test fixtures can be closed one file at a time later |
| NT-8 | medium | `agent.py` (`decide`, `_prune`) | Found by NT8's code review. A run's prune listed the proposals, then deleted the oldest ones without a watcher. An Approve landing between the two made a watcher whose proposal the prune then deleted, leaving a watcher that pointed at nothing (an orphan). The prune now reads each proposal again under the decision's lock and keeps it once it has a watcher. Approve keeps a lock of its own, separate from Run's: creating a watcher can read bars, and Run should not wait on that. | fixed with the commit that adds `test_a_proposal_approved_while_the_prune_runs_keeps_its_watcher`, which failed before |
| NT-9 | low | `EventResults.tsx`, `alerts.py` (`_tell`) | Code review: the Newey-West cell exempted its t ratio along with its p from the 2-decimal check (now only `(p …)` is in `data-digits`). The muted set was read outside the alerts' lock (now under it, as `_flush_board` reads it). | fixed in the same commit |

No finding moves a pinned number except NT-5's snapshot tolerance, which the user approved.

## Joins checked with nothing to fix

- NT5's Watch this and NT7's Approve make the same kind of watcher (`alerts.create`, a `ResearchLink`, a follow-up
  plan), and the flag on both comes from `follow_ups.against()`.
- A set of several symbols is refused by both, with the same text ("save these symbols as a watchlist first").
- An approved proposal whose watcher was deleted later stays approved in the log, as history, unflagged (its trades
  went with the watcher), and Approve is not offered again. Its card shows text only, with no link to the deleted
  watcher (`test_an_approved_proposal_outlives_its_deleted_watcher_as_history`).
- The outbox counts firings, follow-up lines and the agent's message toward the daily cap, and the system notices
  (gap, alive, cap) not, as the NT1, NT4 and NT7 answers say.
- Every NT store (outbox, board, follow-ups, event studies, agent) is in `app.db`: the daily backup takes it, and
  shutdown closes it.
