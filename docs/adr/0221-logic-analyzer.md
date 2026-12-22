# ADR 0221 — The Logic analyzer: a rule as 0/1 lanes under the chart, with its firings

- Status: Accepted (2026-12-22)
- Round: LK9 (`docs/LK_PLAN.md`); extends ADR 0165 (watchers), 0166 (expressions), 0217 (gates) and 0219 (the rule as
  one tree). No verdict, firing, message or saved rule changes. No new dependency, no schema version.

## Context
The Watch board says what a watcher misses now. "Why did it fire here, and why not there" needs every bar. The user
answered four questions before the round, each with the recommendation: a watcher and an Expression indicator open, one
at a time, under the chart (not from the event study or the screener); up to 12 lanes, the form's groups open and an
expression folded; a full triangle for a firing in the log, a hollow one for one that would have fired, an x for a rule
that became true and did not fire, with its reason; the chart's symbol is followed, its interval is not.

## Decisions
- **Nothing is judged twice.** A lane is an array the app already computes:
  - the rows, the groups and the rule are the check's own (`watch.verdicts`, which now hands out its groups too);
  - an expression's parts are the board's (`board.read_rule` with `keep`, which keeps each condition's whole series
    where the board reads the last bar);
  - the firings are the check's state machine (`watch.step`), which also tells what it swallowed and why; an edge
    that Held for never reached is found on the verdicts (`watch.fell_short`).
  The live check and the board pass none of these arguments and do no more work than before.
- **`POST /api/lanes`, over the whole history, answered on the chart's window.** The machine's state on a bar depends on the
  bars before it, so a window never starts it: the same bar has the same mark whatever is loaded on the chart.
- **A watcher is read as its check reads it:** on its own interval, dividend adjustment and hours, not on the chart's. The
  page lines the two up by the bars' times: a chart bar the rule does not have is blank. When the chart shows other
  bars the header says so and offers to match them. A research watcher's member is read on the member's own bars and
  sector, as its nightly check reads it. On another interval there are no lanes, since a lane resampled to
  another bar would be neither. An expression is read as its line is drawn, on the chart's bars.
- **Three marks, three facts.** *In the log* is what was sent. *Would have fired* is the same machine without the log: a bar
  before the watcher was made, one while it was paused, or another symbol. *Did not fire* carries the reason: re-arm
  (how many of the false bars it had), the cooldown (which bar of it), Held for (how many true bars it reached). A bar
  of the log keeps its mark even where the machine, run on today's data, says otherwise: the log is what happened.
- **Undecided is its own look,** dashes in the middle of the lane: a warm-up is not false. The bar still forming is faint
  and has no mark.
- **Drawn by one series primitive** (`chart/laneLayer.ts`) on an empty line that holds a pane of its own (`CLAUDE.md` §7);
  its legend is a React component whose rows are the same pixels high as the lanes. A true run is at least one pixel
  wide, so a one-bar pulse does not vanish when zoomed out. The pane takes the height of its rows, at most 60% of the
  chart, and again only when the rows, the panes or the chart's height change, so a dragged separator stays.
- **At most 12 lanes, and the server chooses them:** the page sends the lanes turned by hand (`toggled`), the answer holds
  the first 12 open and how many more there are. A fold is therefore another request; the old lanes stay until it is
  in. A long rule may have nothing to fold (20 rows in one group), so the lanes left out are shown in turns under the
  rule's own (`skip`).
- **Not stored.** Which rule is open, and what is folded, last until the page is reloaded.

## Consequences
- About 70 ms for a rule on 26 years of daily bars; 1.6 s and 440 MB at the peak on a million one-minute bars.
- The tests compare the lanes with the Expression indicator's own line and with the board's row on the last closed
  bar, the marks with the watcher's own firings, and check on random verdicts that every edge is told once and that a
  mark reads no later bar.
- The gate schematic (LK12) can show live values from the same answer.
- A Python strategy's watcher has no rows and no lanes.
