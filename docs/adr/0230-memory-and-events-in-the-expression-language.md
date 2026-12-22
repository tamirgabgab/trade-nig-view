# ADR 0230 — Memory and events in the expression language

- Status: Accepted (2026-12-22)
- Round: LK11 (`docs/LK_PLAN.md`); extends ADR 0166 (expressions), 0215 (time and sequence) and 0217 (gates and the
  Schmitt trigger). Additions only: every saved text parses to the same tree and gives the same numbers. No new
  dependency and no `app.db` change.

## Context
The language could say what is true now, what was true within n bars, and one thing after another. It could not keep a
state between two events ("in a breakout until the exit"), remember a price ("5% under the high since the entry"),
count events from another one, wait at least some bars, or ask that something hold all the way. The user, an engineer
of digital logic, asked for flip-flops, and then whether D and T come beside JK.

## Decisions
- **The flip-flops**, each a function of truths:

  | Flip-flop | Text |
  |---|---|
  | SR | `latch(set, reset)` |
  | JK | `latch(j, k, "toggle")` |
  | T | `toggle(t, reset)` |
  | D with an enable | `value_when(c, x)`, of a number or a truth |
  | D | `lag(x, 1)`, as before |

- **Set and reset on one bar** (the user's choice): the text says who wins, `"reset"` when it says nothing, `"set"`, or
  `"toggle"`, which turns the state over.
- **A finite memory**, `schmitt`'s rule (ADR 0217): 100 bars, or a number up to 250. A watcher reads a tail of the
  history; a memory from its start would give it another state than the chart. With no event in the memory the answer
  is **undecided** (the user's choice), never "false".
- **`toggle` needs a reset.** Without one its state is the parity of every event since the first bar, which no tail
  knows. It is the count since the reset, odd or even.
- **Three-valued:** an event is known only when no undecided bar comes after it. A latch is decided again by the next
  bar whose inputs decide it whatever came before. The rule is a little stricter than it must be: a set that is
  undecided while the latch is already on leaves it undecided. The tests check that a decided answer is the same however
  the undecided bars turn out.
- **`highest_since(c, x)`, `lowest_since(c, x)`, `count_since(c, reset)`:** the first two read the event's bar too; the
  count starts after it, so that it is 0 there.
- **`rose(c)` and `fell(c)`** are the edges of a truth. A cross stays `cross_above`: it asks for two numbers.
- **`within 3 to 10`** (the user's choice of words) is a delay range. `within 10` stays 1 to 10.
- **`a then b within 5 while c`:** $c$ holds on every bar from $a$'s to $b$'s, both included, as SystemVerilog's
  `throughout`. `while` takes all of `c and d`, as `then` does its step; the next `then` goes on after it. A guard is
  read back as far as $a$ is, so its look-back counts in the 250 bars.
- **In the text only** (the user's choice): no new fields in the watchers' and the screener's form.
- **The Watch board** says "the next in 3 to 5 bars" for a range whose first bar has not come, and a step whose guard
  broke is not counted as done.
- `to` and `while` are read only after `within`'s number, so they stay free as names.

## Consequences
- The Screener, the watchers, the follow-ups' exits, the event studies and the Expression indicators have them at once.
  On the Logic analyzer and the Phase plane a memory is one condition, true or false.
- The schematic (LK12, LK13) draws each as a block, and the state machines (LK14) use the same events, ranges and limits.
- The research agent's atoms do not use them: its trials do not move.
