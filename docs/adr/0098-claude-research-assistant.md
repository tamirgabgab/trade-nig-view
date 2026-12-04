# ADR 0098 — Claude as a research assistant: a ticket's Why, a profile's review, and a guard on every call

- Status: Accepted (2026-12-04)

## Context
AG7 (`docs/PHASE5_PLAN.md`): Claude explains each recommendation in words, and reviews a profile's paper records
periodically, its hypotheses becoming Ideas (C3) walked forward and counted. The rules: Claude only explains and
reviews (it changes no running agent, account, saved model or ticket; no "Claude as the trader"), never sees the
holdout (ADR 0043), a key or `.env`, and no existing number moves. With Claude off (no `ANTHROPIC_API_KEY`)
everything works as before. No new dependency. The user's answers 100 to 117 (PHASE5_PLAN "before AG7") fix the
choices below.

## Decision
- **A guard in every call** (`claude.guard`, from `claude.call`, so C1 to C3 and B7b too, answer 114): what a call
  sends (the system prompt and every turn) is read first; a key (every `SecretStr` of `Settings`, the client's own
  key, any `sk-ant-…`) or the path of the app's `.env`, and in AG7's calls (facts the app built, no user text) also
  any `.env` path or a JSON key naming the holdout, stops it with `ClaudeGuardError` (500 `claude_guard`), which
  names what it found but never the value; nothing is sent. (A user's strategy may say "read from .env".)
- **Placeholders** (`app.assistant.why.check_placeholders`, answers 100 and 111): Claude writes every number as the
  name of a fact in braces (`{p_up}`), never a digit, not even in a word. An unknown name or a stray digit sends the
  answer back once (`claude.checked`), then refuses it (422). So a text holds no number its facts do not. The app
  fills in the value: the Agents view with the card's own formatters (a Why), the backend by the name's unit
  (`_pct`, `_bps`; a review).
- **A ticket's Why** (`POST /api/recommendations/{profile}/why`, answers 101 to 103): on **Explain**, the ticket's
  facts as the card shows them (action, order, exits, size, held position, forecast, expected value, regime,
  volatility percentile, news, the out-of-sample evidence) and the calibration line's forward and earlier Brier
  scores when shown; never the symbol, its name, a date or time, the holdout's return or the meta-label filter's line
  (its last refit learnt from the holdout's trades). A closed bar's is kept by its ticket (the board's model, the
  symbol, the bar and the action; `DocumentStore("explanations")`): read again for free (`GET …/why`, shown with
  the day it was made); Explain again with other facts makes it again. A provisional bar's is not kept.
- **A profile's review** (`POST /api/reviews/{profile}`, `GET /api/reviews?profile=`; answers 104 to 107, 110,
  112, 113, 115 to 117): on demand ("Last review N days ago"), since the previous review (the first: since each record started), Claude Opus
  5.5 at medium effort by default. Sent (`app.api.reviews.review_facts`), each record and each symbol a letter
  (`rec_a_…`, `sym_b_…`): the profile's forward records (its live account, the portfolios that hold its models, its
  forward paper agents): kind, status, return and buy-and-hold's, the drawdown, since the previous review the return,
  trades and wins, and what AG5 measured forward (the band's state, the forward and excess Deflated Sharpe from their
  thresholds, the last rolling Sharpe, the record's own MinTRL, the trades' hit rate and average win and loss, the
  calibration) with each symbol's trades, hits and net; AG3's last report (the differences by reason, the
  unexplained, the slippage measured against assumed by fill kind); the stored board's tickets (action, regime,
  volatility percentile, P(up), expected value); the board's forward calibration; and the earlier hypotheses' names
  and rules. Never: a symbol, a record's name, a date, the holdout, a model's Sharpe, the band's percentiles or the
  months left. The answer: a summary, up to five observations (what no rule can test), and one to three hypotheses,
  each a name (no digit), why, and C1's rules on the profile.
- **A hypothesis** (answers 108 to 110): checked as a leaderboard family (`leaderboard.family_of`: the profile, a HAR
  forecast, a number to tune, a new name, every point valid), saved as an Idea (`source="review"`, goal "Review:
  <Profile>") and added to the profile's families (`add_families`); then the profile's last run is resumed at once
  (`Jobs.walk`), or queued and resumed when the run going on ends (one at a time, in order; one that fails to start
  is logged and skipped; Stop on a leaderboard drops the queue, Run walks it later; nothing queued starts after
  shutdown). Its configurations are recorded under `leaderboard:<profile>` like any family's, so every row of
  the profile is deflated by them. Its status is read from the last run: walked (its best side's median Deflated
  Sharpe, beat and scored, out of sample only), walking, waiting, stopped (Run walks it) or needs a run.
- **The UI**: a **Why** section on each ticket (**Explain**, or the kept text; "Claude is off: …" without a key), and
  a fourth Agents tab, **Reviews** (profile, model, effort, **Review now**, the reviews with their letters' legend).

## Consequences
- The leaderboard's `start_run` and `run_job` are unchanged; `Jobs` gained a queue and a resume hook, and
  `propose_families` shares `family_of` and `add_families` with the review.
- A review with no forward record and no board still runs, on what there is; Claude is told a missing fact is
  unknown.
- The placeholder rule makes Claude's prose plainer ("{rec_a_sessions} sessions"), and a symbol is "symbol A" in
  Claude's words; the legend under the review maps the letters.
- A hypothesis is a trial: proposing three costs every row of the profile a little Deflated Sharpe, by design.
