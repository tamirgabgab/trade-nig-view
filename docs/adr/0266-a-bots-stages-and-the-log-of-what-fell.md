# ADR 0266 — A bot's stages, and the log of what fell

- Status: Accepted (2026-12-25); Stages is part of Agents › Home since ADR [0267](0267-agents-opens-on-what-waits.md)
- Round: BT4 (`docs/BT_PLAN.md`). Builds on ADR [0050](0050-leaderboard-final-models.md),
  [0170](0170-research-agent.md) (the research agent) and [0261](0261-one-account-of-many-assets.md). No `app.db`
  migration (one document beside the boards), no new dependency.

## Context
A board's new run replaces the last one, so a rule that failed left no trace and could be tried again as if it were new. The
research agent's proposals ended as an alert: none could be tested as a strategy. And no screen said where each rule stands
and what it lacks.

## Decision
**Stages** (Agents › Stages, `GET /api/lifecycle`): an idea, tested, a paper account, retired. No stage is stored. Each is
read from the boards' last runs, the saved models, the agent's proposals and the accounts' journals, with what is missing to
move on, so it cannot disagree with them.

**The failure log:** one line a rule, side and role: the stage it fell at (out of sample, the holdout, the robustness check, a
paper account, dismissed), why, when, and in how many runs it was tried.

- What a run erases is kept in one document, `failures`, beside the boards. A run is folded into it only when another takes its
  place, so it counts once however often it is resumed or read. The rules that never fell are counted there too: a later
  fall says how many runs there were.
- Another run updates the line. A rule that passes later keeps it, with the day it passed.
- On its board, a rule that fell in an earlier run says **Fell before**.
- **A reason in the user's words is required** when an account is retired and when a proposal or an added family is dismissed.

**Test as a strategy** (`POST /api/research/agent/proposals/{id}/test`), beside Approve and Dismiss, puts a proposal on the
Position leaderboard: with the alert, without it, or after it. Its condition is the entry, its exit is a number of bars (the
horizon, and half of it to one and a half as the one number searched), it has no stop, and its size is the board's.

- It says that the agent already saw these days and how many rules it tried there: a good row is not new evidence. The paper
  account after it is.
- It is walked on the proposal's side only.
- Claude is not told of these families when it proposes its own: they are on the board because a holdout kept them (ADR
  [0043](0043-research-area-and-ideas.md)).

## Consequences
- The log starts with this round: runs that were replaced before it are not in it.
- The boards' last run stays on the board, and its falls are on its own rows; the log shows them at once.
- The research agent's finalists that did not become proposals stay in its own log.
- The count is of runs, not of the numbers tried inside one; those are the Deflated Sharpe's trials, which are kept as before.
