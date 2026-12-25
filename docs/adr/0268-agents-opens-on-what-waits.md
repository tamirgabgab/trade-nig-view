# ADR 0268 — Agents opens on what waits for the user

- Status: Accepted (2026-12-25)
- Round: BT5 (`docs/BT_PLAN.md`). Amends ADR [0266](0266-a-bots-stages-and-the-log-of-what-fell.md) (Stages is no longer a
  tab) and the place of ADR [0170](0170-research-agent.md)'s research agent. No `app.db` migration, no new dependency, no
  number, trading rule or judgement changed.

## Context
Agents opened on one profile's recommendations. What needed the user was spread over five tabs and two pages: an account that
its stop rule paused, a rule ready for an account, a proposal in Sectors, an order for the next open. A recommendation put its
expected value first and how far its model is proven at the foot, and tables of tests that never ran repeated "Not tested".

## Decision
**Home** is the first tab, and Stages is part of it: what waits for the user, a row for each paper account, every rule by its
stage, and the failure log, folded under how many rules fell and when.

- **What waits** is four kinds: an account that its stop rule or its kill switch stopped, a rule that passed its board and its
  robustness check and lacks only an account, the research agent's unanswered proposals, and what each account buys or sells
  next. An account that the user paused is not one, nor a rule whose profile already has its one account: its line says to
  retire that account first.
- `GET /api/lifecycle` says it: `waiting` and `left` (the sessions until the record can be judged) on each bot, so no text is
  read back for its meaning. The orders come from each account's own view, as the Accounts tab reads them.
- An account's evaluation is a full run of it, so Home asks for the band only from 60 sessions on, where it can be judged.
- Home never says that nothing waits while an account is being read or could not be.

**The research agent** is a tab of Agents, not of Sectors: it proposes rules for the agents and reads no sector.

**Old places lead to the new ones:** `#/agents/stages` opens Home, `#/sectors/agent` and `#/research/agent` open Research agent.
The settings document goes to version 6: a stored start tab Recommendations or Stages becomes Home, once; every other choice
stays. The stored Agent tab of Sectors becomes its first tab.

**A ticket's key numbers** stand together at its top: the expected value after costs, the Deflated Sharpe, the record against
the length it needs, and the holdout. Numbers only: a verdict in words would be a new judgement.

**A table shows what was tested.** What was not is one line that says how many and what is missing (Ranking's two tables, the
meta-label filter's two).

**An equity curve's drawdown axis** has round numbers, and Auto's rule for the scale is the field's tooltip and description,
not a line of text under every chart.

## Consequences
- Home asks one request an account beside the life cycle, and an evaluation for each account past 60 sessions; the answers are
  shared with the Accounts tab.
- A user who chose Recommendations by hand in Settings gets Home once too: the stored value does not say who set it.
- The pictures of the guide with an equity curve, the Sectors tabs or the Agents tabs were taken again.
