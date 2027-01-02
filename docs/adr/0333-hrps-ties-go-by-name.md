# ADR 0333 — HRP's ties go by name, on every computer

- Status: Accepted (2027-01-02)
- Round: AG12, item 11 of "Open" in [PHASE5_REVIEW.md](../PHASE5_REVIEW.md), on ADR 0143 (HRP) and 0332 (a number moves only with a version). `app.db` stays at version 21.

## Context
HRP orders the symbols by the distances between the columns of $d_{ij} = \sqrt{(1-\rho_{ij})/2}$, and ADR 0143 has a tie, within $10^{-12}$, go to the names that sort first. The
diagonal of $d$ is 0, but the code took it as the root of $1 - \sigma^2/(\sigma\cdot\sigma)$, a rounding of about $10^{-16}$: it came out as 0 or about $10^{-8}$, by the symbol and
the processor. Distances that tie then differed by about $10^{-8}$, and that noise chose the order instead of the names. The golden model has a diagonal of exactly 0, and its tests met no tie.

Every distance ties when the correlations are all equal, which is what Ledoit-Wolf gives when it shrinks the whole way to the constant correlation. That is a real case. On 18 US stocks
and ETFs (10 years to 2026, 60 random sets of each size, a window every 21 days or 4 weeks; Yahoo's bars, not in git):

| Returns | Symbols | Windows | Shrunk the whole way | Weights that move | Largest move of one weight |
|---|---|---|---|---|---|
| daily, 252 | 4 | 6,480 | 307 | 92 | 2.57 points |
| daily, 252 | 5 | 6,480 | 91 | 41 | 14.49 points |
| daily, 252 | 6 | 6,480 | 36 | 16 | 9.21 points |
| daily, 252 | 8 | 6,480 | 21 | 13 | 2.21 points |
| daily, 252 | 10 | 6,480 | 3 | 2 | 6.76 points |
| weekly, 52 | 4 | 6,780 | 1,095 | 342 | 7.97 points |
| weekly, 52 | 5 | 6,780 | 691 | 353 | 16.02 points |
| weekly, 52 | 6 | 6,780 | 292 | 158 | 13.17 points |
| weekly, 52 | 8 | 6,780 | 69 | 50 | 3.47 points |
| weekly, 52 | 10 | 6,780 | 29 | 28 | 7.34 points |

No window moved that was not shrunk the whole way. With three symbols or fewer no weight moves: the first by name is alone in its half whatever the order of the others. In another 8,325 windows, of four to six symbols, the code
before differed from the golden model in 188 (205 under another kernel of the matrix library, where 69 also changed with the order the symbols were given in); the code after differs in none, under both.

## Decision (the user's, 2027-01-02)
- **The diagonal is set to 0.** The formula, the tie of $10^{-12}$ and the golden model stay as they are.
- **`ENGINE_VERSION` is 2.** An account that ran since ADR 0332 goes on, and its next run writes `engine 1 → 2`; its past is decided again with the new order where its weights tie.

## Added by the round's review
- **Reconciliation says when a decision is from before a version changed**, found missing by the round's review: its final run is today's code, so a decision of an older version that differs is
  "Unexplained" with nothing beside it. The evidence column now says "Decided before a formula changed: engine 1 → 2" (an indicator's version as well). It stays unexplained and counted. A reason of its own, "Formula
  changed", was written and dropped: which model read what, what followed what and what had differed before the change would each have been a guess, and a wrong one hides a real fault.

## What moves
- A paper account weighted by HRP, on four symbols or more, at an entry whose covariance was shrunk the whole way. Of the recorded runs, whose symbols are not correlated, that one alone:

| Run | Trades or events | Net profit | Last equity | First difference |
|---|---|---|---|---|
| account_hrp | 215 -> 215 | 11,600.88 -> 11,601.68 | 111,600.88 -> 111,601.68 | events[16].units: 404.1877612192191 -> 404.14506527417774 |

  The numbers before are one processor's: the same code gave a profit of 11,598.16 under another kernel (Prescott). The numbers after are the same under four.
- The HRP row of Research › Portfolio (`app/analysis/optimal.py`), and its record out of sample, under the same condition. It is computed when asked and nothing of it is stored.
- Nothing else: no other weighting, no backtest, no leaderboard, no trend portfolio.

## Limits
- **The mark is every account's.** The engine has one version, so an account of another weighting that ran since ADR 0332 is marked **Formula changed** too, with no row of its journal moved.
  One that did not run since then takes version 2 with no mark (ADR 0332's limit), an HRP account included. Reconciliation has no version to name for
  a decision from before ADR 0332, and says that: "Decided before the versions of the formulas were recorded".
- The past orders and fills of such an HRP account, decided again with no `version` row beside them, can make one "While ChartLab was closed" note: ADR 0332 keeps a note back only beside that row.
- Where all the correlations are equal there is no cluster to find, and an order by name is a convention, not a better one. It is the same one on every computer and in every order of the symbols.
- Two symbols that move exactly alike ($\rho = 1$) still have a distance that is the root of a rounding.

## Tests
`test_a_decision_from_before_a_new_formula_says_so_and_stays_unexplained` (after a run took the version, and before one did), `test_a_decision_from_before_versions_were_recorded_says_so`. `test_hrp_of_one_correlation_matches_the_loops` (golden; it fails on the code before under two kernels). The HRP account is recorded on its four symbols again, where ADR 0332 had to leave it on two, and the
recordings read the same under four kernels (Prescott, Nehalem, Haswell, SkylakeX: the largest difference 1e-13).
