# ADR 0149 — The relationships lab: a denoised matrix, clusters, the tree, correlation breaks and factor exposure (QB5)

- Status: Accepted (2026-12-12). Round QB5 of `docs/QB_PLAN.md`; the user's answers are in "Answers (2026-12-12,
  before QB5)". Builds on the research universe (QB4, ADR 0148), the residuals (QB1, ADR 0142), conformal ranges
  (`app.analysis.conformal`), the family tests' FDR (QB3, ADR 0147), the Planner's jobs (M8, ADR 0102) and the alerts
  (G8, ADR 0082; DT7, ADR 0127).

## Context
The Sectors view had a correlation heatmap of a handful of ETFs. QB5 asks for the whole research universe: which
stocks move together once the noise of a 500 × 500 estimate is removed, how they cluster, which stock has stopped
moving with its sector, and how much of a stock's, a strategy's or an account's return the market and the common
tilts explain. The work is heavy (a matrix over 500 stocks and a rolling range per stock) and must not slow the app;
a screen must answer within 200 ms.

## Decision
- **The cores** (numpy only, the user's answer; scipy and statsmodels are not installed): `app.analysis.relations`
  (standardise, correlation, Marchenko-Pastur's edge with $\sigma^2 = 1 - \lambda_1/N$, denoise by the noise
  eigenvalues' mean keeping the trace, Mantegna's distance, Prim's tree, average-linkage clusters cut at the signals'
  count, a group's tree capped at the most connected nodes), `app.analysis.breaks` (Fisher's z of the rolling
  correlation, a one-sided split-conformal lower bound over the finite days of the last `history` days that end a
  window before t, its p-value, the coverage of the last year) and `app.analysis.factors` (OLS with an intercept,
  Newey-West with Bartlett weights and $L = \lfloor 4(T/100)^{2/9}\rfloor$, no small-sample scaling, each factor's
  part a year, a sentence by rule). Each is a DUT: hand vectors, a golden scalar model (`tests/golden/
  relations_models.py`, rtol 1e-9 and atol 1e-12; the rebuilt matrix at atol 1e-10, eigen-decomposition order), and
  hypothesis properties (the denoised matrix symmetric, unit-diagonal, trace N, PSD; the distance a metric; the tree
  spanning; no lookahead in the breaks; the regression invariant to scale and shift).
- **The run** (`app.api.relations_run.Relations`): a Planner job (`kind = "relations"`, progress, Cancel) that reads
  the panel in its thread, symbol by symbol from the cache (no download: offline from the fixtures), on SPY's closed
  sessions; the stocks are the research universe's members on the last day (point in time) plus the trading
  universe's US stocks, each with at least 95% of the days. The memory check (ADR 0129) refuses a panel too large.
  The matrix stage and the break chunks (100 stocks each) run in a `ProcessPoolExecutor` (spawn) so a Cancel lands
  between stages. BH runs over the whole scan. The result is a JSON summary in `app.db` (`relations` document store,
  with `computed_at`, a hash of the inputs and the settings' key) and an `npz` of the arrays under the data folder,
  read once a run. A background thread starts the run after a session closes or when Settings › Quant changes
  (checked every 15 minutes), once 95% of the stocks have a bar on the newest session (read through the backfill
  queue, which refreshes a stale symbol); an attempt that failed or was cancelled waits for a new session or new
  settings, so a Cancel holds. A click while it runs joins it. The arrays file carries its run's `computed_at`, so a
  read between saving the arrays and the summary never pairs them wrongly.
- **The API**: `GET /relations` (summary, stale flag, job, groups), `POST /relations/run`, `GET /relations/jobs/{id}`,
  `GET /relations/map?group=` (watchlist, sector, cluster or the trading universe), `GET /relations/series?symbol=`,
  `GET /relations/factors?symbol=`, `POST /factors` (a backtest's days and equity) and `GET /accounts/{id}/factors`
  (the account's equity in dollars, before the shekel's rate). Every read but the factor regressions answers from
  the stored run; a test holds them under 200 ms.
- **The break alert**: a new kind, `BreakRule {kind: "break", watchlist}`, symbol `*`. It reads the stored run through
  a callable the app gives `AlertService` (`relations.watchlist_breaks`), runs **BH over the watchlist's own stocks**
  (not the scan: with 756 calibration days the smallest p is about 0.0013, so one stock never passes BH over 500),
  arms on the first run it sees, fires one firing per stock newly broken (the firing names the stock), and again
  only after a run finds the stock back inside. `_apply` takes a list of firings.
- **The ticket's line**: `Ticket.relation` (`TicketBreak`), set on the board of now from the stored run; shown only.
- **The screen**: Sectors › Relations (the run's facts, Recompute with progress and Cancel, the stale warning, a
  group's tree as an SVG radial layout coloured by sector, the clusters, the breaks in a virtualised table, a stock's
  rolling correlation against its range and its factor exposure). The factor card also shows in the Backtest's
  Calendar tab and in a paper account's detail. Settings › Quant gains a Relationships group.

## Consequences
- The learn pages `relationships` and `factor-exposure` give the formulas and say the factors are long-only tilts,
  not the academic long-short factors; FF5 with momentum and portfolio optimisation stay out of scope.
- $\sigma^2 = 1 - \lambda_1/N$ assumes a market mode: on a few unrelated stocks every eigenvalue is a signal (the
  learn page says so). On the research universe the market mode is always there.
- A second correlation definition (rolling, `sectors.rolling_correlation`) is reused, not copied; HRP's single
  linkage (`backtest.portfolio`) is unchanged.
