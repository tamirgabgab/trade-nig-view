# ADR 0243 — A state machine drawn, counted, and changed in its drawing

- Status: Accepted (2026-12-23)
- Round: LK15 (`docs/LK_PLAN.md`); extends ADR 0240 (the machine), 0221 (the Logic analyzer), 0233 and 0237 (the
  Schematic and Edit a copy) and 0168 (the Event study). No new dependency and no `app.db` change.

## Context
LK14's machine is written in a form and fires, and nothing shows it. Which state it is in is a word on the Watch board. Whether
its last state is ever reached, or a time limit ends most of its stories, is not said anywhere: a machine that never fires
looks like one that waits. The user wants to see it on the bars, to check it over the history, and to change it in its
drawing. The user's eleven answers are in `docs/LK_PLAN.md`.

## Decisions
- **One run, three readers.** `analysis/machine_history.py` runs LK14's engine once over a symbol's closed bars, the newest
  200,000, and the lane, the drawing and the counts are cut from it. The last four runs are kept, by a hash of the machine
  and of every value of the bars, so a pan of the chart runs nothing again. They cannot disagree with each other, and a test holds
  them to the Watch board's state.
- **A bar's state is the one after its close.** The bar still forming has none, so there the drawing and the lane's name
  stand where the last closed bar left them. A row is marked on the bar it moved the machine on, and it belongs to the state before.
- **Counted from the steps, not from runs of equal bars.** A row may lead to its own state, which is a new entry, and two
  equal bars do not show it. A stay is from an entry to the next step. The one that has not ended has no length and is told
  apart, and an entry by an unknown way (every way met there) belongs to no row. So a state's entries are its exits and the open
  stay, on any bars (a property test).
- **What followed is the Event study's engine as it is** (`/api/machine/followed`, a job): one variant a state, whose
  occurrences are the bars that entered it, and a baseline of the bars on which the state is known. So it has the study's
  costs, its next open, its episodes, its intervals, its FDR and its least number of cases, and no second opinion on any of them. The
  study's reading of a set and of its costs moved into methods that both call; its results did not change.
  - It is asked for by a button (the user's choice): each state and horizon is recorded once in the set's trial count, with the
    study's own. Measured on every change while a machine is written, it would have counted hundreds.
  - Under the least number of cases no number is shown, and the count stands beside every one that is.
  - A watcher of the extended hours is entered in them too, unlike a study: its session is 04:00 to 20:00 New York (four hours past
    an early close). No spread is sampled outside the regular hours, so there Settings' assumed one is charged.
- **A draft is read as the watcher will be.** The request holds a saved watcher's id or the whole rule that is being written, so
  its bars, its hours and its symbols are read by the same code.
- **The drawing is a column of states** (the user's choice): each a box with its rows written in it, their counts at the right end, and
  the arrows in a gutter beside them. It is read in the order the machine reads it, in a narrow panel too.
  `machineLayout.ts` lays it out by arithmetic: a line's height does not depend on its text, so nothing moves as the
  crosshair does. The rows that lead to one state share an arrow; ways that overlap get tracks of their own.
  - Rejected: a free graph with circles. It needs a layout library or positions that the user keeps, its labels are short, and
    the conditions are what is read here.
- **In the Schematic tab,** not in one of its own (the user's choice): the same buttons, the same list of rules, the same
  crosshair. `/api/schematic` still refuses a machine: it has no gates.
- **Each line is a button** whose name is what is read on it. Its whole sentence (where it leads, how many of the times) is its
  tooltip and is written under the drawing when it is picked.
- **It is changed in the watcher's form** (the user's choice), above the fields: one draft, two views. Only the fields of what is
  picked are there, so eight states do not make a page of forms. A row's arrow is pulled by its end to a state; **go to**
  in the fields does the same, and is the keyboard's way. A running watcher is changed as LK13 said, by **Edit a copy**.
- **The drawing's counts follow the draft,** 400 ms after a change, on the chart's symbol. Until they are in, the old ones
  stay, faint, where the machine still has the same states and rows. While it is not whole the line under the drawing says what is missing. When
  **Create watcher** is refused, the state that the refusal names is picked.
- **The lane is one row of cells,** one a stay, with the state's name; `-` is "not known", and the bars on which a state is
  entered again are listed. The Phase plane stays off: a machine has no two numbers that make its region.

## Consequences
- What followed a state is not a backtest: no stop, no target, no size. The panel says so in its words, and the guide too.
- A late state often has too few cases on one symbol. Measured on all of its watcher's symbols together they are more, and they are
  not independent: the study's intervals are clustered by date for that.
- A machine whose state is not known for many bars counts fewer: the number of those bars is said.
- `useRuleQuery` no longer asks again after a refusal (4xx), for the Phase plane and the Schematic too: the refusal is the answer.
- The form's dialog is taller (up to 880 px), for the drawing and the fields to be seen together.
