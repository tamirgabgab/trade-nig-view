# ADR 0157 — Phase QB's review and close (QB9)

- Status: Accepted
- Date: 2026-12-12
- Round: QB9, the close of Phase QB ([QB_PLAN.md](../QB_PLAN.md), [QB_REVIEW.md](../QB_REVIEW.md))

## Context

QB9 read every Phase QB round built (QB1 to QB6 and QB8; QB7 stays Deferred) against the plan's answers and ADRs
0142 to 0149, 0152 and 0155: five readers, every finding reproduced. Before QB9 the user answered (QB_PLAN,
"Answers (2026-12-12, before QB9)"): a finding that would change a number the app shows is recorded and moved to a
follow-up round, QB10, not fixed here; the learn pages carry the studies' numbers, each with its source; the guide
gets an entry section at the head of Research; the combined demo replaces the rounds' paths; QB6's pages take the QB
template, enforced by a test; QB4 gets its own learn page.

## Decision

- **No number the app shows changed in QB9.** The findings that change none (QB-1 to QB-25 in QB_REVIEW) were fixed,
  each with a test that failed before it where the code changed. QB-1 is the safety fix: a paper account now refuses
  a short gated by the s-score in a filter or an order base, not only in the short entry.
- **The findings that would change a number (QB-D1 to QB-D27) wait for QB10.** Each was reproduced on the QB9 code.
  Where the text around one was false, the text was corrected now (the spread's label says gross, the backfill's
  timing, η = 0, bars against days on an intraday plan), so the screen does not claim what the number is not. The
  numbers themselves stay until the user decides, item by item, in QB10. The medium ones first: the ranking's
  spread (D1), the flat cost (D2), the past members' share (D3), the skills' Settings › Quant (D4), the relations
  residuals' window (D6), the 95% rule (D7), the members' re-read (D8), the factor card's 404 (D9), the benchmark's
  exact-time alignment (D11, which a golden test pins), TA35 on adjusted closes (D17), the shorting walks past zero
  (D18), the screen's deflated Sharpe variance (D19) and the board on an unfinished bar (D25).
- **QB-26** (the Residuals tab fits every stock on each request, no cache) is deferred to QB10 with them: a cache
  that keeps the output bit-identical needs a stored run keyed by the bars.
- **The learn pages of Phase QB** (18, `test_learn_pages.QB_PAGES`) share one template, in order: What it answers,
  Formula, Defaults, Worked example, How to read it, Evidence, Decay, Limits, Where it comes from. Every research
  number is in QB_REVIEW's evidence ledger with its source; one not checked is left out, and one read from a
  secondary source says so. `quant` is the index page, `research-universe` the new QB4 page.
- **Real data:** `scripts/qb_real_run.py` runs one Relations run and one Ranking run on the loaded research universe
  through the API and saves `data/qb-real-run.txt`; QB_REVIEW's "Real data" section waits for its output.

## Consequences

- Phase QB is closed with QB7 (SEC EDGAR fundamentals) Deferred and QB10 open for the decisions.
- A new QB learn page fails `test_learn_pages` unless it is listed in `QB_PAGES` and follows the template.
- The Relations, Ranking, Universe, Residuals and Portfolio screens are in `e2e/digits.spec.ts`; the forward record
  and the missing members are virtual tables.
