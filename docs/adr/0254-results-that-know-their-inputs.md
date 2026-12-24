# ADR 0254 — Results that know their inputs

- Status: Accepted (2026-12-24)
- Round: UI1 (`docs/UI_PLAN.md`). Amends ADR [0195](0195-the-planners-results-as-a-story.md) (the results as a story). One new
  field in a response; no existing number moves, no `app.db` migration, no new dependency.

## Context
The Planner and the backtest run on a button. An input edited after a run left the old results beside it, with nothing to
say so: ₪371,628.59 stood beside a deposit of ₪99,000 that it never knew. Two runs could be compared only from memory, and
the plan's course over time was in tables of 120 and 300 rows.

## Decision
**The test is on the requests.** A run keeps the key of the request it sent (`ranWith`). The results are of other inputs
when the request the form would send now has another key. So a value put back removes the mark by itself, a field the plan
does not use never sets it, and a setting it reads (Settings › Tax, the issuers, the Equity tab) does. Each tab subscribes to
those through one hook, `useRequestSources`, so that the request it compares, and the one its buttons send, is always today's.

**Marked, not removed.** A line over the results, the numbers at 0.7 opacity and without colour (0.85 in the Contrast theme),
and **Run again**, which runs the same button. They stay readable: comparing with them is why the input was changed. In the
Planner the line stays at the top while the results scroll.

**The backtest marks only its own form.** A run remembers that the form started it; an idea's run or a saved one is never
marked. Another symbol on the chart is no change, since the results name their own. A commission that was not typed follows the
kind of the run's symbol, a coin or a stock, whatever the chart shows.

**Ctrl+Enter runs** from any field (`isRunKey`, one test for both). A field that took the key, a dialog and a refused value
keep it from running.

**A difference has two references.** Under each headline number of Market and Apartment is its change from the previous run of
other inputs, or from the run the user kept. The baseline is the browser's (`chartlab.planner-baseline`): the headline
numbers, the run's dollar rate and the day, one a tab and an option. Two dollar amounts are each at their own run's rate, as
the cards show them, so the difference is the one between the two numbers seen. No gain or loss colour: more tax or a larger
loan is no gain.

**Two charts, one component** (`PlannerLinesChart`, which Compare's net worth now uses too). Market draws the value, the
deposits and the value in shekels of the first deposit's day, which the path carries as `real`: the backend divides by the
plan's own CPI, from the first deposit as typed, as **Net value, real** does. Apartment draws the value, the balance and the
net worth if sold on that day. Under **Buy the dip** the lines are of what was bought and the note says so, as the summary's
Value at the end is.

**A year is a row.** `PlannerTable` folds more than twelve months into calendar years: an amount paid is summed, a balance is
the year's last. The CSV keeps every month.

- *Not chosen:* running by itself on each edit (a simulation is seconds of work, and a half-typed number is an input);
  hiding old results; the difference in Compare and Withdraw (their results already set options beside each other); marking
  Evaluate's own results (the sweep, the walk-forward, the luck test), which belong to the run they name; a baseline in
  `app.db`.

## Consequences
- A new field that a request reads needs nothing. A new store that a request reads must be added to `useRequestSources`, or a
  change there will not mark.
- The previous run lives with the tab: an option switched or a page loaded again forgets it. The baseline does not.
- A window writes the baselines after reading what another window kept.
