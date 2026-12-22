# ADR 0215 — Time and sequence in the expression language

- Status: Accepted (2026-12-21)
- Round: LK6 (`docs/LK_PLAN.md`); extends ADR 0166. Additions only: every text accepted before parses to the same tree
  and gives the same numbers. No new dependency and no `app.db` change.

## Context
NT3's language says what is true on a bar. It could not say when something was last true, how often, or in which
order: "RSI was under 30, and then the close crossed its average within five bars". The rounds after it (gates, margins, lanes,
the gate schematic) are built on what this round fixes, so each definition is written here. The user answered five
questions before the round, each with the recommendation.

## Decisions
- **`a then b within n`** is the language's one new syntax: $b$ on this bar and $a$ on one of the $n$ bars before it,
  never on the same bar (SVA's `a ##[1:n] b`, read at $b$'s bar). "The same bar will do" is `within(a, n) and b`.
  - It holds on $b$'s bar and is never marked back on $a$'s, so there is no lookahead. When $b$ stays true for some
    bars, so does the sequence; a watcher fires on the edge as on any rule.
  - It chains left to right without a limit of its own: `a then b within 5 then c within 10`. The first side's window
    grows by $n$, so a chain adds up toward the 250 bars, and each link counts one level of depth.
  - It binds loosest, below `or`. After `within n` an `and`, an `or` or a comparison is an error that asks for
    parentheses: `a then b within 5 and c` has two readings, and a rule must not be quietly the other one.
  - `then` is a reserved word. `within` is not: it is also a function, and only after `then`'s second side is it the
    sequence's word. A text with either was refused before, so no saved rule changes meaning.
- **`within(c, n)`** is Kleene's `or` of the last $n$ bars: one true bar decides it, an undecided one leaves it
  undecided otherwise. The bars before the first are undecided, not false.
- **`count(c, n)`** has no value when any of its $n$ bars is undecided, as every window: a count of the bars that
  happen to be known reads too low, and `count(c, n) <= 2` would fire on the first bars of a history.
- **`bars_since(c)`** looks back 100 bars, `bars_since(c, n)` $n$. It needs a stated reach: a watcher reads a tail, and
  the same number must come out of the tail and of the chart. A fixed 250 would use the whole budget of a path and refuse
  `bars_since(close > mean(close, 20))`; "whatever is left" would change its reach when an inner window changes. No
  value when $c$ was not true there, or when an undecided bar is nearer than the last true one.
  - Compared with a written number it is still decided when it can be: with none in 100 known bars, `bars_since(c) > 50`
    is true and `bars_since(c) < 10` false. Left undecided, a watcher would never count those bars as false, never
    re-arm, and fall silent after its first firing. Only a number beyond the reach is undecided (`bars_since(c) < 150`).
    This holds only for `bars_since(...)` itself against a written number, in the expression: inside arithmetic, `min`
    or against another `bars_since`, and in a screener row that compares with a number in its own fields, the empty
    value stays undecided. The guide sends those to `within`.
- **`percentile_rank(x, n)`** is the registry's own `percent_rank` (HV Percentile, Pine's `ta.percentrank`): the share
  of the $n$ values *before* this bar that are at most this one. It reads $n + 1$ bars.
- **`if(c, a, b)`** takes two numbers or two truths. An undecided $c$ has no value even when both sides agree; the side
  not taken may be undecided.
- **`sign(x)`** is 1, 0 or −1. **`clip(x, lo, hi)`** takes series as its bounds; where `lo > hi` it has no value, and two
  written numbers in the wrong order are an error.

## Consequences
- The screener, the watchers, the follow-ups' exits, the event studies and the Expression indicators have them at once,
  and the editor completes them: one compiler, one closed list.
- The research agent's space of atoms does not use them: its trials' count and results do not move.
- The live board shows a sequence as one condition, met or not, without a distance. LK8 opens it.
- A decided comparison may now have a side with no value (`bars_since` past its reach): the board shows it as not met
  with no distance, and LK8's margins must allow for it.
- The backtester and the strategies' rule editor read no expressions yet (ADR 0166).
