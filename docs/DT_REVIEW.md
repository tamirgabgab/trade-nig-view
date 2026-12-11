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
| DT-15 | medium | `data/earnings.py:57`, `:85` | `2026-02-30` matched the date's pattern and crashed the earnings check (500); an entry after the calendar's last session crashed it too. | fixed in `094072a`: a 422, and "not checked"; the test failed before |
| DT-16 | medium | `data/alerts.py:714` | A % move alert armed with no price yet (no tick, no 1m close) took its first price later as a new move and rang for a move made before it existed. | fixed in `47ca671`: its first price arms it; the test failed before |
| DT-17 | low | `analysis/why.py:419` | On an exit every reason only warns, but the card's size rule said "block" for a size of 0: the card disagreed with the check it promises to mirror. | fixed in `34af901` |
| DT-18 | low | `storage/decisions.py` | `INSERT OR REPLACE` deletes the row it collides with and SQLite fires no delete trigger for that, so the append-only journal could be rewritten by hand. | fixed in `34af901`: a `BEFORE INSERT` trigger refuses the collision |
| DT-19 | low | `analysis/why.py:281` | On an exact tie of a risk row and a value row the stop flip named the risk kind while the size bound the earlier row (a hypothesis case found while fixing DT-D5). | fixed in `27e9d5c` |
| DT-20 | low | `analysis/pre_trade.py:248` | The check's trades text wrote its counts raw, not through `fmt`. | fixed in `34af901` |
| DT-21 | medium | `api/journal.py` (the DT-D4 fix) | Code review: a dropped Odds Run gave "a new bar since the Odds Run" for a drawing on an older bar, and its p still put the under-break-even warning in the frozen check. | fixed in the cleanup commit: the true reason, and the check reads no p |
| DT-22 | low | `analysis/setup_history.py` (`mfe_held`) | Code review: a gap through the stop that then ran past the target keeps its whole high, as DT-D9's both bar did. Capping it changes DT1's numbers beyond the approved D9. | fixed in DT17 (ADR 0144, the user's answer 4): the held MFE stops at the open |
| DT-23 | low | `SizeAnswer.tsx`, `deskSteps.ts`, `chartlab-session` | Code review: the ρ line named one cause of several; the Why step called this drawing's failed newest Run "another drawing's"; `/chartlab-session` dropped a typed `--k` on daily bars without a word. | fixed in the cleanup commit (the skill refuses) |

### Decisions (each would change a number: they wait for the user, then an ADR)

The user's answers are in [DT_PLAN.md](DT_PLAN.md) ("Answers (DT16's review: the findings that change a number)");
every fix is recorded in [ADR 0140](adr/0140-phase-dt-review.md).

| Id | Sev | Where | Finding (reproduced) | Status |
|---|---|---|---|---|
| DT-D1 | high | `.claude/skills/chartlab-common/chartlab_api.py:416` and the plan skills | The skills read `GET /settings` only to format: they never send the saved Day trading settings the screen sends (sizing, check, setup history, probabilities, session clock, alerts, VaR levels). With an account of 100,000, max loss $50 and reward:risk 2, `/chartlab-size` gives 33 units and PASS where the screen gives 16 and BLOCK; `/chartlab-journal record` froze that PASS into the append-only journal; `/chartlab-history` runs at 95 % when 80 % is saved (and a different trial key, so m grows); `/chartlab-odds` uses 80/90 % ranges when 60/70 are saved. | fixed in `6b40fe7` (answer 2): one helper, `chartlab_api.screen_parts`, adds the parts each tab sends; a test per skill compares the request with the screen's (13 failed before) |
| DT-D2 | high | `api/trade_size.py:222-228` | A trade a paper account closed today counts as an open position in the correlated bet: its realised loss can size a new trade to 0 and BLOCK it (ADR 0126 counts it only in the day's risk and trades). | fixed in `27e9d5c` (answer 1): out of the bet, in the day's risk and trades; the check's line says "closed today"; `test_a_trade_closed_today_is_not_in_the_correlated_bet` failed before |
| DT-D3 | high | `analysis/calibration.py:78-91` | Isotonic calibration maps thin end blocks to exactly 1.0 or 0.0 (three top scores that all hit: p = 1.0 on a base rate of 0.386); the 0.9–1.0 bin of the walk has forecast 0.987 against observed 0.357. The 1.0 reaches the why card, the check's odds warning and the journal. | fixed in `b96d05f` (answer 3): a new step `pool_ends` pools an end block until it holds Settings › Probabilities › Least points in an isotonic end block (20); `isotonic_fit` and its golden model unchanged; the hand vector and the property failed before |
| DT-D4 | medium | `api/journal.py:224` | The journal freezes DT11's p of an older origin (a drawing on an earlier bar; even 2001-01-02) as the model's p "at that moment". | fixed in `27e9d5c` (answer 1): only an Odds Run whose origin is the last closed bar is frozen, else none, "the drawing's entry is not the last closed bar" (see DT-21) |
| DT-D5 | medium | `analysis/why.py:268-288` | The stop at which another limit binds often lies past the stop where reward:risk refuses (flip 99.00 against 99.33): at it the size is 0, so the line names a stop that sizes nothing. | fixed in `27e9d5c` (answer 1): none past the reward:risk stop, with that reason |
| DT-D6 | medium | `analysis/position_size.py:308` | The daily correlation is measured from 3 common days (2 returns), always ±1: a new listing held short sizes a long to 0. | fixed in `ed2969b` (answer 3): under 20 common returns not measured, counted as ρ⁺ = 1 (the cautious side), said on the check's line |
| DT-D7 | medium | `api/odds.py:333-347` | Each source's Brier "alone" is scored on its own rows, the combined and the constant on others (the setup alone 0.1780 on 304 rows reads as beating the constant 0.1941, which on those rows is 0.1768). | fixed in DT17 (ADR 0144): the constant and the skill on each source's own rows |
| DT-D8 | medium | `api/setup_history.py:417`, `data/trading_calendar.py:95` | History on Tel Aviv and futures intraday bars reads the NYSE's close: TASE 1h counts no firing (all "too late"); the clock and the exits already refuse those calendars. | fixed in `27e9d5c` (answer 1): History and the odds refuse those intraday bars ("use daily bars") |
| DT-D9 | low | `analysis/setup_history.py:361` | A bar touching both levels is the stop, but its MFE takes the bar's high whole (1.5 R past a 1 R target): the MFE quantiles and the "From history" target lean high. | fixed in `e287f14` (answer 4): a new `mfe_held` caps a both bar's at the target; the golden model's `mfe` unchanged |
| DT-D10 | low | `analysis/setup_history.py:583` | `skipped` counts the firing on the drawing's own bar (it has no next bar), so the tab says "1 firings could not enter" in the usual case. | fixed in `27e9d5c` (answer 1) |
| DT-D11 | low | `api/setup_history.py:64`, `SETUP_DEFAULTS.minutes` | The History tab's opening range is 30 minutes by default; the answers before DT2/DT3 say 15 (the scan's and Draw the plan's), so the desk draws on 15 and its Exits step reads 30. | fixed in `51a76c4` (answer 4) |
| DT-D12 | low | `api/odds.py:378` | "Beats the constant" has no minimum of scored rows (39 rows, skill 0.022). | fixed in DT17 (ADR 0144): a Diebold-Mariano test at Settings' confidence; else "Cannot tell yet" |
| DT-D13 | medium | `analysis/volatility.py:229` (pre-DT, shared with the Trade plan) | Every bar's σ window is set by the bar rate at the last bar: on intraday bars appending bars moves past σ, so past DT1 firings and DT11's walked p move (no price is read ahead; the bar count is). | fixed in `faac1c9` (answer 4): each bar's month from the rate up to it; it also moves the Trade plan's and the risk card's numbers (by up to 1.3e-4 relative on AAPL's long history; more on a history under a year, where the rate settles); the DT2 snapshot and DEF6's risk card re-recorded |

## Open after DT16, closed in DT17 (ADR 0144)

Each was seen by a reader after DT16; DT17 fixed or checked them, each fix with a failing test first.

| Where | Finding | DT17 |
|---|---|---|
| `analysis/orb_scan.py`, `frontend/src/api/scan.ts` | The scan read "expired" a step early at the window's end | Fixed: a bar's grace while the window's last bar is due; the tab scans until no row waits (`tests/unit/test_orb_scan.py`) |
| `data/alerts.py` (Alert my plan) | The plan's note on a dated alert: wording | Read again and kept |
| ORB scan request | `window_end` not validated against `window_start` | Already validated by `CheckSettings`; a test pins the 422 |
| `api/odds_why.py` | The zero-weight slice's why line and an unknown source's status: wording | Read again and kept (the session pair is zero only when both weights are) |
| `api/odds.py`, `analysis/meta_models.py` | "Not enough yet (x of ...)": wording | The odds' text goes through `fmt`; AG6's in `meta_models` is kept (`fmt` there is a circular import) |
| `analysis/pre_trade.py` | "1 minutes" | Fixed: "1 minute" |
| `desk/useDeskFacts.ts` | The desk's Odds step called an older bar's Run done | Fixed: one rule (`oddsFor`) for the desk, Record decision and the check's warning |
| History tab (A6, A8, A10, A11) | The recent window's "too few"; no borrow line on a short and the fan in prices only; near = far reset every knob; a flat-by before the open accepted, the exits' flat-by unchecked silently | Fixed: `recent_why`; the borrow line and the fan as %; only near > far falls back, the pair only; History refuses it, `flat_by_note` |
| Skills (F5, F8, F9, F10, F13, F14, F16, F17, F19) | Smaller request and wording gaps of single skills | Fixed, each with a test (`backend/tests/skills`); F17: no Alpaca host at all in `.claude/skills` |

## The combined review of DT16 and DT17 (ADR 0146)

One `code-review` at `high` over both rounds' commits, for what falls between them. Each fix has a failing test first.

| # | Where | Finding | Fix |
|---|---|---|---|
| 1 | `api/odds.py`, `journalView.oddsFor` | The desk and Record decision counted a forming last bar as closed; the journal decides by `close_times(...) <= now` | `/odds` returns the origin's and the next bar's close times and `origin_last_closed` on the `clock` dependency; `oddsFor` checks the times against now |
| 2 | `chartlab-common` `screen_parts` | near = far reset every knob, unlike the screen since DT17 | Only near > far falls back, the pair only |
| 3 | `chartlab-why`, `chartlab-journal` | DT11's p used off the last closed bar | Kept only when `origin_last_closed`, else the reason |
| 4 | `desk/deskSteps.ts` | The Why step hid the odds' reason when missing | Shown |
| 5 | `api/realized.py` | `realized_5m` measured every bar over the last bar's month (a later bar moved earlier sigmas) | The month per bar (`volatility.month_bars`), as DT-D13; numbers move (ADR 0146) |
| 6 | `analysis/pre_trade.py`, `analysis/why.py` | A paper trade closed today blocked a new entry as a duplicate | No duplicate; still in the day's risk and trades (the user's answer, as DT-D2) |
| 7 | `analysis/volatility.py` | The per-bar month and weight computed in a Python loop | Vectorised, same numbers (a property test against the loop) |
| 8 | The desk and the journal | Two spellings of the "not the last closed bar" text | The journal's, ASCII |

## Documented gaps (kept, the user's answer 5)

| Gap | Where it is written |
|---|---|
| A History Run on 5m bars needs about a month of 5m bars before the entry; the E2E data has less, so the desk's E2E sees the refusal, not a Run. | the refusal itself, `setup-history.md` and `day-trade-desk.md` (Limits), the guide's desk chapter |
| The desk was not exercised in real market hours (the E2E answers the scan from a fixture bar). | the combined demo's [market hours] steps |
| The journal's fill inside a bar is cautious (a bar touching both levels is the stop; a resting order fills only when a bar reaches it). | `decision-journal.md` (Limits) |
| The "why" card's stop flip is computed with no edge (no Kelly, a thin ladder) and each input is searched alone. | `odds-why.md`, the card's own lines |
| Survivorship: the universe holds today's listed symbols only. | every DT page's Limits, the History and Scan tabs |
