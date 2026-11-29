# ADR 0043 — The Research area and Ideas (C3)

- Status: Accepted (2026-11-28)

## Context
C3 of `docs/PHASE4_PLAN.md`: in the Strategy tab, a goal in free text and a list of Ideas, each with its rules in
words, its results on the held-out last 30 % of the history, its risks and how many variations were tried. The rule
that cannot be bypassed: every idea is tested on past data only, without lookahead, and the count of ideas tried is
shown. The user's answers before C3 (2026-11-28): Claude sees in-sample results only; every idea is saved at once
(and counted, failed and deleted ones too); ideas are rules only and may be new strategies, not only variations of
the one in the tab; Research deeper runs on the in-sample bars only; 3, 4 or 5 ideas a request (3 by default); a
fixed 70/30 split of the bars, its dates shown; an idea's words in the goal's language, metric names in English; the
count grouped by goal and symbol, across sessions.

## Decision
- **The split** (`app/backtest/holdout.py`): of the bars from the first bar traded (the request's `start`, else the
  first bar) to the last (`until`, else the last), the first 70 % are in-sample and the rest out-of-sample, the split
  moved on to the first bar of a new day so each side holds whole days (minute bars); each side needs two bars.
  - The **in-sample run** loads the bars up to the day before the split (`until`), so no later bar reaches it, and
    finds its first bar by time (each load keeps its newest 20,000 bars; 250,000 since ADR 0053). It equals a
    backtest of those days. Adjusted prices still carry the dividends paid later, as any adjusted history does: a
    constant factor per dividend, so returns are unchanged and absolute price levels shift.
  - The **out-of-sample run** trades from the split on the whole history, its indicators warmed up on the bars before
    it (a value at bar t uses bars up to t only). It equals a backtest from that `start`.
  - Buy-and-hold over each side, at the same cost.
- **`POST /api/ideas/propose`** (`app/api/ideas.py`, `app/assistant/ideas.py`): one Claude call with structured output
  (a list of ideas: name, summary, why, risks and the rules as C1 writes them) and adaptive thinking at the effort
  chosen in the tab. The system prompt is a short intro plus the rules part of C1's guide (the strategy model, the
  profiles, the indicators), cached by the API.
  - **Sent:** the goal (as written), the number of ideas, the profile and decision interval, the count of
    in-sample bars, buy-and-hold's in-sample metrics, and, when the user keeps it ticked, the strategy in the tab with
    its in-sample metrics.
  - **Never sent:** the symbol, any date, any bar, anything out-of-sample, and the strategy's description or file
    name (either may name the market). Claude may know from its training how a
    market moved after a date; not naming the market or the dates keeps that knowledge out of the ideas as far as
    the app can (the user's goal is sent as written, so it can still name them).
  - **Checks:** every idea's rules are validated as a strategy of the request's profile and run in sample; a wrong
    count or a failing idea sends the whole answer back once with the errors (the repair round of C1, now shared:
    `claude.checked`). The errors are the app's own (an unknown indicator, a parameter out of range), with the
    symbol and any date replaced, never out-of-sample numbers. After the repair, an idea that still fails, for any
    reason, is saved as failed with its error; the first answer's ideas that the corrected one dropped are saved
    hidden, and counted. At most 5 ideas an answer.
  - **Warnings** by a fixed template from the numbers: fewer than 5 out-of-sample trades; out of sample less than half
    the in-sample net annual return; out of sample below buy-and-hold's (no CAGR: a ruin, or a gain beyond any
    number, told apart by the total return).
- **Saved and counted** (`DocumentStore("ideas")`): every idea of an answer is saved at once (failed ones too), with
  the goal, symbol, interval, settings, split, rules, results, warnings and the model that proposed it. `GET
  /api/ideas` lists them, the newest request first and each in Claude's order, with **tried**: the number of ideas
  saved for the same goal (ignoring case and spacing) on the same symbol, hidden ones included. `DELETE
  /api/ideas/{id}` hides an idea: it stays stored and counted.
- **In the tab** (`ResearchArea`, `IdeaCard`): a goal box, the model and effort, 3 to 5 ideas, "From <the strategy in
  the tab>" (ticked by default), Propose ideas (at the backtest's capital and cost, now kept in the tab's store), what
  the answer cost; each card shows the words, the rules, two
  tables (in sample, out of sample: the strategy against buy-and-hold, five rows) with their dates and bar counts,
  the warnings, the count tried, and Show on chart (the idea in the tab over its whole range, signals on), Research
  deeper (in sample) (the idea in the tab with `until` the split's previous day: the backtest and C2's research then
  see in-sample bars only) and Delete idea (asked first).
- **Shared on the way:** `hold()` takes the years from the bars (the same numbers); `source_of()` loads a symbol's
  decision bars and their indicator source without a strategy; the results table is one component (`MetricsTable`).

## Consequences
- + Claude's ideas are judged on bars it never saw, against buy-and-hold, with the count of ideas tried in view.
- + The count is the input B4's Deflated Sharpe needs; B4's walk-forward replaces the single split.
- − One split: an idea can pass or fail it by luck of where the split falls; the warnings and the count say so.
- − Repeated requests on the same goal and symbol still let the user pick, by eye, the idea that did best out of
  sample: the out-of-sample bars then stop being unseen. The count of ideas tried is the guard (and B4's correction).
- − Claude's training may include the out-of-sample years; hiding the market and the dates reduces this, not removes
  it.
- − A request takes Claude's answer (tens of seconds at high effort) plus two runs an idea (about a second on daily
  bars).
