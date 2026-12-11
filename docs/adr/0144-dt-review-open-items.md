# ADR 0144 — DT16's open items: beating the constant by a test, a gap's held MFE, the desk's odds (DT17)

- Status: Accepted
- Date: 2026-12-11
- Round: DT17 ([DT_PLAN.md](../DT_PLAN.md), "Answers (before DT17)"; [DT_REVIEW.md](../DT_REVIEW.md))

## Context

DT16 (ADR 0140) left items open: two number-changing findings the user kept as they were (D7, D12), one asked after
the round (DT-22), and a table of small findings ("Open after DT16"). On 2026-12-11 the user asked for one round to
close them, moved DT9 (earnings from SEC filings) into QB7, whose fundamentals store carries its report, and dropped
DT10 (Congress's disclosed trades: weeks late, no use for a day trade, a PDF dependency). The answers: a
Diebold-Mariano test with a HAC variance; its confidence a setting, 95%; each source beside the constant on its own
rows with its skill; a gap's held MFE at the open.

## Decision

Each fix has a test that failed before it; no golden model is edited.

| Item | Before | Now |
|---|---|---|
| D12 (beats the constant) | `brier < brier_constant` on any number of rows (39 rows, skill 0.022, read "beats") | `calibration.skill_lower_bound`: the Diebold-Mariano test on the paired loss differences, Newey-West (Bartlett) variance with lag h − 1 for the overlapping labels; "beats" only when the skill's one-sided lower bound at Settings › Probabilities › `beats_confidence` (95%) is above 0. `beats_constant` is True then, False when the model is no better on the scored rows, None ("Cannot tell yet") between. The response carries `skill_low` |
| D7 (each source alone) | Each source's Brier on its own rows beside the combined's and the constant's on others | `OddsSource.brier_constant` (the constant on the same rows) and `skill`; the Odds tab, the skill and the table show them |
| DT-22 (a gap's MFE) | A gap through the stop kept the bar's high in the held MFE | `Played.mfe_held` of a gap through the stop is the bars before it only (the trade closed at the open, past the stop, so the open is never above the entry); `Played.mfe` (golden) unchanged |
| The desk's Odds step | Done on an Odds Run whose origin was an older bar, while Record decision and the journal leave its p out | One rule in `journalView.oddsFor` (the origin the last closed bar, or the one before a forming bar) for the desk, Record decision and the check's under-break-even warning; the desk says "not the last closed bar" |
| The scan's expiry | "Expired" at the window's end before its last 5m bar was in; the tab stopped scanning | A row waits one bar's grace while that bar is due; the tab scans until no row waits |
| History, a flat-by before the open | 200 with n = 0 | Refused with the fix, as the Plan tab does |
| The exits off the clock's calendars | The flat-by check skipped silently | `flat_by_note` says it was not checked |
| The session clock's recent window | "too few" for too few paths and for paths that never filled | `recent_why` says which |
| Small texts | "1 minutes"; no borrow line on a short; the fan in prices only; Setup history's near = far reset every knob | "1 minute"; "A short's borrow is not charged"; the fan also as % from the entry; only near > far falls back, and only the pair |
| The skills | Gaps F5, F8, F9, F10, F13, F14, F16, F17, F19 | Fixed with a test each (DT_REVIEW); no Alpaca host at all in `.claude/skills` (F17) |

## Consequences

- The Odds tab's badge can now read "Cannot tell yet" where it read "Beats the constant": the calibrated p does not
  move, only the claim about it. A decision recorded before DT17 keeps its frozen `beats_constant` (the journal is
  append-only).
- The DT2 regression snapshot and DEF6's risk card did not move (DT-22 changes only a gap through the stop's held
  MFE, which neither reads). The MAE/MFE quantiles and "From history" move where such gaps exist.
- The API gained `ProbabilitySettings.beats_confidence`, `OddsResponse.skill_low`, `OddsSource.brier_constant` and
  `skill`, `SessionClock.recent_why` and `ExitsResponse.flat_by_note`.
- Kept: AG6's "Not enough yet (x of y events)" text in `meta_models` bypasses `fmt` (importing it there is circular;
  the counts are small whole numbers). The review's wording rows on Alert my plan's note and `odds_why`'s zero-weight
  and unknown lines were read again and kept.
