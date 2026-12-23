# ADR 0240 — A watcher that is a state machine

- Status: Accepted (2026-12-23)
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
  means something, and a value that only some of the ways have set is not remembered there. `@` is the expression language's only in a machine's texts; anywhere else it is refused by name.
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
  - At most 1,000 ways are followed. A machine with more is not known on those bars.
  - A machine whose start is true on every bar may never be known: where it is depends on when it began. That is the
    definition, and the guide says so.
- **What a watcher keeps is one bar:** the last on which the machine was in Idle, or, while it has not been there, the bar
  from which its ways came together. A kept bar further back than all the time limits in a row gives way to a nearer one
  that tells the same state, so a machine that is never in Idle again does not read more bars on each check. Each check
  walks again from the kept bar on bars read again. The state, its age and its prices follow from the bars, so a restart
  changes nothing, and a split or a dividend moves the remembered prices with the others. The rejected way, keeping the
  state and its prices, would leave an old price behind after an adjustment.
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
