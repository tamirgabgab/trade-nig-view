# ADR 0240 — A watcher that is a state machine

- Status: Accepted (2026-12-23); amended by ADR 0246
- Round: LK14 (`docs/LK_PLAN.md`); extends ADR 0165 (watchers), 0166 (expressions), 0169 (the Watch board), 0217
  (gates and `hold_bars`) and 0230 (memory in the language). `app.db` is version 16. No new dependency.

## Context
A rule of rows says what is true now. "It broke out, then came back to the level it broke, then went on" is a story with an
order, a time for each part, and prices of its own. LK11's `then` and `latch` tell short ones, but the price of an earlier
step cannot be read later, and a long expression does not say which part has already happened. The user wants named
states, what moves from one to another, a time limit, prices kept on the way and a cancel. The user's eight answers are
in `docs/LK_PLAN.md`.

## Decisions
- **A third kind of rule in a watcher,** beside its rows and a Python strategy, written in a form. Idle is always there;
  up to 8 states of the user's own, each with up to 6 rows "when an expression is true, go to a state", a time limit, and
  up to 4 values to remember. It is kept in its watcher and reused by **Edit a copy**.
- **One clock: the bar's close.** On a bar the machine takes one step at the most. In a state it entered on an earlier bar it
  reads the cancel, then the state's rows in their order, then the time limit: entered on bar e with a limit of L, it leaves
  on bar e + L, and a row on that bar comes first. An undecided condition moves nothing, and the limit goes on counting.
  The start is read in Idle only.
- **Every state but Idle has a time limit** (the user's choice), and the limits' chain leads back to Idle. So the machine is
  never stuck in a state, and what it is on a bar depends on a bounded past unless its rows keep it going.
- **What is remembered is one number,** taken at the close of the entry's bar from what was remembered before that step, as
  registers on one clock edge: `peak = @high_since` keeps the high of the state that is left. Each state also has
  `@entry_close`, `@entry_high`, `@entry_low`, `@high_since` and `@low_since` by itself. Idle forgets everything. A name is
  refused where some way from Idle has not set it: the check walks the graph, so a `@name` in a saved machine always
  means something, and a value that only some of the ways have set is not remembered there. `@` is the expression
  language's only in a machine's texts; anywhere else it is refused by name.
- **The state is known or it is not; it is never guessed.** The state follows from all the bars before, and a watcher reads
  a tail of them. A run therefore follows *every* way the machine could have gone from its first bar on: each state it could
  already be in, and every state those lead to, with what each remembers where the bars tell it. A condition on a value
  from before the bars is taken both ways. From the first bar on which they have all come together, in Idle or in one state
  entered on that bar with the same values, there is one path. Until then the board says **Not known yet** and nothing
  fires. Two runs from different bars never disagree (a property test against the scalar model on the whole history).
  - Rejected: starting in Idle on the first bar read. It is wrong whenever the machine was on its way, and the answer
    would change with the length of the tail.
  - Rejected: following the set of possible states without what each remembers. It was the first version. A machine with
    two states that go to each other by a remembered price was then never known, so it would never have rung.
  - Rejected: waiting for Idle alone. A Long and a Short that go to each other at each crossing are never surely in Idle,
    and would never have rung (found in the round's review).
  - At most 5,000 ways are followed (1,000 until LK16, ADR 0246). A machine with more is not known on those bars.
  - Only a value that is still read keeps ways apart (`State.holds`). One that no condition reads on any way onward is
    left out of the message and the board where it is not known; it does not hide the state.
  - A machine whose start is true on every bar may never be known: where it is depends on when it began. So may one that
    goes round its states without Idle while it reads a value from its start. That is the definition, and the guide says
    so.
- **What a watcher keeps** is the last bar on which the machine was in Idle and, when that is long ago, a state it entered
  since: its name, the bar it was entered on, that bar's close and the values it remembered there. It is the oldest one in
  the newer half of the bars that a check reads. Each check goes on from the first of these that it can:
  1. **From Idle,** while that bar is in the bars read. All that is remembered is taken again from the bars, so a split or a
     dividend rescales it with them.
  2. **From the state,** when Idle is further back. What it has remembered since is taken again from the bars. When the
     entry's bar has another close than the one read then, the prices were adjusted: the bars are asked first (`settle`),
     and only where they do not tell the state are its prices multiplied by the closes' ratio.
  3. **From the bars alone,** for a new watcher or after a gap longer than the bars read. When they do not tell the state, it is
     asked once of the whole history (LK16, ADR 0246).
  - The number of bars read is therefore fixed by the machine: its longest look-back's tail and every limit in a row.
  - Limit: in the second case, where the bars do not tell the state, a remembered value that the language does not mark as a
    price (`close - 2 * atr(14)`) is not rescaled by an adjustment.
  - Rejected: keeping a bar only, and proving the state again from it. It was the first version. A machine that goes round
    its states without Idle then read one bar more on each check, and lost its state after 5,000 bars when a condition read a
    value from its start (both found in the round's reviews).
  - Rejected: keeping the newest state. Its bar's close may still be corrected by a late print, which is not an adjustment,
    and a dividend whose factor comes after the machine has moved on does not show on it. Its prices would then stay wrong.
- **It fires on entering a state marked Ring on entering.** The message has the state, the way to it and the named values:
  `Continuation (Idle → Breakout → Pullback → Continuation); level 101.50; top 104.20`. Held for, Re-arm and Cooldown are not
  offered: the states say when it fires. Several entries since the last check are one message, as for a rule of rows.
- **The Watch board** shows the state and the bars left in it. Its conditions are the rows out of that state, any one of them
  enough, so Blocking and Distance say what is nearest. The opened row adds the bars since the entry, where the
  limit leads, and what is remembered.
- **A follow-up's "rule is false" exit** is, for a machine, the first bar on which it is known to be in no state that rings.
- **The lanes, the phase plane and the schematic refuse a machine** and say why: they draw rows. LK15 draws its states.
- **The page keeps the draft by the states' numbers,** not their names, so a state can be renamed while its rows are typed,
  and a state that is removed leaves its rows asking for another. What a machine must be is the backend's to say
  (`models/machines.py`), and the form shows the backend's own words. For that `ApiError` now gives a validator's
  message in place of "Request validation failed", in every form.
- **`app.db` version 16** rewrites nothing. The version keeps older code, which drops an alert it cannot read, off the file.
- **Three templates** (`machineTemplates.json`) are read by the form and by a backend test, which checks that each one goes
  through all of its states on the test data.

## Consequences
- A watcher saved before LK14 is the same document and gives the same firings (LK7's test of unchanged watchers stands).
- The state of a machine with long limits needs more bars: a check reads the rule's tail and before it the sum of the limits,
  up to 5,000 bars.
- `CLAUDE.md` §10 holds: a machine tells, it places nothing.
