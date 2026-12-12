# ADR 0153 — The journal's lessons: R by tag with the family test, weekday x hour, a month of days (LP4)

- Status: Accepted (2026-12-12)
- Round: LP4 (`docs/LP_PLAN.md`); the user's answers are in "Answers (2026-12-12, before LP4)". Builds on ADR 0133
  (the decision journal, DT13), ADR 0151 (the tags, LP3), ADR 0147 (the tests on a family, QB3) and ADR 0150 (the
  paper fills, LP2).

## Context
LP3 put setup, mistake and emotion tags on the decisions. The journals the user compared (Tradervue, TradeZella,
Edgewonk) rank tags by what they made or cost; with a dozen tags and a few decisions each, such a ranking calls a
tag "bad" by chance alone. The round adds the ranking with the same honesty as everything else, and changes no
number of DT13.

## Decision
- **The rows** (answer 1): the entered decisions closed with an R (target, stop or neither), not void. Open, void,
  skipped decisions and a fill past a level (no R) are out. The skipped ones are DT13's skipped group, shown in one
  line apart (answer 7).
- **One pass, read only.** `GET /api/journal` gains a `lessons` field computed after the entries' loop, from the
  same entries the list shows: no outcome is joined a second time, no score is recomputed. A test compares every
  other field with a snapshot taken on the commit before LP4 (`tests/fixtures/lp4_journal_before.json`).
- **A pure module**, `app.analysis.lessons` (numpy, formulas in its docstring): a set's count, hit rate with
  `volatility.wilson`'s interval at the History tab's confidence, mean and total; the two-sided permutation test of a
  tag's mean against the rest's on one set of `B` permutations from the seed (Settings › Calculations' draws and
  seed, as QB3), `p = (1 + #{|Δ*| ≥ |Δ| − 1e-9})/(B + 1)`, the tolerance counting a discrete R's exact ties on every
  platform; the family's q-values by `evaluation.fdr` at Settings › Quant's q and method (answer 2). A tag is
  *worse* or *better* only when `q ≤ q*`.
- **The minimum** (answer 3): `JournalSettings.min_tag`, "Decisions a tag needs" (5, 1 to 1000). A tag under it has
  no numbers ("too few"), and a tag whose rest is under it has no test; neither enters the family. The same minimum
  hides a weekday x hour cell.
- **The clock:** the hour of the decision's own time (answer 8) and the day of its outcome's `known_at − 1` (the last
  second of the last bar it read, so a bar closing at midnight, a crypto day, a week or a month, keeps its day), both in the symbol's exchange time zone (`SymbolInfo.timezone`). `exit_time` is a bar's
  open, a daily bar's UTC midnight, which New York's clock would put on the day before. A symbol gone from the
  universe reads `SymbolInfo`'s default zone (New York) rather than failing. Each day carries its decisions' ids,
  so the screen filters by them (looked up again at each answer) and never works out a day itself. The permutations
  are drawn `evaluation.CHUNK` at a time, as `family_means`, so memory stays `CHUNK × n`.
- **Paper trades** (answers 5 and 6) in `GET /api/accounts/lessons`, beside LP2's fills, so the decision journal
  still never reads the agents' journal (ADR 0133). Each account's taken fills (`_taken`, the filter LP2's
  `paper_fills` now shares, its output unchanged) paired by strategy and symbol; the return
  `side·(exit/entry − 1)`, a win on the right side; their own family. The same trade (strategy, symbol, side,
  entry and exit bars) in two accounts running one model counts once, or it would shrink the p.
- **The screen** (answer 4): a **Lessons** section in the Journal tab, above the decisions: a table per tag group
  (a tag's name filters the decisions, LP3's Tag filter), the skipped line, the heatmap, a month calendar
  (previous and next month; a day filters the decisions, **Clear the day**), the paper table, and DT13's honesty
  notes. The request sends the new values only when they are not the default (DEF6's rule), so the journal's URL
  reads as before.

## Consequences
- No number of DT13 changes; a tag change moves the lessons only. The journal's request gets heavier by the
  permutations: about 9 ms for 300 decisions and 1000 draws, about 1.2 s for 2000 decisions and 10 000 draws (the
  largest choice of Settings › Calculations).
- The E2E bars end before now, so the E2E journal holds only open decisions: the Lessons E2E answers the journal
  with a fixed response; the backend's numbers are tested in `tests/unit/test_lessons.py` and
  `tests/api/test_journal_lessons.py`.
- No new dependency. Paper only.
