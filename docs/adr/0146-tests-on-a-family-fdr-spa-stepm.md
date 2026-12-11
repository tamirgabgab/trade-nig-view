# ADR 0146 — Tests on a family of strategies: Benjamini-Hochberg FDR, Hansen's SPA and Romano-Wolf StepM (QB3)

- Status: Accepted (2026-12-11). Round QB3 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-11,
  before QB3)". Builds on B4's evaluation (`app.backtest.evaluation`: the stationary bootstrap, PBO, the Deflated
  Sharpe and the trials registry), the leaderboard (ADR 0057 and its AG rounds), the ETF lab (ADR 0145), the Odds
  tab (DT11, ADR 0130) and Settings › Calculations' draws and seed (DEF6, ADR 0131).

## Context
The Deflated Sharpe corrects one strategy's Sharpe for how many were tried; it does not say which members of a scan
are better than the benchmark once the whole scan is counted, and the trials registry keeps only Sharpes. A sweep of
400 points, a leaderboard run's 14 rows on a symbol and the ETF lab's 67 settings each ask that question. The plan
asked for the three standard answers, numpy only, with a scalar-loop golden model, and for the result in words beside
DSR and PBO.

## Decision
- **The hypotheses.** A family is one scan's run. Each member's excess over the benchmark on the same bars,
  $d_{t,k} = r_{t,k} - r_{t,0}$, is $H_k: \mathbb E[d_k] \le 0$. Benchmarks: buy-and-hold on the same bars (the
  sweep, the luck panel as a family of one, the leaderboard per symbol), the ETF and 1/N (the ETF lab, two tests),
  the constant base rate (the Odds tab's sources). Members whose excess is identical (they traded alike) are one
  hypothesis (`np.unique` on the columns) and share the result.
- **The bootstrap (`evaluation.family_means`).** Politis-Romano's stationary bootstrap through the existing
  `stationary_index`, the same indices for every member. The resampled means are one matrix product,
  $\bar D^* = W D / n$ with $W_{b,t}$ the counts of bar $t$ in draw $b$ (`bincount` per chunk): 0.03 s for 400
  members × 2,520 bars × 1,000 draws against 2.9 s for gathering, identical to $6\cdot10^{-18}$. So the sweep
  computes its family inside its own response, the ETF lab inside its existing grid job, and no new job exists.
- **The block and the size.** The mean block is Settings' days in bars, at most a quarter of the sample: a block
  near the sample's length makes most draws a rotation with the same mean, and the spread collapses (found in the
  code review on 1m bars, 21 × 390 bars against ~2,700). A family whose draws × bars × (members + 1) exceeds
  $5\cdot10^{10}$ is not tested inside a request (`MAX_WORK`): its field is null.
- **Studentisation.** $\hat\omega_k^2 = \frac nB\sum_b(\bar d^*_{b,k} - \bar d_k)^2$, $t_k = \sqrt n\,\bar
  d_k/\hat\omega_k$. A member with no variation relative to its scale ($\max|d - \bar d| \le 10^{-10}\max|d|$, or
  $\hat\omega$ at float noise) is not tested: $t$ is null and $p = 1$.
- **p-values.** Every bootstrap p-value is $(1 + \#\{x^* \ge x\})/(B + 1)$ (Davison and Hinkley), never
  $\#\{x^* > x\}/B$. **Deviation from the plan's sketch:** with $B = 1000$ the plain share was anti-conservative in
  the Monte Carlo (BH at 19% under a complete null, SPA at 9%); with the $+1$ and $\ge$ they measured 10.8% and 6.1%
  over 3,000 families (the exact $t$ gave 5.5% on the same data), within the Monte Carlo's noise.
- **Benjamini-Hochberg / -Yekutieli (`evaluation.fdr`).** q-values: the reverse running minimum of $c\,m\,p_{(i)}/i$
  capped at 1, $c = 1$ (BH, default) or $\sum 1/i$ (BY, Settings › Quant). A discovery is $q \le$ Settings' $q$.
- **Hansen's SPA.** $T = \max(\max_k t_k, 0)$; recentred by $g^l = \max(\bar d, 0)$, $g^c = \bar d\,\mathbf
  1\{\bar d \ge -\hat\omega\sqrt{2\ln\ln n/n}\}$, $g^u = \bar d$ (White's Reality Check), lower ≤ consistent ≤ upper.
- **Romano-Wolf StepM.** Studentised stepdown on the active set with the same $(1 + \#)/(B+1)$ rule; a rejected
  member **Survives the family**. StepM decides the words on every screen (the user's answer); BH's q, the
  member's own p and SPA's three p-values stand beside it. Harvey, Liu and Zhu's $t > 3$ is a note on the row.
- **Settings › Quant › Family of strategies:** `fdr_q` 0.10, `fdr_method` bh, `family_alpha` 0.05,
  `family_block_days` 21 (scaled to bars by the bars a year over 252). Draws and seed are Settings › Calculations'.
  `SCHEMA_VERSION` is unchanged (new fields with defaults).
- **Requests.** `FamilyParams` (q, method, alpha, block_days, draws, seed) rides on the sweep, the luck check (its own
  draws and seed win), the leaderboard's run config and the ETF lab's grid job. The frontend sends only the fields
  that differ from the defaults (`familyParams`), so a run's cache key reads as before at the defaults; the
  leaderboard sends them whole because its config is compared as JSON to resume.
- **Leaderboard: daily excess kept beside the run.** Each finished row's out-of-sample walk is reduced to one excess
  a day per symbol (the day's last bar's equity against buy-and-hold's: intraday profiles become daily, 252 a year)
  and saved as `.npz` (`allow_pickle=False`) under `data/leaderboard-returns/<profile>/`, cleared when a new run
  starts. When the run is done, each symbol's rows on their shared days are one family; the result is stored in the
  run's document (`family`, a symbol each) with its params, so the screen reads it without a bootstrap (an API test
  times the read under 200 ms). A row counts the symbols it survives on (`survives` of `tested`), a symbol's row
  carries its `FamilyTestRow`, and a saved model's evidence keeps `survives` for the agent's ticket (a mark only: no
  account's decision changes).
- **Odds.** Each source's p-value is the one-sided Diebold-Mariano test of its Brier loss against the constant's on
  the same rows (HAC variance with $h - 1$ lags, `calibration.skill_p_value`); BH over the sources gives the q-value
  and "Beats the constant" / "Not shown better".
- **Display.** `FamilyVerdict` and `FamilySummary` say it in words; p, q and SPA through `format(v, 'stat')` inside
  `data-digits`; "a candidate to study, not a proven edge"; never "buy" or "proven".

## Consequences
- No existing number, id, param name or default changed (`test_calc_defaults` pins them); new response fields are
  optional.
- Tests: hand vectors (BH and BY on six p-values as fractions, with ties and $p = 1$; a benchmark, a winner and a
  loser), a scalar-loop golden model on the same indices (`tests/golden/family_models.py`, rtol 1e-9, atol 1e-12),
  Monte Carlo size (300 families each, level + 3 binomial SD), BH's FDR on mixed p-values, hypothesis properties (BH
  order-invariant, BH ⊇ Bonferroni, BY ⊆ BH, a poor member never lowers SPA, StepM monotone in α), timings
  (50 × 2,520 × 1,000 under 1 s, 400 under 2 s) and the API fields on every screen. No lookahead test applies: the
  tests are statistics of a whole sample, not a value at bar $t$.
- The leaderboard's walk does not depend on the family settings: the resume check compares the config without
  `family`, a stopped run resumes with the family settings asked now, and Run on a done run whose only change is
  `family` tests the same rows again from the kept returns, walking nothing. A row with no kept returns (walked
  before QB3, or its file removed) leaves the whole run untested rather than testing a part of the family. The ETF
  lab says "Other settings (its tests on the family)" when its kept grid used other family settings.
- With 1,000 draws no p-value is below about 0.001; on short samples BH can exceed $q$ a little (the learn page says
  so).
- Learn page `docs/indicators/multiple-testing.md`; the guide's Settings › Quant, Strategies, Research and Odds lines.
