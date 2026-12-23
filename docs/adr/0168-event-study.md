# ADR 0168 — The first research: an event study of any condition, expression, time window or event (NT5)

- Status: Accepted (2026-12-14). Amended 2026-12-23: the research universe's prices are adjusted for dividends (below)
- Round: NT5 (`docs/NT_PLAN.md`); the user's answers are in "Answers (2026-12-14, before NT5)". Builds on ADR 0165
  (watchers), ADR 0166 (expressions), ADR 0167 (follow-ups), ADR 0161 (LP9's groups), ADR 0147 (QB3's family and
  FDR), ADR 0122 (DT1's random bar), ADR 0150 (LP1's calendar) and ADR 0148 (QB4's research universe).

## Context
The user wants to ask "what happened after X?" of anything they can watch: a condition, an expression, a time of
day or week, or the days around an event, on one symbol, a list, a watchlist or the S&P 500 point in time, and
then follow a condition that held up as a watcher whose record is set against the study. The answer must be honest:
net of costs, against the same bars without X and against chance, with every trial of a family counted.

## Decision
- **X is a watcher's condition.** The request's filters are LP9's groups (with NT3's expressions) read as a watcher
  reads them (`alerts.readable`, `watch.verdicts`, `watch.step` with trigger `every`); the time window becomes
  expression rows on the `calendar` indicator (`weekday`, `month`, `hour`); a window around an event (earnings,
  dividend, holiday, early close, Bank of Israel) is a mask ANDed before the edges. An occurrence is a bar where X
  turns true. So whatever is studied can be watched, and Watch this fires on the same bars. Age (days) and the
  indicators that read later bars are refused.
- **Known instants.** Bar 0 of an event is the first bar that closes after it was known: earnings before the open at
  that day's open, after the close or unknown at its close; a dividend at its ex date's open; a holiday at the next
  session's open; an early close at its day's open; a rate decision at 16:00 Israel time. Only the kinds published
  in advance may start before 0.
- **Returns and costs as NT4.** Entry at the next bar's open, exit at the close `h` bars on; Settings › Backtests'
  commission and slippage and half a spread a side (measured intraday where sampled, else Settings' assumption),
  through `setup_history.net_r`; MFE and MAE by DT1's walk.
- **Honest statistics** (`app/analysis/event_research.py`, formulas in its docstring). Episodes (`keep_episodes`,
  `h - 1`: windows apart, as a follow-up's next trade); the edge is each occurrence's net over its own symbol's
  baseline mean; dates (the UTC day) are the clusters; the stationary block bootstrap draws each date's sums and
  count together, so the intervals are of the occurrences' mean (a ratio); Newey-West on every occurrence as a
  check; matched random times per symbol and year; by year and by G1's regime; QB3's FDR over the run's whole
  family (every variant, horizon, the set and each symbol). Every run records each condition, value and horizon
  among its set's trials (`trials.record`), and the answer says how many were tried.
- **The run** is a job (the Planner's jobs: progress, Stop) with the study in a spawned worker; the research
  universe reads cached daily bars only and counts an occurrence only while its symbol was a member; one symbol's
  failure is its note. Results are kept by a hash of every input (the request, the settings read, each symbol's
  bars, membership, spreads and events): 20 in memory, up to 50 saved by name in `app.db`'s `event_studies`.
- **Watch this** makes an NT2 watcher (trigger `every`) on the study's symbol, watchlist or universe with an NT4
  follow-up plan at the chosen horizon and no stop or target, and a `ResearchLink` (the study's n, mean net and its
  interval). `FollowUpRecord.research` compares the record with it; `decayed` when the record's interval of the
  mean misses the study's. Off, with the reason, for a window around an event, for symbols typed by name, and under
  the minimum.
- **The screen** is Sectors › Events; CSV of the summary and the occurrences (LP10); Settings › Quant's Event
  studies (horizons, default horizon, minimum).

## Consequences
- Every existing number is unchanged (`tests/api/test_nt5_unchanged.py`: G1's event study, every alert kind, NT2
  and NT3 watchers, follow-ups, the registry and the settings document).
- A study of the past, not a promise; with enough conditions tried one passes by chance, which the trials count
  makes visible. A Stop waits for the study a worker is in. The UTC day is the cluster: a session across UTC
  midnight would split its day.

## Amendment (2026-12-23, the user's decision)
The research universe's bars, and an indicator's benchmark on that set, were read from the cache as they are: adjusted
for splits and not for dividends, although the study said "adjusted". A dividend inside a window counted as a loss, in
the occurrences and in the baseline alike, and a condition could turn true on the ex-date alone. They are now adjusted
for dividends, as every other set's are and as the watcher Watch this makes reads them. A run asked again reads new
bars, so it is a new study with a new id; a study saved by name, and the study a watcher's record is set against, keep
their numbers.
