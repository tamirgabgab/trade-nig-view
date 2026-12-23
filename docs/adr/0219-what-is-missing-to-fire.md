# ADR 0219 — What is missing to fire: the condition that blocks, its distance in σ, and a gate's score

- Status: Accepted (2026-12-22); amended by ADR 0246
- Round: LK8 (`docs/LK_PLAN.md`); extends ADR 0169 (the Watch board) and 0217 (gates). No firing, verdict, message or
  saved rule changes. No new dependency.

## Context
The board gave each row a distance in % and in ATR, and the watcher the farthest one's. A % compares nothing across
rows (RSI 36 against 30 is 20%, a price 20% away is another matter), an XOR, a k-of-n and a score had no distance, and
an expression that was more than one comparison was only true or false. The user answered four questions before the
round, each with the recommendation: σ for everything with ATR beside prices; the sort by the conditions still needed
and then σ; `and`, `or`, `not`, `at_least` and `score` opened into their parts, with a sequence as one line that tells
its progress; a window of 60 bars.

## Decisions
- **One tree.** The watcher's groups, their rows and an expression's own gates are branches of one tree, and every
  branch is a weighted sum against a number: `and` of $n$ is $\ge n$, `or` is $\ge 1$, `not` is $< 1$, `at_least` is
  $\ge k$, a score is itself. So a gate has one meaning in the form and in the text
  (`analysis/missing.py`), and LK9 can draw the same tree.
- **What is needed:** the smallest number of conditions that have to turn; among those choices, the fewest whose
  value is still undecided, and then the one whose farthest condition is nearest. That farthest condition is the one that *blocks*. A part that pushes the wrong way (a
  `not`, a negative weight) has to stop holding, so its distance is its margin.
  - Lexicographic (count, then distance), not a sum of distances: distances of conditions that move together do not
    add up, and "one more condition" is what the user reads.
  - A small knapsack over the parts, nearest first, not a search over subsets: 20 conditions with weights are cheap.
    `tests/golden/test_golden_missing.py` compares it with a search over every subset on 1,440 random trees.
- **σ is a typical one-bar move of the gap itself:** the root mean square of its last 60 one-bar changes. The gap's and
  not the value's, so that a price against a moving average counts both sides' moves. Around zero and not around the
  mean, so a steady drift counts as movement. 60 bars estimate a standard deviation to about 9%
  ($1/\sqrt{2 \cdot 60}$). It says how far, not how likely.
  - None under 61 bars, with a missing change, or when the gap does not move.
  - None for a clock, a counter, a flag or a label (`hour` or the Calendar indicator's, `days_to`, `count`,
    `bars_since`, a sector, a regime, a squeeze's state): their steps are not a spread. They keep the gap in their own
    units.
- **A distance that is not known is not guessed.** A condition with no distance (a sector, a sequence, a crossing
  already past) that has to turn is the one named, and the row sorts after every known distance with as many
  conditions. An undecided condition counts and is not measured. An XOR needs one row to turn, the one with the fewest
  conditions of its own, and names none. A crossing on this bar that blocks by holding (under a `not`) says that it
  clears on the next bar. A score nothing can reach says that it can never hold.
- **The verdicts stay the check's.** A form's row takes its verdict from the check, an expression's parts are compiled
  by the same compiler on the same bars, and a branch is joined by `screen.gated`, the function the check itself calls.
  A test compares an opened expression with the whole one, compiled, on every bar.
- **A sequence is one condition** (`then`, `held`, `within`, `count`) with its progress: "1 of 2 steps, 4 bars left".
- **N of M stays by the form's rows.** When the conditions needed are not the rows that miss, the board adds "needs 1
  more".
- **The % moved** to the opened row and the CSV; the row's own `pct` and `atr` are gone, as the blocking condition has
  them.
- **No schema version.** A board row is a JSON body that every check writes again. A row stored before the round is
  recognised by its missing groups and read at the next check, without waiting for a new bar and without firing; one
  that fired on its last bar keeps saying so.

## Consequences
- About 1 ms a symbol for a rule with several gates (5 ms for one of 31 conditions), on the arrays and the cached
  indicators the check already has.
- `tests/api/test_nt7_unchanged.py` and `test_lk7_unchanged.py` still compare the board recorded before: each form's
  row's values, verdict, % and ATR.
- "Closest to firing" orders some watchers differently than before: an "any of these" with three missing rows needs
  one, not three.
- A condition written twice counts twice, and each is taken as moving alone.
