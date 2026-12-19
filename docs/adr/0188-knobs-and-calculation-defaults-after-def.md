# ADR 0188 — Knobs and calculation defaults added after DEF

- Status: Accepted (2026-12-18)
- Rounds: DEF12 and DEF13 (`docs/DEF_PLAN.md`). The user's answers are in its "Answers (2026-12-18, before DEF12
  and DEF13)" section. Builds on ADR 0120 (the settings document), ADR 0180 and 0185 (the chat), ADR 0186 (SA1's
  additions) and the runs of Relations, Ranking and the research agent (QB, NT7).

## Context
Phases after DEF added constants a user may want to change: the chat's limits, SA1's recent symbols, volume profile
and `.ics` export, the background threads' wait, and a few calculation thresholds (seasonality, relations, the
agent's search space, the board's bins). Every default stays today's value: with the document untouched, no number
moves and no stored run goes stale.

## Decision
- **One field per constant in the settings document**, with today's value as its default and a range. The module
  constant stays as the function's default argument, so callers outside the API and the tests keep it. A test checks
  that each default equals its constant (`test_def13_settings.py`).
- **DEF12, display and behaviour.**
  - Settings › Claude: tool calls (8, 1–20) and proposals (5, 1–10) an answer, research runs a day (10, 0–50), and
    conversations kept (200, 20–1,000). When the kept number is lowered, the oldest go at the next new conversation,
    and a line under the field says how many.
  - Indicators & drawings: recent symbols in search (10, 0–20). 0 hides the list and records nothing.
  - Chart › Volume profile: rows (24, 8–100), value area (70%, 50–95%) and the visible range's width (25%,
    10–50%). A fixed-range drawing carries its own `rows` and `value_area_pct` props. The props are left out when
    unset, so old drawing documents stay byte-identical. Settings never move an existing drawing.
  - Market data: one wait between the background checks (15 min, 5–60), read before each wait by Relations,
    Ranking and the agent's nightly run. A failed read waits 15 minutes and keeps the thread (`background_seconds`).
  - Dates: a timed `.ics` event's length (30 min, 5–240). An **Export ahead** choice next to the button (3, 6, 12 or
    24 months) is kept as a setting.
- **DEF13, Settings › Quant.**
  - Seasonality: a cell's fewest days (30, 10–200), the turn-of-month days (3, 1–5) and its own Holm level (0.05,
    0.001–0.2). The frontend sends them as query parameters (the server defaults to the live settings), and the
    response echoes the values used, so the marks follow the response, never a setting changed since.
  - Relations: a break's fewest rows (126, 63–504, at most the break history; the two fields move together in the
    form), a factor regression's fewest days (60, 30–504) and the significant |t| (2.0, 1–4). The response carries
    `significant`, so the card reads it. A break's fewest rows enters the run key, so a change makes the stored run
    stale; the factor exposure is computed per request, so its two fields apply at the card's next load.
  - The research agent: conditions a candidate at most (3, 1–4) and the pairs' share (60%, 0–100%). Sizes up to 3
    are listed and drawn. Fours, too many to list (1.58 M of 80 atoms), are drawn by rejection, up to 50 tries a
    wanted one, and none come from a space with fewer than four groups. At the defaults the candidate list is
    identical to before (a test).
  - The board's calibration bins (10, 5–20), in the Ranking run's key.
- **Not included** (the user's answers): Storage's limits and the ETF lab's borrow rate.
- **No `app.db` schema change.** The settings document is one JSON value.

## Consequences
- A changed field that moves a stored run's result (a break's fewest rows, the board's bins) changes the run's key, so the stored Relations or Ranking run reads as stale until it
  runs again. Nothing is migrated.
- The ADR number is 0188 because XY11b, another session's round, took 0187 the same day.
