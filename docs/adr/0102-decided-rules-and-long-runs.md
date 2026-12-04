# ADR 0102 — The rules the user decided, the real rate by Fisher, and long runs in the background (M8)

- Status: Accepted (2026-12-04). Supersedes ADR 0093's "a plain difference (not the Fisher ratio)" and, in part,
  ADR 0096 (the provident fund's ceiling) and ADR 0099 (a provident fund untaxed from 60).

## Context
Phase M's review (`docs/PHASE_M_REVIEW.md`) left rules the official sources did not settle and a few choices of the
model open. The user decided each of them on 2026-12-04 (the review's table "The user's decisions"), and asked that
a run that takes seconds show its progress in real percentages, the time left and a way to stop it.

## Decision
- **Rules kept, marked as the user's choice** ("chosen by the user (2026-12-04), not confirmed officially", the
  facts stay `verified=False`): first in, first out; the study fund's nominal gain above its ceiling; no loss on a
  weak currency; the early rate on all both parts of a study fund give; a partial withdrawal's gain pro rata.
- **The provident fund's ceiling** is a form field, 81,711 in 2026 (the Civil Service Commission, January 2026); a
  stored 83,641 becomes it.
- **The ceilings move on 1 January** by the CPI, the study fund's frozen in 2025-2027 (a frozen year's step is 1,
  and the ceiling resumes from the frozen amount after it, without a catch-up); a window of history moves the
  frozen years with the plan.
- **A provident fund is a lump sum by default** (25 % of its real gain at any age); an annuity, untaxed from 60, is
  a choice on Withdraw's form. **A study fund unlocks 3 years after its first deposit** once the member is of the
  **Retirement age** (a field, 67 by default): the lock is $\min(t_0 + 6,\ \max(t_0 + 3,\ t_A))$. The Market tab,
  with no birth date, keeps 6 years.
- **The real rate is the Fisher ratio**, $100\,((1 + i/100)/(1 + \pi/100) - 1)$; the CPI is still known from the
  16th of the next month.
- **The ₪200,000 cap** of the July 2026 proposal waits for legislation: not modelled.
- **Long runs in the background**: both phases' Run history and Simulate (5 to 20 s at 500 worlds) and Compare's
  Simulate (about 6 s at 1,000) start a job (`app/api/jobs.py`). It reports the share done, weighted by the
  measured cost of its stages (the first phase 1, the withdrawals 0.2, each search 1.2 over the alternatives), and
  the time left as $t\,(1 - f)/f$ from 3 %. `DELETE` stops it at its next step; its result endpoint gives the
  result or the error as the synchronous endpoint would (which stays). One job at a time: a new one stops the last.
  The one-phase runs take about a second and stay synchronous.
- **The nightly E2E** opens an issue labelled `nightly-e2e` when it fails, comments on it when it fails again, and
  closes it when it is green.

## Consequences
- The learn pages and the code's facts say which rules are the user's; a later official text replaces the choice.
- The search over arrays (batched bisection) was measured bit-identical and no faster at 500 worlds, and was not
  kept: the first phase is a loop over worlds in the market engine. Faster runs need that engine over arrays, the
  worlds spread over processes, or fewer default worlds; the user chooses.
- The progress weights are measurements: a run whose stages cost otherwise (a long search, few worlds) moves less
  evenly.
- The nightly's issue step runs only on a schedule, so it is first exercised by a real nightly.
