# ADR 0097 — The meta-label filter: a second model on a saved model's trades, shown only

- Status: Accepted (2026-12-04)

## Context
AG6 (`docs/PHASE5_PLAN.md`): a saved model's board gives every entry its rules make, and AG5 (ADR 0095) measures its
record honestly, but nothing asked which of its trades are worth taking. Meta-labeling (López de Prado) answers it
with a second model that predicts whether the first model's trade earns. The user's answers 89 to 99 (PHASE5_PLAN
"The user's answers on AG6's model" and "before AG6") fix the two models, the rule that picks one, the refits, the
embargo, the spread, the null, the penalties and the inputs. The filter only adds: no number of the engine, an
indicator, a golden model, a saved model, the journal or an agent's hash moves; an agent opened before AG6 runs as
it did. No new dependency (numpy only); no boosting. Paper only (CLAUDE.md §10).

## Decision
- **The trades** (`app.agent.meta_filter`): the model's record as AG5 walks it (`record.walk_model`: its family
  walked forward again on its leaderboard run's symbols, windows and costs, then the saved model on the holdout).
  The walk now also keeps each run's trades (`SymbolRun.trades`, `Held.trades`, at the bars of the whole frame);
  nothing it computed before changes. The label: the engine's net return of the trade (both fills' costs) above 0.
- **The features**, read at the close before the entry's bar, `NaN` where unknown: the variance ratio's z, the
  volatility percentile, the forecast's P(up) at the profile's horizon, the bar's headlines, the order-flow imbalance
  and the median quoted spread of the last day sampled before the decision's day (`SpreadProfiles.daily`; A4b's
  curve reads later samples, answer 96). Each is the registered indicator's causal output (a property test runs the
  golden harness' `check_no_lookahead` on them; a feature built from the next close is caught). An unknown value is 0
  with a flag column; a feature known on under 30 % of the training trades, or constant there, is left out.
- **The weights**: each trade's average uniqueness in calendar time, $u_i = |T_i|^{-1}\int_{T_i} d\tau / c(\tau)$.
- **Two models** (`app.analysis.meta_models`, answers 89, 90, 98, 99), both on the features' mid-ranks in the
  training window (an increasing map of a feature changes nothing):
  - *Linear*: a Bayesian logistic regression on the standardised ranks, a Gaussian prior of precision $\lambda$ on
    the slopes (none on the intercept and the flags), the mode by IRLS (Newton, step halving), the Laplace posterior
    $N(\hat\beta, H^{-1})$ and the moderated output $\sigma(\mu / \sqrt{1 + \pi v / 8})$ (MacKay).
  - *GAM*: a penalised logistic GAM, each feature 10 cubic B-splines over equal knots on the rank scale (the
    rank's quantiles) with a sum-to-zero constraint (QR), a second-difference penalty and its own $\lambda_j$; the same IRLS, posterior and
    output. A linear term is the GAM's limit as $\lambda_j \to \infty$.
  - *The penalties* come from the Laplace marginal likelihood (REML) $V(\lambda)$ through the Fellner–Schall update
    $\lambda_j \leftarrow \lambda_j\,(\operatorname{rank} S_j / \lambda_j - \operatorname{tr}(H^{-1}S_j)) /
    \hat\beta^\top S_j \hat\beta$, iterated to its fixed point (`max |Δ ln λ| ≤ 1e-7`, or $V$ flat to `1e-10`). That
    fixed point is PQL's REML (the IRLS weights held at the mode), not the exact maximum of $V$ with $W$ moving with
    $\beta$: the update (Wood and Fasiolo 2017) needs no derivative of $W$ and converges; a safeguard that halved the step
    when $V$ fell stopped at neither point, so it was dropped. Read from the training window only: no trial is spent.
- **The rule** (answer 91), fixed in advance and read from the training window only: under 50 events of the smaller
  class (won or lost) no filter ("Not enough yet (12 of 50 events)"); EPV $= \min(\text{wins}, \text{losses}) /
  \text{edf}_{GAM}$ under 10 the linear model, 10 or more the GAM, with hysteresis from the previous refit's choice
  (up at 12, down under 8). Every refit's choice, why, EPV, edf and the features left out are kept. The rule's text
  is hashed (`RULE_HASH`) and shown.
- **The walk** (answers 94, 95): a refit at the start of each of the leaderboard run's out-of-sample windows before
  the holdout, and of the holdout, on every trade whose label was known the profile's reversal window $H$ (Day 12,
  Swing 70, Position 20, Long-term 12 bars) before the window starts: exit bar $e$ with $t_{e+H} < T_k$ (purged and
  embargoed, expanding). A trade still open at the end is never in a training set. One more refit on every trade
  known at the record's end is the tickets' model. Tests: refit $k$ reads exactly the labels known by its window
  (changing every later label moves neither its choice, its $\lambda$ nor its window's P), and the window's own trades
  move neither its choice nor its $\lambda$.
- **Take** when $p\,W - (1 - p)\,L > 0$, $W$ and $L$ the weighted average win and loss of the training trades.
- **With and without**: a trade passed on is flat over its bars (each bar's return from its entry to its exit made 0;
  an exit bar that another trade enters on is that one's), and both records' daily returns as AG5's: the Sharpe, the
  hit rate, the average win and loss, and the Deflated Sharpe, whose trials are the profile's leaderboard trials and
  the filter's (`meta:<profile>`, one a symbol with a record for each model and rule hash), pooled on each symbol (the most of a
  symbol, the symbols' mean variance).
- **The null** (answer 97): over the windows with a fitted model, the mean net return of the trades taken against
  1,000 random filters that take as many of each window's trades (seed 0), $p = (1 + \#\{\bar r^* \ge \bar r\}) /
  1001$: an edge under 0.05, else "No edge found"; from 20 trades taken by a fitted filter. A planted edge beats it
  and noise does not (tests).
- **The calibration**: P(earn) against the label, AG5's reliability diagram and Brier.
- **Computed** once a model in a background thread (`Filters`, the `Background` AG5's `Records` now shares) and
  stored for good (`DocumentStore("meta_filters")`, with every trade: the tickets' model is fitted again from them,
  the same numbers); a failure is tried again an hour later. Each document keeps the saved model's fingerprint
  (a hash of its strategies document): a model deleted and another saved under its name (the leaderboard numbers
  a save after the highest left) is walked again, not read from the old one's document. AG5's records get it too; a
  record stored before it is kept as it is.
- **API**: `GET /api/recommendations/{profile}/filter[?model=]` (ready, computing or failed with why; the newest 200
  trades). A board read now gives each ticket a `filter` line: take or pass, P(earn), the model and its EPV, or why
  there is none; an entry's at the last close, a held position's at the close before its entry, none for a close.
  A past day's board has none (the tickets' model learnt from trades closed after it), and the board the agent
  service makes (an account's scheduled board, a paper agent's) has none: its stored documents leave the field out,
  as before AG6, and no hash moves.
  The board does not start the walk; the card does.
- **The UI** (answer 93): a **Meta-label filter** card under the board (the verdict, the table with and without, the
  curve, the refits, the tickets' model's curves a feature with ± 2 posterior deviations, the calibration, the newest
  trades), and a **Meta-label filter** row in the ticket's Forecast section. Under every threshold: "Not enough
  yet", never a number.

## Consequences
- Shown only: acting on it (an account's or an agent's trades) is a later round, and only once it beats the null.
- A model with few trades (most Long-term and Position models) shows "Not enough yet" for years: 50 events of the
  smaller class is a high bar on purpose.
- The first card of a model waits for one walk (a minute or two, in the background).
- The scheduled board shows no filter line until the board is read again (a field changed or Refresh).
- Golden scalar models check IRLS and one Fellner–Schall step at `rtol=1e-9, atol=1e-12`; the fitted $\lambda$ is
  checked as the fixed point (one more update moves it by under 1e-5 in log).
