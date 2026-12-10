# Phase DT review — the findings register (DT16)

> Created by DT16 (2026-12-10), the close of Phase DT ([DT_PLAN.md](DT_PLAN.md)). Every round built, DT1 to DT8 and
> DT11 to DT15 (DT9 and DT10 were not built), read against `CLAUDE.md`, the plan's "Rules for every round", its
> "Answers" sections, the rounds' ADRs (0122, 0124, 0126 to 0128, 0130, 0132, 0133, 0135, 0136) and the pack's
> honest wording. A finding gets an id, a severity, where it is, and its status; a bug's fix names its commit and
> the test that failed before it (as [Review 3](REVIEW3.md)).
>
> **Severity:** high = a wrong number or a broken promise the user would act on; medium = wrong in some cases;
> low = a small inaccuracy, a misleading text, a gap in the tests; info = measured, nothing to fix.
> **Status:** fixed · decision (it would change a number the app shows: it waits for the user and an ADR) ·
> documented (a known limit, kept and written where the user reads it) · won't fix.

## How it was read

Six readers, one per area, each reproducing a finding before it counted (a script or a test, run against the
code as it was): DT1 to DT3 (the setup's history, the session clock, the exit rules); DT4, DT5 and DT12 (the size,
the check, the "why" card); DT6 to DT8 (the daily rules, the ORB scan, the alerts, the news); DT11 and DT13 (the
calibrated odds, the conformal ranges, the journal); the frontend of DT1 to DT14 (numbers through `format`, the
wording, stale state, the desk); DT15 (the Claude skills). The code-review findings each round already fixed
(listed in `HANDOFF.md`'s session logs) were not reported again. Every finding below was reproduced again before
its fix.

## Findings

| Id | Sev | Where | Finding | Status |
|---|---|---|---|---|
| DT-1 | low | `docs/adr/README.md` | The ADR index had no rows for 0126 (DT4, DT5), 0128 (DT8) and 0134 (DEF7): lost in merges of parallel sessions. | fixed in `0547d92` |
| DT-2 | medium | `frontend/src/desk/deskSteps.ts:213`, `backend/app/api/setup_history.py:399` | The desk's History step said only "The History Run failed": not why (the API said "no volatility at the entry yet (a month)") nor how to fix it. The Odds step alike. | fixed in `d54fb69`: the step carries the problem's detail of this drawing's own Run (never another drawing's), and the refusal names the fix (about a month of bars, backfill); `deskSteps.test.ts` failed before it |
| DT-3 | low | `frontend/src/components/EarningsWarning.tsx:23`, `VerdictReasons.tsx:22`, `CheckListSection.tsx:194` | The earnings warning's date was shown as the backend wrote it, ISO (2026-12-07), not in Settings › Dates' format (ADR 0079, 0121); `EarningsWarning.test.tsx` pinned the ISO text. | fixed in `859492f`: through `datesIn`; the two tests failed before it |
| DT-4 | low | `AlertMyPlan.tsx:55`, `AlertsPanel.tsx:67` | Alert my plan's toast ("Alerts set for 2026-12-10") and a dated alert's "on 2026-12-10" were ISO; `AlertMyPlan.test.tsx` pinned the ISO text. | fixed in `7097b7d`; both tests failed before |
| DT-5 | medium | `desk/useDeskFacts.ts:26-41`, `deskSteps.ts` (size, `recordBar`) | A failed or running Run counted by the drawing's id alone: after the stop moved, the desk still said the old Run failed; and a later failed Run hid the kept Run that Size & check still sized on ("without a History Run"). | fixed in `af15205`: only a Run sent for the drawing as it stands counts; the size and the History condition read the kept Run |
| DT-6 | medium | `deskSteps.ts:312` (`enteredBar`) | "No entered on a BLOCK" let "entered" through when a size refetch failed (the last BLOCK stays on screen while the query is in error). | fixed in `af15205` |
| DT-7 | medium | `useDeskFacts.ts:142` | Any dated price alert of the symbol counted as the plan's: a user's own dated alert made the Alerts step say "the drawing moved". | fixed in `af15205`: only Alert my plan's stop and target alerts (by their titles) |
| DT-8 | low | `deskSteps.ts` (why), `DeskStepBody.tsx` | The Why step said Done while the odds' card was not shown (the newest Odds Run was another drawing's). | fixed in `af15205`: it waits and says why |
| DT-9 | low | `DeskPanel.tsx:63`, `useDeskFacts.ts` (`exitsWhy`) | A refused exit showed its reason without the fix, ending "..". | fixed in `af15205` |
| DT-10 | low | `historyDepth.ts`, `NewsPanel.tsx`, `TradePlanPanel.tsx`, `ChancesTable.tsx` (pre-DT code on DT screens) | Counts written raw ("3800 days"), not through `format`. | fixed in `6f0eced` |
| DT-11 | low | `JournalPanel.tsx:154` | With 8 reliability bins the edges were rounded (13 to 25 % for 12.5 to 25 %). | fixed in `6f0eced` |
| DT-12 | low | `SizeWhy.tsx:67`, `deskSteps.ts`, `DeskPanel.tsx`, `useDeskFacts.ts` | Wording: "none, ." in the why card; the journal step's "today" (it is since the entry bar); the replay banner did not say a replay is not a prediction; "none yet" after DT11 removed it. | fixed in `6f0eced` |
| DT-13 | medium | `analysis/exit_rules.py:214` | The exit rules accepted an entry whose bar ends exactly at flat-by, which the Plan tab's clock refuses ("the last one before flat-by"); the hand vector `on_time` pinned it. | fixed in `bda535c` |
| DT-14 | medium | `analysis/exit_rules.py:181` | A short's target from R (a 20 R target off a 10 % stop) came back at or below zero, with no refusal: an invented price. | fixed in `bda535c`: refusal `not_a_price` with its fix |

### Decisions (each would change a number: they wait for the user, then an ADR)

| Id | Sev | Where | Finding (reproduced) | Status |
|---|---|---|---|---|
| DT-D1 | high | `.claude/skills/chartlab-common/chartlab_api.py:416` and the plan skills | The skills read `GET /settings` only to format: they never send the saved Day trading settings the screen sends (sizing, check, setup history, probabilities, session clock, alerts, VaR levels). With an account of 100,000, max loss $50 and reward:risk 2, `/chartlab-size` gives 33 units and PASS where the screen gives 16 and BLOCK; `/chartlab-journal record` froze that PASS into the append-only journal; `/chartlab-history` runs at 95 % when 80 % is saved (and a different trial key, so m grows); `/chartlab-odds` uses 80/90 % ranges when 60/70 are saved. | decision |
| DT-D2 | high | `api/trade_size.py:222-228` | A trade a paper account closed today counts as an open position in the correlated bet: its realised loss can size a new trade to 0 and BLOCK it (ADR 0126 counts it only in the day's risk and trades). | decision |
| DT-D3 | high | `analysis/calibration.py:78-91` | Isotonic calibration maps thin end blocks to exactly 1.0 or 0.0 (three top scores that all hit: p = 1.0 on a base rate of 0.386); the 0.9–1.0 bin of the walk has forecast 0.987 against observed 0.357. The 1.0 reaches the why card, the check's odds warning and the journal. | decision |
| DT-D4 | medium | `api/journal.py:224` | The journal freezes DT11's p of an older origin (a drawing on an earlier bar; even 2001-01-02) as the model's p "at that moment". | decision |
| DT-D5 | medium | `analysis/why.py:268-288` | The stop at which another limit binds often lies past the stop where reward:risk refuses (flip 99.00 against 99.33): at it the size is 0, so the line names a stop that sizes nothing. | decision |
| DT-D6 | medium | `analysis/position_size.py:308` | The daily correlation is measured from 3 common days (2 returns), always ±1: a new listing held short sizes a long to 0. | decision |
| DT-D7 | medium | `api/odds.py:333-347` | Each source's Brier "alone" is scored on its own rows, the combined and the constant on others (the setup alone 0.1780 on 304 rows reads as beating the constant 0.1941, which on those rows is 0.1768). | decision |
| DT-D8 | medium | `api/setup_history.py:417`, `data/trading_calendar.py:95` | History on Tel Aviv and futures intraday bars reads the NYSE's close: TASE 1h counts no firing (all "too late"); the clock and the exits already refuse those calendars. | decision |
| DT-D9 | low | `analysis/setup_history.py:361` | A bar touching both levels is the stop, but its MFE takes the bar's high whole (1.5 R past a 1 R target): the MFE quantiles and the "From history" target lean high. | decision |
| DT-D10 | low | `analysis/setup_history.py:583` | `skipped` counts the firing on the drawing's own bar (it has no next bar), so the tab says "1 firings could not enter" in the usual case. | decision |
| DT-D11 | low | `api/setup_history.py:64`, `SETUP_DEFAULTS.minutes` | The History tab's opening range is 30 minutes by default; the answers before DT2/DT3 say 15 (the scan's and Draw the plan's), so the desk draws on 15 and its Exits step reads 30. | decision |
| DT-D12 | low | `api/odds.py:378` | "Beats the constant" has no minimum of scored rows (39 rows, skill 0.022). | decision |
| DT-D13 | medium | `analysis/volatility.py:229` (pre-DT, shared with the Trade plan) | Every bar's σ window is set by the bar rate at the last bar: on intraday bars appending bars moves past σ, so past DT1 firings and DT11's walked p move (no price is read ahead; the bar count is). | decision |

## Documented gaps (kept, the user's answer 5)

| Gap | Where it is written |
|---|---|
| A History Run on 5m bars needs about a month of 5m bars before the entry; the E2E data has less, so the desk's E2E sees the refusal, not a Run. | the refusal itself, `setup-history.md` and `day-trade-desk.md` (Limits), the guide's desk chapter |
| The desk was not exercised in real market hours (the E2E answers the scan from a fixture bar). | the combined demo's [market hours] steps |
| The journal's fill inside a bar is cautious (a bar touching both levels is the stop; a resting order fills only when a bar reaches it). | `decision-journal.md` (Limits) |
| The "why" card's stop flip is computed with no edge (no Kelly, a thin ladder) and each input is searched alone. | `odds-why.md`, the card's own lines |
| Survivorship: the universe holds today's listed symbols only. | every DT page's Limits, the History and Scan tabs |
