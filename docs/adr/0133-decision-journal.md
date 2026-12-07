# ADR 0133 — The decision journal and the calibration of the user's own confidence (DT13)

- Status: Accepted (2026-12-07). Round DT13 of `docs/DT_PLAN.md` (idea g, question 20); the user's answers are in
  "Answers (before DT13)". Builds on ADR 0122 (setup history, DT1), ADR 0126 (sizing and the pre-trade check, DT4,
  DT5), ADR 0130 (the odds, DT11) and ADR 0132 (the why card, DT12). Runs in parallel with Phase DEF.

## Context
DT11 measures how well the model's probability is calibrated; nothing measured the user's. The round keeps the
user's own decisions, with what was known at the moment, joins how each one ended, and scores the user's confidence
against DT11's and a constant on the same decisions. Read only from everything else: no number of F1, G1, AG6, AG7,
DT1, DT2, DT4, DT5, DT11 or DT12 changes (a test compares DT5's answer and today's entries with and without the
journal), the agents' journal (`app/agent/journal.py`, locked by its hash) is never read or written, no new data
source and no new dependency.

## Decision
- **A decision** (answers 2 and 3): Size & check's **Record as entered** or **Record as skipped**, with the user's
  P(target before stop by the horizon), a required whole percent 1 to 99; a saved Trade plan alone is not one. Both
  kinds are scored (a skipped one as if taken). Not during a Bar Replay.
- **Frozen** at the server's clock (answer "missing inputs"): `POST /api/journal` takes the Size & check request
  and runs DT4 and DT5 again on the server (the same `post_size`), and keeps the size, the evidence level, the
  verdict with every reason, G1's regime and volatility rank on the closed bars, DT2's minutes in and left, the
  History form's setup and the Run's numbers the size used, the units taken, a note, and which rules it broke
  (entered against a BLOCK; more units than DT4's). DT11's numbers come from the Odds tab's last Run only on the
  same drawing and the same last bar; else null with the reason. An Odds Run of a bar after now is refused.
- **Stored** in `app.db`'s `decision_journal` (`app/storage/decisions.py`): append-only (triggers abort UPDATE and
  DELETE), one row per decision, its outcome and its void at most (a unique index), notes freely (answer 6). A
  recorded value never moves: the GET reads the stored body; a change of settings or model changes only the scores'
  binning.
- **The outcome** (answer "entry"): DT1's walk itself (`setup_history.walk`, a refactor of `_play`, bit-identical on
  12 configurations), not a copy, on the bars that open after the decision: an entry now fills at the next bar's
  open; a resting order (a limit when it waits for a better price than at the decision, else a stop entry) fills on
  the first bar of the window that reaches it, at its price or the bar's open when past it, else **not filled**; the
  window is DT1's (h bars; intraday at most the session's last bar or the last inside DT2's flat-by). R gross. It is
  joined lazily by the GET once known, appended once and never computed again; it reads only the bars from the
  decision to its exit (a property test).
- **Scores** (answers 5 and 8, "the constant"): on the decisions closed at the target or the stop, not voided;
  neither and not filled are counted, not scored. Brier of the user (every scored decision), of the user and of DT11
  on the decisions holding DT11's p, and of the constant c_i = (w + 1)/(k + 2) over the decisions known before
  decision i was made (no look-ahead). The reliability diagram is `evaluation.reliability`'s; each bin's Wilson
  interval is `volatility.wilson` at the History tab's confidence. Under the minimums (Settings › Day trading ›
  Journal: 10 bins, 5 a bin, 20 a Brier score) a bin or a score is null, shown as "Not enough yet".
- **The rules table**: entered and broke a rule, entered and kept them, skipped: each code's count, the target's
  share with its Wilson interval and the mean R. A BLOCK entered is only in the journal, never in today's entries,
  and DT5 never reads the journal.
- **The screen** (answer 4): a fifth Trade plan tab, **Journal**, of every symbol (a this-symbol filter), mounted
  once opened; a Learn page "The decision journal".

## Consequences
- The GET reads the bars of each open decision's symbol from the day before it; the outcome of a symbol whose bars
  cannot be read stays open until they can.
- No import of DT5's entries (answer 7) and no agent decisions (answer 20): the journal starts empty.
- A few decisions say little; the intervals and "Not enough yet" say so. The `/chartlab-journal` skill (DT15b) is
  out of this round.
