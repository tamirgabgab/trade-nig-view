# ADR 0146 — The combined review of DT16 and DT17: the realized month per bar, and seven fixes that move no number

- Status: Accepted
- Date: 2026-12-11
- Round: after DT17 ([DT_PLAN.md](../DT_PLAN.md), "Answers (after DT17: the combined review of DT16 and DT17)";
  [DT_REVIEW.md](../DT_REVIEW.md))

## Context

Each DT round ran its own review on its own commits. On 2026-12-11 the user asked for one review at `high` over DT16
and DT17 together, to catch what falls between two rounds. It found eight items. The user's answers: fix the six that
move no number; fix the realized month as DT-D13 fixed Yang-Zhang's (it moves numbers, so this ADR); and a paper trade
closed today is no duplicate: it counts in the day's risk and trades only, as DT-D2 has it for the correlated bet.

## Decision

Each fix has a test that failed before it; no golden model is edited.

| # | Before | Now |
|---|---|---|
| 1 | The desk's Odds step and Record decision kept DT11's p when the drawing's entry was not the last closed bar by the journal's own rule (`close_times(...) <= now`): the frontend counted a forming last bar as closed | `/odds` returns `origin_closes_at` and `next_closes_at` (the origin is the last closed bar between them) and `origin_last_closed` on the request's clock (the `clock` dependency, as `POST /journal`); `journalView.oddsFor` checks the two times against now on every render, so a bar that closes with no new bar on the chart changes the answer; the desk's Why step shows the reason |
| 2 | The skills' Setup history fell back on every knob when near = far points | As the screen (DT17): only near > far falls back, and only the pair |
| 3 | `chartlab-why` and `chartlab-journal --with-odds` used DT11's p off the last closed bar | Both freeze or show it only when `origin_last_closed`, else say why |
| 4 | The desk's Why step hid the odds' reason when they were missing | It shows it |
| 5 | `realized_5m` measured every bar over the last bar's month: a later bar moved earlier sigmas | The month is counted at each bar from the bar rate up to it (`volatility.month_bars`, as `unit_volatility` since DT-D13); each distinct month uses `realized.sigma_window` as before, so the golden model holds bar by bar |
| 6 | A paper trade closed today blocked the same symbol and side as a duplicate | It is no duplicate (the check and the why card's rule agree); it still counts in the day's risk and trades |
| 7 | `unit_volatility` called `horizon_bars` and `hv.yz_weight` in Python per bar | Vectorised (`month_bars`, the weight as an array); a property test checks it against the loop, and the DT2 snapshot is unchanged |
| 8 | The frontend's "not the last closed bar" text had a typographic apostrophe, the journal's an ASCII one | The frontend's is the journal's text, byte for byte (the sentences around it keep their typographic apostrophes: a known nit) |

## Consequences

- With Risk's or Trade plan's **Volatility by** on "Realized (5m bars), a month" (daily bars only), sigma moves
  where a bar's own month differs from the last bar's: the first weeks of a history, and the stretches whose year
  held more or fewer sessions (on the NYSE calendar since 2016, a month of 20 or 22 sessions in under 5% of the bars
  past the first weeks). The value at the last bar keeps its own month; the risk card's VaR and ES and the trade
  plan's paths move through the earlier standardised returns. Daily bars hold only a few distinct months, so
  `sigma_window` runs once for each. Yang-Zhang and `har_rv` do not move. No regression snapshot reads
  `realized_5m`, so none is re-recorded.
- A ticket after a paper trade closed today on the same symbol and side now passes the duplicate rule; a decision
  recorded before keeps its frozen verdict (the journal is append-only).
- The API gained `OddsResponse.origin_last_closed`, `origin_closes_at` and `next_closes_at` (`schema.ts`
  regenerated). The skills judge at the request's time, so they read `origin_last_closed`.
