# ADR 0201 — Two of XY17's known limits: a weekly run's drawdown days, a research card through a Stop

- Status: Accepted (2026-12-19)
- Round: XY18 (`docs/XY_PLAN.md`), added after the close at the user's request; the answers are in "Answers
  (2026-12-19, before XY18)". It amends ADR 0198's known limits. No number of a daily or intraday run moved.

## Context
XY17 left three known limits (ADR 0198). The user picked two to fix and left PSAR's lookback as a documented limit
(`docs/indicators/parabolic-sar.md`).

## A weekly or monthly run's drawdown before 1990
Outside the calendar's known range (the NYSE's starts in 1990, ADR 0172) a period counted the run's own bar days, so
on 1W or 1M bars its weeks or months: the 1929 drawdown of `^GSPC` on 1W showed about 52 "sessions" a year.

- A weekly or monthly run now counts, outside the calendar, the symbol's daily bar days (`BarService.get_bars` on 1D,
  the same read as the week's last day in `row_days`), and before the first daily bar every weekday
  (`np.is_busday`, holidays counted: about 261 a year against 252). `outside_sessions` builds them;
  `drawdown_periods` takes them as `outside`. They are read only for a run that starts before the calendar, and a
  read that fails (offline, a breaker open, no daily data) counts weekdays: a drawdown's day count never fails the
  run.
- A daily or intraday run is unchanged: its own bar days are its sessions. Inside the calendar nothing changed.

## A Stop while a research run is proposed
A Stop cancels the answer's task, but not the worker thread where `proposals.check` starts the run (NT7), so in that
window a run could start with no card: no progress, no Stop, no `<research>` line, and still one of the day's ten.

- The research proposal's check is awaited through `asyncio.shield`. On a cancel the code waits for the check, keeps
  the card in the answer's parts and its tool result (`STARTED`) in the history, then re-raises: the answer is
  stopped as before, and the next question reports the run. It keeps waiting through every further cancel (a second
  Stop, or the page closing), so none of them can drop the card, but at most `STOP_WAIT_S` (10 s) from the first:
  a check that hangs (a provider read stuck in its backoff) ends the answer anyway, without its card, so the
  conversation is never held open.
- `anyio.CancelScope(shield=True)` was tried first: it does not hold back asyncio's native `Task.cancel()`, which the
  Stop route sends. Only the research proposal is shielded; its check takes milliseconds, so a Stop is not felt as
  slower. The other proposals start nothing and stay cancellable at once.

## Consequences
- ADR 0198 keeps PSAR's lookback as the one known limit of the three; the ROADMAP's later item names only it.
- Tests: `test_a_weekly_run_before_the_calendar_counts_the_daily_bars_then_weekdays` (1929 weeks, daily bars from
  the fourth week, a missing holiday) and `test_a_stop_while_the_research_is_proposed_keeps_its_card` (a slow fake
  check, a Stop in it), each failing without its fix.
