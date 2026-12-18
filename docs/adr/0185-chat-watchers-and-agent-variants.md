# ADR 0185 — The chat proposes watchers and paper-agent variants, through their gates

- Status: Accepted (2026-12-18)
- Round: XY11 (`docs/XY_PLAN.md`). The user's answers are in "Answers (2026-12-18, before XY11)". Builds on
  ADR 0183 (the chat's proposals), ADR 0170 (NT7's research agent), ADR 0165 (watchers), ADR 0086 (an agent's
  definition, hash and journal), ADR 0090 (live accounts), ADR 0095 (the models' records and AG5's comparison)
  and ADR 0047 (the trials and the Deflated Sharpe).

## Context
After XY10, Claude proposes on the chart. XY11 covers the two things that have a gate of their own:
- A **watcher** is honest only when NT7's research run found it: the run uses a closed space and a holdout it
  never reads, and every candidate is counted.
- A **paper agent** is honest only when a change shows its out-of-sample and holdout record before it trades.

The rule of the phase holds. Claude proposes, a card shows the evidence, and nothing changes until the user
clicks Apply.

## What was checked first
- **The SDK** (`anthropic` 2.14.0) has no deferred tool result. A `tool_use` must be answered in the next user
  turn, and its client tools have no "pending" state. An NT7 run takes seconds on two symbols and minutes on a
  universe, and only one `agent` job runs at a time (shared with Research › Agent and the nightly run).
  Holding the answer open for the whole run would also lock the conversation (XY10's 409). So the tool starts
  the run and answers at once, and the result comes back through its card and the next question.
- **An agent is frozen at its first run.** `PUT /agents/{id}` is a 409 after it, the hash is in the journal's
  `start` row, and the journal is append-only. A live account can only be paused, resumed, retired or reset.
  The only existing form writes a new agent (`POST /agents`). A "change" is therefore a new agent, and AG5
  already compares two forward records over the sessions they share (answer 86, "Compare with").
- **An agent's only walk-forward and holdout returns** are its saved models' records (AG5): each family is
  walked again to its holdout, then the model runs on the holdout. They are combined at the account's weights
  (`model_weights`, now one function shared with the band). They ignore the limits (ADR 0095), and the capital
  and the profile do not move them. A card about those three would show the same numbers on both sides, an
  empty gate.
- **Counting.** `ResearchAgent.run` already records every candidate in the trials and in the holdout's ledger,
  whoever starts it, so a run from the chat needs no count of its own.

## Decision
- **Three chat-only tools** (`app/assistant/proposals.py`). They are not in the catalogue, so the MCP server
  lists the same fourteen read tools (a test):
  - **`propose_research_run`**: NT7's `AgentRequest` (the set, the side, the horizon, a goal, the templates,
    the budget). A valid one starts NT7's job with a run id chosen first (`ResearchAgent.new_id`, `start(...,
    run_id, chat=True)`), and its card carries the run and job ids. Claude is told that the run started and
    that it learns the result with the next question, so it does not describe one now.
  - **`propose_watcher`**: a watcher Claude wrote, checked by `AlertIn` and `WatcherRule` and by the alert
    service's own check. It is marked untested: its title starts with "Untested:" and it has no
    `ResearchLink`.
  - **`propose_agent_change`**: the agent's models (saved models, on the symbols each was validated on) and
    equal or fixed weights (answer 1). The variant is the agent's definition with those, checked by
    `AgentDefinition` and the agents' own `check_definition`. A live account is never changed (answer 7): the
    variant drops `account` and becomes a forward paper agent beside it. Then both records are compared
    (`app/agent/variant.py`). Without a record there is no card: the card is refused with "Computing the
    record…", and `Records.get` starts the computing in the background as the Evaluation tab does (answer
    10). The same definition is refused.
- **The comparison** (`variant.compare`, formulas in the docstring): the two combined records on the days both
  have, cut at the latest holdout of every model on both sides. Before the cut, a day is out of sample for
  every model; from it on, it is in every model's holdout. For each part: the total return, the annual Sharpe
  (from 60 returns), the deepest drawdown and the days. The two curves are thinned to 300 points, because the
  card is stored with the conversation. N is the agent's variants so far, this one included (`trials.values`
  under `agents.VARIANTS`), and the Deflated Sharpe uses that N. A hand computation checks the parts, the cut
  and the curves.
- **Limits** (answer 6): one research run an answer and ten a day from the chat (`AgentRun.chat`, counted by
  UTC day); three agent variants an answer, inside the five proposals. Past a limit, the card is refused and
  Claude is told to explain the rest in words.
- **What the next question says**: `<research>` lists each run the conversation started, with its state and
  its survivors' ids, titles and states, read from NT7's log. They are app data built from the run's own
  fields. Research cards are left out of `<cards>`. The history stays append-only.
- **Writes, and why they are allowed.** The tools write nothing to `app.db` (tests cover each kind). Starting
  the run is a job, not a tool's write. It writes what every NT7 run writes (`agent_runs`, `trials`), and a
  test checks that nothing else changes. The records' computing is AG5's cache, written by its own thread.
- **Apply, in the frontend**, goes through the endpoints the screens use. Each Apply is one `historyStore`
  step with a toast and Undo:
  - **A survivor** of a run (`ResearchRunCard`): Apply is NT7's Approve, which makes the watcher with its
    follow-up and its link to the holdout. Its Undo is a new NT7 transition, approved back to proposed, which
    deletes the watcher; the proposal stays counted, and Redo approves it again (answer 9). Dismiss keeps it
    in the log. The card polls the job (`/planner/jobs/{id}`: progress and Stop) and the log until the run
    ends. A run that proposes nothing says so.
  - **An untested watcher**: the alerts' create, as XY10's alert.
  - **A variant**: `POST /agents` (the form's save) with `origin` {agent, card, Sharpe}, then its first run.
    Creating it records the variant as one more trial of the agent (a variant applied twice counts once).
    Its first `start` row carries `origin` beside the hash, which is computed from the definition alone, so
    it does not change. Undo deletes the variant with its journal, as Delete does, and its trial stays
    counted. Redo creates it again (answer 8). A failed first run deletes the draft it left.
- **The card** (answer 5): `AgentCompare` shows a table of now and the variant (out of sample and holdout:
  return, Sharpe, deepest drawdown, days) and one chart (`CompareChart`, which gains an optional marker for
  the holdout's first day, and keeps only its end dates when narrow). Under it: the variant's number, its
  Deflated Sharpe, and the source ("from the models' records"). An untested watcher shows its note.
- **No schema change**: no table, column, index or trigger, so `app.db` stays at version 2 (AB3). The cards'
  states live in the conversation's display, NT7's proposals in `agent_runs`, the variants in `trials`.
- **No new SSE event**: the run's progress comes from the existing job endpoint, and its survivors from NT7's
  log.

## Consequences
- Every watcher Claude proposes is either NT7's survivor, with its holdout, or marked untested. Every change to
  a paper agent shows its walk-forward and holdout before Apply, and each one applied is counted.
- No paper agent is ever edited in place, and no live account is touched: a variant is a new paper agent beside
  it, compared in its Evaluation tab. There is still no broker, no account endpoint and no order (CLAUDE.md
  §10).
- A run from the chat competes with Research › Agent and the nightly run for the one `agent` job: the card says
  so when it is refused.
- The records' comparison ignores the limits and treats risk parity as equal weights, as AG5's band does. A
  variant is therefore proposed only for what its records can show.
