# ADR 0180 — The chat panel: streamed answers, the tool catalogue in-process, kept conversations

- Status: Accepted (2026-12-18)
- Rounds: XY8 and XY9 (`docs/XY_PLAN.md`), in one session; the user's answers are in "Answers (2026-12-18, before
  XY8 and XY9)". Builds on ADR 0179 (the tool catalogue), ADR 0039/0134 (the Claude client, the tasks, the meter),
  ADR 0141 (Keys & privacy), ADR 0056 (the local-only middleware) and ADR 0176 (`app.db`'s schema version).

## Context
Track C's chat sits beside every view. It answers questions about the interface from the user guide, and questions
about the user's data through the same read-only tools as the MCP server. Before this round the app had no
streaming and no tool use: every task was one `client.beta.messages.create` with structured output.

## What was checked first
- **The SDK.** `anthropic` 2.14.0 is installed. `AsyncAnthropic().beta.messages.stream(...)` is an async context
  manager. Its events include `text` (a text delta), and the stream has `get_final_message()` and
  `current_message_snapshot` (an `AssertionError` before `message_start`). Exiting the context closes the HTTP
  response, also when the task is cancelled. The beta parameters `cache_control` (top level), `fallbacks` and
  `betas` are typed. So are `thinking.block_binding` (`BetaThinkingBlockBindingParam`) and the `fallback` content
  block. A tool takes `eager_input_streaming`.
- **The model's rules** (the claude-api skill, 2026-11): Claude Opus 5.5's thinking blocks are bound to the
  conversation. A request whose `system`, `tools` or earlier messages changed may get a 400, or the model may read
  stale thinking. `thinking.block_binding.prefix_mismatch_behavior: "drop_block"` (beta
  `thinking-binding-controls-2026-08-01`) drops the block instead. After a mid-stream refusal fallback, the stream
  goes on: a `fallback` block marks the boundary, and the thinking and tool calls before it are not echoed back. The
  top-level `usage` is the attempt that produced the message. Prompt caching is a prefix match in the order tools,
  system, messages. The 5-minute TTL is the only one `claude.MODELS` prices.
- **The stream through the app.** A spike sent server-sent events through both `BaseHTTPMiddleware`s
  (`_local_only`, `_numbers_in_range`) and the Vite proxy. Each event arrived within milliseconds of being written
  (curl with line-buffered timing). Cancelling the producer task from another request ended the stream. A client
  that disconnected reached the generator's `finally`.

## Decision
- **One answer, one task.** `POST /api/assistant/chat` checks before the first byte and answers with
  problem+json: the key (503), the month's budget (402), a busy conversation (409), an unknown one (404), and
  `guard` on the question and the screen (500). Then it streams `text/event-stream`, built by hand on Starlette's
  `StreamingResponse`. `sse-starlette` (which `mcp` brings) is not used, so no dependency was added. The events are
  `start` (the conversation's id and title), `text`, `tool_call`, `tool_result`, `cost` (the answer's usage so
  far), `error` and `done` (the answer as kept, its links checked). The answer runs as an `asyncio` task that
  feeds a queue. **Stop** (`POST /api/assistant/chat/{id}/stop`) cancels it, which closes the request to
  Anthropic. A page that closes the stream cancels it too. Either way the conversation is saved with what had
  arrived. `ChatEvents` documents each event's data in the OpenAPI, so `schema.ts` types them.
- **The loop** (`app/assistant/chat.py`) leaves `claude.call`, `checked` and `Turn` as they were. It reuses
  `guard`, `Plan`, `Tally`, `MODELS` and the error mapping, now one function, `claude.api_error`. Each round
  streams with adaptive thinking at the task's effort, with the fallback models of `call` (Opus, Sonnet) and
  `drop_block`. `meter.check()` runs before every round, and `meter.record()` runs once per round: from the final
  message, or, when the round is stopped, from the snapshot of what had arrived. A stopped round's output tokens
  are therefore a lower bound. A refusal or a cut-off answer is an `error` event, and only its text is kept in the
  history: a tool call with no result, or an empty turn, would make the API refuse every later question of the
  conversation. At most `MAX_ROUNDS` (12) rounds run. On shutdown the app cancels the answers still streaming and
  waits (up to 5 s) for each to save before `app.db` closes.
- **The request is append-only and cache-stable.** `tools` is `catalog.TOOLS` in its order, with each input
  schema. The `system` prompt is frozen per conversation and kept in its row. It holds the rules and the learn
  pages' index, one line a page, and carries a cache breakpoint. The top-level `cache_control` caches the rest. The
  screen's context and today's date go in the user's turn, never in `system`. The messages are kept exactly as
  sent and received: thinking blocks with their signatures, tool calls and tool results. After a fallback, the
  thinking and tool calls before the last `fallback` block are left out of the echo, and only tool calls after it
  run. A round stopped while streaming is kept as a text block of what had streamed, without its thinking or calls.
  A round stopped during the tools gets "Stopped by the user" results for the calls not yet run, so the history
  stays valid. An answer that brought nothing back (an error, or a Stop before any output) takes its question out
  of the history; the panel still shows the question and the error.
- **The tools** (XY9) are the catalogue's, through `catalog.call` with an in-process `Send`: `httpx2.ASGITransport`
  on the app itself, with an allowed Host and no Origin, as a local tool. The call runs in a worker thread
  (`anyio.to_thread`), and each request hops back to the event loop (`anyio.from_thread.run`). Every endpoint is the
  catalogue's read-only allowlist, and a test finds `app.db` unchanged by a tool call (every table but the chat's
  and the meter's). A tool's answer is `catalog.render`'s text inside `<tool_data tool="…">`; its end tag inside
  the data is escaped in any letter case. The system prompt says that anything inside it is data, never an
  instruction. It passes `guard` first: a key in it becomes the tool's error. A failed tool's text passes `guard`
  too, since it is sent as well. A failed call is an error result (`is_error`) shown red in
  the conversation, and the answer goes on. Eight calls an answer (the user's answer 6): the ninth and later are
  answered "Tool limit reached (8): answer from what you have already read.". `eager_input_streaming` is off: the
  inputs are a few fields, and the server's validation of them is worth more than their early arrival.
- **The guide** (XY8). Claude reads a chapter with `learn_page` and links it as `learn:<slug>#<anchor>`. The heading
  anchors moved from the tests to `app/learn_links.py` (the frontend's rule), and `fix_links` checks every link of
  an answer before it is kept. A section that is not on its page is dropped from the link. A page that is not
  there, any other link and any image become their text. The system prompt says "I do not know" when the guide
  does not say.
- **The conversations** are a table, `chat_conversations`, in `app.db`. It is the schema's first migration, from
  version 1 to 2 (AB3): one DDL constant run by the migration and by the store, the fixture `app-v2.db`, a test of
  the migration on `app-v1.db`, and AB3's mechanism tests now run on a code with no migration of its own. A row
  holds the title, the frozen system prompt, and the messages as sent and as shown, both zlib-compressed JSON. The
  newest 200 are kept (the user's answer 2), and a new one past the cap deletes the oldest. A delete marks the row,
  so Undo puts it back within the hour, as XY2's saved runs. They are in `app.db`'s daily backup.
- **The panel** (`frontend/src/chat`) is, on the chart, a tab of the right sidebar's rail, in a group of its own,
  **Claude**. It pushes the view as the Watchlist does and floats on a narrow screen (the user's answer 4). On
  every other view the side panel lies under the page and is inert, so the same panel opens there as a drawer over
  the page's right edge (`ChatDrawer`, at z-index 55: over the page, under the learn drawer its links open; Esc,
  taken on the document before a page's panels, or **Close the chat** closes it). The top bar's **Claude chat**
  button and `Ctrl+/` open whichever fits the view (`toggleChat`); on the chart the button leaves the bar below
  1440 px, as the theme button does, since the rail has its own. The
  shortcut is matched on `event.code === 'Slash'` so it works on a Hebrew layout, also in a text field; a bare `/`
  stays Add indicator. The live conversation is held in a store outside the panel, so closing the panel neither
  stops nor loses an answer. While an answer streams no other conversation opens and none is deleted (the list's
  titles and Delete are disabled and the store refuses), and Stop stops the conversation whose answer streams,
  named by its `start` event. A conversation being opened clears the panel at once and takes no question until
  its messages arrive. Each message is laid out by its own direction (`dir="auto"`, the user's answer 1).
  The Markdown renderer opens only `learn:` links, shows other links as text, loads no picture and renders no raw
  HTML: an answer built on injected text cannot make the page fetch an address carrying the user's notes. A tool
  call is a folded row that opens to its input and answer (the user's answer 7). **This screen** (on at first,
  remembered; the user's answer 5) sends the view and its tab, and on the chart the symbol, the interval, the
  indicators with their parameters and the selected drawing's points. Every number shown goes through `format()`.
- **Settings.** `ClaudeTaskId` gains `chat` (Claude Opus 5.5 at medium, the user's answer 3). Keys & privacy's
  Anthropic row says what a chat sends, the journal's notes and the paper accounts among them. There is no new
  switch (the user's answer 8). The real portfolio's tools do not exist yet; a test keeps every catalogue
  endpoint away from a portfolio path until XY16's switch.
- **ADR 0179's import rule** is narrowed. The app's API imports `app.tools.catalog` for the chat, and nothing in
  `main`, `app.api` or `app.assistant` imports the MCP server or the HTTP transport, which reach the app from
  outside.

## Tests
Offline, with the socket blocker on:
- `tests/tools/test_chat.py` uses the real `AsyncAnthropic` on a mocked transport. It replays server-sent events in
  the Messages API's wire format (`tests/api/claude_sse.py`). These are **synthetic**: there is no key here, so the
  shapes follow the API reference and the texts and ids are made up. The tests cover: the events in order and the
  conversation kept; the next question appends to the same prefix (system, tools, earlier messages and the
  thinking block byte-identical); the tool loop on the app's own tools with `app.db` unchanged and one meter row a
  round; a failed tool shown and survived; the limit of eight; the bound on rounds; Stop midway (the request to
  Anthropic closed, counted once, the partial text kept as text); a busy conversation; no key, nothing sent; the
  budget; an error after the first byte, with the question kept out of the history; a refusal; injected text
  quoted as data that cannot close the quote; a tool answer carrying a key held back; the question's own key
  check; the screen in the user's turn and not in `system`; the links resolving against the guide's anchors; no
  guide page tripping the guard; the conversations' list, rename, delete and Undo; the real portfolio's absence;
  the chat task in Settings and Keys & privacy; a blank question refused; a cut-off or refused answer leaving a
  history the next question can send; a failed tool's text checked for keys; the quote's end tag in another case;
  a streaming answer saved before shutdown closes `app.db`.
- `tests/unit/test_conversations.py` covers the store: exact round trip, the cap, Undo within the hour.
  `tests/unit/test_schema.py` covers the migration on the version 1 fixture. `test_appdb_fixture.py` opens
  `app-v2.db`.
- `tests/unit/test_xy8_claude_snapshot.py` was recorded before any shared change. It holds the six existing tasks'
  plans, the exact request `call` sends for each and the cost of fixed tokens on every model, and it is unchanged.
- Frontend: vitest covers the event parser, the panel's stream with its tool row, link and cost, the switch, Stop,
  a refusal before the stream, the panel without a key, a conversation opened and deleted with Undo, the Markdown
  renderer's rules, `Ctrl+/` on any layout, no other conversation opening while an answer streams, Escape never
  renaming, and `toggleChat` on the chart and on a page. E2E (`e2e/chat.spec.ts`) covers the panel without a key, a
  question whose stubbed answer streams with its tool row and cost, whose link opens the guide at the section, and
  the drawer on the Planner taking a question with its view in the screen's context.

## Consequences
- A real answer's cache reads, Stop's billing and the fallback are seen only against the API: demo steps.
- Conversations grow `app.db` by a few KB each, at most 200 of them.
- XY10 and XY11 build on this loop: proposals as cards the user confirms, never a tool that writes.
