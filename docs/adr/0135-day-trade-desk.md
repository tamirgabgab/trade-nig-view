# ADR 0135 — The day-trade desk: one trade through the steps, each one the tab's own part (DT14)

- Status: Accepted (2026-12-10). Round DT14 of `docs/DT_PLAN.md` (session S8, question 12); the user's answers are
  in "Answers (before DT14)". Builds on ADR 0122 (setup history, DT1), ADR 0124 (the session clock and exit rules,
  DT2, DT3), ADR 0126 (sizing and the pre-trade check, DT4, DT5), ADR 0127 (the scan and the plan's alerts, DT6,
  DT7), ADR 0128 (news and the earnings date, DT8), ADR 0130 (the odds, DT11), ADR 0132 (the why card, DT12) and
  ADR 0133 (the journal, DT13).

## Context
DT1 to DT13 built every part of a day trade, each in its own tab. Nothing showed where one trade stands across
them: which parts were looked at, which are missing, and which answer belongs to a drawing that has since moved.
The round adds one screen that walks a trade in the pack's order. Read only from everything else: no number of F1,
G1, AG6, AG7 or DT1 to DT13 changes (a test compares their answers with and without the desk's reads), the agents'
journals and accounts (`app/agent/journal.py`, ADR 0090) are never read or written, no new data source and no new
dependency. Paper only: no trading, account or order endpoint.

## Decision
- **Where** (answers 2 and 3): a right-sidebar tab, **Desk**, in the Market group beside Scan, on the main chart's
  symbol and its Trade plan drawing. One trade at a time; nothing is stored: every state is derived from facts the
  other parts already hold, so a reload shows the same desk.
- **The steps**, in the pack's order: scan (DT6), news and earnings date (DT8), trigger (DT6), exits (DT3), setup
  history and session clock (DT1, DT2), calibrated odds and range (DT11), size and evidence (DT4), pre-trade check
  (DT5), why card (DT12), alerts from the plan (DT7), the journal (DT13). The list is an accordion, one step open at
  a time; an open step is the tab's own component on the same hooks and endpoints (`ScanPanel`, `NewsPanel`,
  `ExitRulesForm`, `SetupHistoryPanel`, `OddsPanel`, `SizeCheckView`, `AlertMyPlan`, `RecordDecision`,
  `JournalPanel`), not a copy. The tabs themselves do not change.
- **A step's state** is one of done, waiting, missing, blocked or stale, with the reason in words, from a pure
  function of the facts (`frontend/src/desk/deskSteps.ts`). The desk computes no number: the facts are the other
  parts' answers and their Runs.
- **Stale** follows the parts' own rules: a History Run belongs to its drawing (symbol, entry, stop, target), and
  the step says how many bars ago it ran; an Odds Run belongs to its drawing, horizon and last bar (`oddsFor`);
  the alerts are stale once the dated price alerts on the symbol are not at the drawing's stop and target (one
  paused, fired or deleted is waiting, not stale). A stale
  step is never shown as done (a property test) and feeds no later step: the size reads no History Run of another
  drawing, the why card and the journal read no Odds Run of another drawing or bar.
- **The order guides, it does not gate** (answer 4): any step opens at any time. A step is marked **Skipped** when
  it waits or is missing and the user acted on a later one (drew the plan, ran the History or the Odds, armed the
  alerts, recorded the decision); a blocked step said no, and a stale one was done before the drawing or the bar
  moved on, so neither is marked. Steps that answer on their own (size, check, why) mark nothing.
- **Runs are shared across tabs**: the sidebar mounts only the active tab, so a Run started in the History or Odds
  tab must be visible on the desk and the other way. Both use one react-query mutation per kind
  (`useSharedRun`, key `['run', kind]`, kept for the session), so a Run in flight, its result and its failure are
  the same object in both places.
- **Draw the plan** (the trigger step): a Trade plan on the 5m chart, the entry at the scan row's last closed bar's
  close, the stop and the target from DT3's own endpoint (`GET /trade-plan/exits`: the opening-range rule of
  Settings › Day trading › Exits and its R multiple). A refusal of the rule draws nothing and is listed in words.
  No price is computed on the desk.
- **The odds reach the check as a warning only** (answer 5): `POST /trade-plan/size` takes an optional `odds_p`,
  DT11's calibrated probability of the same drawing and last bar. Under the plan's break-even 1/(1+R) the check
  adds one reason, `odds`, that never blocks and changes no other field (tests on the size and on the frozen
  journal body). The Size & check tab sends it too, so the desk's check is the tab's.
- **Recording** (answer 5): only through DT13's `POST /journal`, with the tab's own `RecordDecision`. On the desk
  alone two conditions apply, both on by default (Settings › Day trading › Desk): no decision without a History
  Run on this drawing, and no "Record as entered" while DT5 blocks ("Record as skipped" stays). A decision the desk
  allows is the tab's record on the same inputs (an API test and a panel test compare the two bodies).
- **No hand-off** (answer 1, question 12): the desk ends at "Add to today's entries" and "Record decision". No
  ticket to a paper account and never a broker.
- **Bar Replay and seconds charts**: the desk reads, and records nothing (DT13's rule); Draw the plan and "Add to
  today's entries" are off in a replay.
- **Settings**: `day_trading.desk` (`DeskSettings`): `require_history`, `no_entered_on_block`, and `hidden`, the
  steps not shown. A hidden step is only not listed; its part still answers.
- A Learn page "The day-trade desk" and a guide chapter (`docs/guide/desk.md`).

## Consequences
- The History Run on a 5m plan needs a month of 5m bars for its volatility; on a shorter history the step says so
  and stays missing, and with the default settings the desk then records no decision.
- A scan with no bars today (outside the session, or a symbol the scan does not hold) leaves the scan and trigger
  steps missing; a plan drawn by hand still walks the other steps.
- The agents' tickets are out of the desk (answer 7); DT15's skills and the optional sources DT9 and DT10 are out
  of the round.
