# ADR 0140 — Phase DT's review: the fixes that change a number (DT16)

- Status: Accepted
- Date: 2026-12-10
- Round: DT16, the close of Phase DT ([DT_PLAN.md](../DT_PLAN.md), [DT_REVIEW.md](../DT_REVIEW.md))

## Context

DT16 read every Phase DT round against the plan's answers and ADRs 0122 to 0136 (six readers, each finding
reproduced). Findings that change no number were fixed in the round. Thirteen would change a number the app shows;
the brief allows that only when a finding proves the number wrong, with the user's approval and an ADR, and never by
editing a golden model. The user answered on 2026-12-10 (DT_PLAN, "Answers (DT16's review: the findings that change
a number)"): fix D1 to D6 and D8 to D11 and D13; keep D7 and D12 as they are.

## Decision

Each fix has a test that failed before it. Where a golden model defines the old number, the model and the function it
checks stay as they were, and the change is a new step with its own harness.

| Finding | Before | Now |
|---|---|---|
| D1 (skills) | The skills sent no saved Settings | One helper in `chartlab_api.py` adds the Settings parts each tab sends; a test per skill compares the request with the screen's |
| D2 (closed trade) | A paper trade closed today was an open position in the correlated bet | In the day's risk and trades only (`Entry.closed`, `pre_trade.open_bet`); `Counted.closed` on the screen |
| D3 (isotonic ends) | A thin end block mapped to exactly 1 or 0 | `calibration.pool_ends` pools an end block until it holds Settings › Probabilities › `min_end_block` (20) points; `isotonic_fit` unchanged; the walk's default `min_end=0` keeps its golden test |
| D4 (journal odds) | Any Odds Run's p was frozen | Only one whose origin (the drawing's entry bar) is the last closed bar; else none, "the drawing's entry is not the last closed bar", and the frozen check reads no p either. Record decision says so before it records (it accepts the bar before a forming one) |
| D5 (stop flip) | It could name a stop past the reward:risk refusal | None there, with that reason (`refuse_at`); an exact tie follows the row order, as the size does |
| D6 (daily ρ) | 3 common days (2 returns) gave ±1 | Under 20 common returns not measured, counted as ρ⁺ = 1 (`MIN_RHO_RETURNS`) |
| D8 (calendars) | History on Tel Aviv or futures intraday bars read the NYSE's close | History and the odds refuse them ("use daily bars"), as the session clock does |
| D9 (both-bar MFE) | A both bar's MFE took the bar's high | `Played.mfe_held` caps it at the target; the excursions and "From history" read it; `Played.mfe` (golden) unchanged |
| D10 (skipped) | Counted the drawing's own bar | Leaves it out |
| D11 (opening range) | 30 minutes on the History tab and its API | 15 everywhere |
| D13 (σ window) | Every bar's month window was set by the last bar's rate | Each bar's from the rate up to it, by prefix sums; a property test (a prefix gives the same σ) and a scoreboard against `hv.rolling_variance` per window |

## Consequences

- `unit_volatility` is shared: D13 also moves the Trade plan's paths, the risk card's VaR and ES and the "why"
  card's σ. On AAPL's long daily history the risk card moved by at most 1.3e-4 relative; on a history under a year
  the bar rate is still settling, so the early σ and the numbers from it move more. F1, G1, AG6 and AG7 do not read
  it. The DT2 regression snapshot (`dt2_snapshot.json`) was re-recorded after D13 and again after D9, and DEF6's
  risk card (`def6_risk_before.json`), each in its fix's commit with the reason in the test's docstring. On those
  short synthetic frames the random bar's verdict on one of them moved (unclear to below) and one firing left the
  5m long count (7 to 6).
- The API gained `Counted.closed` and `ProbabilitySettings.min_end_block`; the guide and `controls.json` list the new
  field.
- D7 (each source's Brier on its own rows) and D12 (no minimum of scored rows for "beats the constant") stay open.
