# ADR 0039 — Claude turns a described strategy into rules (C1)

- Status: Accepted (2026-11-28)

## Context
The user wants to write a strategy in words in the Strategy tab and get rules the app can run
(`docs/PHASE4_PLAN.md`, C1). Before C0 the user chose (2026-11-28): the official `anthropic` SDK; the model chosen
in the tab (Claude Opus 5.5 by default, Claude Sonnet 5.5 or Claude Haiku 5.5); the key in `.env`; Claude answers in
the language the user wrote in; nothing runs before the user confirms; a Python file is saved only after an explicit
confirmation (it runs without a sandbox). Before C1 the user chose: a rejected answer is sent back once
automatically; a correction continues the conversation; the effort is chosen in the tab; the tab shows the tokens and
an estimated cost.

## Decision
- **The call** (`app/assistant/translate.py`, `anthropic` 2.14): one Messages API request per answer, through the
  beta endpoint for the refusal fallback: adaptive thinking, `output_config.effort` (low, medium or high, from the
  tab), structured output in the shape of `Draft` (`output_config.format`, the schema from the SDK's
  `transform_schema`), `max_tokens` 16,000 (non-streaming), and for Opus and Sonnet the server-side fallback
  (`server-side-fallback-2026-07-01`, `fallbacks: "default"`): when a model's safety check declines, the API answers
  with another model. Haiku has no such fallback; a refusal is shown.
- **What is sent:** a system prompt in one cached block (`app/assistant/prompt.py`: the strategy model, the
  profiles, the indicator catalog with defaults and ranges, the Python contract as `python_loader` states it, the
  universe's symbols), the conversation so far (cached too: a correction reads it back at the cache price), and the
  user's text with its context (today, the chart's symbol and interval, the profile chosen). No bars, no keys, no
  saved strategies.
- **The schema Claude fills:** `Draft` = what it understood, its assumptions and open questions (in the user's
  language), a name, exactly one of `rules` and `python`, and the run (symbol, decision interval, first and last
  dates; null keeps the chart's). `rules` is the strategy model with each indicator's parameters as name and value
  pairs: structured output allows no free-form object, so a `dict` field would always come back empty.
- **The checks:** the answer is parsed (`Draft`), turned into a `RulesStrategy` (every rule of ADR 0036 and 0038),
  and its run checked (a symbol of the universe, a decision interval of the profile, start before end); a Python file
  is parsed (`ast`), never run. A failing answer is sent back once with the error ("the app rejected this answer");
  a second failure is shown. Refusals (`stop_reason: refusal`) and cut-off answers (`max_tokens`) are shown too.
- **The key:** `ANTHROPIC_API_KEY` in `.env` (`Settings.anthropic_api_key`, a `SecretStr`; empty = none). The client
  is built at start-up only when it is set (the SDK is imported only then and when a call is made: it adds about a
  second to the app's start); without it `GET /api/assistant` says `enabled: false` and the tab says
  how to turn it on. The key travels only in the SDK's `Authorization` header: never in a response, a log or the
  frontend (tested on the SDK's own debug log).
- **Errors** as problem+json: no key 503 `claude_not_configured`; key refused 502 `claude_key_rejected`; rate limit
  429 `claude_rate_limited`; other API errors and the network 502 `claude_unavailable`; declined, cut off or failed
  twice 422 `claude_answer`.
- **The conversation** lives in the open tab: each answer returns the history (the user turns with their context and
  Claude's accepted answers), sent back with a correction; switching the model or effort mid-conversation is allowed.
- **Cost:** each answer returns its tokens (input, output with thinking, cache reads and writes, both calls when one
  was sent back) and an estimate from the list prices in the code; the bill is Anthropic's.
- **In the tab:** "Describe a strategy" (the text, the model, the effort, Translate / Send correction / Start
  over). The answer shows what Claude understood, its assumptions and questions, the rules as text and the run;
  "Use this strategy" puts it in the tab as "From Claude", switches the chart to the run's symbol and interval and
  fills the backtest's From and To dates (new fields; the dates belong to the strategy they came with, so another
  strategy starts without them). Nothing runs until the user presses Run backtest.
- **A Python file** (when rules cannot express the strategy) is shown in full with its file name; "Save to
  strategies/" is enabled only after "I have read this code" and calls `POST /api/strategies/python` with
  `confirmed: true`, which writes a new file (never replaces one, 409) after a syntax check; the file-name rule
  and the syntax check live in `python_loader`, which applies them itself. The saved file enters the tab as that
  Python file, with Claude's profile and run. The file is run only when the user chooses it, with the lookahead check
  of ADR 0036.
- **Tests:** the real SDK client on a mocked transport (`httpx2.MockTransport`): what is sent (model, effort, schema,
  cached system blocks, the fallback for Opus and Sonnet only, the key in its header only), the answer checked and
  priced, a rejected answer sent back once, two rejections, a correction, a refusal, a cut-off answer, API errors,
  the key absent from the debug log, a Python proposal saved only when confirmed. Unit tests on the prompt and the
  schema (no keyword structured output rejects; parameters as an array). Vitest on the tab; an E2E with the answer
  stubbed in the browser and the backtest real.

## Consequences
- + A strategy can be written in Hebrew or English and run after the user reads the rules.
- + Every answer passes the same checks as a strategy built in the editor; Claude cannot bypass the no-lookahead
  rules, which live in the strategy model and the engine.
- − Each Translate costs money (cents on Opus or Sonnet, a fraction of a cent on Haiku); the tab shows the estimate.
- − The schema has not been sent to the real API in a test (tests make no network calls): the first real request is
  the check that the API accepts it.
- − The conversation is lost on a reload (kept in the tab only, as chosen).
