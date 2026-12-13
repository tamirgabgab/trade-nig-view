# Phase QB review: the findings register (QB9)

> Created by QB9 (2026-12-12), the close of Phase QB ([QB_PLAN.md](QB_PLAN.md)). Every round built (QB1 to QB6 and
> QB8; QB7 stays Deferred) was read against `CLAUDE.md`, the plan's rules for every round and its "Answers" sections,
> the rounds' ADRs (0142 to 0149, 0152, 0155) and the pack's honest wording. Each finding has an id, a severity, a
> location and a status. A fix names its commit and the test that failed before it.
>
> **Severity:** high = a wrong number or a broken promise the user would act on; medium = wrong in some cases;
> low = a small inaccuracy, a misleading text or a gap in the tests; info = measured, nothing to fix.
> **Status:**
> - **fixed**
> - **QB10**: the fix would change a number the app shows. Under the user's answer before QB9 it is recorded here and
>   moved to a follow-up round; [ADR 0157](adr/0157-phase-qb-review.md) lists them.
> - **documented**: a known limit, kept and written where the user reads it.
> - **deferred**: changes no number, but is not fixed here, with the reason.

## How it was read

Five readers worked one area each, and a finding counted only once it was reproduced (by a script or a test, run on
the code as it was):

- QB1 and QB6: the s-score and the ten indicators.
- QB2a and QB2b: the covariance, the weights, the ETF lab.
- QB3 and QB8: the tests on a family and the ranking.
- QB4 and QB5: the research universe and the relationships lab.
- The QB screens on the frontend, for consistency across the rounds.

Each reader filled the same matrix: correctness (lookahead, NaN, survivorship, units), `check_no_lookahead`,
performance (the 200 ms screens, the worker process, Settings › Storage's memory limit, the timing tests), multiple
testing, consistency across the rounds (q, the FDR, the covariance window, point in time, costs, wording), costs,
honest wording and safety (paper only, "candidate", never "buy"), the frontend (`format`, stale results, error
states) and the docs.

The findings each round's own code review already fixed (in `HANDOFF.md`'s session logs) are not reported again.
Before QB10, the reproduction scripts of the QB10 items were run again on the QB9 code; every one still reproduces.

## Findings

| Id | Sev | Where | Finding | Status |
|---|---|---|---|---|
| QB-1 | medium | `backend/app/api/agents.py` (`_shorts_on_residual`) | A paper account refuses a strategy that shorts on the s-score (the user's decision, ADR 0142). The check read only the short entry, but filters gate both sides. An s-score filter behind an always-true short entry was accepted, and so was a short order based on the s-score. | fixed in `d6fb84aa`; `test_a_short_gated_by_the_s_score_in_a_filter_is_refused` failed before |
| QB-2 | low | `frontend/src/agents/Ranking.tsx`, `backend/app/api/ranking_run.py` | A test with days but no p (one IC day, or an IC with no spread) read **Fails** in the table, while its feature line said "not tested, under 30 stocks a day", the wrong cause. The line's q had 2 digits where the table's had 3. | fixed in `346666ae` (`feature_why`); the backend and vitest tests failed before |
| QB-3 | low | `RelationsTab.tsx`, `TicketView.tsx`, `AlertForm.tsx`, `QuantSettings.tsx`, the guide | The text said "BH" when Settings › Quant's method is Benjamini-Yekutieli; every run uses the method set. | fixed in `346666ae`; a BY case in `RelationsTab.test.tsx` (`90fe9a75`) |
| QB-4 | low | `SweepResults.tsx`, `LuckResults.tsx` | A sweep's and Luck and skill's tests on the family showed no mark once Settings › Quant changed (the user's answer before QB3: a stale result is marked). The Leaderboard, the ETF lab, Ranking and Odds mark it. | fixed in `346666ae` (`FamilyStaleNote`, with its test) |
| QB-5 | low | ADR 0155, `QuantSettings.tsx`, `HANDOFF.md`, guide `settings.md` | Stale docs: 96 bytes a cell (the code uses 128); ADR 0154 cited for QB8 (0155); the guide said a board above the candidates "is not kept" (the other field moves along). | fixed in `346666ae` |
| QB-6 | low | `backend/app/api/optimal.py`, `etf_lab.py` | A symbol flat over an earlier walk window (a long suspension, stale prices) made the covariance singular: Portfolio and the ETF lab answered 500. | fixed in `16453a2a`: a note; `test_a_symbol_flat_over_a_walk_window_is_a_note_not_a_500` |
| QB-7 | low | `RelationsTab.tsx` | Relations is a result over the universe but showed no survivorship line (the plan's rule, ADR 0148). | fixed in `90fe9a75`: the line with the past members' missing share |
| QB-8 | low | `frontend/src/api/relations.ts` | The map's and the factor card's queries were keyed without Map nodes and Factor window, and the run's stale flag was not asked again after a settings change: the old answer stayed until a remount. | fixed in `90fe9a75` |
| QB-9 | low | `RelationsTab.tsx` | A stock's series error was never shown: the area stayed empty. | fixed in `90fe9a75` |
| QB-10 | low | `RelationsTab.tsx` | "Computed" showed the UTC date (yesterday after midnight in Israel); "members on {as_of}" implied a membership known past the file's date. | fixed in `90fe9a75`: the run's age, and "by the membership file as of …" |
| QB-11 | low | `PortfolioTab.tsx`, `EtfLabTab.tsx` | Counts were written with `String()`, not `format(…, 'count')` ("1000 daily returns"). | fixed in `90fe9a75` |
| QB-12 | low | `EtfLabTab.tsx` | A null comparison with 1/N read "—" in the ETF lab and "Not enough data" on Portfolio. | fixed in `90fe9a75`: "Not enough data" on both |
| QB-13 | low | `PortfolioTab.tsx` | On weekly returns the hybrid estimator is Ledoit-Wolf (no Yang-Zhang volatility on a week), but the note still named the hybrid. Kan and Zhou's correction was shown as exact, though it is only a guide with a shrunk mean or covariance; with no tangency it read "is —; less its bias … nothing is left". | fixed in `90fe9a75` |
| QB-14 | low | `backend/app/api/etf_lab.py` | The sector ETF set carried the survivorship warning, although ETFs do not drop out. | fixed in `90fe9a75`; `test_etf_lab_api.py` |
| QB-15 | low | `Ranking.tsx`, guide `agents.md` | "Top − bottom, net" is the gross spread: every stock pays the same cost, so it cancels. The forward record's "Trading stocks" column is gross beside a net one. | labels fixed in `90fe9a75` ("Spread, IC's side", "Trading stocks, gross"); the number is QB-D1 |
| QB-16 | low | `backend/app/api/relations_run.py` | Every missing research member was labelled "bars that are not its own", including the ones no provider has. | fixed in `90fe9a75` |
| QB-17 | low | `UniverseTab.tsx` | The Universe tab had no learn link, and there was no `research-universe` page. | fixed in `90fe9a75` and `46381458` |
| QB-18 | low | guide `research.md`, `settings.md`, `chart.md`; ADRs 0142, 0145; learn pages | Sentences the code contradicts: the backfill re-reads research members "once a day" (it is once per app run); "L2 η = 0 is minimum variance" (it is the mean-variance optimum at the risk aversion); QB2a's walk "held that month" (it rebalances daily); the residual source's window "days" on an intraday plan (it is bars); the industry ETF map promised by ADR 0142 (not built); the residual family's short side "with the borrow cost" (none unless typed); the alert's family; "No range yet"; where the survivorship warning shows. | fixed in `93d194fd`; the numbers behind them are QB-D8, QB-D13 to QB-D16 |
| QB-19 | low | `backend/app/data/alerts.py` (`_break_step`) | A broken stock taken off the watchlist stayed remembered for ever: added back and broken again, it never rang. | fixed in `f360e9d5`; `test_a_stock_taken_off_the_watchlist_is_forgotten` failed before |
| QB-20 | low | `RelationsTab.tsx`, `ResidualsTab.tsx`, `FactorExposureCard.tsx`, `e2e/digits.spec.ts` | p, q and R² (statistics, 3 digits) sat outside `data-digits`, and `digits.spec` never opened Residuals, Portfolio, Relations or Universe. | fixed in `d4c7035e` |
| QB-21 | low | `Ranking.tsx`, `UniverseTab.tsx` | Long tables were not virtualised (performance rule 6): the forward record (a row a night, no cap) and the missing members (hundreds). | fixed in `49a44cb3` |
| QB-22 | info | `FamilySummary.tsx` | One setting, q, was written three ways (10.00%, 0.100, 0.1). | fixed in `49a44cb3`: q ≤ 0.100 |
| QB-23 | info | learn pages `momentum-12-1`, `high-52w`, `beta-vs` | They said the features feed DT11's odds; `odds.SOURCES` holds none of them (QB8's ranking reads them). | fixed in `46381458` |
| QB-24 | low | tests | Gaps in the tests: AVWAP's daily and midnight-anchor branches have no `check_no_lookahead`; the residual fit has a prefix property for `s` only; QB2a's `walk_forward` has no lookahead property; no test cancels the ETF lab's grid or a Relations run, or refuses a Relations run over the memory limit; no screen budget runs on the largest ETF set. | fixed in the tests commit (38 tests; each lookahead test was shown to fail on a leaking copy of the function), except the budget on the largest set: the E2E universe has no QQQ, and the sector set's budget is already tested |
| QB-25 | medium | `backend/tests/api/test_lp6_unchanged.py` (CI on `main`) | Quality gates (ubuntu) were red on `main`: LP6's settings snapshot was recorded before QB8's Settings › Quant fields reached `main`. | fixed in `fd8944c1`: a field the recording lacks must hold its default |
| QB-26 | low | `backend/app/api/sectors.py` (`/sectors/residuals`) | The Residuals tab fits every stock on each request (67 fits × 1,200 bars: 252 ms of numpy measured synthetically, 49 ms on the E2E data), against performance rules 1 and 3. | deferred to QB10: a cache that keeps the output bit-identical needs a stored run keyed by the bars, a store this round does not add |
| QB-27 | info | `backend/config/research/renames.csv` | The file is header only, so renamed companies (FB/META, ABC/COR, …) count as two members until `scripts/research-universe` runs with the Alpaca keys. | documented: the user's step in the demo |

### Unconfirmed (traced, not reproduced)

- **The Residuals tab after a failed row.** A click on a row whose bars are missing raises in the API. With
  `keepPreviousData` the table, which holds the row's toggle, may vanish.
- **An indicator alert on a peer's late bar.** When the benchmark's cache lacks the stock's last bar, the s-score or
  beta is NaN there. The alert's `checked` still advances, so a crossing on that bar may never be read.
- **Rows blanked by one missing benchmark day.** The note explains "—" only as a half-life outside the band.
- **The ranking board on today's unfinished daily bar** (QB-D25).

## Decisions for QB10 (each would change a number the app shows)

Each was reproduced, and reproduced again on the QB9 code. QB9 changed none of them (the user's answer before QB9).
[ADR 0157](adr/0157-phase-qb-review.md) carries the list to QB10.

| Id | Sev | Where | Finding (reproduced) |
|---|---|---|---|
| QB-D1 | medium | `Ranking.tsx` (`spread`), `ranking_run.py` | The quantile spread is gross: with a flat cost, net − net equals gross − gross at 0, 10 and 100 bps. It takes its sign from the realised IC, so for the composite (direction set in advance) a negative IC shows a positive spread beside a negative Sharpe. Proposal: gross hi − lo and net hi − lo − 2c, signed by the set direction. |
| QB-D2 | medium | `ranking_run.py` (`Params.cost`), `ranking_board.py` | QB8's answer says "10 bps a side for a symbol without a measured spread"; the code charges the flat setting to every stock, those with a B3 spread profile included. |
| QB-D3 | medium | `ranking_run.py` (`members`, `past`) | "Past members: X of Y left out" divides by every member since 2016, today's included; QB4 counts past (non-current) members only, so the Ranking tab's share is diluted and disagrees with Universe. |
| QB-D4 | medium | `.claude/skills/chartlab-common/chartlab_api.py` (`screen_parts["odds"]`) | `/chartlab-odds` and `/chartlab-why` do not send Settings › Quant, which the Odds tab sends: with a saved window, band or FDR the skill's residual source and FDR verdicts differ from the screen's (a DT-D1-type gap). |
| QB-D5 | low | `ranking_run.py` (`_forward`) | The forward record subtracts the current cost setting from every stored board, so a change of Cost a side rewrites history. |
| QB-D6 | medium | `relations_run.py` | The Relations matrix of residuals calls `beta.rolling_fit` with its 60-day default, ignoring Settings › Quant's regression window, which Residuals and Ranking use; the stale flag leaves it out. |
| QB-D7 | medium | `relations_run.py` | The 95% rule counts finite returns or residuals, not bars: one missing bar costs 2 returns, and about 61 residuals in residuals mode (13 isolated missing bars, 97.4% of the bars, leave a stock out). |
| QB-D8 | medium | `backend/app/data/backfill.py` (`_research_done`) | Research members are re-read once per app run, not once a day: with the app open across a close, a Recompute sees SPY's new day without the members' bars, so their newest return is NaN and most stocks read "No range yet". (The guide now says what happens.) |
| QB-D9 | medium | `backend/app/api/relations.py` (`stock_factors`) | The factor card resolves through the trading universe only: a research-only stock in the breaks table (the default pick) shows a 404. |
| QB-D10 | low | `backend/app/api/research_universe.py` | `past_missing_share` counts members still being retried after a provider fault. |
| QB-D11 | medium | `beta.align`, `indicators/benchmark.py`, `residual_mr.py`, `data/resample.py` | The benchmark is matched by exact bar time. BTC-USD against SPY on 1D has 0 of 800 bars finite; TA35.TA has 170 of 1,140; on 1W a US Monday holiday shifts SPY's week key, so the week is NaN. The golden test pins the exact-time NaN, so the fix is the user's decision (`common_days`, `period_keys`). |
| QB-D12 | low | `backend/app/api/sectors.py` (cumulative residual) | One missing SPY day blanks about 61 residuals, and `nan_to_num` draws them flat at 0: the cumulative ends at −7.47% against −1.85% with SPY complete. |
| QB-D13 | low | `backend/app/api/odds.py` | On an intraday plan, the residual source reads Settings › Quant's window and band as bars, not days (ADR 0142 says daily bars). The docs now say bars; QB10 decides which way the code goes. |
| QB-D14 | low | `residual_mr.py` (`benchmark_of`) | "auto" still maps sector SPDRs only, although QB4 added the industry ETFs (NVDA against XLK, not SMH). |
| QB-D15 | low | `backend/app/backtest/families.py` | The residual family's grid walks the long side's levels only; the short side keeps ±1.25 / ±0.5. |
| QB-D16 | low | `backend/app/api/backtest.py` | A short on the s-score from the Strategy tab pays no borrow unless one is typed (the leaderboard charges 1%). |
| QB-D17 | medium | `backend/app/api/optimal.py` (`prepare`) | Every series is on dividend-adjusted closes, the TA35 index included (price only): in the Tel Aviv 35 set the members earn their dividends and TA35 does not (a few % a year toward the members). |
| QB-D18 | medium | `backend/app/analysis/etf_lab.py` (`walk`) | Shorting books can lose more than their equity inside a hold: the value crosses zero and the daily return turns to nonsense (window 126, λ = 1: 10 seeds of 10 have a day below −100%; λ = 3: 1 of 10). Those Sharpe ratios reach the trial registry. |
| QB-D19 | medium | `etf_lab.py` (`get_lab`) | The screen's deflated Sharpe uses the variance of the grid's 8-year walks for its own 3-year walks: 0.398 against 0.122 with a 3-year variance. |
| QB-D20 | low | `etf_lab.py` | The screen's walks under the current settings are never recorded as trials. |
| QB-D21 | low | `optimal.py`, `etf_lab.py` | The labs' costs are the engine's 0.05% constant: Settings › Backtests' commission and slippage never reach them, and short legs pay no borrow. |
| QB-D22 | low | `optimal.py` | With "Add the other markets' indexes", TA35's returns are in shekels beside the ETFs' dollars, in one covariance. |
| QB-D23 | low | `backend/app/analysis/relations.py` | With a small N and no market mode, σ² = 1 − λ₁/N puts λ+ under every eigenvalue: every eigenvalue counts as a signal (4 of 4 in the smoke run on the E2E data). By design (Laloux), but it reads as structure. |
| QB-D24 | low | `optimal.py:268`, `etf_lab.py:441` | `bool(sharpe > equal)` with a NaN Sharpe says "Does not beat 1/N" where "Not enough data" fits. Traced, not reproduced. |
| QB-D25 | medium | `ranking_board.py` (`candidate`) | The board may price a candidate on today's still-forming daily bar during market hours, while the panel keeps finished sessions only. Traced, not reproduced. |
| QB-D26 | info | `ranking_board.py` | The regime sources are chosen on the first walk's out-of-sample rows and judged on the same rows, so "beats the base rate" is optimistic. It follows the user's answer; recorded for QB10. |
| QB-D27 | info | `ranking_board.py`, `ranking_run.py` | The board's plan enters at the as-of close, while the IC tests and the forward record enter at the next close. A design question. |

## QB10's outcome

The user's decisions ("Answers (2026-12-13, before QB10)" in `docs/QB_PLAN.md`), carried out in QB10,
[ADR 0159](adr/0159-qb10-review-decisions.md).

| Id | Outcome | Commit |
|---|---|---|
| QB-D1, D2, D5, D25 | fixed: each stock's measured spread, gross and net spread, each board's own cost, finished bars only | `a342cc18` |
| QB-D6, D7, D8, D9 | fixed: Quant's regression window, bars counted, members after each close, research-only factor cards | `c06091f8` |
| QB-D4 | fixed: the skills send Settings › Quant | `56bb4395` |
| QB-D12, D15, D16, D24 | fixed: the residual's gaps, the mirrored short, the 1% borrow, "Not enough data" | `33662d33` |
| QB-D18, D19, D21 | fixed: Backtests' costs and a 1% borrow, ruin, the deflated Sharpe on a matching grid | `54ee75c8` |
| QB-D11 | fixed: benchmark indicators on the periods both symbols have | `b7ec022b` |
| QB-D13 | fixed: DT11's residual source on closed daily bars; QB-D14 kept, ADR 0142 corrected | `ee1cc456` |
| QB-D3, D10, D14, D20, D23 | kept as they are (the user's decision) | |
| QB-D17, D22 | fixed (QB10c): the price-only index left out of its group's set and lab, a set across currencies in dollars | `fecf8a9b` |
| QB-D26 | fixed (QB10c): the regime sources chosen on the earlier half of the rows, judged on the later | `d2b881ef` |
| QB-D27 | kept, and the board says where the plan and the tests enter (QB10c) | `d2b881ef` |
| QB-26 | not asked yet: open for a later round | |

## The code review of QB9's own commits

`code-review` at high on `65abb523..HEAD` found nine; all fixed in `9c3cd8b1`:

1. After a Settings › Quant change, the Relations tab asked before the change was saved (300 ms later) and kept the old answer under the new key. Each query now sends the waiting change first (`savedNow`); a test failed before.
2. A singular window in the ETF lab's Every setting job was a 500 (QB-6 wrapped only the screens). It is a 422 `etf_lab_unavailable` with the note; a test failed before.
3. Ranking's left-out label for a missing research member, as in Relations (QB-16).
4. A feature's q (3 digits) on Ranking inside `data-digits`.
5. The forward record with the virtual table's sticky header and 28 px rows.
6. The singular-window note also names two symbols that move as one.
7. `qb_real_run.py` prints an answer's problem (status and body), not "start it first".
8. "Computed on" after a week in the display time zone (`computedAgo` moved to `formatClock.ts`).
9. The missing members' rows no longer show a pointer (`.picking` holds it).

## Real data

Asked of the user at the end of QB9: one Relations run and one Ranking run on the real research universe, the
universe loaded, with `cd backend; uv run python ..\scripts\qb_real_run.py` (it saves `data/qb-real-run.txt`). This
section waits for that output: the stocks kept, λ+ and the signals, the coverage against its 95% aim, the breaks; the
ranking's ICs by horizon, the gate, the candidates and the board. The on-screen numbers can be read beside it.

*Waiting for the user's output.*

## The evidence ledger

Every research number on the QB learn pages comes from this ledger, checked on 2026-12-12 against each paper's
abstract or listing. A number read from a secondary source says so on its page; the unchecked ones are left out.

| Claim | Number | Sample | Source | Check |
|---|---|---|---|---|
| Avellaneda-Lee, residuals against sector ETFs | Sharpe 1.1 | US 1997-2007 | Quantitative Finance 10(7), 2010 | checked |
| Avellaneda-Lee, residuals against principal components | Sharpe 0.9 | 2003-2007 | same | checked |
| Avellaneda-Lee, ETFs with volume | Sharpe 1.51 | 2003-2007 | same | checked |
| Avellaneda-Lee, the 2008 working paper's PCA figure after costs | 1.44 | 1997-2007 | working paper, 2008 | checked (not the published paper's) |
| McLean-Pontiff | 97 predictors; 26% lower out of sample, 58% lower after publication | US | Journal of Finance 71(1), 2016 | checked |
| Chen-Velikov | the average anomaly nets about 4 bp a month; the best about 10, combinations about 20; 204 anomalies | US | JFQA 58(3), 2023 | checked |
| Harvey-Liu-Zhu | a new factor needs t > 3.0; 316 factors | US | Review of Financial Studies 29(1), 2016 | checked |
| Jegadeesh-Titman 1993 | 3 to 12 month momentum significant; 6/6 about 1% a month | US 1965-1989 | Journal of Finance 48(1) | checked (the 1% from a secondary summary) |
| Jegadeesh-Titman 2001 | momentum continued in the 1990s; reversal 4 to 5 years out | US | Journal of Finance 56(2) | checked |
| Daniel-Moskowitz | crashes in panic states, after market falls, in high volatility; 1932 and March to May 2009 | US | JFE 122(2), 2016 | checked (the size of the 2009 loss is not: left out) |
| George-Hwang | nearness to the 52-week high explains a large part of momentum; no long-run reversal | US 1963-2001 | Journal of Finance 59(5), 2004 | checked (no size a month: left out) |
| DeMiguel-Garlappi-Uppal | 14 models, 7 datasets, none consistently beats 1/N; about 3,000 months for 25 assets, 6,000 for 50 | | Review of Financial Studies 22(5), 2009 | checked |
| López de Prado | HRP: lower out-of-sample variance than the critical line algorithm (Monte Carlo) | simulation | Journal of Portfolio Management, 2016 | checked (no number) |
| Laloux et al. | most eigenvalues of the S&P 500's correlation matrix inside the random band | S&P 500 | Physical Review Letters 83, 1999 | checked (the 94% is not: left out) |
| Plerou et al. | 1,000 largest US stocks, 1994-1995: GOE statistics; a few largest eigenvalues deviate | US | Physical Review Letters 83, 1999 | checked |
| Mantegna | the minimum spanning tree of correlation distances gives an economic taxonomy | DJIA, S&P 500 | European Physical Journal B 11, 1999 | checked |
| Frazzini-Pedersen | high beta, low alpha: US equities, 20 international markets, bonds, futures; BAB alpha about 55 bp a month | | JFE 111(1), 2014 | checked; the 55 bp is cited by a later replication (Herculano 2024), marked as cited |
| Novy-Marx-Velikov | BAB's alpha leans on micro and nano caps | | working paper, 2018 | checked (secondary) |
| Sullivan-Timmermann-White | the 26 Brock-Lakonishok-LeBaron rules expanded; 100 years of the DJIA; the rules lose power after the mid-1980s | DJIA | Journal of Finance 54(5), 1999 | checked |
| Brock-Lakonishok-LeBaron | moving-average and range rules beat buy-and-hold | DJIA 1897-1986 | Journal of Finance 47(5), 1992 | sample years from Sullivan et al. |
| Gervais-Kaniel-Mingelgrin | unusually high volume over a day or a week is followed by a rise over the next month | US | Journal of Finance 56(3), 2001 | checked (no size) |
| Elton-Gruber-Blake | survivorship bias in fund performance | funds since 1976 | Review of Financial Studies 9(4), 1996 | checked (the bp figure is not: left out) |
| Shumway; Shumway-Warther | missing delisting returns of negative delistings are large; about −55% for Nasdaq performance delistings | CRSP since 1962 | Journal of Finance 52(1), 1997; 54(6), 1999 | checked |
| Brown-Goetzmann-Ibbotson-Ross | survivorship bias in performance studies | | Review of Financial Studies 5(4), 1992 | citation only |
