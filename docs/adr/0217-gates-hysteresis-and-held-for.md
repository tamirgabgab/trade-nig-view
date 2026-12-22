# ADR 0217 — Gates, a Schmitt trigger and "held for k bars"

- Status: Accepted (2026-12-22)
- Round: LK7 (`docs/LK_PLAN.md`); extends ADR 0165 (watchers), 0166 (expressions) and 0215. Additions only: a watcher,
  a screen or a text saved before reads and fires as before. No new dependency.

## Context
A rule could join its conditions by AND, OR and XOR. It could not say "any two of these three", "this one counts
double", "under 30, and still so until it is over 35", or "only once it has held for five bars". The user answered
four questions before the round, each with the recommendation: gates in the text and in the form, the score as pairs of
condition and weight, the Schmitt trigger per condition, one Held for field on the watcher.

## Decisions
- **`at_least(k, c1, ..., cn)`** is true when $k$ or more of 2 to 20 conditions are. $k$ is a whole number from 1 to $n$.
- **`score(c1, w1, c2, w2, ...)`** is a number: the sum of the weights whose condition is true. 1 to 20 pairs, a weight
  from −1000 to 1000. It has no value while any condition is undecided. The sum is rounded to 9 decimals, so that
  0.1 + 0.2 reaches 0.3.
- **Decided when it can be (Kleene).** With one of three conditions undecided and two true, `at_least(2, ...)` is true
  whatever the third turns out to be. `score(...)` compared with a written number asks the same: the lowest and the
  highest sum the undecided conditions could still give; when both compare alike the answer is known. For `==` and
  `!=` only one value decides, as the values between the two may include the number. Anywhere else (in arithmetic,
  against another series) the score's empty value stays undecided, as `bars_since`'s (ADR 0215).
- **`schmitt(x, on, off)`** is a Schmitt trigger on two written numbers. With `on < off` it turns true when $x$ is
  under `on` and false when $x$ is over `off`; with `on > off` the mirror. Between them it keeps its state.
  - **A finite memory:** the state is read from the last bar outside the band, at most 100 bars back (`schmitt(x, on,
    off, n)`: $n$). A latch from the start of the history would give a watcher, which reads a tail, another state than
    the chart. With no bar outside the band there it is undecided, never "false": the first bar outside decides it.
  - An undecided bar hides the ones before it: what happened there is not known.
- **`held(c, n)`** is true when $c$ was true on each of the last $n$ bars: $1 - \text{within}(1 - c, n)$, so one false
  bar decides it and an undecided one leaves it open.
- **In the form**, a group's operator gains "at least so many of these" ($k$) and "a score of these reaches" (a
  threshold, and a weight on each row). A row that is above or below a *number* gains **until**, the other edge of its
  band. These are fields of the row and the group, not texts: the board, the message and the reason a symbol was left
  out read them, and one function (`expr_eval.reaches`, `schmitt`) computes both the form's and the text's.
  - A gate that can never change is refused when it is saved: $k$ over the rows, a threshold above the weights' sum or
    at most the least one, an `until` on the wrong side of the number.
- **Held for (bars)** on a watcher's rule (1 to 250, 1 is the behaviour until now): the rule fires on the $k$-th bar in a
  row on which it is true. It is a field of the watcher, not of the screen: a screen asks about today.
  - **The re-arm counts the rule's own false bars**, not "not held yet" ones. Otherwise one false bar inside a long
    state would give $k$ bars of "not held", arm the symbol, and send the message again $k$ bars later.
  - An undecided bar neither ends what held nor completes it.
  - A Python strategy's watcher refuses it: its entry is an event.
- **The Watch board:** a row that is latched shows the distance to its `until`; a gate has no distance yet (LK8 defines
  margins). A rule that is true and has not held long enough says how many more bars it needs.
- **`app.db` version 11 without a change of a table.** The rules live in JSON documents, and the new fields are written
  only when they are used, so a document saved before is byte-identical. The version is there for the other direction:
  code from before LK7 drops an alert it cannot read when it writes the document again. A newer file is refused by
  older code (ADR 0176), and `rollback` puts back the file of before the upgrade.

## Consequences
- The Screener, the watchers, the follow-ups' exits, the event studies and the Expression indicators have the four
  functions at once. A sweep of an event study refuses a value that leaves no band before the row's `until`.
- `tests/api/test_lk7_unchanged.py` runs 70 checks of watchers recorded before the round: the same firings, states and
  messages.
- The research agent's atoms do not use the gates: its trials do not move.
- The backtester's rule editor has none of them yet: it reads no expressions (ADR 0166), and its own groups stay AND,
  OR and XOR.
- RM4's "speak once, re-arm inside a band" can use `schmitt`.
