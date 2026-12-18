# ADR 0183 — The chat proposes: cards checked by the screen's models, Apply as one undo step

- Status: Accepted (2026-12-18)
- Round: XY10 (`docs/XY_PLAN.md`); the user's answers are in "Answers (2026-12-18, before XY10)". Builds on
  ADR 0180 (the chat), ADR 0179 (the read-only catalogue), ADR 0154 (LP5: drawings' anchors in data space, their
  alerts), ADR 0039 (the translate's checks) and ADR 0176 (`app.db`'s schema version).

## Context
Until XY10 the chat only read. Track C's next step lets Claude propose a change on the chart and elsewhere, while
the phase's rule holds: Claude never acts alone. A proposal is a card that the user applies, and each Apply is one
undo step that says what it changed. The round's named risk is a proposal that reads well and is wrong.

## What was checked first
- **The SDK** (`anthropic` 2.14.0, installed). A proposal tool is an ordinary client tool: the round ends on
  `tool_use`, the backend answers it with a `tool_result` in the next user turn, and nothing in the stream differs
  from a read tool. Only its result's content differs: a fixed text, never Claude's own input.
- **History stays append-only.** The cards' states (applied, dismissed, undone) are never written into the
  messages already sent. The next question carries them in its own turn (`<cards>`).
- **Old conversations.** The tools list grows by six, and the system prompt of a conversation stays frozen, so the
  proposal rules live in the tools' descriptions too. A conversation begun before XY10 continues with the longer
  list: its earlier messages are sent unchanged, with `thinking.block_binding.prefix_mismatch_behavior:
  "drop_block"`. Offline, a test checks the request (`test_a_conversation_from_before_goes_on_with_the_new_tools`).
  What the API does with the thinking blocks bound to the old tools (drops them, no 400) is seen only on a live
  call. The XY8 demo already exercises `drop_block` there.

## Decision
- **Six tools, the chat's only** (`app/assistant/proposals.py`): `propose_drawing`, `propose_indicator`,
  `propose_alert`, `propose_screen`, `propose_strategy`, `propose_page`. They are not in the catalogue, so the MCP
  server lists the same fourteen read tools (a test). Each input has `reason` (one line, the question's language)
  and `basis` (up to six numbers, each with a label and the tool it came from).
- **Checked by the screen's own models.** Each kind is checked as the screen checks it:
  - **drawing:** a closed list of types. The `Drawing` model, with `author: "claude"` and a dashed line. Each
    anchor must be a real bar's open of the chart's own interval (a week's, not a day mid-week; read from the
    cache, `get_bars`). A `YYYY-MM-DD` names a daily-or-longer bar, and epoch seconds the bar they fall in.
  - **indicator:** the registry (`get_spec`, `resolve_params`). Past twenty on the chart, per the screen's
    context, it is refused.
  - **alert:** price, indicator and % move only, through `AlertIn` and the alert service's own `check` (create's
    checks, storing nothing). No watcher (XY11's gate), no follow-up, no channel: `telegram` stays null.
  - **screen:** `ScreenFilters`, the screener's `check` and at least one row.
  - **strategy:** rules only (no Python), `DraftRules.strategy` and the translate's `check_run` (taken out of
    `_accept` with its behaviour unchanged).
  - **page:** a view, or a learn page whose section exists.

  An unexpected failure refuses that card only, and the answer goes on.
- **Evidence is checked, not claimed.** A basis number keeps its tool only when that tool was called in the
  conversation and one of its answers holds the number, to the decimals Claude wrote. Otherwise the card says "not
  from a tool".
- **Limits** (answers 6 and 8): five proposal calls an answer, counted apart from the eight reads. A refused
  proposal shows as a grey card with its reason, and Claude is told to fix it once. A second refusal of the same
  tool says not to try again, and a third is refused without a check.
- **The stream:** a new `proposal` event whose data is the card (`ChatProposal`, in `ChatEvents` and the OpenAPI
  document), and a `ChatPart` of kind `proposal`. The card's state is kept in the conversation's `display` JSON:
  `PUT /assistant/conversations/{id}/proposals/{card}`. That route is refused while an answer of that conversation
  streams, because the answer's save at the end would overwrite it; the page sends the state again after the
  answer ends. No table, column or index changes, so `app.db` stays at schema version 2 (no migration, AB3).
- **Apply, in the frontend** (`frontend/src/chat/proposals.ts`), goes through the stores and endpoints the screen
  uses: `drawingStore.add`, `addIndicator` (the card's parameters over the registry's, not my default's), the
  alerts' `create`, the screener's draft, the Strategy tab's store, the views and the learn drawer. There is no
  second write path. Each Apply is one step of its own in `historyStore` (`pushStep`), never merged with the
  change before or after it. An `action` step covers what the history did not hold before: an alert (Undo
  deletes it, Redo creates it again), the screener's rows, and the strategy with the chart's symbol and interval
  it opened on. A step's `hooks` set the card back to proposed on Undo and to applied on Redo. The toast says
  "Applied: …" with Undo, which undoes the step only while it is the last.
- **Marking** (answer 3): `Drawing.author` is left out of the JSON when it is null, so every stored document and
  fixture is written byte for byte as before (a snapshot test). A drawing of Claude's is dashed and has a "Claude"
  tag. The trash menu's **Remove N Claude drawings…** removes them on this symbol, through LP5's removal and its
  alerts. Its Undo puts back only what it took.
- **Another symbol** (answer 4): a drawing's card offers **Open <symbol>**, a plain switch that is its own step.
  Apply follows once the symbol is on the chart. An alert needs no switch. A page shows **Open** and is not a step
  (answer 11). The screener's draft moves from the page's state to a small store (`screenerDraftStore`), so a
  proposal can load rows and Undo can put the last ones back. Rows loaded from outside stop the run of the rows
  before them.

## Consequences
- What Claude proposes is checked by the same code the user's own input meets. A refused card says why, and the
  number a card rests on shows where it came from.
- The chat now writes through the user's Apply only. The tools themselves write nothing (`app.db` unchanged by
  every proposal's check, a test), and no key reaches a card: Claude is told a fixed text, never its own input
  back.
- The screener's rows survive switching away from the Screener within the session (they live in the store).
- XY11 builds on this for watchers and paper agents, through their own gates.
